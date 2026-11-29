import io
import json
import sys

from PIL import Image, ImageDraw, ImageOps

from app.qparse_vlm import _upright, detect_figure
from app.qparse import _fit
import app.qparse_vlm as v

img = ImageOps.exif_transpose(Image.open(sys.argv[1])).convert("RGB")
img, _ = _upright(img)
img = _fit(img, 1400)
buf = io.BytesIO()
img.save(buf, format="JPEG", quality=85)

box, raw = detect_figure(buf.getvalue(), img.size)
print("raw reply:", raw)
print("box used:", json.dumps(box))

# draw the raw numbers under both readings so you can see which one is right
try:
    nums = json.loads(raw).get("box") or json.loads(raw).get("bbox_2d")
    w, h = img.size
    for name, b in (("norm", [nums[0] * w / 1000, nums[1] * h / 1000, nums[2] * w / 1000, nums[3] * h / 1000]),
                    ("px", nums)):
        im = img.copy()
        ImageDraw.Draw(im).rectangle(b, outline="red", width=5)
        im.save(f"data/fig_{name}.jpg")
    print("saved data/fig_norm.jpg and data/fig_px.jpg")
except Exception as e:
    print("could not draw:", e)