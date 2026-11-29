import numpy as np
from scipy import ndimage

from .ocr import get_reader

BLOCK = 16
STD_MIN = 18          # raise if backgrounds are picked up, lower if figures are missed


def find_figure(img):
    """img: upright PIL image. Returns a box as fractions of the image, or None."""
    gray = np.array(img.convert("L")).astype(float)
    h, w = gray.shape
    gh, gw = h // BLOCK, w // BLOCK
    if gh < 4 or gw < 4:
        return None

    text = np.zeros((h, w), bool)
    for pts, _, _ in get_reader().readtext(np.array(img)):
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        x0, x1 = max(0, int(min(xs)) - 6), min(w, int(max(xs)) + 6)
        y0, y1 = max(0, int(min(ys)) - 6), min(h, int(max(ys)) + 6)
        text[y0:y1, x0:x1] = True

    def blocks(a):
        return a[:gh * BLOCK, :gw * BLOCK].reshape(gh, BLOCK, gw, BLOCK)

    std = blocks(gray).std(axis=(1, 3))
    text_share = blocks(text.astype(float)).mean(axis=(1, 3))
    cand = (std > STD_MIN) & (text_share < 0.05)
    cand = ndimage.binary_opening(cand, iterations=1)
    cand = ndimage.binary_closing(cand, iterations=2)

    labels, n = ndimage.label(cand)
    if n == 0:
        return None
    sizes = ndimage.sum(cand, labels, range(1, n + 1))
    best = int(np.argmax(sizes)) + 1
    ys, xs = np.where(labels == best)
    box = {"x0": xs.min() / gw, "y0": ys.min() / gh,
           "x1": (xs.max() + 1) / gw, "y1": (ys.max() + 1) / gh}
    area = (box["x1"] - box["x0"]) * (box["y1"] - box["y0"])
    if area < 0.03 or area > 0.85:
        return None
    pad = 0.01
    return {"x0": max(0.0, box["x0"] - pad), "y0": max(0.0, box["y0"] - pad),
            "x1": min(1.0, box["x1"] + pad), "y1": min(1.0, box["y1"] + pad)}