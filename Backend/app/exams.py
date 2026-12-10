import random
import time
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .db import get_conn
from .exam_schedule import ANCHOR, SPECS, exam_type, start_window
# from .exam_select import (P_MAX, age_days, pick_biweekly, pick_daily,
#                           pick_monthly, update_level)
import json
import re
import math
from datetime import date, datetime, timedelta
from .exam_daily import (COOLDOWN, EXAM_SIZE, MIN_BANK_DAILY, is_held, next_level, plan_daily)
from .exam_select import P_MAX, age_days, pick_biweekly, pick_monthly

MIN_POOL = {"biweekly": 99, "monthly": 199}      # a pool must have MORE than this
POOL_RANGE = {"biweekly": (0, float("inf")), "monthly": (0, float("inf"))}   # question age in days
GRACE_SEC = 5
router = APIRouter()


# ---------- helpers ----------
FIXED = re.compile(r"\b(all|none)\s+of\s+(the\s+)?(above|these|following)\b", re.I)


def make_order(options_json):
    """Random display order of the original letters, or None if it should not be shuffled."""
    if not options_json:
        return None
    opts = json.loads(options_json)
    if any(FIXED.search(t) for t in opts.values()):
        return None
    order = sorted(opts)
    random.shuffle(order)
    return order


def to_original(chosen, shuffle_json):
    """Convert the letter the student clicked back to the stored option letter."""
    if not chosen:
        return None
    if not shuffle_json:
        return chosen
    order = json.loads(shuffle_json)
    i = ord(chosen) - 65
    return order[i] if 0 <= i < len(order) else None


def shown(r):
    """(options as displayed, correct letter as displayed) for one exam question."""
    if not r["options"]:
        return None, r["correct"]
    opts = json.loads(r["options"])
    if not r["shuffle"]:
        return opts, r["correct"]
    order = json.loads(r["shuffle"])
    return ({chr(65 + i): opts[o] for i, o in enumerate(order)},
            chr(65 + order.index(r["correct"])))

def get_p(conn):
    row = conn.execute("SELECT value FROM settings WHERE key = 'p'").fetchone()
    return float(row["value"]) if row else P_MAX


