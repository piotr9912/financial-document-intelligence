import hashlib
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import sqlite_vec

from .extract import extract
from .search import encode

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def session():
    db = sqlite3.connect(os.getenv("VAULT_DB", "folio.sqlite3"), timeout=15)
    try:
        db.enable_load_extension(True)
        try:
            sqlite_vec.load(db)
        finally:
            db.enable_load_extension(False)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            yield db
    finally:
        db.close()


def insert(name, data):
    digest = hashlib.sha256(data).hexdigest()
    with session() as db:
        if db.execute("SELECT 1 FROM documents WHERE id=?", (digest,)).fetchone():
            return False
    rows = extract(data)
    with session() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT COUNT(*) FROM documents").fetchone()[0] >= 40:
            raise ValueError("Library full (40 documents).")
        if not db.execute(
            "INSERT OR IGNORE INTO documents VALUES(?,?,?)", (digest, name, data)
        ).rowcount:
            return False
        db.executemany(
            "INSERT INTO pages(doc,number,source,body,embedding) VALUES(?,?,?,?,?)",
            [(digest, n, s, t, encode(t)) for n, s, t in rows],
        )
    return True


def init():
    with session() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY,name TEXT NOT NULL,pdf BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS pages(id INTEGER PRIMARY KEY,doc TEXT REFERENCES documents(id),
         number INTEGER,source TEXT,body TEXT,embedding BLOB NOT NULL,UNIQUE(doc,number));
        """)
    for f in sorted((ROOT / "samples").glob("*.pdf")):
        insert(f.name, f.read_bytes())
