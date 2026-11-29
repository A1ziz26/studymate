from app.db import init_db
from app.ingest import register_book, get_book, printed_to_pdf_range, iter_pages
from app.chunking import chunk_page

PDF = r"data\pdfs\Bailey and love 28th edition.pdf"

init_db()
book_id = register_book(PDF, "Bailey & Love 28th Edition", page_offset=21)
book = get_book(book_id)

start, end = printed_to_pdf_range(book, 24, 26)   # printed pages 24 to 26
print(f"Printed 24-26 -> PDF pages {start}-{end}")

total = 0
for page, text in iter_pages(book["pdf_path"], start, end):
    chunks = chunk_page(book_id, page, text)
    total += len(chunks)
    print(f"PDF page {page} (printed {page - book['page_offset']}): "
          f"{len(text.split())} words, {len(chunks)} chunks")
    if page == start:
        print("\nSample chunk:\n", chunks[0]["text"][:400], "\n")
print("Total chunks:", total)