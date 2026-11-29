import io

import numpy as np
from PIL import Image

_reader = None


def get_reader():
    global _reader
    if _reader is None:
        import easyocr
        _reader = easyocr.Reader(["en"], gpu=False)
    return _reader


def image_to_text(data: bytes) -> str:
    img = Image.open(io.BytesIO(data)).convert("RGB")
    longest = max(img.size)
    if longest > 2200:                      # huge screenshots are slow and gain nothing
        scale = 2200 / longest
        img = img.resize((int(img.width * scale), int(img.height * scale)))
    lines = get_reader().readtext(np.array(img), detail=0, paragraph=True)
    return "\n".join(lines).strip()