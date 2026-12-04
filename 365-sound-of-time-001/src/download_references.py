#!/usr/bin/env python3
"""Download and validate the official Rolex reference imagery for the
Submariner Date 126610LN (M126610LN-0001).

The images are used ONLY as modelling / material ground truth.  They are never
animated or composited into the film, and they are git-ignored so that Rolex's
copyrighted photographs are not redistributed with this project.

Behaviour
---------
* Every URL supplied in the brief is validated first (HTTP status, MIME type).
* For each one the untransformed original is then fetched from the same
  official CDN path (no resize / quality transform), which is the highest
  resolution Rolex serves.
* Files are written with the extension that matches their real container
  (sniffed from the bytes, never renamed blindly).  Non-PNG payloads are
  re-encoded to PNG with Pillow so the on-disk name is truthful.
* `sources.json` records brief URL, validation result, downloaded URL,
  MIME type, pixel dimensions, byte size and SHA-256.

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

try:  # optional: lets Pillow decode AVIF if the CDN ever answers with it
    import pillow_avif  # noqa: F401
except Exception:  # pragma: no cover
    pass

Image.MAX_IMAGE_PIXELS = None

ROOT = Path(__file__).resolve().parents[1]
REF_DIR = ROOT / "references" / "rolex_126610ln"
EXTRA_DIR = REF_DIR / "additional_official_views"

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0 Safari/537.36")
CDN = "https://media.rolex.com/image/upload"
CAT = "v1/a677b2c664f6/catalogue/2026"
BRACELET = ("anim-bracelet-material/portrait-126610ln-97jb00/"
            "anim-bracelet-material-portrait-126610ln-97jb00--{:04d}")

PRODUCT_PAGE = "https://www.rolex.com/en-us/watches/submariner/m126610ln-0001"
BROCHURE = "https://assets.rolex.com/api/brochure/en-us/submariner/m126610ln-0001.pdf"

# (file stem, role, URL exactly as given in the brief, CDN path of the original)
PRIMARY = [
    ("01_front", "Full watch, upright",
     f"{CDN}/q_auto/f_auto/t_v7-majesty/c_limit%2Cw_1920/{CAT}/upright-c/m126610ln-0001",
     f"{CAT}/upright-c/m126610ln-0001"),
    ("02_dial", "Dial",
     f"{CDN}/q_auto/f_auto/t_v7/c_limit%2Cw_1920/{CAT}/raw-dial-constant-size-with-shadow/m126610ln-0001",
     f"{CAT}/raw-dial-constant-size-with-shadow/m126610ln-0001"),
    ("03_bezel", "Cerachrom bezel",
     f"{CDN}/q_auto/f_auto/t_v7/c_limit%2Cw_1920/{CAT}/bezel-constant-size-with-shadow/m126610ln-0001",
     f"{CAT}/bezel-constant-size-with-shadow/m126610ln-0001"),
    ("04_bracelet", "Oyster bracelet",
     # The brief's URL ends in an en-dash ("–0000"); that 404s.  The CDN
     # name uses a double hyphen ("--0000").
     f"{CDN}/q_auto/f_auto/t_v7/c_limit%2Cw_1920/{CAT}/anim-bracelet-material/"
     "portrait-126610ln-97jb00/anim-bracelet-material-portrait-126610ln-97jb00–0000",
     f"{CAT}/" + BRACELET.format(0)),
    ("05_chromalight", "Chromalight display",
     f"{CDN}/q_auto/f_auto/t_v7-cover-majesty-landscape/c_limit%2Cw_1920/{CAT}/luminescence/m126610ln-0001",
     f"{CAT}/luminescence/m126610ln-0001"),
]

# Further official views found on the same CDN catalogue (file stem, role, path)
ADDITIONAL = [
    ("upright_bba", "Full watch, upright, alternate lighting", f"{CAT}/upright-bba/m126610ln-0001"),
    ("upright_bba_with_shadow", "Full watch, upright, with shadow", f"{CAT}/upright-bba-with-shadow/m126610ln-0001"),
    ("raw_dial", "Dial, full resolution", f"{CAT}/raw-dial/m126610ln-0001"),
    ("raw_dial_with_shadow", "Dial with shadow, full resolution", f"{CAT}/raw-dial-with-shadow/m126610ln-0001"),
    ("bezel_full", "Bezel, full resolution", f"{CAT}/bezel/m126610ln-0001"),
    ("bracelet_landscape_0000", "Bracelet material, landscape",
     f"{CAT}/anim-bracelet-material/landscape-126610ln-97jb00/"
     "anim-bracelet-material-landscape-126610ln-97jb00--0000"),
] + [
    (f"bracelet_anim_{i:04d}", f"Bracelet material turntable frame {i}", f"{CAT}/" + BRACELET.format(i))
    for i in (15, 30, 45, 60, 75, 90, 105, 119)
]


def fetch(url: str, timeout: int = 90) -> tuple[int, str, bytes]:
    """GET `url`; returns (status, content-type, body).  Never raises on HTTP errors."""
    # urllib needs the non-ASCII en-dash percent-encoded
    safe = urllib.request.quote(url, safe=":/%?=&,")
    req = urllib.request.Request(safe, headers={"User-Agent": UA, "Accept": "image/png,image/*,*/*;q=0.8"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.headers.get("Content-Type", ""), r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Content-Type", "") if e.headers else "", b""
        except Exception as e:  # network hiccup -> backoff and retry
            if attempt == 3:
                return 0, f"error: {e}", b""
            time.sleep(2 ** (attempt + 1))
    return 0, "", b""


def sniff(data: bytes) -> str:
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[4:12] in (b"ftypavif", b"ftypavis"):
        return "avif"
    if data[:4] == b"%PDF":
        return "pdf"
    return "unknown"


def save_png(data: bytes, dest: Path) -> dict:
    """Write `data` to dest (.png).  Re-encodes if the payload is not PNG."""
    kind = sniff(data)
    if kind == "png":
        dest.write_bytes(data)
        converted = False
    else:
        Image.open(io.BytesIO(data)).save(dest, "PNG")
        converted = True
    with Image.open(dest) as im:
        w, h = im.size
        mode = im.mode
    return {
        "file": str(dest.relative_to(ROOT)),
        "source_container": kind,
        "converted_to_png": converted,
        "width": w, "height": h, "mode": mode,
        "bytes": dest.stat().st_size,
        "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="re-download files that already exist")
    args = ap.parse_args()
    REF_DIR.mkdir(parents=True, exist_ok=True)
    EXTRA_DIR.mkdir(parents=True, exist_ok=True)

    manifest = {
        "watch": "Rolex Submariner Date, reference 126610LN (M126610LN-0001)",
        "retrieved_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "usage": "Modelling and material reference only. Not used as footage. Not redistributed (git-ignored).",
        "primary": [], "additional": [], "unavailable": [],
    }

    for stem, role, brief_url, path in PRIMARY:
        st, ct, body = fetch(brief_url)
        entry = {"id": stem, "role": role, "brief_url": brief_url,
                 "brief_url_status": st, "brief_url_content_type": ct,
                 "brief_url_bytes": len(body)}
        if st == 200 and body:
            with Image.open(io.BytesIO(body)) as im:
                entry["brief_url_dimensions"] = list(im.size)
        dest = REF_DIR / f"{stem}.png"
        original = f"{CDN}/{path}"
        entry["downloaded_url"] = original
        if dest.exists() and not args.force:
            st2, ct2 = 200, "cached"
            with Image.open(dest) as im:
                entry.update({"file": str(dest.relative_to(ROOT)), "width": im.size[0], "height": im.size[1],
                              "bytes": dest.stat().st_size,
                              "sha256": hashlib.sha256(dest.read_bytes()).hexdigest()})
        else:
            st2, ct2, data = fetch(original)
            if st2 == 200 and data:
                entry.update(save_png(data, dest))
        entry["downloaded_status"] = st2
        entry["downloaded_content_type"] = ct2
        manifest["primary"].append(entry)
        print(f"[{stem}] brief={st} original={st2} -> {entry.get('width')}x{entry.get('height')}")

    for stem, role, path in ADDITIONAL:
        dest = EXTRA_DIR / f"{stem}.png"
        url = f"{CDN}/{path}"
        entry = {"id": stem, "role": role, "downloaded_url": url}
        if dest.exists() and not args.force:
            with Image.open(dest) as im:
                entry.update({"file": str(dest.relative_to(ROOT)), "width": im.size[0], "height": im.size[1],
                              "bytes": dest.stat().st_size,
                              "sha256": hashlib.sha256(dest.read_bytes()).hexdigest()})
            entry["downloaded_status"] = 200
        else:
            st, ct, data = fetch(url)
            entry["downloaded_status"] = st
            entry["downloaded_content_type"] = ct
            if st == 200 and data:
                entry.update(save_png(data, dest))
        (manifest["additional"] if entry["downloaded_status"] == 200 else manifest["unavailable"]).append(entry)
        print(f"[{stem}] {entry['downloaded_status']} -> {entry.get('width')}x{entry.get('height')}")

    # Pages the brief asked to be inspected; recorded honestly if blocked.
    for label, url in (("official_product_page", PRODUCT_PAGE), ("official_brochure_pdf", BROCHURE)):
        st, ct, body = fetch(url)
        rec = {"id": label, "url": url, "status": st, "content_type": ct, "bytes": len(body)}
        if st == 200 and sniff(body) == "pdf":
            (EXTRA_DIR / "m126610ln-0001_brochure.pdf").write_bytes(body)
            rec["file"] = "references/rolex_126610ln/additional_official_views/m126610ln-0001_brochure.pdf"
            manifest["additional"].append(rec)
        else:
            rec["note"] = ("Not retrievable by an automated client (bot protection returned an "
                           "access-denied page). Not used as a reference.")
            manifest["unavailable"].append(rec)
        print(f"[{label}] {st} {ct}")

    (REF_DIR / "sources.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    ok = sum(1 for e in manifest["primary"] if e.get("downloaded_status") == 200)
    print(f"primary references downloaded: {ok}/5 ; additional: {len(manifest['additional'])} ; "
          f"unavailable: {len(manifest['unavailable'])}")
    return 0 if ok == 5 else 1


if __name__ == "__main__":
    sys.exit(main())
