"""Per-numeral comparison in a flat local frame, after registering each
numeral to the official image by a small translation (the official picture
is not a strict plan view, so marks are displaced by a few tenths of a mm)."""
import math, os, sys, types
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.modules.setdefault("bpy", types.ModuleType("bpy"))
sys.modules.setdefault("materials", types.ModuleType("materials"))
import bezel
from shapely import affinity
from watch_geometry import iter_polys
Image.MAX_IMAGE_PIXELS = None
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
cx, cy, pxmm = 1983.5, 2950.5, 47.9
im = np.array(Image.open("references/rolex_126710blnr/03_bezel.png")).astype(np.float32)
RES, WMM, HMM, RC = 60, 7.2, 4.0, 17.09
def ref_patch(hour):
    th = math.radians(hour * 15.0)
    ux, uy, ox, oy = math.cos(th), math.sin(th), math.sin(th), -math.cos(th)
    nx, ny = int(WMM * RES), int(HMM * RES)
    xs = (np.arange(nx) - nx / 2 + 0.5) / RES; ys = (ny / 2 - 0.5 - np.arange(ny)) / RES
    X = cx + (xs[None, :] * ux + (RC + ys[:, None]) * ox) * pxmm
    Y = cy + (xs[None, :] * uy + (RC + ys[:, None]) * oy) * pxmm
    p = np.stack([ndi.map_coordinates(im[..., c], [Y, X], order=1) for c in range(3)], -1)
    lum = p.mean(2); sat = (p.max(2) - p.min(2)) / (p.max(2) + 1)
    return (lum > 150) & (sat < 0.22)
def my_patch(hour):
    g = affinity.rotate(bezel.numeral(str(hour), hour), hour * 15.0, origin=(0, 0))     # bring to 12 o'clock
    img = Image.new("L", (int(WMM * RES), int(HMM * RES)), 0); d = ImageDraw.Draw(img)
    f = lambda x, y: (x * RES + WMM * RES / 2, (HMM / 2 - (y - RC)) * RES)
    for poly in iter_polys(g):
        d.polygon([f(x, y) for x, y in poly.exterior.coords], fill=255)
        for h in poly.interiors:
            d.polygon([f(x, y) for x, y in h.coords], fill=0)
    return np.array(img) > 127
tiles, ious = [], []
print("hour  IoU(registered)  shift mm (x, y)  area drawn/ref")
for hr in (2, 4, 6, 10, 12, 16, 18):
    r, m = ref_patch(hr), my_patch(hr)
    lab, n = ndi.label(r)                    # keep the numeral: drop dots / neighbours touching the patch edge
    keep = np.zeros_like(r)
    for k, sl in enumerate(ndi.find_objects(lab), 1):
        if sl[1].start > 2 and sl[1].stop < r.shape[1] - 2 and (lab[sl] == k).sum() > 1500:
            keep |= lab == k
    r = keep
    best = (0, 0, 0)
    for dy in range(-30, 31, 2):
        for dx in range(-30, 31, 2):
            s = np.roll(np.roll(m, dy, 0), dx, 1)
            iou = (s & r).sum() / max((s | r).sum(), 1)
            if iou > best[0]:
                best = (iou, dx, dy)
    iou, dx, dy = best
    s = np.roll(np.roll(m, dy, 0), dx, 1)
    ious.append(iou)
    print(f"  {hr:2d}   {iou:.3f}   ({dx / RES:+.2f}, {-dy / RES:+.2f})   {m.sum() / max(r.sum(), 1):.3f}")
    ov = np.zeros(r.shape + (3,), np.uint8); ov[..., 0] = s * 255; ov[..., 1] = r * 255; ov[..., 2] = (s & r) * 255
    tiles.append(ov)
print(f"mean IoU after registration: {np.mean(ious):.3f}")
row1 = np.concatenate(tiles[:4], 1); row2 = np.concatenate(tiles[4:] + [np.zeros_like(tiles[0])], 1)
Image.fromarray(np.concatenate([row1, row2], 0)).save(os.path.join(OUT, "glyph_overlay.png"))
