import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StrictBool
from starlette.concurrency import run_in_threadpool

from .extract import LIMIT, fields, preview
from .generate import generate
from .search import retrieve
from .storage import ROOT, init, insert, session


@asynccontextmanager
async def lifespan(app):
    init()
    yield


app = FastAPI(title="Folio", lifespan=lifespan, docs_url=None, redoc_url=None)
static = ROOT / "app" / "static"
app.mount("/static", StaticFiles(directory=static), name="static")


@app.middleware("http")
async def local(request: Request, call_next):
    host = request.headers.get("host")
    if host not in ("127.0.0.1:8004", "localhost:8004") or request.headers.get(
        "origin"
    ) not in (None, "http://" + host):
        return JSONResponse({"detail": "Local requests only"}, 403)
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        upload = request.url.path == "/api/documents"
        if (
            not size.isdecimal()
            or len(size) > 8
            or int(size) > (LIMIT if upload else 10000)
        ):
            return JSONResponse({"detail": "Request too large"}, 413)
        if request.headers.get("content-type", "").split(";")[0] != (
            "application/pdf" if upload else "application/json"
        ):
            return JSONResponse({"detail": "Unexpected content type"}, 415)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; frame-ancestors 'none'; object-src 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/")
def index():
    return FileResponse(static / "index.html")


@app.get("/api/documents")
def library():
    with session() as db:
        pages = [
            dict(p)
            for p in db.execute(
                "SELECT p.id,p.doc,d.name,p.number,p.source FROM pages p JOIN documents d ON d.id=p.doc ORDER BY p.id"
            )
        ]
    return {
        "pages": pages,
        "configured": bool(os.getenv("OPENAI_API_KEY") and os.getenv("OPENAI_MODEL")),
    }


@app.post("/api/documents")
async def upload(request: Request, name: str):
    if (
        not 4 < len(name) <= 100
        or not name.lower().endswith(".pdf")
        or not name.isprintable()
        or "/" in name
        or chr(92) in name
    ):
        raise HTTPException(400, "Expected a short PDF filename.")
    try:
        return {"added": await run_in_threadpool(insert, name, await request.body())}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


@app.get("/api/pages/{key}")
def page(key: int):
    with session() as db:
        p = db.execute(
            "SELECT p.id,p.doc,d.name,p.number,p.source,p.body FROM pages p JOIN documents d ON d.id=p.doc WHERE p.id=?",
            (key,),
        ).fetchone()
        if not p:
            raise HTTPException(404, "Unknown page")
        return dict(p, fields=fields(p["body"]))


@app.get("/api/pages/{key}/image")
def image(key: int):
    with session() as db:
        row = db.execute(
            "SELECT d.pdf,p.number FROM pages p JOIN documents d ON d.id=p.doc WHERE p.id=?",
            (key,),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Unknown page")
    return Response(preview(*row), media_type="image/png")


class Question(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    cloud_consent: StrictBool = False


@app.post("/api/search")
def search(q: Question):
    if len(q.query.strip()) < 2:
        raise HTTPException(400, "Enter a question.")
    with session() as db:
        hits = retrieve(db, q.query)
    answer = generate(q.query, hits) if q.cloud_consent and hits else None
    for hit in hits:
        del hit["body"], hit["rank"]
    return {"hits": hits, "draft": answer}
