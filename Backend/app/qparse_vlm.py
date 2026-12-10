import base64
import io
import json
import re

import numpy as np
import ollama
from PIL import Image, ImageOps

from .ocr import get_reader
from .qparse import _fit, _score
from .tags import match_tags

VISION_MODEL = "qwen3.5:4b"      # or "qwen2.5vl:3b", or "qwen3.5:4b" if it has vision


PROMPT = """This is a screenshot of a multiple-choice question from a medical exam app.
Read it carefully and return ONLY JSON with these keys:
- "question": the full question text, without the leading question number
- "options": an object whose keys are the letters shown (A, B, C, D, E) and whose values are the option text, without any [percentage] tags. Include EVERY option that is visible.
- "marked_correct": the letter that has a green tick or green text, or null if none is marked
- "pct_right": the number from a line like "55% of the people got this right", or null
Copy the medical terms exactly as written. Do not add anything that is not in the image.
- "tags": a list of the hashtags shown near the bottom of the screenshot, each written like "#Eponyms". Return [] if there are none. Ignore long random-looking ids."""


def _upright(img):
    small = _fit(img, 900)
    reader = get_reader()
    angle = max((0, 90, 180, 270),
                key=lambda a: _score(reader.readtext(np.array(small.rotate(a, expand=True)))))
    return img.rotate(angle, expand=True), angle

def _tags_from_strip(img):
    """Fallback: read the bottom strip of the screenshot with OCR and keep #hashtags."""
    w, h = img.size
    strip = img.crop((0, int(h * 0.7), w, h))
    strip = strip.resize((strip.width * 2, strip.height * 2))
    texts = [t for _, t, _ in get_reader().readtext(np.array(strip))]
    return match_tags(re.findall(r"#\s*\w+", " ".join(texts)))


def parse_question_vision(data: bytes) -> dict:
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    img, angle = _upright(img)
    img = _fit(img, 1400)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    jpeg = buf.getvalue()

    resp = ollama.chat(
        model=VISION_MODEL,
        messages=[{"role": "user", "content": PROMPT, "images": [jpeg]}],
        format="json",
        think=False,
        options={"temperature": 0, "num_ctx": 4096},
    )
    raw = resp["message"]["content"]
    try:
        out = json.loads(raw)
    except ValueError:
        m = re.search(r"\{.*\}", raw, re.S)
        out = json.loads(m.group(0)) if m else {}

    opts = {}
    for k, v in (out.get("options") or {}).items():
        k = str(k).strip().upper()[:1]
        if k in "ABCDE" and str(v).strip():
            opts[k] = re.sub(r"\s*\[\s*\d+\s*%?\s*\]\s*$", "", str(v)).strip()

    correct = str(out.get("marked_correct") or "").strip().upper()[:1]
    correct = correct if correct in opts else None
    try:
        pct = int(out.get("pct_right"))
    except (TypeError, ValueError):
        pct = None

    raw_tags = out.get("tags") or []
    if isinstance(raw_tags, str):
        raw_tags = re.findall(r"#?\w+", raw_tags)
    tags = match_tags(raw_tags)
    if not tags:
        try:
            tags = _tags_from_strip(img)
        except Exception:
            tags = []

    warnings = []
    if len(opts) < 2:
        warnings.append("The model found fewer than two options. Fill them in by hand.")
    if correct is None:
        warnings.append("Could not tell which option is correct. Choose it yourself.")

    prev = io.BytesIO()
    img.save(prev, format="JPEG", quality=85)
    return {
        "stem": re.sub(r"^\d+\s*[.)]\s*", "", str(out.get("question") or "")).strip(),
        "options": opts,
        "correct": correct,
        "pct_right": pct,
        "difficulty": max(1, min(10, 10 - pct // 10)) if pct is not None else None,
        "rotation": angle,
        "warnings": warnings,
        "preview": "data:image/jpeg;base64," + base64.b64encode(prev.getvalue()).decode(),
        "tags": tags,
    }