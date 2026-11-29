import sqlite3
from datetime import date

c = sqlite3.connect("data/books.db")
c.execute("PRAGMA foreign_keys = ON")
cur = c.execute("DELETE FROM exams WHERE exam_date = ? AND status = 'ready'",
                (date.today().isoformat(),))
c.commit()
print("deleted", cur.rowcount, "exam(s)")