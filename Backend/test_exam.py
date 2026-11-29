import random
from collections import Counter
from datetime import date, timedelta

from app.exam_schedule import exam_type, SPECS
from app.exam_select import (pick_daily, pick_biweekly, pick_monthly,
                             update_level, _stratum, OLD_BUCKETS)

rng = random.Random(1)
bank = [{"id": i, "difficulty": rng.randint(1, 10), "age": rng.randint(0, 90)}
        for i in range(400)]


def describe(name, exam):
    recent = sum(q["age"] < 7 for q in exam)
    diff = Counter(_stratum(q) for q in exam)
    old = [q for q in exam if q["age"] >= 7]
    buckets = [sum(lo <= q["age"] <= hi for q in old) for lo, hi, _ in OLD_BUCKETS]
    print(f"{name:<16} total {len(exam):>3} | last 7 days {recent:>3} | old {len(old):>3} "
          f"{buckets} | easy/med/hard {diff['easy']}/{diff['medium']}/{diff['hard']}")


print("--- Daily exam at different levels (400 fake questions)")
for p in (0.70, 0.40, 0.10):
    describe(f"p = {int(p*100)}%", pick_daily(bank, p, rng))

print("\n--- Sunday exams")
describe("bi-weekly", pick_biweekly(bank, rng))
describe("monthly", pick_monthly(bank, rng))

print("\n--- Small banks")
describe("20 questions", pick_daily(bank[:20], 0.7, rng))
describe("45 questions", pick_daily(bank[:45], 0.7, rng))
describe("bi-weekly, 60q", pick_biweekly(bank[:60], rng))

print("\n--- Level changes (starting at 65%)")
print("perfect score:", round(update_level(0.65, [(True, 3)] * 30) * 100, 2))
print("1 wrong, 14 days old:", round(update_level(0.65, [(False, 14)]) * 100, 2))
print("1 wrong, 30 days old:", round(update_level(0.65, [(False, 30)]) * 100, 2))
print("3 wrong, 3 days old:", round(update_level(0.65, [(False, 3)] * 3) * 100, 2))
print("at the cap:", round(update_level(0.70, [(False, 2)] * 5) * 100, 2))

print("\n--- Schedule")
d = date(2026, 11, 28)
for i in range(0, 70):
    day = d + timedelta(days=i)
    t = exam_type(day)
    if t != "daily":
        print(day.strftime("%a %d %b %Y"), t, SPECS[t])