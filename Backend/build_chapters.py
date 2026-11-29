import csv
import re
import sys
import pymupdf

pdf_path, first, last = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
doc = pymupdf.open(pdf_path)

NUM = re.compile(r"^\d+[A-Z]?$")
PAGE = re.compile(r"^\d+$")
WATERMARK = {"Bailey", "&", "Love"}


def norm(s):
    return re.sub(r"\W+", " ", s.lower()).strip()


def group_lines(words):
    """Group words into lines by vertical position."""
    words = sorted(words, key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    lines, cur, cur_y = [], [], None
    for w in words:
        y = (w[1] + w[3]) / 2
        if cur_y is None or abs(y - cur_y) <= 3:
            cur.append(w)
            cur_y = y if cur_y is None else cur_y
        else:
            lines.append(sorted(cur, key=lambda w: w[0]))
            cur, cur_y = [w], y
    if cur:
        lines.append(sorted(cur, key=lambda w: w[0]))
    return lines


def split_columns(words, width):
    """Split at the widest vertical gap near the middle of the page."""
    spans = sorted((w[0], w[2]) for w in words)
    best_gap, best_x, reach = 0, width / 2, spans[0][1]
    for x0, x1 in spans[1:]:
        gap = x0 - reach
        if gap > best_gap and 0.3 * width < x0 < 0.7 * width:
            best_gap, best_x = gap, (x0 + reach) / 2
        reach = max(reach, x1)
    if best_gap < 15:
        return [words]
    return [[w for w in words if w[0] < best_x],
            [w for w in words if w[0] >= best_x]]


entries = []
for pno in range(first, last + 1):
    page = doc[pno - 1]
    words = [w for w in page.get_text("words") if w[4] not in WATERMARK]
    if not words:
        continue
    for col in split_columns(words, page.rect.width):
        if not col:
            continue
        left = min(w[0] for w in col)
        cur = None
        for line in group_lines(col):
            toks = [w[4] for w in line]
            starts = (NUM.match(toks[0]) and len(toks) > 1
                      and line[0][0] - left < 20)
            if starts:
                cur = {"number": toks[0], "title": []}
                body = toks[1:]
            elif cur is not None:
                body = toks
            else:
                continue  # part headings, author lines, etc.
            if PAGE.match(body[-1]):
                cur["title"] += body[:-1]
                entries.append((cur["number"], " ".join(cur["title"]),
                                int(body[-1])))
                cur = None
            else:
                cur["title"] += body

# keep plain numbered chapters, in order
chapters = [(int(n), t, p) for n, t, p in entries if n.isdigit()]
chapters.sort()
print(f"Found {len(chapters)} chapters")

# printed page -> PDF page offset, found by locating chapter 1's heading
n1, t1, p1 = chapters[0]
offset = None
for pno in range(last + 1, last + 80):
    if norm(t1) in norm(doc[pno - 1].get_text()):
        offset = pno - p1
        break
if offset is None:
    sys.exit("Could not detect page offset. Tell me and we'll set it manually.")
print(f"Offset: PDF page = printed page + {offset}")

# write CSV and verify each chapter heading really is on its start page
rows, bad = [], []
for i, (n, t, p) in enumerate(chapters):
    start = p + offset
    end = chapters[i + 1][2] + offset - 1 if i + 1 < len(chapters) else doc.page_count
    rows.append((n, t, p, start, max(end, start)))
    if norm(t)[:30] not in norm(doc[start - 1].get_text()):
        bad.append((n, t, start))

with open("data/chapters.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["number", "title", "printed_page", "pdf_start", "pdf_end"])
    w.writerows(rows)

for r in rows[:8] + rows[-3:]:
    print(r)
print(f"\nHeading NOT found on start page for {len(bad)} chapters:")
for b in bad:
    print("  ", b)