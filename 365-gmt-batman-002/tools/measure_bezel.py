"""Measure the official bezel image (modelling reference only)."""
import math, json, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
Image.MAX_IMAGE_PIXELS = None
R = "references/rolex_126710blnr"
import os, tempfile
WORK = os.environ.get("MEASURE_DIR", os.path.join(tempfile.gettempdir(), "gmt_measure"))    # scratch output, not kept
os.makedirs(WORK, exist_ok=True)
im = np.array(Image.open(f"{R}/03_bezel.png")).astype(np.float32)
rgb, alpha = im[..., :3], im[..., 3]
ys, xs = np.where(alpha > 128)
cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
rx, ry = (xs.max() - xs.min()) / 2, (ys.max() - ys.min()) / 2
print(f"centre {cx:.1f},{cy:.1f}  half-extent x {rx:.1f} y {ry:.1f}")
# polar unwrap: angle clockwise from 12, radius in px
NA, NR = 7200, 1100
ang = np.linspace(0, 2 * np.pi, NA, endpoint=False)
rad = np.arange(NR, dtype=np.float32)
X = cx + rad[None, :] * np.sin(ang)[:, None]
Y = cy - rad[None, :] * np.cos(ang)[:, None]
def samp(ch):
    return ndi.map_coordinates(ch, [Y, X], order=1, mode="constant")
A = samp(alpha)
P = np.stack([samp(rgb[..., i]) for i in range(3)], -1)
np.save(os.path.join(WORK, "bezel_polar_rgb.npy"), P.astype(np.uint8))
np.save(os.path.join(WORK, "bezel_polar_a.npy"), A.astype(np.uint8))
# silhouette radius per angle (outermost opaque) and inner edge
opaque = A > 128
r_out = np.array([np.max(np.where(o)[0]) if o.any() else 0 for o in opaque]).astype(float)
r_in = np.array([np.min(np.where(o)[0]) if o.any() else 0 for o in opaque]).astype(float)
print(f"outer silhouette radius px: min {r_out.min():.1f} max {r_out.max():.1f} mean {r_out.mean():.1f}")
print(f"inner edge radius px: min {r_in.min():.1f} max {r_in.max():.1f} mean {r_in.mean():.1f}")
spec = np.abs(np.fft.rfft(r_out - r_out.mean()))
top = np.argsort(spec[1:200])[::-1][:6] + 1
print("silhouette FFT peaks (cycles/rev, amplitude):", [(int(k), round(float(spec[k]), 1)) for k in top])
pxmm = 2 * r_out.max() / 40.0
print(f"scale if crest diameter = 40.0 mm: {pxmm:.3f} px/mm")
# radial colour profile averaged over a clean blue sector (around 12h = 180 deg +- 3) avoiding numerals: use median
def prof(a0, a1):
    i0, i1 = int(a0 / 360 * NA), int(a1 / 360 * NA)
    return np.median(P[i0:i1], axis=0), np.median(A[i0:i1], axis=0)
for name, (a0, a1) in {"blue@~172": (170, 174), "black@~352": (350, 354), "blue@~97.5": (96.5, 98.5)}.items():
    p, a = prof(a0, a1)
    lum = p.mean(1)
    # report where luminance changes strongly
    d = np.abs(np.diff(lum))
    edges = np.where(d > 12)[0]
    grp = []
    for e in edges:
        if not grp or e - grp[-1][-1] > 3: grp.append([e])
        else: grp[-1].append(e)
    print(name, "edges px:", [round(float(np.mean(g)), 1) for g in grp][:20])
    for r in (700, 740, 780, 820, 860, 900):
        print(f"   r={r}px rgb={p[r].round(0)} a={a[r]:.0f}")
json.dump({"cx": cx, "cy": cy, "pxmm": pxmm}, open(os.path.join(WORK, "bezel_scale.json"), "w"))
