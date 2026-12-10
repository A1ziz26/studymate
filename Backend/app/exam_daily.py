import math
import random

EXAM_SIZE = 40
MIN_BANK_DAILY = 40        # smaller banks cannot make a 40-question exam
MAX_TODAY = 2              # hard cap on questions added today
COOLDOWN = 3               # daily exams a question sits out after appearing
P_MIN, P_MAX, P_DROP = 0.10, 0.70, 0.01
HOLD_TOLERANCE = 0         # questions of gap allowed between target and actual recent count


def allocate(n, R, n_today, n_prev, n_older, max_today=MAX_TODAY):
    """Slots per group, or None if the exam cannot be filled."""
    qt = min(max_today, n_today, n)
    qp = min(max(R - qt, 0), n_prev)
    qo = min(n_older, n - qt - qp)
    short = n - qt - qp - qo
    if short > 0:                       # older ran out: take more from the previous six days
        extra = min(n_prev - qp, short)
        qp += extra
        short -= extra
    return None if short > 0 else (qt, qp, qo)


def _top(items, q, relaxed, rng):
    """Highest exposure debt first. Ties are random, or least recently shown when relaxed."""
    def key(x):
        debt = round(x["e"] - x["c"], 9)
        recency = (x["last_seq"] if x["last_seq"] is not None else -1) if relaxed else 0
        return (-debt, recency, rng.random())
    return sorted(items, key=key)[:q]


def _validate(picked, n):
    ids = [q["id"] for q in picked]
    if len(ids) != n or len(set(ids)) != n:
        raise RuntimeError("Exam validation failed: wrong size or duplicate questions")
    if sum(1 for q in picked if q["age"] <= 0) > MAX_TODAY:
        raise RuntimeError("Exam validation failed: too many questions from today")


def plan_daily(qs, n, p, seq, rng=random, cooldown=COOLDOWN):
    """qs: [{id, age, e, c, last_seq}]. p: recent share as a fraction (0.10 to 0.70)."""
    R = int(math.floor(n * p + 0.5))
    for k in range(cooldown, -1, -1):             # relax the cooldown step by step
        elig = [q for q in qs if q["last_seq"] is None or seq - q["last_seq"] > k]
        groups = {"today": [q for q in elig if q["age"] <= 0],
                  "prev": [q for q in elig if 1 <= q["age"] <= 6],
                  "older": [q for q in elig if q["age"] >= 7]}
        alloc = allocate(n, R, len(groups["today"]), len(groups["prev"]), len(groups["older"]))
        if alloc is None:
            continue
        quota = dict(zip(("today", "prev", "older"), alloc))
        picked, credits = [], {}
        for g, items in groups.items():
            q = quota[g]
            if q == 0 or not items:
                continue
            credit = q / len(items)                # expected exposure for every eligible question
            for it in items:
                credits[it["id"]] = credit
            picked += _top(items, q, k < cooldown, rng)
        rng.shuffle(picked)
        _validate(picked, n)
        return {"picked": picked, "credits": credits, "r_target": R,
                "r_actual": quota["today"] + quota["prev"], "cooldown_used": k}
    return None


def is_held(r_target, r_actual):
    return (r_target is not None and r_actual is not None
            and abs(r_actual - r_target) > HOLD_TOLERANCE)


def next_level(p, score, n, held=False):
    if held or n <= 0:
        return p
    if score >= n:
        return max(P_MIN, p - P_DROP)
    return min(P_MAX, p + (n - score) * (2.0 / n) / 100)    # (40 - score) / 20 points at n = 40