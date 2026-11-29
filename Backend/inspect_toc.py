import sys
from app.ingest import read_toc
import pymupdf as fitz

toc, pages = read_toc(sys.argv[1])
print(f"Pages: {pages}, bookmarks: {len(toc)}")
for lvl, title, page in toc[:60]:
    print("  " * (lvl - 1) + f"[L{lvl}] {title}  -> page {page}")