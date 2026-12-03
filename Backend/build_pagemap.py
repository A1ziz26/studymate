import sys

from app.db import init_db, get_conn
from app.ingest import get_book
from app.pagemap import detect, runs

init_db()
book = get_book(int(sys.argv[1]))
mapping, n = detect(book["pdf_path"])

print(f"{book['title']}: {len(mapping)} of {n} pages have a printed number\n")
for a, b, off in runs(mapping, n):
    if off is None:
        print(f"PDF {a:>5}-{b:<5}  no printed number  ({b - a + 1} pages)")
    else:
        print(f"PDF {a:>5}-{b:<5}  printed {a + off}-{b + off}  (offset {off})")

if "--save" in sys.argv:
    with get_conn() as conn:
        conn.execute("DELETE FROM page_map WHERE book_id = ?", (book["id"],))
        conn.executemany("INSERT INTO page_map (book_id, pdf_page, printed) VALUES (?, ?, ?)",
                         [(book["id"], p, pr) for p, pr in mapping.items()])
    print("\nSaved.")
else:
    print("\nNot saved. Run again with --save if this looks right.")