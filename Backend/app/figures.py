import pymupdf


def page_jpeg(book, pdf_page, zoom=1.4, quality=70):
    """Render one PDF page as JPEG bytes. Nothing is written to disk."""
    doc = pymupdf.open(book["pdf_path"])
    try:
        pix = doc[pdf_page - 1].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        return pix.tobytes("jpeg", jpg_quality=quality)
    finally:
        doc.close()