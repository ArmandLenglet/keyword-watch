import logging
import os
import threading
import time

from . import db
from .sources import SOURCES

log = logging.getLogger("scanner")
INTERVAL = int(os.environ.get("SCAN_INTERVAL", "900"))
PAUSE = 1.5

state = {"running": False, "last_run": None, "last_new": 0, "errors": []}
_scan_lock = threading.Lock()


def scan_keyword(kw: str) -> int:
    new = 0
    for src in SOURCES:
        try:
            for m in src(kw):
                if m.get("url") and db.save_mention(kw, m):
                    new += 1
        except Exception as e:
            msg = f"{src.__name__} / {kw} : {type(e).__name__}"
            log.warning(msg)
            state["errors"] = (state["errors"] + [msg])[-20:]
        time.sleep(PAUSE)
    return new


def scan_all() -> int:
    if not _scan_lock.acquire(blocking=False):
        return 0  # un scan est déjà en cours
    try:
        state["running"] = True
        state["errors"] = []
        total = 0
        for k in db.list_keywords():
            total += scan_keyword(k["keyword"])
        state["last_new"] = total
        state["last_run"] = db.now()
        return total
    finally:
        state["running"] = False
        _scan_lock.release()


def loop():
    time.sleep(5)
    while True:
        try:
            scan_all()
        except Exception:
            log.exception("scan loop")
        time.sleep(INTERVAL)


def start():
    threading.Thread(target=loop, daemon=True).start()
