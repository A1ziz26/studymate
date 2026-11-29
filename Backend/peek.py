import sys
import pymupdf

doc = pymupdf.open(sys.argv[1])

# 1. Is the text selectable, or is this a scan?
for p in (10, 100, 500, 1000):
    print(f"page {p}: {len(doc[p - 1].get_text())} characters")

# 2. Show the first pages, where the Contents list usually is
for p in range(1, 16):
    text = doc[p - 1].get_text().strip()
    print(f"\n===== PDF page {p} =====\n{text[:700]}")