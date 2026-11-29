import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from .db import get_conn

Q_DIR = Path(__file__).resolve().parent.parent / "data" / "questions"
Q_DIR.mkdir(parents=True, exist_ok=True)

EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_BYTES = 10 * 1024 * 1024

router = APIRouter()


def _row(r):
    d = dict(r)
    name = d.pop("image_name")
    d["image_url"] = f"/qimg/{name}" if name else None
    return d


@router.get("/questions")
def list_questions(q: str = ""):
    sql = "SELECT * FROM questions"
    args = []
    if q.strip():
        sql += " WHERE text LIKE ?"
        args.append(f"%{q.strip()}%")
    sql += " ORDER BY id DESC"
    with get_conn() as conn:
        return [_row(r) for r in conn.execute(sql, args)]


@router.post("/questions")
def add_question(
    correct: str = Form(...),
    difficulty: int = Form(...),
    text: str = Form(""),
    file: Optional[UploadFile] = File(None),
):
    correct = correct.upper()
    if correct not in ("A", "B", "C", "D", "E"):
        raise HTTPException(400, "Correct answer must be A to E")
    if not 1 <= difficulty <= 10:
        raise HTTPException(400, "Difficulty must be 1 to 10")

    name, data = None, None
    if file is not None and file.filename:
        ext = Path(file.filename).suffix.lower()
        if ext not in EXTS:
            raise HTTPException(400, "Use a jpg, png, webp or gif image")
        data = file.file.read()
        if len(data) > MAX_BYTES:
            raise HTTPException(400, "Image is larger than 10 MB")
        name = f"{uuid.uuid4().hex}{ext}"

    if name is None and not text.strip():
        raise HTTPException(400, "Add an image or some text")

    if name:
        (Q_DIR / name).write_bytes(data)
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO questions (image_name, text, correct, difficulty) "
            "VALUES (?, ?, ?, ?)", (name, text.strip(), correct, difficulty))
        row = conn.execute("SELECT * FROM questions WHERE id = ?",
                           (cur.lastrowid,)).fetchone()
    return _row(row)


@router.delete("/questions/{qid}")
def delete_question(qid: int):
    with get_conn() as conn:
        row = conn.execute("SELECT image_name, figure_name FROM questions WHERE id = ?",
                           (qid,)).fetchone()
        conn.execute("DELETE FROM questions WHERE id = ?", (qid,))
    if row and row["image_name"]:
        for n in (row["image_name"], row["figure_name"]):
            if n:
                (Q_DIR / n).unlink(missing_ok=True)
        (Q_DIR / row["image_name"]).unlink(missing_ok=True)
    return {"deleted": qid}