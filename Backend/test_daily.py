import math
import random

from app.exam_daily import COOLDOWN, EXAM_SIZE, is_held, next_level, plan_daily


def simulate(intake, days=90, seed=1):
    rng = random.Random(seed)
    bank, nid, p, seq = [], 0, 0.70, 0
    exams = held = relaxed = worst_today = 0
    for day in range(days):
        for _ in range(intake):
            nid += 1
            bank.append({"id": nid, "born": day, "e": 0.0, "c": 0, "last_seq": None})
        if len(bank) < EXAM_SIZE:
            continue
        qs = [{"id": q["id"], "age": day - q["born"], "e": q["e"], "c": q["c"],
               "last_seq": q["last_seq"]} for q in bank]
        seq += 1
        plan = plan_daily(qs, EXAM_SIZE, p, seq, rng)
        if plan is None:
            continue
        by = {q["id"]: q for q in bank}
        for i, c in plan["credits"].items():
            by[i]["e"] += c
        for q in plan["picked"]:
            by[q["id"]]["c"] += 1
            by[q["id"]]["last_seq"] = seq
        worst_today = max(worst_today, sum(1 for q in plan["picked"] if q["age"] == 0))
        h = is_held(plan["r_target"], plan["r_actual"])
        held += h
        relaxed += plan["cooldown_used"] < COOLDOWN
        score = max(0, min(EXAM_SIZE, round(rng.gauss(34, 4))))
        p = next_level(p, score, EXAM_SIZE, h)
        exams += 1
    debts = [q["e"] - q["c"] for q in bank]
    print(f"intake {intake:>2}/day | bank {len(bank):>4} | exams {exams:>2} | level {p*100:5.1f}% | "
          f"held {held:>2} | cooldown relaxed {relaxed:>2} | max from today {worst_today} | "
          f"never selected {sum(q['c'] == 0 for q in bank):>3} | "
          f"sum D {sum(debts):+.6f} | RMSE {math.sqrt(sum(x*x for x in debts)/len(debts)):.2f}")


for rate in (5, 15, 30):
    simulate(rate)