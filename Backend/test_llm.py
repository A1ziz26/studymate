import time
from app.db import init_db
from app.ingest import register_book, get_book
from app.retrieval import retrieve
from app.llm import generate_study_notes

PDF = r"data\pdfs\Bailey and love 28th edition.pdf"
init_db()
book = get_book(register_book(PDF, "Bailey & Love 28th Edition", page_offset=21))

explanation = ("Keloid scars grow beyond the margins of the original wound, "
               "unlike hypertrophic scars which stay within it.")

results = [retrieve(book, a, b, explanation) for a, b in [(1, 10), (11, 23), (24, 37)]]
for r in results:
    print(r["range"], r["status"], r["top_score"])

t = time.time()
print("\n" + generate_study_notes(explanation, results))
print(f"\n[{time.time() - t:.0f}s]")