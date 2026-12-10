"""White version of the supplied logo, for use on the black closing shot.

    python3 src/logo_prepare.py

The supplied file (assets/brand/365_Luxury_Logo.png) is green artwork on a
transparent canvas.  The brief calls for the white logo; the official white
files were not supplied, so this makes one by the only change that leaves the
artwork intact: every pixel keeps its alpha value, and its colour becomes
white.  No pixel is moved, resampled, cropped, redrawn or re-typeset.

If the official white SVG or PNG is later placed in assets/brand/, the
compositor uses it instead and this derived file is ignored.
"""
from __future__ import annotations

import hashlib
import json
import os

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets", "brand", "365_Luxury_Logo.png")
OUT = os.path.join(ROOT, "assets", "brand", "derived", "365_Luxury_Logo_white_from_supplied_png.png")


def main():
    src = Image.open(SRC)
    if src.mode != "RGBA":
        raise SystemExit(f"expected a transparent RGBA logo, got {src.mode}")
    a = np.asarray(src)
    alpha = a[..., 3]
    ink = a[alpha == 255][:, :3]
    out = np.empty_like(a)
    out[..., :3] = 255
    out[..., 3] = alpha
    Image.fromarray(out, "RGBA").save(OUT, optimize=True)
    back = np.asarray(Image.open(OUT))
    assert back.shape == a.shape and np.array_equal(back[..., 3], alpha), "alpha channel changed"
    ys, xs = np.nonzero(alpha > 8)
    info = {
        "source": os.path.relpath(SRC, ROOT),
        "source_sha256": hashlib.sha256(open(SRC, "rb").read()).hexdigest(),
        "source_size_px": list(src.size),
        "source_ink_rgb": [int(v) for v in ink.mean(axis=0).round()] if len(ink) else None,
        "source_ink_is_one_flat_colour": bool(len(ink) and (ink.min(axis=0) == ink.max(axis=0)).all()),
        "output": os.path.relpath(OUT, ROOT),
        "output_rgb": [255, 255, 255],
        "alpha_channel_identical": True,
        "artwork_bbox_px": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
        "change": "colour only (green -> white); geometry, proportions, spacing and canvas untouched",
        "status": "DERIVED from the supplied green PNG. Not the official white file.",
    }
    json.dump(info, open(os.path.splitext(OUT)[0] + ".json", "w"), indent=2)
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
