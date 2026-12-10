#!/usr/bin/env python3
"""Download the official Rolex reference imagery for the GMT-Master II
126710BLNR (M126710BLNR-0003, Oyster bracelet; -0002 is the Jubilee).

The images are used ONLY as modelling / material ground truth.  They are never
animated or composited into the film, and they are git-ignored so that Rolex's
copyrighted photographs are not redistributed with this project.

Run:  python3 src/download_references.py [--force]
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = Path(__file__).resolve().parents[1]
REF_DIR = ROOT / "references" / "rolex_126710blnr"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0 Safari/537.36")
CDN = "https://media.rolex.com/image/upload"
CAT = "v1/a677b2c664f6/catalogue/2026"

VIEWS = [
    ("01_front_oyster", "Full watch, upright, Oyster bracelet", "upright-c/m126710blnr-0003"),
    ("02_dial", "Dial", "raw-dial/m126710blnr-0003"),
    ("03_bezel", "Cerachrom bezel", "bezel/m126710blnr-0003"),
    ("04_front_oyster_bba", "Full watch, alternate lighting", "upright-bba/m126710blnr-0003"),
    ("05_luminescence", "Chromalight display", "luminescence/m126710blnr-0003"),
    ("06_front_jubilee", "Full watch, upright, Jubilee bracelet", "upright-c/m126710blnr-0002"),
    ("07_dial_shadow", "Dial with shadow", "raw-dial-with-shadow/m126710blnr-0003"),
]


def fetch(url: str, timeout: int = 120):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "image/png,image/*,*/*;q=0.8"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.headers.get("Content-Type", ""), r.read()
        except urllib.error.HTTPError as e:
            return e.code, "", b""
        except Exception as e:
            if attempt == 3:
                return 0, f"error: {e}", b""
            time.sleep(2 ** (attempt + 1))
    return 0, "", b""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    REF_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {"watch": "Rolex GMT-Master II, reference 126710BLNR",
                "retrieved_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "usage": "Modelling and material reference only. Not used as footage. Not redistributed (git-ignored).",
                "views": []}
    ok = 0
    for stem, role, path in VIEWS:
        dest = REF_DIR / f"{stem}.png"
        url = f"{CDN}/{CAT}/{path}"
        entry = {"id": stem, "role": role, "url": url}
        if not dest.exists() or a.force:
            st, ct, body = fetch(url)
            entry["status"], entry["content_type"] = st, ct
            if st == 200 and body[:8] == b"\x89PNG\r\n\x1a\n":
                dest.write_bytes(body)
            elif st == 200 and body:
                Image.open(io.BytesIO(body)).save(dest, "PNG")
        if dest.exists():
            with Image.open(dest) as im:
                entry.update(width=im.size[0], height=im.size[1], mode=im.mode, bytes=dest.stat().st_size,
                             sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
            ok += 1
        manifest["views"].append(entry)
        print(f"[{stem}] {entry.get('status', 'cached')} -> {entry.get('width')}x{entry.get('height')} {entry.get('mode')}")
    (REF_DIR / "sources.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(f"downloaded {ok}/{len(VIEWS)}")
    return 0 if ok == len(VIEWS) else 1


if __name__ == "__main__":
    sys.exit(main())
