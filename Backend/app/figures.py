from pathlib import Path
import pymupdf

FIG_DIR = Path(__file__).resolve().parent.parent / "data" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

MIN_SIDE = 120      # ignore icons and tiny graphics
MAX_RATIO = 6       # ignore thin lines and banners


def page_figures(book, pdf_page):
    """Save the embedded images of one PDF page as PNGs (cached). Returns URLs."""
    folder = FIG_DIR / str(book["id"])
    folder.mkdir(exist_ok=True)
    marker = folder / f"p{pdf_page}.done"
    if not marker.exists():
        doc = pymupdf.open(book["pdf_path"])
        seen, n = set(), 0
        for img in doc[pdf_page - 1].get_images(full=True):
            xref = img[0]
            if xref in seen:
                continue
            seen.add(xref)
            try:
                pix = pymupdf.Pixmap(doc, xref)
                small, big = sorted((pix.width, pix.height))
                if small < MIN_SIDE or big / small > MAX_RATIO:
                    continue
                if pix.n - pix.alpha >= 4:          # CMYK -> RGB
                    pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                pix.save(folder / f"p{pdf_page}_{n}.png")
                n += 1
            except Exception:
                continue
        doc.close()
        marker.touch()
    return [f"/figures/{book['id']}/{p.name}"
            for p in sorted(folder.glob(f"p{pdf_page}_*.png"))]


def page_image(book, pdf_page, zoom=1.6):
    """Render a whole PDF page as a PNG (cached). Returns the file path."""
    folder = FIG_DIR / str(book["id"])
    folder.mkdir(exist_ok=True)
    path = folder / f"page{pdf_page}.png"
    if not path.exists():
        doc = pymupdf.open(book["pdf_path"])
        doc[pdf_page - 1].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).save(path)
        doc.close()
    return path