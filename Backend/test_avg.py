import random
from collections import Counter
from app.exam_select import pick_daily, _stratum, OLD_BUCKETS

rng = random.Random(7)
bank = [{"id": i, "difficulty": rng.randint(1, 10), "age": rng.randint(0, 90)}
        for i in range(400)]

RUNS, P = 500, 0.40
recent, diff, buckets, old_total = 0, Counter(), [0] * 4, 0
for _ in range(RUNS):
    exam = pick_daily(bank, P, rng)
    recent += sum(q["age"] < 7 for q in exam)
    diff.update(_stratum(q) for q in exam)
    for q in exam:
        if q["age"] >= 7:
            old_total += 1
            for i, (lo, hi, _) in enumerate(OLD_BUCKETS):
                if lo <= q["age"] <= hi:
                    buckets[i] += 1

print(f"avg from last 7 days: {recent / RUNS:.1f}   (target {30 * P:.0f})")
print("avg easy/med/hard:   ",
      "/".join(f"{diff[s] / RUNS:.1f}" for s in ("easy", "medium", "hard")),
      "  (target 6/15/9)")
print("old buckets share %: ",
      [round(100 * b / old_total) for b in buckets], "  (target 40/30/20/10)")