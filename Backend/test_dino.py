import sys
from PIL import Image, ImageDraw, ImageOps
from transformers import pipeline

from app.qparse_vlm import _upright
from app.qparse import _fit

img = ImageOps.exif_transpose(Image.open(sys.argv[1])).convert("RGB")
img, _ = _upright(img)
img = _fit(img, 1000)

det = pipeline("zero-shot-object-detection", model="IDEA-Research/grounding-dino-tiny")
labels = ["a medical photograph", "an ECG tracing", "an x-ray or scan", "a microscope slide"]
res = det(img, candidate_labels=labels)

draw = ImageDraw.Draw(img)
for r in sorted(res, key=lambda r: -r["score"])[:3]:
    b = r["box"]
    print(round(r["score"], 2), r["label"], b)
    draw.rectangle([b["xmin"], b["ymin"], b["xmax"], b["ymax"]], outline="red", width=4)
img.save("data/fig_dino.jpg")