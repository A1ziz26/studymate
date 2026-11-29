import sys
from PIL import Image, ImageDraw, ImageOps

from app.qparse_vlm import _upright
from app.qparse import _fit
from app.figure_cv import find_figure

img = ImageOps.exif_transpose(Image.open(sys.argv[1])).convert("RGB")
img, _ = _upright(img)
img = _fit(img, 1400)
box = find_figure(img)
print("box:", box)
if box:
    w, h = img.size
    ImageDraw.Draw(img).rectangle(
        [box["x0"] * w, box["y0"] * h, box["x1"] * w, box["y1"] * h], outline="red", width=5)
img.save("data/fig_cv.jpg")
print("saved data/fig_cv.jpg")