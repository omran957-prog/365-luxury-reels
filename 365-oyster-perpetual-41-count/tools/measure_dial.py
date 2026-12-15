"""Reads the Jubilee-motif dial off Rolex's own catalogue image and writes assets/dial_tiles.json.

    python3 -I tools/measure_dial.py /path/to/raw-dial-m134300-0010.png

The image is a reference only: it is never drawn into the film and is not kept in the repository
(https://media.rolex.com/image/upload/v1/a677b2c664f6/catalogue/2026/raw-dial-constant-size-with-shadow/m134300-0010).

What is measured
    the dial's centre and radius (from the image's transparency)
    the square grid the motif is laid on (from the colour edges)
    for every square: which letter it holds, and its two colours

The letter of each square is found twice: by fitting the five letter shapes to the pixels, and by the rule
the grid turned out to follow, letter = (column + row) mod 5 in R, O, L, E, X.  The two must agree.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
from PIL import Image

LETTERS = "ROLEX"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def figure(letter: str, n: int) -> np.ndarray:
    """True where a square of n x n pixels shows its second colour (the 'figure'); the rest is the ground.

    The same shapes are drawn by src/watch_svg.py.
    """
    v = (np.arange(n) + 0.5) / n
    x, y = np.meshgrid(v, v)
    if letter == "R":
        d = np.hypot(x - 0.7, y - 0.3)
        outer = (y < 0.6) & ((x <= 0.7) | (d <= 0.3))
        counter = (y > 0.2) & (y < 0.4) & ((x <= 0.7) | (d <= 0.1))
        stem = (x < 0.2) & (y >= 0.4)
        x0 = 0.5 + (y - 0.6) * 0.7
        leg = (y >= 0.6) & (x >= x0) & (x <= x0 + 0.22)
        return (outer & ~counter) | stem | leg
    if letter == "O":
        return np.hypot(x - 0.5, y - 0.5) <= 0.3
    if letter == "L":
        return (x < 0.2) | (y > 0.8)
    if letter == "E":
        return (x > 0.2) & (((y > 0.2) & (y < 0.4)) | ((y > 0.6) & (y < 0.8)))
    if letter == "X":
        return (np.abs(y - x) < 0.18) | (np.abs(y - (1 - x)) < 0.18)
    raise ValueError(letter)


def grid(rgb: np.ndarray, inside: np.ndarray, centre: float, axis: int) -> tuple[float, float]:
    """Period and position of the grid lines along one axis, from summed colour steps."""
    g = np.abs(np.diff(rgb, axis=1 - axis)).sum(axis=2)
    m = inside[:, 1:] if axis == 0 else inside[1:, :]
    p = (g * m).sum(axis=axis)
    best = (-1.0, 0.0, 0.0)
    for period in np.arange(72, 78, 0.05):
        for ph in np.arange(0, period, 0.5):
            pos = np.arange(centre - 8 * period + ph, centre + 8 * period, period)
            pos = pos[(pos > centre - 430) & (pos < centre + 430)]
            v = sum(p[int(round(q)) - 1:int(round(q)) + 2].max() for q in pos) / len(pos)
            if v > best[0]:
                best = (v, period, pos[np.argmin(np.abs(pos - centre))])
    return best[1], best[2]


def main(path: str) -> None:
    im = np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)
    rgb, alpha = im[..., :3], im[..., 3]
    ys, xs = np.where(alpha > 250)
    cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
    radii = []
    for a in np.linspace(0, 2 * np.pi, 720, endpoint=False):
        for r in np.arange(470, 400, -0.5):
            if alpha[int(round(cy + r * np.sin(a))), int(round(cx + r * np.cos(a)))] > 250:
                radii.append(r)
                break
    radius = float(np.mean(radii))
    px, gx = grid(rgb, alpha > 250, cx, 0)
    py, gy = grid(rgb, alpha > 250, cy, 1)
    tile = (px + py) / 2
    print(f"dial centre {cx:.1f},{cy:.1f}  radius {radius:.1f} px   grid {px:.2f} x {py:.2f} px, a line {gx - cx:+.1f},{gy - cy:+.1f} px from the centre")
    print(f"radius = {radius / tile:.3f} squares")

    H, W = alpha.shape
    yy, xx = np.mgrid[0:H, 0:W]
    on_dial = np.hypot(xx - gx, yy - gy) < radius - 5
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    printing = (rgb.min(axis=2) > 175) & (sat < 60)                  # markers, lettering and their bright edges
    n = int(round(tile))
    masks = {L: figure(L, n) for L in LETTERS}
    tiles = []
    for r in range(-6, 6):
        for c in range(-6, 6):
            x0, y0 = int(round(gx + c * px)), int(round(gy + r * py))
            sl = (slice(y0, y0 + n), slice(x0, x0 + n))
            ok = on_dial[sl] & ~printing[sl]
            seen = float(on_dial[sl].mean())
            if seen < 0.12:
                continue
            pix = rgb[sl]
            fits = {}
            for L in LETTERS:
                fig = masks[L]
                a, b = ok & ~fig, ok & fig
                if a.sum() < 30 or b.sum() < 30:
                    continue
                ma, mb = np.median(pix[a], axis=0), np.median(pix[b], axis=0)
                err = (np.abs(pix[a] - ma).sum() + np.abs(pix[b] - mb).sum()) / (a.sum() + b.sum()) / 3
                contrast = np.abs(ma - mb).sum() / 3
                fits[L] = (err - 0.25 * min(contrast, 60), ma, mb, err)
            rule = LETTERS[(c + r) % 5]
            fit = min(fits, key=lambda k: fits[k][0]) if fits else None
            src = fits.get(rule)
            tiles.append({"r": r, "c": c, "letter": rule, "fit": fit, "on_dial": round(seen, 3),
                          "clear": round(float(ok.mean()), 3),
                          "ground": None if src is None else [float(v) for v in src[1]],
                          "figure": None if src is None else [float(v) for v in src[2]],
                          "err": None if src is None else round(float(src[3]), 1)})

    # ---- the colours: every square uses two of a small set
    cols = np.array([t[k] for t in tiles for k in ("ground", "figure") if t[k] is not None and t["clear"] > 0.55])
    rng = np.random.default_rng(1)
    best = None
    for _ in range(40):
        cen = cols[rng.choice(len(cols), 10, replace=False)]
        for _ in range(60):
            lab = np.argmin(((cols[:, None] - cen[None]) ** 2).sum(axis=2), axis=1)
            cen = np.array([cols[lab == k].mean(axis=0) if (lab == k).any() else cen[k] for k in range(10)])
        cost = ((cols - cen[lab]) ** 2).sum()
        if best is None or cost < best[0]:
            best = (cost, cen)
    cen = best[1]

    def name(c):
        r, g, b = c
        if max(c) < 70: return "black"
        if b > 150 and r < 90: return "sky"
        if b > 90 and r < 70 and g < 100: return "navy"
        if g > 140 and r < 80: return "teal"
        if g > r and g > b: return "green"
        if r > 200 and g > 180: return "yellow"
        if r > 200 and g > 120 and b < 110: return "orange"
        if r > 200 and b > 80: return "coral"
        if r > 130 and g < 80 and b < 80: return "red"
        return "purple"
    palette = {}
    for c in cen:
        nm = name(c)
        if nm in palette:
            nm += "2"
        palette[nm] = c
    names = list(palette)
    P = np.array([palette[k] for k in names])
    for t in tiles:
        for k in ("ground", "figure"):
            if t[k] is not None:
                t[k] = names[int(np.argmin(((P - np.array(t[k])) ** 2).sum(axis=1)))]
    out = {
        "source": "measured from Rolex's catalogue image of the dial of m134300-0010 (tools/measure_dial.py); the image itself is not in the repository",
        "squares_across": 12, "radius_in_squares": round(radius / tile, 3),
        "grid_line_through_centre": [round(float(gx - cx), 1), round(float(gy - cy), 1)],
        "rule": "letter = ROLEX[(column + row) mod 5], columns and rows counted from the centre (0 is the first square right of / below it)",
        "palette": {k: "#%02X%02X%02X" % tuple(int(round(v)) for v in palette[k]) for k in names},
        "tiles": tiles,
    }
    bad = [t for t in tiles if t["fit"] != t["letter"]]
    print(f"{len(tiles)} squares on the dial; shape fit disagrees with the rule in {len(bad)}:")
    for t in bad:
        print(f"   row {t['r']:+d} col {t['c']:+d}: rule {t['letter']}, fit {t['fit']}, on dial {t['on_dial']:.2f}, clear of printing {t['clear']:.2f}")
    print("palette", out["palette"])
    json.dump(out, open(os.path.join(ROOT, "assets", "dial_tiles.json"), "w"), indent=1)
    print("wrote assets/dial_tiles.json")


if __name__ == "__main__":
    main(sys.argv[1])
