import base64
import io
import re

import numpy as np
from PIL import Image, ImageOps

from .ocr import get_reader
from .tags import match_tags

# optional icon junk (the tick or cross), then "A." / "B)" and the option text
OPTION = re.compile(r"^(?:\S{1,2}\s+)?([A-E])\s*[.)]\s*(.*)$")
PEOPLE = re.compile(r"(\d{1,3})\s*%\s*of\s+the\s+people", re.I)
PERCENT_TAG = re.compile(r"\s*\[\s*\d+\s*%?\s*\]\s*$")
COUNTER = re.compile(r"^\(?\s*\d+\s*/\s*\d+\s*\)?$")


def _fit(img, longest):
    scale = longest / max(img.size)
    if scale >= 1:
        return img
    return img.resize((int(img.width * scale), int(img.height * scale)))


def _score(results):
    """How much readable text OCR found. Wrong rotations give junk."""
    total = 0.0
    for _, text, conf in results:
        total += conf * sum(len(w) for w in re.findall(r"[A-Za-z]{3,}", text))
    return total


def _lines(results):
    boxes = []
    for pts, text, conf in results:
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        boxes.append({"x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys),
                      "text": text.strip()})
    if not boxes:
        return []
    med = float(np.median([b["y1"] - b["y0"] for b in boxes]))
    boxes.sort(key=lambda b: (b["y0"] + b["y1"]) / 2)
    groups, cur = [], [boxes[0]]
    for b in boxes[1:]:
        yc = (b["y0"] + b["y1"]) / 2
        cur_yc = np.mean([(c["y0"] + c["y1"]) / 2 for c in cur])
        if abs(yc - cur_yc) <= 0.6 * med:
            cur.append(b)
        else:
            groups.append(cur)
            cur = [b]
    groups.append(cur)
    lines = []
    for g in groups:
        g.sort(key=lambda b: b["x0"])
        lines.append({
            "text": " ".join(b["text"] for b in g),
            "box": (min(b["x0"] for b in g), min(b["y0"] for b in g),
                    max(b["x1"] for b in g), max(b["y1"] for b in g)),
        })
    return lines


def _green_share(arr, box):
    h, w = arr.shape[:2]
    x0, y0, x1, y1 = (int(v) for v in box)
    crop = arr[max(0, y0):min(h, y1), max(0, x0):min(w, x1)].astype(int)
    if crop.size == 0:
        return 0.0
    r, g, b = crop[..., 0], crop[..., 1], crop[..., 2]
    return float(((g > 130) & (g > r + 15) & (g > b + 50)).mean())


def parse_question(data: bytes) -> dict:
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    reader = get_reader()

    small = _fit(img, 900)
    angle = max((0, 90, 180, 270),
                key=lambda a: _score(reader.readtext(np.array(small.rotate(a, expand=True)))))
    upright = _fit(img.rotate(angle, expand=True), 1800)
    arr = np.array(upright)
    lines = _lines(reader.readtext(arr))

    stem, opts, boxes, pct, cur = [], {}, {}, None, None
    for ln in lines:
        t = ln["text"]
        m = PEOPLE.search(t)
        if m:
            pct = int(m.group(1))
            break
        if "#" in t and opts:
            break
        om = OPTION.match(t)
        if om and om.group(1) not in opts:
            cur = om.group(1)
            opts[cur], boxes[cur] = om.group(2), ln["box"]
        elif cur:
            opts[cur] += " " + t
            a, b = boxes[cur], ln["box"]
            boxes[cur] = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
        elif not COUNTER.match(t):
            stem.append(t)

    tags = match_tags(re.findall(r"#\s*\w+", " ".join(l["text"] for l in lines)))
    opts = {k: PERCENT_TAG.sub("", v).strip() for k, v in opts.items()}
    stem_text = re.sub(r"^\d+\s*[.)]\s*", "", " ".join(stem).strip())

    shares = {k: _green_share(arr, boxes[k]) for k in opts}
    correct = None
    if shares:
        ranked = sorted(shares.items(), key=lambda kv: -kv[1])
        top = ranked[0]
        second = ranked[1][1] if len(ranked) > 1 else 0
        if top[1] > 0.01 and top[1] > 2 * second:
            correct = top[0]

    warnings = []
    if len(opts) < 2:
        warnings.append("Could not find the options. Fill them in by hand.")
    if correct is None:
        warnings.append("Could not tell which option is correct. Choose it yourself.")

    buf = io.BytesIO()
    _fit(upright, 900).save(buf, format="JPEG", quality=80)
    return {
        "stem": stem_text,
        "options": opts,
        "correct": correct,
        "pct_right": pct,
        "difficulty": max(1, min(10, 10 - pct // 10)) if pct is not None else None,
        "rotation": angle,
        "warnings": warnings,
        "preview": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode(),
    }