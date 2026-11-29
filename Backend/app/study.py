import json
import re
import time

from fastapi import APIRouter, HTTPException, Query

from .db import get_conn

router = APIRouter()
MODES = ("focus", "relax")

SEC_PER_WORD = 4.5        # 200 words -> 15 minutes
MIN_ALLOCATED_SEC = 120
EXTEND_SEC = 300
START_RATING = 50.0
ALPHA = 0.25              # how fast the rating reacts to a new session
SKIM_RATIO = 0.25         # finishing in under 25% of the time counts as skimming
STREAK_FREE = 2           # penalty starts at the 3rd session in a row with an extension

WORD = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*")


def count_words(text):
    return len(WORD.findall(text))


def allocate(words):
    return max(MIN_ALLOCATED_SEC, round(words * SEC_PER_WORD / 60) * 60)


def _session(row):
    if row is None:
        return None
    d = dict(row)
    d["ends_at"] = d["started_at"] + d["allocated_sec"] + d["extensions"] * EXTEND_SEC
    d["open"] = d["ended_at"] is None
    return d


def _open(conn, sid):
    row = conn.execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
    if row is None:
        raise HTTPException(404, "Session not found")
    if row["ended_at"] is not None:
        raise HTTPException(400, "Session already finished")
    return _session(row)


def current_rating(conn):
    row = conn.execute(
        "SELECT rating_after FROM sessions WHERE score IS NOT NULL "
        "ORDER BY id DESC LIMIT 1").fetchone()
    return row["rating_after"] if row else START_RATING


def current_streak(conn):
    streak = 0
    for r in conn.execute(
            "SELECT extensions FROM sessions WHERE score IS NOT NULL ORDER BY id DESC"):
        if r["extensions"] > 0:
            streak += 1
        else:
            break
    return streak


def score_session(elapsed, allocated, extensions, streak_before):
    e = elapsed / allocated
    notes = []
    if e <= 1:
        speed = min(1.0, (1 - e) / 0.5)
        score = 60 + 40 * speed
        if e < SKIM_RATIO:
            score = min(score, 60)
            notes.append("Finished very fast, so it was counted as skimming.")
    else:
        score = max(0.0, 60 - 60 * (e - 1))
        notes.append("You went over the allocated time.")
    streak = streak_before + 1 if extensions > 0 else 0
    if streak > STREAK_FREE:
        penalty = min(20, 5 * (streak - STREAK_FREE))
        score = max(0.0, score - penalty)
        notes.append(f"{streak} sessions in a row needed extra time (-{penalty}).")
    return round(score, 1), notes


def create_session(doc_id, notes_text, mode="focus"):
    """Start a session for a document (or return its open one)."""
    words = count_words(notes_text)
    now = time.time()
    with get_conn() as conn:
        same = conn.execute(
            "SELECT * FROM sessions WHERE document_id = ? AND ended_at IS NULL",
            (doc_id,)).fetchone()
        if same:
            return _session(same)
        conn.execute("UPDATE sessions SET ended_at = ? WHERE ended_at IS NULL", (now,))
        cur = conn.execute(
            "INSERT INTO sessions (document_id, word_count, allocated_sec, started_at, mode) "
            "VALUES (?, ?, ?, ?, ?)", (doc_id, words, allocate(words), now, mode))
        row = conn.execute("SELECT * FROM sessions WHERE id = ?",
                           (cur.lastrowid,)).fetchone()
    return _session(row)


@router.post("/documents/{doc_id}/session")
def begin(doc_id: int, mode: str = Query("focus")):
    if mode not in MODES:
        raise HTTPException(400, "Unknown mode")
    with get_conn() as conn:
        row = conn.execute("SELECT payload FROM documents WHERE id = ?",
                           (doc_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Document not found")
    return create_session(doc_id, json.loads(row["payload"])["notes"], mode)


@router.get("/documents/{doc_id}/session")
def latest(doc_id: int):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE document_id = ? ORDER BY id DESC LIMIT 1",
            (doc_id,)).fetchone()
    return _session(row)


@router.post("/sessions/{sid}/extend")
def extend(sid: int):
    with get_conn() as conn:
        s = _open(conn, sid)
        if time.time() < s["ends_at"] - 5:
            raise HTTPException(400, "The time has not run out yet")
        conn.execute("UPDATE sessions SET extensions = extensions + 1 WHERE id = ?",
                     (sid,))
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
    return _session(row)

@router.post("/sessions/{sid}/mode")
def set_mode(sid: int, mode: str = Query(...)):
    if mode not in MODES:
        raise HTTPException(400, "Unknown mode")
    with get_conn() as conn:
        _open(conn, sid)
        conn.execute("UPDATE sessions SET mode = ? WHERE id = ?", (mode, sid))
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
    return _session(row)


@router.post("/sessions/{sid}/finish")
def finish(sid: int):
    now = time.time()
    with get_conn() as conn:
        s = _open(conn, sid)
        elapsed = max(1, int(now - s["started_at"]))
        if s["mode"] == "relax":
            conn.execute("UPDATE sessions SET ended_at = ?, elapsed_sec = ? WHERE id = ?",
                         (now, elapsed, sid))
            return {"mode": "relax", "elapsed_sec": elapsed,
                    "rating": round(current_rating(conn), 1),
                    "notes": ["Relax mode: your rating was not changed."]}
        prev = current_rating(conn)
        score, notes = score_session(elapsed, s["allocated_sec"], s["extensions"],
                                     current_streak(conn))
        rating = prev + ALPHA * (score - prev)
        conn.execute(
            "UPDATE sessions SET ended_at = ?, elapsed_sec = ?, score = ?, "
            "rating_after = ? WHERE id = ?", (now, elapsed, score, rating, sid))
    return {"mode": "focus","score": score, "elapsed_sec": elapsed, "rating": round(rating, 1),
            "previous_rating": round(prev, 1), "notes": notes}


@router.get("/rating")
def rating():
    with get_conn() as conn:
        recent = conn.execute(
            "SELECT id, score, rating_after, elapsed_sec, allocated_sec, extensions, "
            "word_count FROM sessions WHERE score IS NOT NULL "
            "ORDER BY id DESC LIMIT 10").fetchall()
        return {"rating": round(current_rating(conn), 1),
                "streak": current_streak(conn),
                "recent": [dict(r) for r in recent]}