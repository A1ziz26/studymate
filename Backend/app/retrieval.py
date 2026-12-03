from .ingest import printed_to_pdf_range, pdf_to_printed
from .vectorstore import ensure_indexed, search, get_collection, rerank

FOUND_THRESHOLD = 0.5  # provisional, we tune it from real examples
OVERLAP = 40             # must match chunk_page's overlap


def _range_chunks(book, start, end):
    """All indexed chunks in a PDF page range, in reading order."""
    res = get_collection().get(where={"$and": [
        {"book_id": book["id"]},
        {"page": {"$gte": start}},
        {"page": {"$lte": end}},
    ]})
    items = [{"page": m["page"], "idx": m["idx"], "text": d}
             for d, m in zip(res["documents"], res["metadatas"])]
    return sorted(items, key=lambda c: (c["page"], c["idx"]))


def _expand(book, start, end, hits, window):
    """Add `window` neighbouring chunks on each side of every hit,
    merge overlapping windows, and return readable sections."""
    chunks = _range_chunks(book, start, end)
    pos = {(c["page"], c["idx"]): i for i, c in enumerate(chunks)}

    keep = set()
    best = {}
    for h in hits:
        i = pos[(h["page"], h["idx"])]
        best[i] = h.get("score", 0)
        keep.update(range(max(0, i - window), min(len(chunks), i + window + 1)))

    # group consecutive chunk positions into runs
    runs, run = [], []
    for i in sorted(keep):
        if run and i != run[-1] + 1:
            runs.append(run)
            run = []
        run.append(i)
    if run:
        runs.append(run)

    sections = []
    for run in runs:
        parts, prev = [], None
        for i in run:
            c = chunks[i]
            words = c["text"].split()
            if prev is not None and prev["page"] == c["page"]:
                words = words[OVERLAP:]        # drop text repeated from the previous chunk
            parts.append(" ".join(words))
            prev = c
        sections.append({
            "from_page": pdf_to_printed(book, chunks[run[0]]["page"]),
            "to_page": pdf_to_printed(book, chunks[run[-1]]["page"]),
            "text": " ".join(parts),
            "score": round(max([s for i, s in best.items() if run[0] <= i <= run[-1]] or [0]), 3),
        })
    return sections


def retrieve(book, printed_from, printed_to, query, top_k=3, window=1):
    start, end = printed_to_pdf_range(book, printed_from, printed_to)
    ensure_indexed(book, start, end)
    cands = search(book, start, end, query, n=8, use_prefix=False)
    cands = rerank(query, cands)
    hits = cands[:top_k]
    top = hits[0]["score"] if hits else -99.0
    return {
        "range": (printed_from, printed_to),
        "status": "Found" if top >= FOUND_THRESHOLD else "Weak match",
        "top_score": round(top, 3),
        "sections": _expand(book, start, end, hits, window) if hits else [],
    }

WIDE_CANDIDATES = 60
WIDE_MAX_HITS = 15
WIDE_HIT_MIN = 0.5


def retrieve_wide(book, printed_from, printed_to, query, window=1):
    """Every passage in the range that the reranker scores as valid."""
    start, end = printed_to_pdf_range(book, printed_from, printed_to)
    ensure_indexed(book, start, end)
    cands = rerank(query, search(book, start, end, query, n=WIDE_CANDIDATES, use_prefix=False))
    hits = [h for h in cands if h["score"] >= WIDE_HIT_MIN][:WIDE_MAX_HITS]
    top = cands[0]["score"] if cands else -99.0
    return {
        "range": (printed_from, printed_to),
        "status": "Found" if top >= FOUND_THRESHOLD else "Weak match",
        "top_score": round(top, 3),
        "sections": _expand(book, start, end, hits, window) if hits else [],
    }