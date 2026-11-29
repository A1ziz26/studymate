from pathlib import Path
import chromadb
from sentence_transformers import SentenceTransformer
from .db import get_conn
from .ingest import iter_pages
from .chunking import chunk_page

CHROMA_DIR = Path(__file__).resolve().parent.parent / "data" / "chroma"
MODEL_NAME = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

_model = None
_collection = None


def get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def get_collection():
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        _collection = client.get_or_create_collection(
            "textbook_chunks", metadata={"hnsw:space": "cosine"})
    return _collection


def ensure_indexed(book, start, end):
    """Embed only the PDF pages in [start, end] that are not indexed yet.
    Returns the number of chunks added."""
    with get_conn() as conn:
        done = {r["pdf_page"] for r in conn.execute(
            "SELECT pdf_page FROM indexed_pages "
            "WHERE book_id = ? AND pdf_page BETWEEN ? AND ?",
            (book["id"], start, end))}
    todo = [p for p in range(start, end + 1) if p not in done]
    if not todo:
        return 0

    chunks = []
    for p in todo:
        for page, text in iter_pages(book["pdf_path"], p, p):
            chunks.extend(chunk_page(book["id"], page, text))

    if chunks:
        model = get_model()
        col = get_collection()
        for i in range(0, len(chunks), 500):
            batch = chunks[i:i + 500]
            vecs = model.encode([c["text"] for c in batch], batch_size=32,
                                normalize_embeddings=True,
                                show_progress_bar=True)
            col.upsert(
                ids=[c["id"] for c in batch],
                embeddings=vecs.tolist(),
                documents=[c["text"] for c in batch],
                metadatas=[{"book_id": book["id"], "page": c["page"],
                            "idx": c["idx"]} for c in batch],
            )

    # mark every requested page as done, including blank or figure-only ones
    with get_conn() as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO indexed_pages (book_id, pdf_page) VALUES (?, ?)",
            [(book["id"], p) for p in todo])
    return len(chunks)


def search(book, start, end, query, n=5, use_prefix=True):
    """Semantic search inside one page range. Returns hits with similarity."""
    text = (QUERY_PREFIX + query) if use_prefix else query
    vec = get_model().encode([QUERY_PREFIX + query],
                             normalize_embeddings=True).tolist()
    res = get_collection().query(
        query_embeddings=vec,
        n_results=n,
        where={"$and": [
            {"book_id": book["id"]},
            {"page": {"$gte": start}},
            {"page": {"$lte": end}},
        ]},
    )
    hits = []
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0],
                               res["distances"][0]):
        hits.append({"page": meta["page"], "idx": meta["idx"],
                     "similarity": round(1 - dist, 3), "text": doc})
    return hits

_reranker = None


def rerank(query, hits):
    """Score each hit against the query with a cross-encoder. Sorted best first."""
    global _reranker
    if not hits:
        return hits
    if _reranker is None:
        from sentence_transformers import CrossEncoder
        _reranker = CrossEncoder("BAAI/bge-reranker-base")
    scores = _reranker.predict([(query, h["text"]) for h in hits])
    for h, s in zip(hits, scores):
        h["score"] = float(s)
    return sorted(hits, key=lambda h: -h["score"])