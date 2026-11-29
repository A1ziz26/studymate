import re
import pymupdf
from .db import get_conn

# Bailey & Love prints this watermark on every page. Remove it from the text.
WATERMARK = re.compile(r"Bailey\s*&\s*Love")


def register_book(pdf_path, title, page_offset=0):
    """Add the book (or update it if already added). Returns the book id."""
    doc = pymupdf.open(pdf_path)
    page_count = doc.page_count
    doc.close()
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM books WHERE pdf_path = ?",
                           (str(pdf_path),)).fetchone()
        if row:
            conn.execute("UPDATE books SET title = ?, page_offset = ? WHERE id = ?",
                         (title, page_offset, row["id"]))
            return row["id"]
        cur = conn.execute(
            "INSERT INTO books (title, pdf_path, page_count, page_offset) "
            "VALUES (?, ?, ?, ?)", (title, str(pdf_path), page_count, page_offset))
        return cur.lastrowid


def get_book(book_id):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if row is None:
        raise ValueError(f"No book with id {book_id}")
    return dict(row)


def printed_to_pdf_range(book, printed_from, printed_to):
    """Convert page numbers printed in the book to PDF page numbers."""
    start = max(1, printed_from + book["page_offset"])
    end = min(book["page_count"], printed_to + book["page_offset"])
    if start > end:
        raise ValueError("Page range is outside the book")
    return start, end


def iter_pages(pdf_path, start, end):
    """Yield (pdf_page, clean_text) for a PDF page range (1-based)."""
    doc = pymupdf.open(pdf_path)
    for p in range(start, end + 1):
        text = WATERMARK.sub(" ", doc[p - 1].get_text("text"))
        text = " ".join(text.split())
        if len(text) > 50:          # skip blank or figure-only pages
            yield p, text
    doc.close()