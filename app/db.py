import hashlib
import os
import sqlite3
import threading
from datetime import datetime, timezone

DATA_DIR = os.environ.get("DATA_DIR", "/data")
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "veille.db")

_lock = threading.Lock()


def conn():
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def init():
    with _lock, conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS keywords (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                keyword TEXT UNIQUE NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS mentions (
                id TEXT PRIMARY KEY,
                keyword TEXT NOT NULL,
                source TEXT, origin TEXT, site TEXT, author TEXT,
                title TEXT, url TEXT, published TEXT, seen_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_mentions_keyword ON mentions(keyword);
            CREATE INDEX IF NOT EXISTS idx_mentions_seen ON mentions(seen_at);
            """
        )


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def add_keyword(kw: str):
    with _lock, conn() as c:
        try:
            c.execute("INSERT INTO keywords(keyword, created_at) VALUES (?,?)", (kw, now()))
            return True
        except sqlite3.IntegrityError:
            return False


def list_keywords():
    with conn() as c:
        rows = c.execute(
            """SELECT k.id, k.keyword, k.created_at,
                      (SELECT COUNT(*) FROM mentions m WHERE m.keyword = k.keyword) AS mentions
               FROM keywords k ORDER BY k.keyword"""
        ).fetchall()
    return [dict(r) for r in rows]


def delete_keyword(kid: int):
    with _lock, conn() as c:
        row = c.execute("SELECT keyword FROM keywords WHERE id=?", (kid,)).fetchone()
        if not row:
            return False
        c.execute("DELETE FROM keywords WHERE id=?", (kid,))
        c.execute("DELETE FROM mentions WHERE keyword=?", (row["keyword"],))
        return True


def save_mention(kw: str, m: dict) -> bool:
    uid = hashlib.sha1((kw + m["url"]).encode()).hexdigest()
    with _lock, conn() as c:
        try:
            c.execute(
                "INSERT INTO mentions VALUES (?,?,?,?,?,?,?,?,?,?)",
                (uid, kw, m["source"], m["origin"], m["site"], m["author"],
                 m["title"], m["url"], m["published"], now()),
            )
            return True
        except sqlite3.IntegrityError:
            return False


def search_mentions(keyword=None, source=None, q=None, limit=200):
    sql = "SELECT * FROM mentions WHERE 1=1"
    args = []
    if keyword:
        sql += " AND keyword=?"
        args.append(keyword)
    if source:
        sql += " AND source=?"
        args.append(source)
    if q:
        sql += " AND (title LIKE ? OR origin LIKE ? OR site LIKE ? OR author LIKE ?)"
        args += [f"%{q}%"] * 4
    sql += " ORDER BY seen_at DESC LIMIT ?"
    args.append(min(int(limit), 1000))
    with conn() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def stats():
    with conn() as c:
        by_source = [dict(r) for r in c.execute(
            "SELECT source, COUNT(*) AS n FROM mentions GROUP BY source ORDER BY n DESC")]
        by_site = [dict(r) for r in c.execute(
            "SELECT site, COUNT(*) AS n FROM mentions WHERE site<>'' GROUP BY site ORDER BY n DESC LIMIT 15")]
        total = c.execute("SELECT COUNT(*) FROM mentions").fetchone()[0]
    return {"total": total, "by_source": by_source, "by_site": by_site}
