import time
from app.db import init_db
from app.ingest import register_book, get_book
from app.retrieval import retrieve

PDF = r"data\pdfs\Bailey and love 28th edition.pdf"
init_db()
book = get_book(register_book(PDF, "Bailey & Love 28th Edition", page_offset=21))

explanation = ("Vitamin C deficiency impairs collagen cross-linking, "
               "which delays wound healing and weakens the scar.")

for a, b in [(1, 10), (11, 23), (24, 37)]:
    t = time.time()
    r = retrieve(book, a, b, explanation)
    print(f"\n=== Printed pages {a}-{b}: {r['status']} "
          f"(top similarity {r['top_similarity']})  [{time.time() - t:.0f}s]")
    for s in r["sections"]:
        print(f"  pages {s['from_page']}-{s['to_page']}: {s['text'][:150]}...")