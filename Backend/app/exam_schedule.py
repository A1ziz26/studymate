from datetime import date, datetime, time, timedelta

ANCHOR = date(2026, 11, 29)          # first bi-weekly Sunday
DAILY_OPEN = time(18, 30)
DAILY_CLOSE = time(22, 0)            # last moment you can START the daily exam

SPECS = {
    "daily":    {"count": 30,  "minutes": 30},
    "biweekly": {"count": 150, "minutes": 120},
    "monthly":  {"count": 180, "minutes": 180},
}


def exam_type(d: date) -> str:
    """Which exam belongs to this date. Monthly wins over bi-weekly."""
    if d.weekday() == 6:                         # Sunday
        if d.day <= 7:                           # first Sunday of the month
            return "monthly"
        if (d - ANCHOR).days % 14 == 0:
            return "biweekly"
    return "daily"


def start_window(d: date, typ: str):
    """(opens_at, last_start_time) in local time."""
    if typ == "daily":
        return datetime.combine(d, DAILY_OPEN), datetime.combine(d, DAILY_CLOSE)
    day = datetime.combine(d, time.min)
    return day, day + timedelta(days=1)