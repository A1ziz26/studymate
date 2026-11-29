import time
from app.db import init_db
from app.ingest import register_book, get_book, printed_to_pdf_range
from app.vectorstore import ensure_indexed, search

PDF = r"data\pdfs\Bailey and love 28th edition.pdf"

init_db()
book = get_book(register_book(PDF, "Bailey & Love 28th Edition", page_offset=21))
start, end = printed_to_pdf_range(book, 24, 37)   # chapter 3, printed pages

t = time.time()
added = ensure_indexed(book, start, end)
print(f"Added {added} chunks in {time.time() - t:.1f}s")

t = time.time()
print(f"Run again: added {ensure_indexed(book, start, end)} chunks "
      f"({time.time() - t:.1f}s)  <- should be 0\n")

for q in ["stages of wound healing",
          "beta blockers in hypertrophic cardiomyopathy"]:   # off-topic on purpose
    print(f"=== {q}")
    for h in search(book, start, end, q, n=3):
        print(f"  sim {h['similarity']}  printed p.{h['page'] - book['page_offset']}"
              f"  | {h['text'][:100]}")
    print()