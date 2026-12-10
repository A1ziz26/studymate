import json
import uuid
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import BaseModel

from .db import get_conn
from .dedupe import canonical, find_duplicate, fingerprint, norm
from .qparse import parse_question
from .qparse_vlm import parse_question_vision
from .questions import Q_DIR
from .tags import KNOWN_TAGS, match_tags

router = APIRouter(prefix="/beta/questions")
LETTERS = ("A", "B", "C", "D", "E")
FIG_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
NO_TOPIC = "__none__"


class NewQuestion(BaseModel):
    text: str
    options: Dict[str, str]
    correct: str
    difficulty: int
    topic: str = ""
    tags: List[str] = []
    force: bool = False


class EditQuestion(BaseModel):
    topic: Optional[str] = None
    tags: Optional[List[str]] = None


def _clean_tags(tags):
    keep = set(match_tags(tags))
    return [t for t in KNOWN_TAGS if t in keep]


def _canon_topic(conn, topic):
    """Reuse the spelling of an existing topic that differs only in case."""
    t = " ".join(topic.split())
    if not t:
        return ""
    row = conn.execute("SELECT topic FROM questions WHERE topic = ? COLLATE NOCASE LIMIT 1",
                       (t,)).fetchone()
    return row["topic"] if row else t


def _rows(conn, rows):
    ids = [r["id"] for r in rows]
    tagmap = {i: set() for i in ids}
    if ids:
        marks = ",".join("?" * len(ids))
        for t in conn.execute(
                f"SELECT question_id, tag FROM question_tags WHERE question_id IN ({marks})", ids):
            tagmap[t["question_id"]].add(t["tag"])
    out = []
    for r in rows:
        d = dict(r)
        for k in ("image_name", "fingerprint", "norm"):
            d.pop(k, None)
        name = d.pop("figure_name", None)
        d["figure_url"] = f"/qimg/{name}" if name else None
        d["options"] = json.loads(d["options"]) if d.get("options") else None
        d["tags"] = [t for t in KNOWN_TAGS if t in tagmap[r["id"]]]
        out.append(d)
    return out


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
def list_beta(q: str = "", topic: str = "", tags: str = "", match: str = "all",
              page: int = 1, size: int = 20):
    size = max(1, min(size, 100))
    page = max(1, page)
    where, args = ["options IS NOT NULL"], []

    for w in q.split():                              # every word must appear
        w = norm(w)
        if w:
            where.append("instr(norm, ?) > 0")
            args.append(w)

    if topic == NO_TOPIC:
        where.append("(topic IS NULL OR topic = '')")
    elif topic.strip():
        where.append("instr(lower(coalesce(topic, '')), ?) > 0")
        args.append(topic.strip().lower())

    wanted = _clean_tags(tags.split(",")) if tags else []
    if wanted:
        marks = ",".join("?" * len(wanted))
        sub = f"SELECT question_id FROM question_tags WHERE tag IN ({marks})"
        if match == "any":
            where.append(f"id IN ({sub})")
            args += wanted
        else:
            where.append(f"id IN ({sub} GROUP BY question_id HAVING COUNT(DISTINCT tag) = ?)")
            args += wanted + [len(wanted)]

    clause = " AND ".join(where)
    with get_conn() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM questions WHERE {clause}", args).fetchone()[0]
        rows = conn.execute(
            f"SELECT * FROM questions WHERE {clause} ORDER BY id DESC LIMIT ? OFFSET ?",
            args + [size, (page - 1) * size]).fetchall()
        items = _rows(conn, rows)
    return {"items": items, "total": total, "page": page, "size": size,
            "pages": max(1, -(-total // size))}


@router.get("/tags")
def tag_counts():
    with get_conn() as conn:
        counts = {r["tag"]: r["n"] for r in conn.execute(
            "SELECT tag, COUNT(*) AS n FROM question_tags GROUP BY tag")}
    return [{"tag": t, "count": counts.get(t, 0)} for t in KNOWN_TAGS]


@router.get("/topics")
def topic_list():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT topic, COUNT(*) AS n FROM questions "
            "WHERE topic IS NOT NULL AND topic != '' "
            "GROUP BY topic COLLATE NOCASE ORDER BY n DESC, topic").fetchall()
    return [dict(r) for r in rows]


@router.post("")
def add_beta(q: NewQuestion):
    correct = q.correct.upper()
    if correct not in LETTERS:
        raise HTTPException(400, "Correct answer must be A to E")
    if not 1 <= q.difficulty <= 10:
        raise HTTPException(400, "Difficulty must be 1 to 10")
    if not q.text.strip():
        raise HTTPException(400, "The question text is empty")
    topic_in = " ".join(q.topic.split())
    if not topic_in:
        raise HTTPException(400, "Enter a topic")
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
        topic = _canon_topic(conn, topic_in)
        cur = conn.execute(
            "INSERT INTO questions (image_name, text, options, correct, difficulty, "
            "fingerprint, norm, topic) VALUES (NULL, ?, ?, ?, ?, ?, ?, ?)",
            (q.text.strip(), json.dumps(opts), correct, q.difficulty, fp, canon, topic))
        conn.executemany("INSERT INTO question_tags (question_id, tag) VALUES (?, ?)",
                         [(cur.lastrowid, t) for t in _clean_tags(q.tags)])
        row = conn.execute("SELECT * FROM questions WHERE id = ?", (cur.lastrowid,)).fetchone()
        return _rows(conn, [row])[0]


@router.patch("/{qid:int}")
def edit_beta(qid: int, body: EditQuestion):
    with get_conn() as conn:
        if conn.execute("SELECT id FROM questions WHERE id = ?", (qid,)).fetchone() is None:
            raise HTTPException(404, "Question not found")
        if body.topic is not None:
            topic = _canon_topic(conn, body.topic)
            if not topic:
                raise HTTPException(400, "The topic can't be empty")
            conn.execute("UPDATE questions SET topic = ? WHERE id = ?", (topic, qid))
        if body.tags is not None:
            conn.execute("DELETE FROM question_tags WHERE question_id = ?", (qid,))
            conn.executemany("INSERT INTO question_tags (question_id, tag) VALUES (?, ?)",
                             [(qid, t) for t in _clean_tags(body.tags)])
        row = conn.execute("SELECT * FROM questions WHERE id = ?", (qid,)).fetchone()
        return _rows(conn, [row])[0]


@router.post("/{qid}/figure")
def set_figure(qid: int, file: UploadFile = File(...)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in FIG_EXTS:
        raise HTTPException(400, "Use a jpg, png or webp image")
    data = file.file.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(400, "Image is larger than 10 MB")
    with get_conn() as conn:
        row = conn.execute("SELECT figure_name FROM questions WHERE id = ?", (qid,)).fetchone()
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
        row = conn.execute("SELECT figure_name FROM questions WHERE id = ?", (qid,)).fetchone()
        conn.execute("UPDATE questions SET figure_name = NULL WHERE id = ?", (qid,))
    if row and row["figure_name"]:
        (Q_DIR / row["figure_name"]).unlink(missing_ok=True)
    return {"ok": True}