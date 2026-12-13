FROM python:3.12-slim
WORKDIR /srv
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir -p /data && chown 10001 /data
COPY app ./app
COPY samples ./samples
ENV VAULT_DB=/data/folio.sqlite3 HOME=/data
USER 10001
EXPOSE 8004
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8004","--no-access-log"]
