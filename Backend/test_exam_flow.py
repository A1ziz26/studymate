import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import app.db as db
db.DB_PATH = Path("data/test_exams.db")          # temporary database, not your real one
db.DB_PATH.unlink(missing_ok=True)

from app.db import init_db, get_conn
from app import exams

init_db()
rng = random.Random(3)
now_utc = datetime.now(timezone.utc)
with get_conn() as conn:
    for i in range(120):
        created = (now_utc - timedelta(days=rng.randint(0, 45))).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("INSERT INTO questions (text, correct, difficulty, created_at) "
                     "VALUES (?, ?, ?, ?)",
                     (f"fake {i}", rng.choice("ABCDE"), rng.randint(1, 10), created))


def play(ex, start, accuracy, minutes=10):
    exams.start_exam(ex["id"], start)
    with get_conn() as conn:
        key = {r["position"]: r["correct"] for r in conn.execute(
            "SELECT eq.position, q.correct FROM exam_questions eq "
            "JOIN questions q ON q.id = eq.question_id WHERE eq.exam_id = ?", (ex["id"],))}
    for pos, right in key.items():
        if rng.random() < accuracy:
            choice = right
        else:
            choice = rng.choice([c for c in "ABCDE" if c != right])
        exams.answer(ex["id"], pos, choice, start + timedelta(minutes=1))
    return exams.submit(ex["id"], start + timedelta(minutes=minutes))


def show(label, e):
    print(f"{label:<34} {e.get('type', '-'):<9} {e['status']:<11} "
          f"questions {e.get('count', '-')!s:<4} score {e.get('score')}/{e.get('total')} "
          f"p {e.get('p_before')} -> {e.get('p_after')}")


t = datetime(2026, 11, 28, 10, 0)
show("Sat 10:00 (before 6:30 PM)", exams.today_exam(t))

e = exams.today_exam(datetime(2026, 11, 28, 19, 0))
show("Sat 19:00 created", e)
show("  perfect score", play(e, datetime(2026, 11, 28, 19, 0), 1.0))

e = exams.today_exam(datetime(2026, 11, 29, 9, 0))
show("Sun 29 Nov 09:00 created", e)
print(f"  duration {e['duration_sec'] // 60} min")
show("  80% correct (level unchanged)", play(e, datetime(2026, 11, 29, 9, 0), 0.8, 60))

e = exams.today_exam(datetime(2026, 11, 30, 19, 0))
show("Mon 19:00 created", e)
show("  80% correct", play(e, datetime(2026, 11, 30, 19, 0), 0.8))

show("Tue 22:30 (window closed)", exams.today_exam(datetime(2026, 12, 1, 22, 30)))

e = exams.today_exam(datetime(2026, 12, 2, 19, 0))
exams.start_exam(e["id"], datetime(2026, 12, 2, 19, 0))
show("Wed started, checked 45 min later", exams.today_exam(datetime(2026, 12, 2, 19, 45)))

try:
    exams.answer(e["id"], 1, "A", datetime(2026, 12, 2, 19, 46))
except Exception as err:
    print("answer after time is up ->", err.detail)