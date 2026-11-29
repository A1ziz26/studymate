def chunk_page(book_id, page, text, size=180, overlap=40):
    """Split one page into overlapping word windows.
    A chunk never crosses a page, so every chunk has an exact page number."""
    words = text.split()
    chunks, i, idx = [], 0, 0
    while i < len(words):
        piece = words[i:i + size]
        chunks.append({
            "id": f"{book_id}:{page}:{idx}",
            "page": page,
            "idx": idx,
            "text": " ".join(piece),
        })
        idx += 1
        if i + size >= len(words):
            break
        i += size - overlap
    return chunks