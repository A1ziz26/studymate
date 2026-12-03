import bisect

import pymupdf

WINDOW = 5        # neighbouring pages that must agree on an offset
MAX_FILL = 3      # largest unnumbered gap filled when both sides agree


def _candidates(page):
    w, h = page.rect.width, page.rect.height
    out = []
    for x0, y0, x1, y1, word, *_ in page.get_text("words"):
        if word.isdigit() and len(word) <= 4:
            in_band = y1 < 0.10 * h or y0 > 0.90 * h
            at_side = x1 < 0.30 * w or x0 > 0.70 * w
            if in_band and at_side:
                out.append(int(word))
    return out


def detect(pdf_path):
    """Returns ({pdf_page: printed_number}, page_count)."""
    doc = pymupdf.open(pdf_path)
    n = doc.page_count
    offs = {p: {c - p for c in _candidates(doc[p - 1])} for p in range(1, n + 1)}
    doc.close()

    mapping = {}
    for p in range(1, n + 1):
        best, best_support = None, 0
        for o in offs[p]:
            support = sum(1 for q in range(max(1, p - WINDOW), min(n, p + WINDOW) + 1)
                          if q != p and o in offs[q])
            if support > best_support:
                best, best_support = o, support
        if best is not None and p + best >= 1:
            mapping[p] = p + best

    keys = sorted(mapping)                       # fill short gaps with equal offsets
    for p in range(1, n + 1):
        if p in mapping:
            continue
        i = bisect.bisect_left(keys, p)
        if 0 < i < len(keys):
            a, b = keys[i - 1], keys[i]
            if p - a <= MAX_FILL and b - p <= MAX_FILL and mapping[a] - a == mapping[b] - b:
                mapping[p] = p + (mapping[a] - a)
    return mapping, n


def runs(mapping, n):
    """Group pages into (first_pdf, last_pdf, offset or None)."""
    out, start, cur = [], 1, None
    for p in range(1, n + 2):
        off = (mapping[p] - p) if p in mapping else None
        if p == n + 1 or (p > start and off != cur):
            out.append((start, p - 1, cur))
            start = p
        cur = off
    return out

def save_map(book_id, mapping):
    from .db import get_conn
    with get_conn() as conn:
        conn.execute("DELETE FROM page_map WHERE book_id = ?", (book_id,))
        conn.executemany("INSERT INTO page_map (book_id, pdf_page, printed) VALUES (?, ?, ?)",
                         [(book_id, p, pr) for p, pr in mapping.items()])