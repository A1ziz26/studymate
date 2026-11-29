import json
import threading
import time
import uuid
from pathlib import Path
from typing import List

from fastapi import APIRouter, File, HTTPException, Query, UploadFile

from .db import get_conn
from .qparse import parse_question
from .qparse_vlm import parse_question_vision
from .questions_beta import NewQuestion, add_beta

D_DIR = Path(__file__).resolve().parent.parent / "data" / "drafts"
D_DIR.mkdir(parents=True, exist_ok=True)

EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_BYTES = 10 * 1024 * 1024

router = APIRouter(prefix="/beta/drafts")
_started = False
_lock = threading.Lock()


def _next_job():
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM drafts WHERE status = 'queued' ORDER BY id LIMIT 1").fetchone()
        if row:
            conn.execute("UPDATE drafts SET status = 'processing' WHERE id = ?", (row["id"],))
        return row


def _work():
    while True:
        job = _next_job()
        if job is None:
            time.sleep(1.5)
            continue
        path = D_DIR / job["disk_name"]
        try:
            fn = parse_question_vision if job["reader"] == "vision" else parse_question
            result = fn(path.read_bytes())
            with get_conn() as conn:
                conn.execute("UPDATE drafts SET status = 'ready', payload = ?, error = NULL "
                             "WHERE id = ?", (json.dumps(result), job["id"]))
            path.unlink(missing_ok=True)
        except Exception as e:
            with get_conn() as conn:
                conn.execute("UPDATE drafts SET status = 'failed', error = ? WHERE id = ?",
                             (f"{type(e).__name__}: {e}", job["id"]))


def start_worker():
    global _started
    with _lock:
        if _started:
            return
        _started = True
    with get_conn() as conn:      # a restart can interrupt a job, so queue it again
        conn.execute("UPDATE drafts SET status = 'queued' WHERE status = 'processing'")
    threading.Thread(target=_work, daemon=True).start()


def _remove(did):
    with get_conn() as conn:
        row = conn.execute("SELECT disk_name FROM drafts WHERE id = ?", (did,)).fetchone()
        conn.execute("DELETE FROM drafts WHERE id = ?", (did,))
    if row:
        (D_DIR / row["disk_name"]).unlink(missing_ok=True)


@router.post("")
def add_drafts(files: List[UploadFile] = File(...), reader: str = Query("vision")):
    if reader not in ("vision", "ocr"):
        raise HTTPException(400, "Unknown reader")
    staged = []
    for f in files:
        ext = Path(f.filename or "").suffix.lower()
        if ext not in EXTS:
            raise HTTPException(400, f"{f.filename}: use jpg, png, webp or gif")
        data = f.file.read()
        if len(data) > MAX_BYTES:
            raise HTTPException(400, f"{f.filename} is larger than 10 MB")
        staged.append((f.filename, f"{uuid.uuid4().hex}{ext}", data))
    with get_conn() as conn:
        for name, disk, data in staged:
            (D_DIR / disk).write_bytes(data)
            conn.execute("INSERT INTO drafts (filename, disk_name, reader) VALUES (?, ?, ?)",
                         (name, disk, reader))
    return {"queued": len(staged)}


@router.get("")
def list_drafts():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM drafts ORDER BY id").fetchall()
    return [{"id": r["id"], "filename": r["filename"], "status": r["status"],
             "error": r["error"],
             "payload": json.loads(r["payload"]) if r["payload"] else None}
            for r in rows]


@router.post("/{did}/retry")
def retry(did: int):
    with get_conn() as conn:
        conn.execute("UPDATE drafts SET status = 'queued', error = NULL "
                     "WHERE id = ? AND status = 'failed'", (did,))
    return {"ok": True}


@router.post("/{did}/save")
def save(did: int, q: NewQuestion):
    saved = add_beta(q)              # same checks as the single-question form
    _remove(did)
    return saved


@router.delete("/{did}")
def discard(did: int):
    _remove(did)
    return {"deleted": did}