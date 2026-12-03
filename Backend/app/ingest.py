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

def _maps(book_id):
    with get_conn() as conn:
        rows = conn.execute("SELECT pdf_page, printed FROM page_map WHERE book_id = ?",
                            (book_id,)).fetchall()
    if not rows:
        return None
    p2p = {r["pdf_page"]: r["printed"] for r in rows}
    pr2p = {}
    for pdf, pr in sorted(p2p.items()):
        pr2p.setdefault(pr, pdf)
    return p2p, pr2p


def printed_to_pdf(book, printed):
    """PDF page for a printed number, or None if that page does not exist."""
    m = _maps(book["id"])
    if m:
        return m[1].get(printed)
    pdf = printed + book["page_offset"]
    return pdf if 1 <= pdf <= book["page_count"] else None


def pdf_to_printed(book, pdf_page):
    m = _maps(book["id"])
    if not m:
        return pdf_page - book["page_offset"]
    if pdf_page in m[0]:
        return m[0][pdf_page]
    earlier = [k for k in m[0] if k < pdf_page]       # unnumbered page: nearest earlier number
    return m[0][max(earlier)] if earlier else 1


def printed_to_pdf_range(book, printed_from, printed_to):
    """Convert page numbers printed in the book to PDF page numbers."""
    m = _maps(book["id"])
    if m:
        pdfs = [pdf for pr, pdf in m[1].items() if printed_from <= pr <= printed_to]
        if not pdfs:
            raise ValueError("No numbered pages in that range")
        return min(pdfs), max(pdfs)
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