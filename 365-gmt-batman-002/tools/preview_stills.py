"""Preview stills as the viewer will see them: rendered frame + scrim + text card.

    python3 tools/preview_stills.py --src <dir with still_####.png> --out previews [--frames 0,240]

Also writes a second copy of each still with Instagram's interface zones
marked (top 250 px, bottom 420 px, right-hand buttons), to check that nothing
that matters sits under them.  The zones are the commonly published safe
areas for a 1080 x 1920 Reel, not something measured here.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import text_cards  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", default=os.path.join(ROOT, "previews"))
    ap.add_argument("--frames", default="")
    ap.add_argument("--zones", action="store_true")
    a = ap.parse_args()
    prod = json.load(open(os.path.join(ROOT, "config", "production.json"), encoding="utf-8"))
    tl = json.load(open(os.path.join(ROOT, "config", "timeline.json"), encoding="utf-8"))
    files = sorted(glob.glob(os.path.join(a.src, "still_*.png")))
    want = {int(x) for x in a.frames.split(",") if x}
    os.makedirs(a.out, exist_ok=True)
    cards = None
    for f in files:
        n = int(os.path.basename(f)[6:10])
        if want and n not in want:
            continue
        im = Image.open(f).convert("RGB")
        if cards is None or cards.size != im.size:
            cards = text_cards.Cards(prod, tl, im.size)
        out = cards.apply(np.asarray(im).astype(np.float32) / 255.0, n)
        res = Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))
        p = os.path.join(a.out, f"preview_{n:04d}.jpg")
        res.save(p, quality=93)
        print(p)
        if a.zones:
            W, H = res.size
            k = H / 1920.0
            z = res.convert("RGBA")
            ov = Image.new("RGBA", z.size, (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)
            d.rectangle([0, 0, W, int(250 * k)], fill=(255, 60, 60, 70))
            d.rectangle([0, H - int(420 * k), W, H], fill=(255, 60, 60, 70))
            d.rectangle([W - int(150 * k), H - int(1000 * k), W, H - int(420 * k)], fill=(255, 160, 60, 70))
            z.alpha_composite(ov)
            z.convert("RGB").save(os.path.join(a.out, f"zones_{n:04d}.jpg"), quality=88)
    print(json.dumps(cards.layout, ensure_ascii=False, indent=1) if cards else "no frames")


if __name__ == "__main__":
    main()
