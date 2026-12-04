import json
from typing import Dict

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from .qparse_vlm import parse_question_vision
from pydantic import BaseModel

from .db import get_conn
from .qparse import parse_question
import uuid
from pathlib import Path
from .questions import Q_DIR
from .dedupe import canonical, fingerprint, find_duplicate

router = APIRouter(prefix="/beta/questions")
LETTERS = ("A", "B", "C", "D", "E")


class NewQuestion(BaseModel):
    text: str
    options: Dict[str, str]
    correct: str
    difficulty: int
    force: bool = False


def _row(r):
    d = dict(r)
    d.pop("image_name", None)
    name = d.pop("figure_name", None)
    d["figure_url"] = f"/qimg/{name}" if name else None
    d["options"] = json.loads(d["options"]) if d.get("options") else None
    return d


@router.post("/parse")
def parse(file: UploadFile = File(...), reader: str = Query("ocr")):
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(400, "Please upload an image file")
    data = file.file.read()
    try:
        if reader == "vision":
            return parse_question_vision(data)
        return parse_question(data)
    except Exception as e:
        raise HTTPException(400, f"Could not read that image ({type(e).__name__}: {e})")


@router.get("")
def list_beta():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM questions WHERE options IS NOT NULL ORDER BY id DESC")
        return [_row(r) for r in rows]


@router.post("")
def add_beta(q: NewQuestion):
    correct = q.correct.upper()
    if correct not in LETTERS:
        raise HTTPException(400, "Correct answer must be A to E")
    if not 1 <= q.difficulty <= 10:
        raise HTTPException(400, "Difficulty must be 1 to 10")
    if not q.text.strip():
        raise HTTPException(400, "The question text is empty")
    opts = {k.upper(): v.strip() for k, v in q.options.items()
            if k.upper() in LETTERS and v.strip()}
    if len(opts) < 2:
        raise HTTPException(400, "Add at least two options")
    if correct not in opts:
        raise HTTPException(400, "The correct option has no text")
    canon = canonical(q.text, opts)
    fp = fingerprint(canon)
    with get_conn() as conn:
        if not q.force:
            dup = find_duplicate(conn, fp, canon)
            if dup:
                raise HTTPException(409, detail=dup)
        cur = conn.execute(
            "INSERT INTO questions (image_name, text, options, correct, difficulty, "
            "fingerprint, norm) VALUES (NULL, ?, ?, ?, ?, ?, ?)",
            (q.text.strip(), json.dumps(opts), correct, q.difficulty, fp, canon))
        row = conn.execute("SELECT * FROM questions WHERE id = ?",
                           (cur.lastrowid,)).fetchone()
    return _row(row)

FIG_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


@router.post("/{qid}/figure")
def set_figure(qid: int, file: UploadFile = File(...)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in FIG_EXTS:
        raise HTTPException(400, "Use a jpg, png or webp image")
    data = file.file.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(400, "Image is larger than 10 MB")
    with get_conn() as conn:
        row = conn.execute("SELECT figure_name FROM questions WHERE id = ?",
                           (qid,)).fetchone()
        if row is None:
            raise HTTPException(404, "Question not found")
        name = f"{uuid.uuid4().hex}{ext}"
        (Q_DIR / name).write_bytes(data)
        conn.execute("UPDATE questions SET figure_name = ? WHERE id = ?", (name, qid))
    if row["figure_name"]:
        (Q_DIR / row["figure_name"]).unlink(missing_ok=True)
    return {"figure_url": f"/qimg/{name}"}


@router.delete("/{qid}/figure")
def remove_figure(qid: int):
    with get_conn() as conn:
        row = conn.execute("SELECT figure_name FROM questions WHERE id = ?",
                           (qid,)).fetchone()
        conn.execute("UPDATE questions SET figure_name = NULL WHERE id = ?", (qid,))
    if row and row["figure_name"]:
        (Q_DIR / row["figure_name"]).unlink(missing_ok=True)
    return {"ok": True}