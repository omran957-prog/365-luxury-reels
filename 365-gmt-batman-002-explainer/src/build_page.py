"""Builds build/film.html: the whole film as one self-contained page.

    python3 src/build_page.py

The page is 1080 x 1920 and has a single entry point, window.seek(t), that
puts every element where it belongs at time t (seconds).  src/render.js
steps through the frames with a headless browser and FFmpeg encodes them.

Inputs
    config/film.json          script, labels, colours of the words
    config/word_times.json    optional: measured word times of a recorded voice
    assets/gmt_shapes.json    the watch (tools/export_shapes.py)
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
    fade = np.clip((yy - 430) / 260, 0, 1) * np.clip((1890 - yy) / 200, 0, 1)      # the grid lives under the drawing
    img -= (grid * fade * 5.5)[..., None]
    rng = np.random.default_rng(365)
    grain = rng.normal(0, 1, (h, w)).astype(np.float32)
    g = Image.fromarray(np.clip(grain * 40 + 128, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
    img += ((np.asarray(g, np.float32) - 128) / 40 * 2.3)[..., None]
    blot = rng.normal(0, 1, (h // 60, w // 60)).astype(np.float32)                 # slow unevenness, like real stock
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


def speak_time(word: str) -> float:
    """How long a word takes to say, until a recorded voice replaces this estimate."""
    n = len(AR_LETTER.findall(word))
    if re.fullmatch(r"[0-9٠-٩]+[،.؟:]?", word):
        n = 14                                       # a year is said as a whole phrase
    return 0.17 + 0.048 * n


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
    with its first word.  That holds for an estimate and for a recorded voice alike, so the pauses of a
    real speaker are simply part of the phrase before them.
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
                        t += speak_time(w["text"])
                        w["end"] = round(t, 3)
                        if w["text"][-1] in "،:":
                            t += cfg["pause_comma"]
                    flat.append(w)
            t += cfg["pause_phrase"]
            phrases.append({"lines": lines})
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


def label_box(bid: str, cx: float, cy: float, w: float, h: float, title: str, value: str, col: str = INK) -> str:
    """A caption box as in the reference design: small title, larger value."""
    return (f'<g id="{bid}" class="pop" data-cx="{f(cx)}" data-cy="{f(cy)}" opacity="0">'
            f'<rect x="{f(-w / 2 + 3)}" y="{f(-h / 2 + 4)}" width="{f(w)}" height="{f(h)}" rx="7" fill="#5C4E38" opacity="0.13"/>'
            f'<rect x="{f(-w / 2)}" y="{f(-h / 2)}" width="{f(w)}" height="{f(h)}" rx="7" fill="{BOX_FILL}" stroke="{col}" stroke-width="2"/>'
            f'<text class="bt" x="0" y="-11" fill="{col}">{title}</text>'
            f'<text class="bv" id="{bid}-v" x="0" y="30" fill="{col}">{value}</text></g>')


def one_line_box(bid: str, cx: float, cy: float, w: float, h: float, text: str, col: str = INK) -> str:
    return (f'<g id="{bid}" class="pop" data-cx="{f(cx)}" data-cy="{f(cy)}" opacity="0">'
            f'<rect x="{f(-w / 2 + 3)}" y="{f(-h / 2 + 4)}" width="{f(w)}" height="{f(h)}" rx="7" fill="#5C4E38" opacity="0.13"/>'
            f'<rect x="{f(-w / 2)}" y="{f(-h / 2)}" width="{f(w)}" height="{f(h)}" rx="7" fill="{BOX_FILL}" stroke="{col}" stroke-width="2"/>'
            f'<text class="bo" id="{bid}-v" x="0" y="9" fill="{col}">{text}</text></g>')


def leader(lid: str, col: str) -> str:
    """A callout line from a box to a point on the watch; the pale halo keeps it readable over the dial."""
    return (f'<g id="{lid}" opacity="0"><path id="{lid}-h" d="" fill="none" stroke="#F6F2E8" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round" opacity="0.85"/>'
            f'<path id="{lid}-p" d="" fill="none" stroke="{col}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle id="{lid}-d" r="6.5" fill="{col}" stroke="#F6F2E8" stroke-width="2"/></g>')


def plane() -> str:
    """A four-engined jet airliner seen from above, nose towards +x, about 64 px long."""
    body = "M34,0 C34,-3.2 28,-4.6 20,-4.6 L-24,-4.2 C-29,-3.6 -32,-1.6 -32,0 C-32,1.6 -29,3.6 -24,4.2 L20,4.6 C28,4.6 34,3.2 34,0 Z"
    wing = "M10,-4 L-8,-34 L-15,-34 L-4,-4 Z"
    tail = "M-22,-4 L-31,-15 L-35,-15 L-29,-4 Z"
    eng = "".join(f'<rect x="{x}" y="{y}" width="9" height="4.4" rx="2"/>' for x, y in ((-4, -17), (-9.5, -27)))
    half = f'<path d="{wing}"/><path d="{tail}"/>{eng}'
    return (f'<g fill="#F3EFE5" stroke="{INK}" stroke-width="2" stroke-linejoin="round">'
            f'{half}<g transform="scale(1,-1)">{half}</g><path d="{body}"/></g>')


def sun(cx: float, cy: float, col: str) -> str:
    rays = "".join(f'<line x1="{f(cx + 22 * math.cos(a))}" y1="{f(cy + 22 * math.sin(a))}" x2="{f(cx + 33 * math.cos(a))}" y2="{f(cy + 33 * math.sin(a))}"/>'
                   for a in (math.radians(k * 45) for k in range(8)))
    return (f'<g stroke="{col}" stroke-width="3.2" stroke-linecap="round" fill="none">{rays}'
            f'<circle cx="{f(cx)}" cy="{f(cy)}" r="14" fill="{BOX_FILL}"/></g>')


def moon(cx: float, cy: float, col: str) -> str:
    d = (f"M{f(cx + 6)},{f(cy - 24)} A25,25 0 1 0 {f(cx + 22)},{f(cy + 12)} "
         f"A19,19 0 1 1 {f(cx + 6)},{f(cy - 24)} Z")
    return f'<path d="{d}" fill="{col}" stroke="{col}" stroke-width="2.4" stroke-linejoin="round"/>'


def art_layers(shapes: dict) -> tuple[str, str, str]:
    """(behind the watch, in the watch's own millimetres, in front of the watch)."""
    dim = shapes["dim"]
    ro, ri = dim["insert_r_out"], dim["insert_r_in"]
    paper = "#EBE6DC"

    # ---- behind: the 1959 route
    x0, x1 = 150.0, 930.0
    zones = ""
    for i in range(7):
        x = x0 + (i + 0.5) * (x1 - x0) / 7
        zones += (f'<g id="zone{i}" opacity="0"><line x1="{f(x)}" y1="742" x2="{f(x)}" y2="1092" stroke="{BLUE}" stroke-width="2" stroke-dasharray="3 9" stroke-linecap="round"/>'
                  f'<text class="zt" x="{f(x)}" y="724" fill="{BLUE}">+{i + 1}</text></g>')
    route = "M150,1085 Q540,560 930,925"
    behind = f"""<g id="map" opacity="0">
  {zones}
  <path id="route-ghost" d="{route}" fill="none" stroke="{INK}" stroke-width="2" stroke-dasharray="2 12" stroke-linecap="round" opacity="0.28"/>
  <clipPath id="route-clip"><rect id="route-clip-r" x="0" y="500" width="0" height="800"/></clipPath>
  <path id="route" d="{route}" fill="none" stroke="{INK}" stroke-width="4" stroke-dasharray="16 11" stroke-linecap="round" clip-path="url(#route-clip)"/>
  <g id="city-a"><circle cx="150" cy="1085" r="15" fill="none" stroke="{INK}" stroke-width="2"/><circle cx="150" cy="1085" r="7" fill="{INK}"/>
    <text class="ct" x="150" y="1138" fill="{INK}">NEW YORK</text></g>
  <g id="city-b" opacity="0"><circle id="city-b-ring" cx="930" cy="925" r="15" fill="none" stroke="{INK}" stroke-width="2"/><circle cx="930" cy="925" r="7" fill="{INK}"/>
    <text class="ct" x="930" y="978" fill="{INK}">MOSCOW</text></g>
  <g id="plane">{plane()}</g>
</g>"""

    # ---- in the watch's millimetres: things that ride on the watch
    badges = ""
    for n, col in ((1, INK), (2, INK), (3, INK), (4, BLUE)):
        badges += (f'<g id="badge{n}" opacity="0"><circle r="1.62" fill="{col}" stroke="#F6F2E8" stroke-width="0.22"/>'
                   f'<text x="0" y="0.78" text-anchor="middle" font-family="JetBrains Mono" font-weight="800" font-size="2.25" fill="#F6F2E8">{n}</text></g>')
    on_watch = f"""
<path id="dim-night" d="{W._half_annulus(ro, ri, False)}" fill="{paper}" opacity="0"/>
<path id="dim-day" d="{W._half_annulus(ro, ri, True)}" fill="{paper}" opacity="0"/>
<circle id="ping" r="2" fill="none" stroke="{BLUE}" stroke-width="0.32" opacity="0"/>
<circle id="ping2" r="2" fill="none" stroke="{INK}" stroke-width="0.32" opacity="0"/>
<path id="lap-arc" d="" fill="none" stroke="{BLUE}" stroke-width="0.52" stroke-linecap="round" opacity="0"/>
<path id="lap-head" d="M0,-1.25 L2.3,0 L0,1.25 Z" fill="{BLUE}" opacity="0"/>
<path id="day-arc" d="" fill="none" stroke="{BLUE}" stroke-width="0.6" stroke-linecap="round" opacity="0"/>
{badges}"""

    # ---- in front: boxes, leaders, the hanging tag
    front = f"""
{label_box("s1-a", 176, 1500, 290, 104, "MOST WATCHES", "3 HANDS")}
{label_box("s1-b", 806, 1500, 290, 104, "THIS ONE", "4 HANDS", BLUE)}
{label_box("s2-a", 176, 1480, 290, 104, "FLIGHT TIME", "0 H 00")}
{label_box("s2-b", 780, 1480, 290, 104, "TIME ZONES", "+0 H", BLUE)}
{one_line_box("s2-stamp", 540, 1180, 430, 62, "JULY 1959 · NON-STOP")}
<text id="s2-note" class="nt" x="540" y="1240" fill="{INK}" opacity="0">AS ROLEX TELLS IT, THE CAPTAIN USED HIS GMT-MASTER TO NAVIGATE</text>
{leader("lead-home", BLUE)}
{leader("lead-local", INK)}
{label_box("s3-home", 176, 1500, 300, 104, "HOME · NEW YORK", "15:10", BLUE)}
{label_box("s3-local", 806, 1500, 316, 104, "LOCAL · MOSCOW", "22:10")}
{label_box("s4-a", 176, 1500, 290, 104, "ELAPSED", "00 H")}
{label_box("s4-b", 806, 1500, 316, 104, "24-HOUR HAND", "0 TURN", BLUE)}
<g id="s5-day" class="pop" data-cx="176" data-cy="1500" opacity="0">{sun(-84, 0, BLUE)}
  <rect x="-40" y="-52" width="196" height="104" rx="7" fill="{BOX_FILL}" stroke="{BLUE}" stroke-width="2"/>
  <text class="bt" x="58" y="-11" fill="{BLUE}">DAY</text><text class="bv" x="58" y="30" fill="{BLUE}">06–18</text></g>
<g id="s5-night" class="pop" data-cx="806" data-cy="1500" opacity="0">{moon(118, 0, INK)}
  <rect x="-140" y="-52" width="196" height="104" rx="7" fill="{BOX_FILL}" stroke="{INK}" stroke-width="2"/>
  <text class="bt" x="-42" y="-11" fill="{INK}">NIGHT</text><text class="bv" x="-42" y="30" fill="{INK}">18–06</text></g>
<g id="tag" opacity="0">
  <line x1="0" y1="-150" x2="0" y2="8" stroke="{INK}" stroke-width="2"/>
  <path d="M-98,2 L-122,26 L-122,128 L122,128 L122,26 L98,2 Z" fill="#5C4E38" opacity="0.14" transform="translate(4,5)"/>
  <path d="M-98,2 L-122,26 L-122,128 L122,128 L122,26 L98,2 Z" fill="{BOX_FILL}" stroke="{INK}" stroke-width="2.4" stroke-linejoin="round"/>
  <circle cx="0" cy="22" r="6" fill="#EBE6DC" stroke="{INK}" stroke-width="2"/>
  <text class="tg" x="0" y="72" fill="{INK}">GMT-MASTER II</text><text class="tg2" x="0" y="106" fill="{GREEN}">REF. 126710BLNR</text></g>
<g id="call" opacity="0"><text class="cl" x="0" y="8" fill="{BLUE}">24-HOUR HAND</text>
  <path id="call-h" d="" fill="none" stroke="#F6F2E8" stroke-width="6" stroke-linecap="round" opacity="0.85"/>
  <path id="call-p" d="" fill="none" stroke="{BLUE}" stroke-width="2.4" stroke-linecap="round"/>
  <circle id="call-d" cy="0" r="6.5" fill="{BLUE}" stroke="#F6F2E8" stroke-width="2"/></g>
"""
    return behind, on_watch, front


# --------------------------------------------------------------------------- page
def caption_html(film: dict) -> str:
    out = []
    k = 0
    for si, sc in enumerate(film["scenes"]):
        for pi, ph in enumerate(sc["phrases"]):
            ph["id"] = f"ph{k}"
            lines = []
            for line in ph["lines"]:
                spans = []
                for w in line:
                    w["id"] = f"ph{k}w{len(spans)}l{len(lines)}"
                    spans.append(f'<span class="w" id="{w["id"]}">{w["text"]}</span>')
                lines.append('<div class="ln">' + " ".join(spans) + "</div>")
            out.append(f'<div class="ph" id="ph{k}">' + "".join(lines) + "</div>")
            k += 1
    return "\n".join(out)


def build() -> str:
    cfg = json.load(open(os.path.join(ROOT, "config", "film.json"), encoding="utf-8"))
    mpath = os.path.join(ROOT, "config", "word_times.json")
    measured = json.load(open(mpath, encoding="utf-8")) if os.path.exists(mpath) else None
    film = schedule(cfg, measured)
    shapes = json.load(open(os.path.join(ROOT, "assets", "gmt_shapes.json")))
    behind, on_watch, front = art_layers(shapes)
    captions = caption_html(film)
    logo, logo_ar = logo_png()
    fonts = os.path.join(ROOT, "assets", "fonts")
    js = open(os.path.join(HERE, "film.js"), encoding="utf-8").read()
    film["hands"] = {k: shapes["hands"][k]["len"] for k in ("hour", "minute", "second", "gmt")}
    film["dim"] = {k: shapes["dim"][k] for k in ("bezel_r", "insert_r_out", "insert_r_in", "crystal_r")}

    logo_h = 120.0
    end_h = 530.0
    html = f"""<!DOCTYPE html>
<html lang="ar"><head><meta charset="utf-8"><title>365 Luxury · The Pilots' Watch</title>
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
.ct {{ font-weight: 700; font-size: 24px; letter-spacing: 3px; }}
.zt {{ font-weight: 700; font-size: 22px; }}
.nt {{ font-weight: 500; font-size: 17px; letter-spacing: 1.6px; }}
.tg {{ font-weight: 800; font-size: 25px; letter-spacing: 2px; }}
.tg2 {{ font-weight: 700; font-size: 20px; letter-spacing: 2px; }}
.cl {{ font-weight: 700; font-size: 24px; letter-spacing: 3px; text-anchor: start; }}
</style></head>
<body><div id="stage">
<img id="paper" src="data:image/jpeg;base64,{base64.b64encode(paper_jpeg()).decode()}">
<svg id="art" xmlns="http://www.w3.org/2000/svg" width="1080" height="1920" viewBox="0 0 1080 1920">
<defs>{W.defs()}</defs>
{behind}
<g id="watch">{W.watch(shapes)}{on_watch}</g>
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
