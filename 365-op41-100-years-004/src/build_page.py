"""Builds build/film.html: the whole film as one self-contained page.

    python3 src/build_page.py

The page is 1080 x 1920 and has a single entry point, window.seek(t), that puts every element where it
belongs at time t (seconds).  src/render.js steps through the frames with a headless browser and FFmpeg
encodes them.

Inputs
    config/film.json          script, labels, colours of the words
    config/word_times.json    optional: measured word times of a recorded voice
    assets/fonts, assets/brand
"""
from __future__ import annotations

import base64
import io
import json
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import watch_svg as W  # noqa: E402

GREEN = "#325046"
INK = "#151914"
BLUE = "#27488A"
BOX_FILL = "#F7F2EB"


# --------------------------------------------------------------------------- assets
def b64(path: str) -> str:
    return base64.b64encode(open(path, "rb").read()).decode()


def paper_jpeg() -> bytes:
    """The sheet the film is drawn on: warm paper, a faint 46 px grid, a vignette and grain."""
    w, h = 1080, 1920
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2)) / math.sqrt(2)
    u = np.clip((r - 0.28) / 0.72, 0, 1) ** 1.6
    c0 = np.array([236, 231, 222], np.float32)
    c1 = np.array([222, 213, 198], np.float32)
    img = c0 + (c1 - c0) * u[..., None]
    grid = np.zeros((h, w), np.float32)
    grid[:, 16::46] = 1.0
    grid[20::46, :] = 1.0
    fade = np.clip((yy - 430) / 260, 0, 1) * np.clip((1890 - yy) / 200, 0, 1)
    img -= (grid * fade * 5.5)[..., None]
    rng = np.random.default_rng(365)
    grain = rng.normal(0, 1, (h, w)).astype(np.float32)
    g = Image.fromarray(np.clip(grain * 40 + 128, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
    img += ((np.asarray(g, np.float32) - 128) / 40 * 2.3)[..., None]
    blot = rng.normal(0, 1, (h // 60, w // 60)).astype(np.float32)
    b = Image.fromarray(np.clip(blot * 40 + 128, 0, 255).astype(np.uint8)).resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(30))
    img += ((np.asarray(b, np.float32) - 128) / 40 * 2.0)[..., None]
    out = io.BytesIO()
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(out, "JPEG", quality=94, subsampling=0)
    return out.getvalue()


def logo_png() -> tuple[bytes, float]:
    """The supplied logo, cropped to its ink and resampled; nothing else is done to it."""
    im = Image.open(os.path.join(ROOT, "assets", "brand", "365_Luxury_Logo.png")).convert("RGBA")
    box = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    im = im.crop(box)
    hgt = 1100
    im = im.resize((round(im.width * hgt / im.height), hgt), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, "PNG", optimize=True)
    return out.getvalue(), im.width / im.height


# --------------------------------------------------------------------------- timing
AR_LETTER = re.compile(r"[ء-ي٠-٩A-Za-z0-9]")


def speak_time(word: str, spoken: dict) -> float:
    """How long a word takes to say, until a recorded voice replaces this estimate."""
    said = spoken.get(word, word)
    n = len(AR_LETTER.findall(said))
    return 0.17 + 0.048 * n + (0.45 if said.endswith("...") else 0.0)


def parse_phrase(src: str) -> list[list[dict]]:
    """'word word|b@cue / word'  ->  lines of {text, colour, cue}."""
    lines = []
    for part in src.split("/"):
        words = []
        for tok in part.split():
            cue = None
            if "@" in tok:
                tok, cue = tok.split("@", 1)
            col = None
            if "|" in tok:
                tok, col = tok.split("|", 1)
            words.append({"text": tok, "col": col, "cue": cue})
        lines.append(words)
    return lines


def schedule(cfg: dict, measured: dict | None) -> dict:
    """Every word gets a start and an end, estimated or measured; phrases and scenes follow the words.

    A phrase is on screen from its first word until the first word of the next phrase; a scene starts
    with its first word.
    """
    scenes, flat = [], []
    t = cfg["start"]
    for sc in cfg["scenes"]:
        phrases = []
        for src in sc["phrases"]:
            lines = parse_phrase(src)
            for line in lines:
                for w in line:
                    if measured:
                        m = measured["words"][len(flat)]
                        w["t"], w["end"] = round(m["t"], 3), round(m["end"], 3)
                    else:
                        w["t"] = round(t, 3)
                        t += speak_time(w["text"], cfg.get("spoken", {}))
                        w["end"] = round(t, 3)
                        if w["text"][-1] in "،:":
                            t += cfg["pause_comma"]
                    flat.append(w)
            t += cfg["pause_phrase"]
            phrases.append({"lines": lines, "big": bool(sc.get("big"))})
        t += cfg["pause_scene"] - cfg["pause_phrase"]
        scenes.append({"id": sc["id"], "label": sc["label"], "phrases": phrases})
    if measured and len(measured["words"]) != len(flat):
        raise SystemExit(f"word_times.json has {len(measured['words'])} words, the script has {len(flat)}")

    end0 = round(flat[-1]["end"] + cfg["pause_scene"] + cfg["hold_last"], 3)
    allp = [ph for sc in scenes for ph in sc["phrases"]]
    for ph in allp:
        ph["t0"] = ph["lines"][0][0]["t"]
    for a, b in zip(allp, allp[1:]):
        a["t1"] = b["t0"]
    allp[-1]["t1"] = end0
    cues: dict[str, float] = {}
    for sc in scenes:
        sc["t0"] = sc["phrases"][0]["t0"]
        cues[sc["id"]] = sc["t0"]
    for a, b in zip(scenes, scenes[1:]):
        a["t1"] = b["t0"]
    scenes[-1]["t1"] = end0
    for w in flat:
        if w["cue"]:
            cues[w["cue"]] = w["t"]
    dur = math.ceil((end0 + cfg["end_card"]) * cfg["fps"]) / cfg["fps"]
    return {"fps": cfg["fps"], "duration": dur, "end0": end0, "scenes": scenes, "cues": cues, "handle": cfg["handle"], "cta": cfg.get("cta", ""),
            "words": len(flat), "timing": "measured" if measured else "estimated",
            "voice": (measured or {}).get("voice")}


# --------------------------------------------------------------------------- drawing helpers (screen space, px)
def f(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def label_box(bid: str, cx: float, cy: float, w: float, h: float, title: str, value: str, col: str = INK, arabic: bool = False) -> str:
    vy = 38 if arabic else 30
    vcls = 'class="bv" style="font-family:Rubik;font-size:60px;letter-spacing:0"' if arabic else 'class="bv"'
    return (f'<g id="{bid}" class="pop" data-cx="{f(cx)}" data-cy="{f(cy)}" opacity="0">'
            f'<rect x="{f(-w / 2 + 3)}" y="{f(-h / 2 + 4)}" width="{f(w)}" height="{f(h)}" rx="7" fill="#5C4E38" opacity="0.13"/>'
            f'<rect x="{f(-w / 2)}" y="{f(-h / 2)}" width="{f(w)}" height="{f(h)}" rx="7" fill="{BOX_FILL}" stroke="{col}" stroke-width="2"/>'
            f'<text class="bt" id="{bid}-t" x="0" y="{-11 if not arabic else -34}" fill="{col}">{title}</text>'
            f'<text {vcls} id="{bid}-v" x="0" y="{vy if not arabic else 38}" fill="{col}">{value}</text></g>')


def one_line_box(bid: str, cx: float, cy: float, w: float, h: float, text: str, col: str = INK) -> str:
    return (f'<g id="{bid}" class="pop" data-cx="{f(cx)}" data-cy="{f(cy)}" opacity="0">'
            f'<rect x="{f(-w / 2 + 3)}" y="{f(-h / 2 + 4)}" width="{f(w)}" height="{f(h)}" rx="7" fill="#5C4E38" opacity="0.13"/>'
            f'<rect x="{f(-w / 2)}" y="{f(-h / 2)}" width="{f(w)}" height="{f(h)}" rx="7" fill="{BOX_FILL}" stroke="{col}" stroke-width="2"/>'
            f'<text class="bo" id="{bid}-v" x="0" y="9" fill="{col}">{text}</text></g>')


def leader(lid: str, col: str) -> str:
    return (f'<g id="{lid}" opacity="0"><path id="{lid}-h" d="" fill="none" stroke="#F6F2E8" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round" opacity="0.85"/>'
            f'<path id="{lid}-p" d="" fill="none" stroke="{col}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle id="{lid}-d" r="6.5" fill="{col}" stroke="#F6F2E8" stroke-width="2"/></g>')


def scene_boxes(cfg: dict) -> str:
    """One label box per scene that has one, at the foot of the picture (ids bx-<scene>)."""
    out = []
    for sc in cfg["scenes"]:
        if "box" not in sc:
            continue
        title, value = sc["box"]
        ar = bool(sc.get("box_arabic"))
        w = max(len(value) * (24 if not ar else 0) + 70, len(title) * 15 + 70, 420 if ar else 0)
        out.append(label_box("bx-" + sc["id"], 540, 1500, w, 104 if not ar else 150, title, value, BLUE, arabic=ar))
    return "\n".join(out)


def art_layers(cfg: dict) -> tuple[str, str]:
    """(in the watch's own units, in front of the watch).

    In front: the loupe (a second copy of the watch, enlarged, inside a lens), the water (two waves, light
    on the bottom, bubbles), the year counter, the scene boxes and the closing tag.
    """
    bubbles = "".join(f'<circle id="bb{i}" r="1" fill="#FFFFFF" fill-opacity="0.16" stroke="#FFFFFF" stroke-width="2" stroke-opacity="0.75" opacity="0"/>' for i in range(70))
    digits = []
    for k, (a, b) in enumerate([("1", "2"), ("9", "0"), ("2", "2"), ("6", "6")]):
        x = -138 + k * 92
        digits.append(f'<g clip-path="url(#yr-clip{k})"><g id="yr-c{k}"><text class="yr" x="{x}" y="0">{a}</text><text class="yr" x="{x}" y="176">{b}</text></g></g>')
    clips = "".join(f'<clipPath id="yr-clip{k}"><rect x="{-138 + k * 92 - 50}" y="-128" width="100" height="160"/></clipPath>' for k in range(4))
    front = f"""
<g id="loupe" opacity="0">
  <clipPath id="loupe-clip"><circle id="loupe-cc" r="150"/></clipPath>
  <line id="loupe-handle" x1="0" y1="0" x2="0" y2="0" stroke="{INK}" stroke-width="30" stroke-linecap="round"/>
  <circle id="loupe-back" r="150" fill="#EBE6DC"/>
  <g clip-path="url(#loupe-clip)"><use id="loupe-use" href="#w"/></g>
  <circle id="loupe-ring" r="150" fill="none" stroke="{INK}" stroke-width="13"/>
  <circle id="loupe-ring2" r="140" fill="none" stroke="#FFFFFF" stroke-width="3" opacity="0.7"/>
  <path id="loupe-glint" d="" fill="none" stroke="#FFFFFF" stroke-width="7" stroke-linecap="round" opacity="0.55"/>
</g>
<g id="water" opacity="0">
  <path id="wv-back" d="" fill="#2C6A88" opacity="0.26"/>
  <path id="wv-front" d="" fill="url(#water-body)"/>
  <clipPath id="wv-clip"><path id="wv-clip-p" d=""/></clipPath>
  <g clip-path="url(#wv-clip)">
    <rect id="caustic-a" x="0" y="0" width="1080" height="1920" filter="url(#caustic1)" opacity="0.5"/>
    <rect id="caustic-b" x="0" y="0" width="1080" height="1920" filter="url(#caustic2)" opacity="0.3"/>
    <g id="rays">{"".join(f'<path id="ray{i}" d="" fill="#FFFFFF" opacity="0"/>' for i in range(5))}</g>
    {bubbles}
  </g>
  <path id="wv-line" d="" fill="none" stroke="#FFFFFF" stroke-width="5" stroke-linejoin="round" opacity="0.8"/>
  <path id="wv-line2" d="" fill="none" stroke="#FFFFFF" stroke-width="2" stroke-linejoin="round" opacity="0.35"/>
  <g id="splash">{"".join(f'<circle id="sp{i}" r="1" fill="#FFFFFF" stroke="#2C6A88" stroke-width="2" opacity="0"/>' for i in range(18))}</g>
</g>
<g id="yr" opacity="0" transform="translate(540,820)">{clips}{"".join(digits)}
  <text class="yr2" id="yr-sub" x="0" y="74" opacity="0">THE OYSTER · 100 YEARS</text></g>
""" + scene_boxes(cfg) + f"""
<g id="tag" opacity="0">
  <line x1="0" y1="-150" x2="0" y2="8" stroke="{INK}" stroke-width="2"/>
  <path d="M-128,2 L-152,26 L-152,128 L152,128 L152,26 L128,2 Z" fill="#5C4E38" opacity="0.14" transform="translate(4,5)"/>
  <path d="M-128,2 L-152,26 L-152,128 L152,128 L152,26 L128,2 Z" fill="{BOX_FILL}" stroke="{INK}" stroke-width="2.4" stroke-linejoin="round"/>
  <circle cx="0" cy="22" r="6" fill="#EBE6DC" stroke="{INK}" stroke-width="2"/>
  <text class="tg" x="0" y="72" fill="{INK}">OYSTER PERPETUAL 41</text><text class="tg2" x="0" y="106" fill="{GREEN}">IN STOCK NOW</text></g>
"""
    return "", front


WATER_DEFS = """
<linearGradient id="water-body" gradientUnits="userSpaceOnUse" x1="0" y1="600" x2="0" y2="1920">
  <stop offset="0" stop-color="#6FB4CE" stop-opacity="0.30"/><stop offset="0.45" stop-color="#2D6E8E" stop-opacity="0.40"/>
  <stop offset="1" stop-color="#123E58" stop-opacity="0.66"/></linearGradient>
<filter id="caustic1" x="0" y="0" width="1080" height="1920" filterUnits="userSpaceOnUse">
  <feTurbulence type="turbulence" baseFrequency="0.0085 0.012" numOctaves="2" seed="11" result="n"/>
  <feOffset id="caustic1-off" in="n" dx="0" dy="0" result="m"/>
  <feColorMatrix in="m" type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  -9 0 0 0 1.9"/>
</filter>
<filter id="caustic2" x="0" y="0" width="1080" height="1920" filterUnits="userSpaceOnUse">
  <feTurbulence type="turbulence" baseFrequency="0.014 0.009" numOctaves="1" seed="37" result="n"/>
  <feOffset id="caustic2-off" in="n" dx="0" dy="0" result="m"/>
  <feColorMatrix in="m" type="matrix" values="0 0 0 0 0.85  0 0 0 0 0.95  0 0 0 0 1  -11 0 0 0 2.1"/>
</filter>
<filter id="refract" x="-10%" y="-10%" width="120%" height="120%">
  <feTurbulence type="fractalNoise" baseFrequency="0.16 0.22" numOctaves="2" seed="5" result="n"/>
  <feOffset id="refract-off" in="n" dx="0" dy="0" result="m"/>
  <feDisplacementMap id="refract-map" in="SourceGraphic" in2="m" scale="0" xChannelSelector="R" yChannelSelector="G"/>
</filter>
"""


# --------------------------------------------------------------------------- page
def caption_html(film: dict) -> str:
    out = []
    k = 0
    for sc in film["scenes"]:
        for ph in sc["phrases"]:
            ph["id"] = f"ph{k}"
            lines = []
            for line in ph["lines"]:
                spans = []
                for w in line:
                    w["id"] = f"ph{k}w{len(spans)}l{len(lines)}"
                    spans.append(f'<span class="w" id="{w["id"]}">{w["text"]}</span>')
                lines.append('<div class="ln">' + " ".join(spans) + "</div>")
            cls = "ph big" if ph["big"] else "ph"
            out.append(f'<div class="{cls}" id="ph{k}">' + "".join(lines) + "</div>")
            k += 1
    return "\n".join(out)


def build() -> str:
    cfg = json.load(open(os.path.join(ROOT, "config", "film.json"), encoding="utf-8"))
    mpath = os.path.join(ROOT, "config", "word_times.json")
    measured = json.load(open(mpath, encoding="utf-8")) if os.path.exists(mpath) else None
    film = schedule(cfg, measured)
    on_watch, front = art_layers(cfg)
    captions = caption_html(film)
    logo, logo_ar = logo_png()
    fonts = os.path.join(ROOT, "assets", "fonts")
    js = open(os.path.join(HERE, "film.js"), encoding="utf-8").read()
    film["unit"] = {"dial_r": W.R}

    logo_h = 120.0
    end_h = 530.0
    html = f"""<!DOCTYPE html>
<html lang="ar"><head><meta charset="utf-8"><title>365 Luxury · Oyster Perpetual 41, 100 years</title>
<style>
@font-face {{ font-family: "Rubik"; font-weight: 700; src: url(data:font/woff2;base64,{b64(os.path.join(fonts, "Rubik-Bold-arabic.woff2"))}) format("woff2"); unicode-range: U+0600-06FF, U+0750-077F, U+FB50-FDFF, U+FE70-FEFC, U+200C-200E; }}
@font-face {{ font-family: "Rubik"; font-weight: 700; src: url(data:font/woff2;base64,{b64(os.path.join(fonts, "Rubik-Bold-latin.woff2"))}) format("woff2"); unicode-range: U+0000-00FF; }}
@font-face {{ font-family: "JetBrains Mono"; font-weight: 500; src: url(data:font/woff2;base64,{b64(os.path.join(fonts, "JetBrainsMono-Medium.woff2"))}) format("woff2"); }}
@font-face {{ font-family: "JetBrains Mono"; font-weight: 700; src: url(data:font/woff2;base64,{b64(os.path.join(fonts, "JetBrainsMono-Bold.woff2"))}) format("woff2"); }}
@font-face {{ font-family: "JetBrains Mono"; font-weight: 800; src: url(data:font/woff2;base64,{b64(os.path.join(fonts, "JetBrainsMono-ExtraBold.woff2"))}) format("woff2"); }}
html, body {{ margin: 0; background: #111; }}
#stage {{ position: relative; width: 1080px; height: 1920px; overflow: hidden; background: #EBE6DC; }}
#stage > * {{ position: absolute; }}
#paper, #end-paper {{ left: 0; top: 0; width: 1080px; height: 1920px; }}
#art {{ left: 0; top: 0; }}
#logo {{ left: {f(1020 - logo_h * logo_ar)}px; top: 150px; height: {f(logo_h)}px; }}
#label {{ left: 0; top: 280px; width: 1080px; text-align: center; font: 700 30px/44px "JetBrains Mono"; letter-spacing: 3.6px; text-indent: 3.6px; color: {GREEN}; white-space: pre; }}
#caption {{ left: 40px; top: 322px; width: 1000px; height: 240px; }}
.ph {{ position: absolute; left: 0; top: 0; width: 1000px; direction: rtl; text-align: center; font: 700 89px/115px "Rubik"; color: {INK}; opacity: 0; white-space: nowrap; }}
.ph.big {{ font: 700 212px/236px "Rubik"; }}
.w {{ display: inline-block; opacity: 0; will-change: filter, opacity; }}
#handle {{ right: 68px; top: 565px; font: 700 18px/24px "JetBrains Mono"; letter-spacing: 0.6px; color: #9D988C; }}
#end {{ left: 0; top: 0; width: 1080px; height: 1920px; opacity: 0; }}
#end > * {{ position: absolute; }}
#end-logo {{ left: {f(540 - end_h * logo_ar / 2)}px; top: 635px; height: {f(end_h)}px; }}
#end-rule {{ left: 410px; top: 1224px; width: 260px; height: 2px; background: #B9A988; transform-origin: 50% 50%; }}
#end-cta {{ left: 0; top: 1330px; width: 1080px; text-align: center; direction: rtl; font: 700 54px/1.4 Rubik; color: {INK}; }}
#end-handle {{ left: 0; top: 1256px; width: 1080px; text-align: center; font: 700 25px/36px "JetBrains Mono"; letter-spacing: 4.6px; text-indent: 4.6px; color: {GREEN}; }}
svg text {{ font-family: "JetBrains Mono"; text-anchor: middle; }}
.bt {{ font-weight: 500; font-size: 23px; letter-spacing: 2px; }}
.bv {{ font-weight: 700; font-size: 35px; letter-spacing: 2px; }}
.bo {{ font-weight: 700; font-size: 27px; letter-spacing: 3px; }}
.tg {{ font-weight: 800; font-size: 22px; letter-spacing: 1.6px; }}
.tg2 {{ font-weight: 700; font-size: 19px; letter-spacing: 1.6px; }}
.yr {{ font-weight: 800; font-size: 168px; fill: #FFFFFF; stroke: #123E58; stroke-width: 10px; paint-order: stroke; stroke-linejoin: round; }}
.yr2 {{ font-weight: 700; font-size: 24px; letter-spacing: 3px; fill: #FFFFFF; stroke: #123E58; stroke-width: 6px; paint-order: stroke; }}
</style></head>
<body><div id="stage">
<img id="paper" src="data:image/jpeg;base64,{base64.b64encode(paper_jpeg()).decode()}">
<svg id="art" xmlns="http://www.w3.org/2000/svg" width="1080" height="1920" viewBox="0 0 1080 1920">
<defs>{W.defs()}{WATER_DEFS}
<linearGradient id="top-fade" gradientUnits="userSpaceOnUse" x1="0" y1="556" x2="0" y2="606"><stop offset="0" stop-color="#000"/><stop offset="1" stop-color="#fff"/></linearGradient>
<mask id="top-mask" maskUnits="userSpaceOnUse" x="0" y="0" width="1080" height="1920"><rect width="1080" height="1920" fill="url(#top-fade)"/></mask>
</defs>
<g mask="url(#top-mask)"><g id="watch">{W.watch()}{on_watch}</g></g>
{front}
</svg>
<img id="logo" src="data:image/png;base64,{base64.b64encode(logo).decode()}">
<div id="label"></div>
<div id="caption">{captions}</div>
<div id="handle">{film["handle"]}</div>
<div id="end"><img id="end-paper"><img id="end-logo"><div id="end-rule"></div><div id="end-handle">{film["handle"]}</div><div id="end-cta">{film.get("cta", "")}</div></div>
</div>
<script>window.FILM = {json.dumps(film, ensure_ascii=False)};</script>
<script>{js}</script>
</body></html>"""
    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    out = os.path.join(ROOT, "build", "film.html")
    open(out, "w", encoding="utf-8").write(html)
    json.dump(film, open(os.path.join(ROOT, "build", "timeline.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"wrote build/film.html  {os.path.getsize(out) / 1e6:.2f} MB   {film['duration']:.2f} s   {film['words']} words   timing: {film['timing']}")
    for sc in film["scenes"]:
        print(f"  {sc['id']}  {sc['t0']:6.2f} -> {sc['t1']:6.2f}   {sc['label']}")
    return out


if __name__ == "__main__":
    build()
