"""Builds build/film.html: the whole film as one self-contained page (1080 x 1920, one entry point: window.seek(t)).

    sh src/render_layers.sh && python3 src/build_page.py

Inputs: build/layers (the 3D renders of src/watch3d.py), src/film.js, config/film.json, assets, and, once there is a
voice, config/word_times.json."""
from __future__ import annotations
import base64, io, json, math, os, re
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); LAY = os.path.join(ROOT, "build", "layers")
GREEN, INK, BLUE = "#325046", "#151914", "#27488A"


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


# ---------------------------------------------------------------- the watches
def webp(im: Image.Image, q: int = 92) -> str:
    out = io.BytesIO(); im.save(out, "WEBP", quality=q, method=4)
    return "data:image/webp;base64," + base64.b64encode(out.getvalue()).decode()


def fade_ends(im: Image.Image, mm: float, hh: float) -> Image.Image:
    """The bracelet runs out into the paper: the last `mm` millimetres at both ends fade away."""
    a = np.asarray(im, np.float32).copy(); h = a.shape[0]; n = int(h * mm / (2 * hh)); r = np.ones(h, np.float32)
    u = np.linspace(0, 1, n); r[:n] = u * u * (3 - 2 * u); r[-n:] = r[:n][::-1]; a[..., 3] *= r[:, None]
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def ink_lines(flat: str, body: Image.Image) -> Image.Image:
    """The drawing of the same model: white paper shapes with a little pencil shading, and ink wherever the surface
    turns or steps.  Case, bracelet and crown stay like this for the whole film; only bezel and dial become metal."""
    a = np.asarray(Image.open(flat).convert("RGBA").resize(body.size, Image.LANCZOS), np.float32) / 255
    n = a[..., :2] * 2 - 1; z = a[..., 2]; al = a[..., 3]
    def g(v): dy = np.abs(np.roll(v, 1, 0) - v); dx = np.abs(np.roll(v, 1, 1) - v); return np.maximum(dx, dy)
    inner = np.maximum(np.clip((g(n[..., 0]) + g(n[..., 1]) - .30) / .5, 0, 1) * .8, np.clip((g(z) - .008) / .02, 0, 1) * .85)
    outer = np.clip(g(al) * 2.5, 0, 1)
    e = np.maximum(np.asarray(Image.fromarray((inner * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)), np.float32),
                   np.asarray(Image.fromarray((outer * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(7)), np.float32)) / 255
    e = np.asarray(Image.fromarray((e * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.8)), np.float32) / 255
    lum = np.asarray(body.convert("L").filter(ImageFilter.GaussianBlur(2.5)), np.float32) / 255
    shade = 253 * (1 - .20 * np.clip(1 - lum, 0, 1) ** 1.4)      # the render, taken almost up to white: pencil shading
    C = np.array([24, 28, 26])[None, None, :] * e[..., None] + shade[..., None] * (1 - e)[..., None]
    A = np.maximum(al, e)
    return Image.fromarray(np.dstack([np.clip(C, 0, 255), A * 255]).astype(np.uint8), "RGBA")


def shadow(body: Image.Image) -> Image.Image:
    """A soft contact shadow, a quarter of the size, with a margin of 60 px on every side."""
    a = body.getchannel("A").resize((body.width // 4, body.height // 4), Image.BOX); c = Image.new("L", (a.width + 120, a.height + 120), 0); c.paste(a, (60, 60))
    v = np.asarray(c.filter(ImageFilter.GaussianBlur(6)), np.float32) * .16 + np.asarray(c.filter(ImageFilter.GaussianBlur(22)), np.float32) * .22
    s = Image.new("RGBA", c.size, (52, 46, 36, 0)); s.putalpha(Image.fromarray(v.astype(np.uint8))); return s


def grade(im: Image.Image) -> Image.Image:
    """A little more contrast in the metal; whites stay just under paper white."""
    a = np.asarray(im.convert("RGBA"), np.float32); x = a[..., :3] / 255; x = x + .10 * (x - .5) * 4 * x * (1 - x); a[..., :3] = np.clip(x * 252, 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def head(body: Image.Image, r_mm: float, hw: float) -> Image.Image:
    """Only bezel and dial of the render: a disc about the centre, with a little more contrast."""
    a = np.asarray(body, np.float32).copy(); h, w = a.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]; k = w / (2 * hw)
    rr = np.hypot(xx - (w - 1) / 2, yy - (h - 1) / 2) / k
    x = a[..., :3] / 255; x = np.clip(x + .16 * (x - .5) * 4 * x * (1 - x), 0, 1); a[..., :3] = x * 255
    a[..., 3] *= np.clip((r_mm * k - rr * k) / 1.5 + .5, 0, 1)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def whole(body: Image.Image, r_mm: float, hw: float) -> Image.Image:
    """The whole render: bezel and dial as head() makes them, the steel round them a little darker so that it stands off the paper."""
    a = np.asarray(body, np.float32).copy(); h, w = a.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]; k = w / (2 * hw)
    out = np.clip((np.hypot(xx - (w - 1) / 2, yy - (h - 1) / 2) - r_mm * k) / 1.5 + .5, 0, 1)[..., None]
    x = a[..., :3] / 255; a[..., :3] = (x * (1 - out) + x ** 1.45 * .97 * out) * 255
    im = Image.fromarray(a.astype(np.uint8), "RGBA"); im.alpha_composite(head(body, r_mm, hw)); return im


def watches() -> dict:
    # name: layer suffix, half width mm, half height mm, radius of bezel and dial mm
    half = {"op": ("opblue", 26.2, 47, 20.0), "dj": ("dj", 24.6, 47, 20.1), "sub": ("sub", 26.2, 47, 20.75)}; out = {}
    for w, (n, hw, hh, r) in half.items():
        body = grade(Image.open(f"{LAY}/body{n}.png")); f = lambda im: fade_ends(im, 30, hh)       # the bracelet fades out a few links from the case
        out[w] = {"hw": hw, "hh": hh, "r": r, "body": webp(f(whole(body, r, hw))), "line": webp(f(ink_lines(f"{LAY}/flat{n}.png", body)), 90), "shadow": webp(shadow(f(body)), 85),
                  "second": webp(grade(Image.open(f"{LAY}/second{n}.png")))}
    return out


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


def caption_html(film: dict) -> str:
    out, k = [], 0
    for sc in film["scenes"]:
        for ph in sc["phrases"]:
            ph["id"] = f"ph{k}"; lines = []
            for line in ph["lines"]:
                spans = []
                for w in line:
                    w["id"] = f"ph{k}w{len(spans)}l{len(lines)}"; spans.append(f'<span class="w" id="{w["id"]}">{w["text"]}</span>')
                lines.append('<div class="ln">' + " ".join(spans) + "</div>")
            out.append(f'<div class="{"ph big" if ph["big"] else "ph"}" id="ph{k}">' + "".join(lines) + "</div>"); k += 1
    return "\n".join(out)


def build() -> None:
    cfg = json.load(open(os.path.join(ROOT, "config", "film.json"), encoding="utf-8")); mp = os.path.join(ROOT, "config", "word_times.json")
    film = schedule(cfg, json.load(open(mp, encoding="utf-8")) if os.path.exists(mp) else None); film["keyword"] = cfg["keyword"]; RED = "#A32A2E"
    caps = caption_html(film); logo, ar = logo_png(); fo = os.path.join(ROOT, "assets", "fonts"); lh, eh = 120.0, 530.0
    face = "".join(f'@font-face {{ font-family: "{n}"; font-weight: {w}; src: url(data:font/woff2;base64,{b64(os.path.join(fo, p))}) format("woff2");{u} }}\n' for n, w, p, u in (
        ("Rubik", 700, "Rubik-Bold-arabic.woff2", " unicode-range: U+0600-06FF, U+0750-077F, U+FB50-FDFF, U+FE70-FEFC, U+200C-200E;"), ("Rubik", 700, "Rubik-Bold-latin.woff2", " unicode-range: U+0000-00FF;"),
        ("JetBrains Mono", 500, "JetBrainsMono-Medium.woff2", ""), ("JetBrains Mono", 700, "JetBrainsMono-Bold.woff2", ""), ("JetBrains Mono", 800, "JetBrainsMono-ExtraBold.woff2", "")))
    cta = cfg["cta"].replace(" / ", "<br>"); logo64 = base64.b64encode(logo).decode()
    html = f"""<!DOCTYPE html>
<html lang="ar"><head><meta charset="utf-8"><title>365 Luxury · first Rolex 2027</title><style>
{face}
html, body {{ margin: 0; background: #111; }}
#stage {{ position: relative; width: 1080px; height: 1920px; overflow: hidden; background: #EBE6DC; }}
#stage > *, #end > * {{ position: absolute; }}
#paper, #end-paper, #art {{ left: 0; top: 0; width: 1080px; height: 1920px; }}
#art {{ -webkit-mask-image: linear-gradient(to bottom, transparent 594px, #000 640px); }}
#logo {{ left: {1020 - lh * ar:.2f}px; top: 150px; height: {lh}px; }}
#label {{ left: 0; top: 280px; width: 1080px; text-align: center; font: 700 30px/44px "JetBrains Mono"; letter-spacing: 3.6px; text-indent: 3.6px; color: {GREEN}; white-space: pre; }}
#caption {{ left: 40px; top: 322px; width: 1000px; height: 240px; }}
.ph {{ position: absolute; left: 0; top: 0; width: 1000px; direction: rtl; text-align: center; font: 700 89px/115px "Rubik"; color: {INK}; opacity: 0; white-space: nowrap; }}
.ph.big {{ font: 700 200px/236px "Rubik"; }}
.w {{ display: inline-block; opacity: 0; }}
#handle {{ right: 68px; top: 565px; font: 700 18px/24px "JetBrains Mono"; letter-spacing: .6px; color: #9D988C; }}
.chip {{ left: 0; top: 0; opacity: 0; white-space: nowrap; direction: rtl; font-family: "Rubik"; font-weight: 700; }}
.stamp {{ padding: 6px 26px 8px; border: 6px double {RED}; border-radius: 10px; color: {RED}; font-size: 46px; line-height: 62px; text-align: center; background: #F7F2EB; box-shadow: 3px 5px 0 rgba(92,78,56,.14); }}
.stamp i {{ display: block; font: 800 44px/48px "JetBrains Mono"; letter-spacing: 6px; }} .stamp.blue {{ border-color: {BLUE}; color: {BLUE}; }}
.card {{ padding: 20px 34px 16px; background: #F7F2EB; border: 2px solid {INK}; border-radius: 9px; box-shadow: 4px 6px 0 rgba(92,78,56,.16); color: {INK}; }}
#price div {{ display: flex; justify-content: space-between; align-items: baseline; gap: 56px; font-size: 40px; line-height: 64px; }} #price b {{ color: {BLUE}; font: 800 54px/64px "JetBrains Mono"; direction: ltr; unicode-bidi: isolate; }}
#price .bl, #price .bl b {{ color: {BLUE}; }} #price small, #note {{ display: block; margin-top: 8px; font: 700 21px/30px "Rubik"; color: #8B8578; text-align: center; }}
#tl {{ width: 860px; height: 190px; }} #tl s {{ position: absolute; left: 0; top: 44px; width: 860px; height: 4px; background: {INK}; }}
#tl u {{ position: absolute; left: 418px; top: 20px; width: 24px; height: 52px; background: {RED}; border-radius: 4px; }}
#tl b {{ position: absolute; top: 84px; width: 300px; text-align: center; font-size: 50px; line-height: 62px; color: {INK}; text-decoration: none; }}
#tl b i {{ display: block; font: 800 50px/50px "JetBrains Mono"; height: 50px; opacity: 0; }} #tl em {{ position: absolute; left: 330px; width: 200px; top: 84px; text-align: center; font: 700 40px/62px "Rubik"; color: {RED}; font-style: normal; }}
#tl .bf {{ right: 0; }} #tl .af {{ left: 0; }} #tl.done .bf {{ color: {BLUE}; }} #tl.done .af {{ color: #A39D90; text-decoration: line-through; }} #tl.done b i {{ opacity: 1; }}
.tag {{ direction: ltr; font-family: "JetBrains Mono"; padding: 8px 24px 10px; background: #F7F2EB; border: 2px solid {BLUE}; border-radius: 40px; color: {BLUE}; font-size: 40px; line-height: 56px; box-shadow: 3px 5px 0 rgba(92,78,56,.14); }}
.tag i {{ font: 800 44px/56px "JetBrains Mono"; margin-right: 10px; }} .tag.grey {{ border-color: #8B8578; color: #6E695E; }}
#sixty {{ font-size: 40px; line-height: 56px; text-align: center; }} #sixty b {{ display: block; font-size: 54px; line-height: 66px; color: {BLUE}; }} #sixty span {{ font: 800 36px/50px "JetBrains Mono"; direction: ltr; unicode-bidi: isolate; }}
#note {{ margin: 0; font-size: 32px; line-height: 44px; padding: 6px 20px; background: rgba(247,242,235,.9); border-radius: 6px; color: #6E695E; }}
#list {{ width: 430px; padding: 10px 36px 14px; }} #list h4 {{ margin: 0 0 6px; font: 800 36px/54px "JetBrains Mono"; letter-spacing: 3px; direction: ltr; color: {GREEN}; border-bottom: 2px solid #CFC7B7; text-align: center; }}
#list p {{ margin: 0; font-size: 54px; line-height: 72px; position: relative; }} #list p.x {{ color: #A39D90; text-decoration: line-through; text-decoration-color: {RED}; text-decoration-thickness: 5px; }}
#list span {{ margin-right: 22px; font-size: 34px; color: {RED}; }} #list i {{ position: absolute; left: 0; top: 0; font: 800 62px/72px "JetBrains Mono"; color: {BLUE}; opacity: 0; }}
#list.ok i {{ opacity: 1; }} #list.ok #l2 {{ color: {BLUE}; }} #list.ok span {{ opacity: 0; }}
#field {{ left: 130px; top: 1432px; width: 820px; height: 118px; box-sizing: border-box; border-radius: 59px; background: #FFFEFB; border: 2px solid #CFC7B7; box-shadow: 0 14px 34px rgba(60,48,28,.24); direction: rtl; opacity: 0; }}
#field span {{ position: absolute; right: 52px; top: 0; font: 700 50px/112px "Rubik"; }} #f-hint {{ color: #A39D90; }} #f-word {{ color: {BLUE}; }}
#f-send {{ position: absolute; left: 13px; top: 11px; width: 92px; height: 92px; border-radius: 50%; background: {BLUE}; }}
#end {{ left: 0; top: 0; width: 1080px; height: 1920px; opacity: 0; }}
#end-logo {{ left: {540 - eh * ar / 2:.2f}px; top: 635px; height: {eh}px; }} #end-rule {{ left: 410px; top: 1224px; width: 260px; height: 2px; background: #B9A988; }}
#end-cta {{ left: 0; top: 1330px; width: 1080px; text-align: center; direction: rtl; font: 700 62px/1.4 Rubik; color: {INK}; }} #end-kw {{ color: {BLUE}; }}
#end-handle {{ left: 0; top: 1256px; width: 1080px; text-align: center; font: 700 25px/36px "JetBrains Mono"; letter-spacing: 4.6px; text-indent: 4.6px; color: {GREEN}; }}
</style></head><body><div id="stage">
<img id="paper" src="data:image/jpeg;base64,{base64.b64encode(paper_jpeg()).decode()}">
<canvas id="art" width="1080" height="1920"></canvas>
<div id="n-op" class="chip tag">Oyster Perpetual</div><div id="n-dj" class="chip tag">Datejust</div><div id="n-sub" class="chip tag">Submariner</div>
<div id="list" class="chip card"><h4>Wishlist</h4><p id="l0">سفرة</p><p id="l1">سيارة</p><p id="l2">رولكس<span id="cnt"></span><i>✓</i></p></div>
<div id="days" class="chip stamp blue">خلال 3 أيام</div>
<div id="field"><span id="f-hint">ميزانيتكم…</span><span id="f-word">{cfg["keyword"]}</span><div id="f-send"><svg width="92" height="92" viewBox="0 0 92 92"><path d="M46 67V28M30 43L46 27L62 43" fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/></svg></div></div>
<img id="logo" src="data:image/png;base64,{logo64}"><div id="label"></div><div id="caption">{caps}</div><div id="handle">{film["handle"]}</div>
<div id="end"><img id="end-paper"><img id="end-logo"><div id="end-rule"></div><div id="end-handle">{film["handle"]}</div><div id="end-cta">{cta}</div></div>
</div><script>window.FILM = {json.dumps(film, ensure_ascii=False)}; window.WATCH = {json.dumps(watches())};</script>
<script>{open(os.path.join(HERE, "film.js"), encoding="utf-8").read()}</script></body></html>"""
    out = os.path.join(ROOT, "build", "film.html"); open(out, "w", encoding="utf-8").write(html)
    json.dump(film, open(os.path.join(ROOT, "build", "timeline.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"wrote build/film.html {os.path.getsize(out) / 1e6:.1f} MB  {film['duration']:.2f} s  {film['words']} words  timing: {film['timing']}")
    for sc in film["scenes"]: print(f"  {sc['id']}  {sc['t0']:6.2f} -> {sc['t1']:6.2f}   {sc['label']}")


if __name__ == "__main__":
    build()