def set_p(conn, p):
    conn.execute("INSERT INTO settings (key, value) VALUES ('p', ?) "
                 "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (str(p),))


def _summary(row):
    d = dict(row)
    d["ends_at"] = d["started_at"] + d["duration_sec"] if d["started_at"] else None
    return d


def _qrows(conn, exam_id):
    return conn.execute(
        "SELECT eq.position, eq.chosen, eq.age_days, eq.is_correct, eq.shuffle, "
        "q.id AS qid, q.image_name, q.figure_name, q.text, q.options, q.correct "
        "FROM exam_questions eq JOIN questions q ON q.id = eq.question_id "
        "WHERE eq.exam_id = ? ORDER BY eq.position", (exam_id,)).fetchall()

def _store_questions(conn, exam_id, picked):
    opt_rows = {r["id"]: r["options"] for r in conn.execute("SELECT id, options FROM questions")}
    rows = []
    for i, q in enumerate(picked):
        order = make_order(opt_rows.get(q["id"]))
        rows.append((exam_id, i + 1, q["id"], q["age"], json.dumps(order) if order else None))
    conn.executemany(
        "INSERT INTO exam_questions (exam_id, position, question_id, age_days, shuffle) "
        "VALUES (?, ?, ?, ?, ?)", rows)


def generate_daily(conn, exam, now):
    """Pick the 40 questions and apply the exposure updates, once, inside the caller's transaction."""
    today = now.date()
    rows = conn.execute("SELECT id, created_at, appearance_count, expected_exposure, last_seq "
                        "FROM questions").fetchall()
    if len(rows) < MIN_BANK_DAILY:
        raise HTTPException(400, f"The daily exam needs at least {MIN_BANK_DAILY} questions "
                                 f"in the bank. You have {len(rows)}.")
    n = min(EXAM_SIZE, len(rows))
    base = conn.execute("SELECT value FROM settings WHERE key = 'seq_base'").fetchone()
    seq = max(conn.execute("SELECT COALESCE(MAX(seq), 0) FROM exams").fetchone()[0],
              int(base["value"]) if base else 0) + 1
    qs = [{"id": r["id"], "age": age_days(r["created_at"], today),
           "e": r["expected_exposure"], "c": r["appearance_count"], "last_seq": r["last_seq"]}
          for r in rows]
    plan = plan_daily(qs, n, get_p(conn), seq)
    if plan is None:
        raise HTTPException(400, "Not enough questions to fill the exam. At most 2 questions "
                                 "added today can be used, so the rest must come from earlier days.")
    conn.executemany("UPDATE questions SET expected_exposure = expected_exposure + ? WHERE id = ?",
                     [(c, i) for i, c in plan["credits"].items()])
    conn.executemany("UPDATE questions SET appearance_count = appearance_count + 1, "
                     "last_seq = ?, last_appeared_at = ? WHERE id = ?",
                     [(seq, now.isoformat(timespec="seconds"), q["id"]) for q in plan["picked"]])
    _store_questions(conn, exam["id"], plan["picked"])
    conn.execute("UPDATE exams SET seq = ?, count = ?, r_target = ?, r_actual = ?, "
                 "cooldown_used = ? WHERE id = ?",
                 (seq, n, plan["r_target"], plan["r_actual"], plan["cooldown_used"], exam["id"]))


def _finalize(conn, exam, finished_ts):
    rows = _qrows(conn, exam["id"])
    score = 0
    for r in rows:
        ok = to_original(r["chosen"], r["shuffle"]) == r["correct"]   # unanswered counts as wrong
        score += ok
        conn.execute("UPDATE exam_questions SET is_correct = ? WHERE exam_id = ? AND position = ?",
                     (int(ok), exam["id"], r["position"]))
    p_before = get_p(conn)
    p_after = p_before
    if exam["type"] == "daily" and rows:              # only daily exams change your level
        answered = sum(1 for r in rows if r["chosen"])
        held = answered == 0 or is_held(exam["r_target"], exam["r_actual"])
        p_after = next_level(p_before, score, len(rows), held)
        set_p(conn, p_after)
    conn.execute(
        "UPDATE exams SET status = 'submitted', finished_at = ?, score = ?, "
        "total = ?, p_before = ?, p_after = ? WHERE id = ?",
        (finished_ts, score, len(rows), p_before, p_after, exam["id"]))


def _refresh(conn, exam_id, ts):
    """Apply time-based changes: auto-submit when time is up, mark missed."""
    row = conn.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Exam not found")
    if row["status"] == "in_progress":
        end = row["started_at"] + row["duration_sec"]
        if ts > end:
            _finalize(conn, row, end)
    elif row["status"] == "ready" and ts > row["last_start"]:
        conn.execute("UPDATE exams SET status = 'missed' WHERE id = ?", (exam_id,))
    return conn.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()

def pool_size(qs, typ):
    lo, hi = POOL_RANGE[typ]
    return sum(lo <= q["age"] <= hi for q in qs)
# ---------- logic (take `now` so tests can fake the clock) ----------
def today_exam(now: Optional[datetime] = None):
    now = now or datetime.now()
    d, ts = now.date(), now.timestamp()
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM exams WHERE exam_date = ?", (d.isoformat(),)).fetchone()
        if row:
            return _summary(_refresh(conn, row["id"], ts))

        bank = conn.execute("SELECT id, difficulty, created_at FROM questions").fetchall()
        if not bank:
            return {"status": "empty"}

        qs = [{"id": r["id"], "difficulty": r["difficulty"],
               "age": age_days(r["created_at"], d)} for r in bank]

        typ = exam_type(d)
        if typ == "monthly" and pool_size(qs, "monthly") <= MIN_POOL["monthly"]:
            typ = "biweekly" if (d - ANCHOR).days % 14 == 0 else "daily"
        if typ == "biweekly" and pool_size(qs, "biweekly") <= MIN_POOL["biweekly"]:
            typ = "daily"

        if typ == "daily" and len(bank) < MIN_BANK_DAILY:
            return {"status": "insufficient", "type": "daily",
                    "have": len(bank), "need": MIN_BANK_DAILY}

        opens, last = start_window(d, typ)
        spec = SPECS[typ]
        n = min(spec["count"], len(bank))
        duration = max(300, round(spec["minutes"] * 60 * n / spec["count"]))

        if ts < opens.timestamp():
            return {"status": "not_open", "type": typ, "count": n,
                    "duration_sec": duration, "opens_at": opens.timestamp(),
                    "last_start": last.timestamp()}

        if ts > last.timestamp():                      # window already closed
            cur = conn.execute(
                "INSERT INTO exams (exam_date, type, status, count, duration_sec, "
                "opens_at, last_start) VALUES (?, ?, 'missed', 0, ?, ?, ?)",
                (d.isoformat(), typ, duration, opens.timestamp(), last.timestamp()))
            return _summary(conn.execute("SELECT * FROM exams WHERE id = ?",
                                         (cur.lastrowid,)).fetchone())

        cur = conn.execute(
            "INSERT INTO exams (exam_date, type, status, count, duration_sec, "
            "opens_at, last_start) VALUES (?, ?, 'ready', ?, ?, ?, ?)",
            (d.isoformat(), typ, n, duration, opens.timestamp(), last.timestamp()))
        if typ != "daily":              # daily questions are picked when you press Start
            picked = pick_biweekly(qs, random, n) if typ == "biweekly" else pick_monthly(qs, random, n)
            _store_questions(conn, cur.lastrowid, picked)
            conn.execute("UPDATE exams SET count = ? WHERE id = ?", (len(picked), cur.lastrowid))
        return _summary(conn.execute("SELECT * FROM exams WHERE id = ?",
                                     (cur.lastrowid,)).fetchone())


def start_exam(exam_id, now=None):
    now = now or datetime.now()
    ts = now.timestamp()
    with get_conn() as conn:
        e = _refresh(conn, exam_id, ts)
        if e["status"] == "missed":
            raise HTTPException(400, "The start window for this exam has closed")
        if e["status"] != "ready":
            raise HTTPException(400, "This exam was already started")
        if ts < e["opens_at"]:
            raise HTTPException(400, "This exam has not opened yet")
        has_q = conn.execute("SELECT COUNT(*) FROM exam_questions WHERE exam_id = ?",
                             (exam_id,)).fetchone()[0]
        if e["type"] == "daily" and not has_q:        # a leftover exam from the old system keeps its questions
            generate_daily(conn, e, now)
        conn.execute("UPDATE exams SET status = 'in_progress', started_at = ? WHERE id = ?",
                     (ts, exam_id))
    return detail(exam_id, now)


def detail(exam_id, now=None):
    now = now or datetime.now()
    with get_conn() as conn:
        e = _refresh(conn, exam_id, now.timestamp())
        out = _summary(e)
        out["questions"] = []
        if e["status"] in ("in_progress", "submitted"):
            done = e["status"] == "submitted"
            for r in _qrows(conn, exam_id):
                opts, correct = shown(r)
                item = {"position": r["position"], "chosen": r["chosen"],
                        "image_url": f"/qimg/{r['image_name']}" if r["image_name"] else None,
                        "figure_url": f"/qimg/{r['figure_name']}" if r["figure_name"] else None,
                        "text": r["text"] if not r["image_name"] else "",
                        "options": opts}
                if done:                                   # never reveal answers mid-exam
                    item["correct"] = correct
                    item["is_correct"] = bool(r["is_correct"])
                out["questions"].append(item)
    return out


def answer(exam_id, position, choice, now=None):
    now = now or datetime.now()
    if choice is not None and choice not in ("A", "B", "C", "D", "E"):
        raise HTTPException(400, "Choice must be A to E")
    with get_conn() as conn:
        e = _refresh(conn, exam_id, now.timestamp())
        if e["status"] != "in_progress":
            raise HTTPException(400, "The exam is not running")
        cur = conn.execute("UPDATE exam_questions SET chosen = ? "
                           "WHERE exam_id = ? AND position = ?",
                           (choice, exam_id, position))
        if cur.rowcount == 0:
            raise HTTPException(404, "No such question in this exam")
    return {"ok": True}


def submit(exam_id, now=None):
    now = now or datetime.now()
    ts = now.timestamp()
    with get_conn() as conn:
        e = _refresh(conn, exam_id, ts)
        if e["status"] == "in_progress":
            _finalize(conn, e, ts)
    return detail(exam_id, now)

def upcoming(now=None):
    """Next bi-weekly and monthly dates, with the pool size projected to that date."""
    now = now or datetime.now()
    today = now.date()
    with get_conn() as conn:
        ages = [age_days(r["created_at"], today)
                for r in conn.execute("SELECT created_at FROM questions")]
        row = conn.execute("SELECT type FROM exams WHERE exam_date = ?",
                           (today.isoformat(),)).fetchone()
    out = []
    for kind in ("biweekly", "monthly"):
        for i in range(70):
            d = today + timedelta(days=i)
            if exam_type(d) != kind:
                continue
            if i == 0 and row and row["type"] != kind:     # today already became a different exam
                continue
            lo, hi = POOL_RANGE[kind]
            out.append({
                "kind": kind, "date": d.isoformat(), "days_left": i,
                "count": SPECS[kind]["count"], "minutes": SPECS[kind]["minutes"],
                "need": MIN_POOL[kind],
                "pool": sum(lo <= a + i <= hi for a in ages),   # questions age by i days by then
                "eligible": sum(lo <= a + i <= hi for a in ages) > MIN_POOL[kind],
            })
            break
    return out


# ---------- endpoints ----------
class AnswerBody(BaseModel):
    position: int
    choice: Optional[str] = None


@router.get("/exams/today")
def api_today():
    return today_exam()


@router.get("/exams/history")
def api_history():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM exams ORDER BY exam_date DESC LIMIT 60").fetchall()
        return {"level": round(get_p(conn), 4), "exams": [_summary(r) for r in rows]}

@router.get("/exams/upcoming")
def api_upcoming():
    return upcoming()

@router.get("/exams/fairness")
def api_fairness():
    today = date.today()
    with get_conn() as conn:
        qrows = conn.execute("SELECT appearance_count AS c, expected_exposure AS e "
                             "FROM questions").fetchall()
        intake = {r["day"]: r["n"] for r in conn.execute("SELECT day, n FROM intake_log")}
        recent = conn.execute(
            "SELECT exam_date, r_target, r_actual, cooldown_used FROM exams "
            "WHERE type = 'daily' AND seq IS NOT NULL ORDER BY id DESC LIMIT 14").fetchall()
        level = get_p(conn)
    debts = [r["e"] - r["c"] for r in qrows]
    n = len(debts)

    def added(days):
        return sum(intake.get((today - timedelta(days=i)).isoformat(), 0) for i in range(days))

    a7, a30 = added(7), added(30)
    return {
        "questions": n,
        "never_selected": sum(1 for r in qrows if r["c"] == 0),
        "rmse": round(math.sqrt(sum(x * x for x in debts) / n), 3) if n else 0,
        "max_debt": round(max(debts), 2) if debts else 0,
        "min_debt": round(min(debts), 2) if debts else 0,
        "debt_sum": round(sum(debts), 6),
        "added_today": added(1), "added_7d": a7, "added_30d": a30,
        "avg_7d": round(a7 / 7, 1), "avg_30d": round(a30 / 30, 1),
        "capacity_pressure": a7 / 7 > EXAM_SIZE,
        "level": round(level, 4),
        "held": sum(1 for r in recent if is_held(r["r_target"], r["r_actual"])),
        "relaxed": sum(1 for r in recent if (r["cooldown_used"] or 0) < COOLDOWN),
        "recent_exams": len(recent),
    }



@router.get("/exams/{exam_id:int}")
def api_detail(exam_id: int):
    return detail(exam_id)


@router.post("/exams/{exam_id:int}/start")
def api_start(exam_id: int):
    return start_exam(exam_id)


@router.put("/exams/{exam_id}/answer")
def api_answer(exam_id: int, body: AnswerBody):
    return answer(exam_id, body.position, body.choice)


@router.post("/exams/{exam_id}/submit")
def api_submit(exam_id: int):
    return submit(exam_id)