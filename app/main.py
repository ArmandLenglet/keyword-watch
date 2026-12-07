import csv
import io
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import db, scanner

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init()
    scanner.start()
    yield


app = FastAPI(title="keyword-watch", lifespan=lifespan)


class KeywordIn(BaseModel):
    keyword: str = Field(min_length=2, max_length=100)


@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC / "index.html").read_text(encoding="utf-8")


@app.get("/api/keywords")
def keywords():
    return db.list_keywords()


@app.post("/api/keywords", status_code=201)
def add_keyword(body: KeywordIn):
    kw = body.keyword.strip()
    if not db.add_keyword(kw):
        raise HTTPException(409, "Mot-clé déjà existant")
    threading.Thread(target=scanner.scan_keyword, args=(kw,), daemon=True).start()
    return {"ok": True}


@app.delete("/api/keywords/{kid}")
def remove_keyword(kid: int):
    if not db.delete_keyword(kid):
        raise HTTPException(404, "Introuvable")
    return {"ok": True}


@app.get("/api/mentions")
def mentions(keyword: str | None = None, source: str | None = None,
             q: str | None = None, limit: int = Query(200, le=1000)):
    return db.search_mentions(keyword, source, q, limit)


@app.post("/api/scan")
def scan_now():
    if scanner.state["running"]:
        return {"started": False, "reason": "scan déjà en cours"}
    threading.Thread(target=scanner.scan_all, daemon=True).start()
    return {"started": True}


@app.get("/api/status")
def status():
    return {**scanner.state, "interval": scanner.INTERVAL}


@app.get("/api/stats")
def stats():
    return db.stats()


@app.get("/api/export.csv")
def export_csv():
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["keyword", "source", "origin", "site", "author", "title", "url", "published", "seen_at"])
    for m in db.search_mentions(limit=1000):
        w.writerow([m["keyword"], m["source"], m["origin"], m["site"], m["author"],
                    m["title"], m["url"], m["published"], m["seen_at"]])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=mentions.csv"})
