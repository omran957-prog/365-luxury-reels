"""Overlay the drawn 24-hour graduations on the official bezel image and
report how well they agree (intersection over union of the marking masks)."""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
Image.MAX_IMAGE_PIXELS = None
import types
# bezel.py imports bpy/materials only for building; stub them for a 2-D check
sys.modules.setdefault("bpy", types.ModuleType("bpy"))
sys.modules.setdefault("materials", types.ModuleType("materials"))
import bezel
from watch_geometry import iter_polys

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
cx, cy, pxmm = 1983.5, 2950.5, 47.9
im = np.array(Image.open("references/rolex_126710blnr/03_bezel.png")).astype(np.float32)
rgb = im[..., :3]
lum = rgb.mean(2); sat = (rgb.max(2) - rgb.min(2)) / (rgb.max(2) + 1)
H, W = lum.shape
yy, xx = np.mgrid[0:H, 0:W]
rr = np.hypot(xx - cx, yy - cy) / pxmm
ann = (rr > 15.45) & (rr < 18.8)
ref = (lum > 150) & (sat < 0.22) & ann
drawn = Image.new("L", (W, H), 0)
d = ImageDraw.Draw(drawn)
for poly in iter_polys(bezel.graduations()):
    d.polygon([(cx + x * pxmm, cy - y * pxmm) for x, y in poly.exterior.coords], fill=255)
    for hole in poly.interiors:
        d.polygon([(cx + x * pxmm, cy - y * pxmm) for x, y in hole.coords], fill=0)
drawn = np.array(drawn) > 127
ang = (np.degrees(np.arctan2(xx - cx, -(yy - cy))) % 360)
print("sector (24h)   IoU   drawn_px  ref_px")
tot_i = tot_u = 0
for hr in range(0, 24):
    a0, a1 = (hr * 15 - 7.5) % 360, hr * 15 + 7.5
    sec = ((ang >= a0) | (ang < a1)) if a0 > a1 else ((ang >= a0) & (ang < a1))
    sec &= ann
    i = (drawn & ref & sec).sum(); u = ((drawn | ref) & sec).sum()
    clean = hr not in (7, 8, 9, 13, 14, 15, 20, 21, 22, 23)      # sectors under the painted highlight are unreliable
    if clean:
        tot_i += i; tot_u += u
    print(f"  {hr:2d} {'clean' if clean else 'glare'}  {i / max(u, 1):.3f}  {(drawn & sec).sum():7d} {(ref & sec).sum():7d}")
print(f"IoU over the clean sectors: {tot_i / tot_u:.3f}")
ov = np.zeros((H, W, 3), np.uint8)
ov[..., 0] = np.where(drawn, 255, 0); ov[..., 1] = np.where(ref, 255, 0); ov[..., 2] = np.where(drawn & ref, 255, 0)
x0, x1, y0, y1 = int(cx - 19.2 * pxmm), int(cx + 19.2 * pxmm), int(cy - 19.2 * pxmm), int(cy + 19.2 * pxmm)
Image.fromarray(ov[y0:y1, x0:x1]).resize((1400, 1400), Image.LANCZOS).save(os.path.join(OUT, "bezel_overlay.png"))
