import sys
import pymupdf

doc = pymupdf.open(sys.argv[1])

def flat(p, n=160):
    t = doc[p - 1].get_text().replace("Bailey & Love", " ")
    return " ".join(t.split())[:n]

# Chapter 1 should start at PDF 20, chapter 2 at 30, chapter 5 at 69, chapter 61 at 1016
for p in [19, 20, 21, 29, 30, 31, 68, 69, 70, 1015, 1016, 1017]:
    print(f"--- PDF page {p}: {flat(p)}")

# Do chapter-opening pages share a marker we could detect automatically?
hits = [p for p in range(1, doc.page_count + 1)
        if "learning objectives" in doc[p - 1].get_text().lower()]
print(f"\n'learning objectives' on {len(hits)} pages, first ones: {hits[:15]}")