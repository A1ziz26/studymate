import random
from datetime import date, datetime, timezone, timedelta

P_MAX, P_MIN = 0.70, 0.10
P_DROP = 0.01                      # after a perfect daily exam
WRONG_GAIN = 3.0                   # points added for a wrong answer on a brand new question
HALF_LIFE = 14                     # days: older mistakes add half as much every 14 days

# difficulty mix, independent of the recent/old split and of your level
STRATA = {"easy": (1, 3), "medium": (4, 7), "hard": (8, 10)}
MIX = {"easy": 0.20, "medium": 0.50, "hard": 0.30}
ADJ = {"easy": ["medium", "hard"], "medium": ["easy", "hard"], "hard": ["medium", "easy"]}

# how the "older than 7 days" part is spread over age ranges (age in days)
OLD_BUCKETS = [(7, 14, 0.40), (15, 30, 0.30), (31, 60, 0.20), (61, 10**6, 0.10)]

IST = timezone(timedelta(hours=5, minutes=30))

def age_days(created_at_utc: str, today: date) -> int:
    dt = datetime.strptime(created_at_utc, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    return (today - dt.astimezone(IST).date()).days


def _stratum(q):
    for name, (lo, hi) in STRATA.items():
        if lo <= q["difficulty"] <= hi:
            return name


def _sample(items, k, rng, weights=None):
    """Pick k items without replacement, optionally weighted."""
    k = min(k, len(items))
    if k <= 0:
        return []
    if not weights:
        return rng.sample(items, k)
    keyed = sorted(items, key=lambda q: rng.random() ** (1.0 / weights[q["id"]]),
                   reverse=True)
    return keyed[:k]


def _quotas(n):
    raw = {s: n * MIX[s] for s in MIX}
    q = {s: int(raw[s]) for s in raw}
    for s in sorted(raw, key=lambda s: raw[s] - q[s], reverse=True)[: n - sum(q.values())]:
        q[s] += 1
    return q


def stratified(pool, n, rng, weights=None):
    """Pick n questions following the difficulty mix. Short groups borrow from neighbours."""
    n = min(n, len(pool))
    if n <= 0:
        return []
    avail = {s: [q for q in pool if _stratum(q) == s] for s in STRATA}
    quota = _quotas(n)
    taken = {s: _sample(avail[s], quota[s], rng, weights) for s in STRATA}
    left = {s: [q for q in avail[s] if q not in taken[s]] for s in STRATA}
    for s in STRATA:
        need = quota[s] - len(taken[s])
        for nb in ADJ[s]:
            if need <= 0:
                break
            extra = _sample(left[nb], need, rng, weights)
            taken[s] += extra
            left[nb] = [q for q in left[nb] if q not in extra]
            need -= len(extra)
    return [q for s in STRATA for q in taken[s]]


def _old_weights(old):
    """Weight each old question so each age bucket gets its share, spilling over if empty."""
    counts = {}
    for q in old:
        for i, (lo, hi, _) in enumerate(OLD_BUCKETS):
            if lo <= q["age"] <= hi:
                counts[i] = counts.get(i, 0) + 1
    weights = {}
    for q in old:
        for i, (lo, hi, w) in enumerate(OLD_BUCKETS):
            if lo <= q["age"] <= hi:
                weights[q["id"]] = w / counts[i]
    return weights


def pick_daily(qs, p, rng=random, n=30):
    """qs: list of {id, difficulty, age}. p: share taken from the last 7 days."""
    if len(qs) <= n:
        return list(qs)
    recent = [q for q in qs if q["age"] < 7]
    old = [q for q in qs if q["age"] >= 7]
    n_recent = min(round(n * p), len(recent))
    n_old = n - n_recent
    if n_old > len(old):
        n_old = len(old)
        n_recent = n - n_old
    chosen = (stratified(recent, n_recent, rng)
              + stratified(old, n_old, rng, _old_weights(old)))
    rng.shuffle(chosen)
    return chosen


def pick_window(qs, lo, hi, n, rng=random):
    """Bi-weekly / monthly: ages lo..hi, difficulty mix only.
    If the window is short, add the questions whose age is closest to it."""
    if len(qs) <= n:
        return list(qs)
    pool = [q for q in qs if lo <= q["age"] <= hi]
    if len(pool) < n:
        others = [q for q in qs if not lo <= q["age"] <= hi]
        others.sort(key=lambda q: min(abs(q["age"] - lo), abs(q["age"] - hi)))
        pool += others[: n - len(pool)]
    chosen = stratified(pool, n, rng)
    rng.shuffle(chosen)
    return chosen


def pick_biweekly(qs, rng=random, n=150):
    return pick_window(qs, 0, float("inf"), n, rng)


def pick_monthly(qs, rng=random, n=200):
    return pick_window(qs, 0, float("inf"), n, rng)


def update_level(p, answers):
    """answers: list of (is_correct, question_age_days). Returns the new p."""
    wrong = [age for ok, age in answers if not ok]
    if not wrong:
        return max(P_MIN, p - P_DROP)
    gain = sum(WRONG_GAIN * 0.5 ** (age / HALF_LIFE) for age in wrong) / 100
    return min(P_MAX, p + gain)