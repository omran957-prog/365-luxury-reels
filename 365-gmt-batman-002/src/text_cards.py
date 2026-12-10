"""On-screen text for the feed: one Arabic line (large) with a small English
line under it, per beat, and the supplied logo as a signature on the last card.

Text is laid out with Raqm (HarfBuzz shaping and bidirectional ordering), so
Arabic joins and reads right to left without any pre-processing.  The fonts
are open-licence files kept in assets/fonts so the film can be rebuilt on a
machine that has no Arabic fonts installed.

The same module serves the compositor (every frame) and the preview stills.
"""
from __future__ import annotations

import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont, features

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SS = 2                                             # text is drawn at twice the size and reduced


def _font(path, px):
    if not features.check("raqm"):
        raise SystemExit("Pillow was built without Raqm: Arabic text would not join. Install libraqm.")
    return ImageFont.truetype(os.path.join(ROOT, path), px, layout_engine=ImageFont.Layout.RAQM)


def _check_glyphs(path, lines):
    """A character the font lacks would be drawn as an empty box: refuse to render instead."""
    from fontTools.ttLib import TTFont
    cmap = TTFont(os.path.join(ROOT, path)).getBestCmap()
    missing = sorted({ch for line in lines for ch in line if ord(ch) not in cmap})
    if missing:
        raise SystemExit(f"{os.path.basename(path)} has no glyph for {missing} (in {lines})")


def _fit(path, px, lines, max_w, **kw):
    """Largest size up to `px` at which every line fits `max_w`."""
    _check_glyphs(path, lines)
    while True:
        f = _font(path, px)
        if max(f.getlength(l, **kw) for l in lines) <= max_w or px <= 20:
            return f
        px -= 2


def logo_image(prod):
    """The official white file if supplied, else the white copy derived from the supplied artwork."""
    L = prod["logo"]
    for key in ("png_fallback", "derived_white_png"):
        p = os.path.join(ROOT, L[key])
        if os.path.exists(p):
            return Image.open(p).convert("RGBA"), L[key]
    raise SystemExit("no logo file found in assets/brand")


def card_layer(prod, card, size):
    """Transparent full-frame layer for one card -> (RGBA image, layout dict)."""
    W, H = size
    k = W / 1080.0
    c = prod["text_cards"]
    s = k * SS
    im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ar = dict(direction="rtl", language="ar")
    scales = card.get("ar_scale", [1.0] * len(card["ar"]))        # e.g. a year set larger than the line under it
    fa = _fit(prod["fonts"]["card_arabic"], int(round(c["arabic_size_px"] * s)),
              [l for l, m in zip(card["ar"], scales) if m == 1.0] or card["ar"], c["max_width_px"] * s, **ar)
    fe = _fit(prod["fonts"]["card_english"], int(round(c["english_size_px"] * s)), [card["en"]], c["max_width_px"] * s)
    y = c["top_y_px"] * s
    for line, m in zip(card["ar"], scales):
        f = fa if m == 1.0 else _font(prod["fonts"]["card_arabic"], int(round(fa.size * m)))
        asc, _ = f.getmetrics()
        d.text((W * SS / 2, y + asc), line, font=f, fill=tuple(c["arabic_colour"]) + (255,), anchor="ms", **ar)
        y += c["arabic_line_pitch_px"] * s * m
    y += c["english_gap_px"] * s
    d.text((W * SS / 2, y), card["en"], font=fe, fill=tuple(c["english_colour"]) + (255,), anchor="ma")
    y += fe.size * 1.3
    layout = {"arabic_px": fa.size / s, "english_px": fe.size / s, "text_bottom_y": y / s}
    if card.get("logo"):
        L = prod["logo"]
        logo, used = logo_image(prod)
        a = np.asarray(logo)[..., 3]
        ys, xs = np.where(a > 8)
        ink_w, ink_h = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
        f = min(L["max_width_px"] * s / ink_w, L["max_height_px"] * s / ink_h)       # one factor: uniform scale
        lw, lh = int(round(logo.width * f)), int(round(logo.height * f))
        small = logo.resize((lw, lh), Image.LANCZOS)
        ink_cx, ink_top = (xs.min() + xs.max() + 1) / 2 * f, ys.min() * f
        top = y + L["gap_above_px"] * s
        im.alpha_composite(small, (int(round(L["centre_x_px"] * s - ink_cx)), int(round(top - ink_top))))
        layout.update(logo_file=used, logo_ink_px=[round(ink_w * f / s), round(ink_h * f / s)],
                      logo_bottom_y=(top + ink_h * f) / s)
    return im.resize((W, H), Image.LANCZOS), layout


def scrim(prod, size, deep=False):
    """Multiplier (H x 1 x 1, float): 0 down to the solid line, rising smoothly to 1.
    `deep` is the lower scrim used under the logo, so that it sits on clean black."""
    W, H = size
    c = prod["text_cards"]
    k = H / 1920.0
    a, b = (c["deep_scrim_solid_to_y_px"], c["deep_scrim_clear_at_y_px"]) if deep else \
           (c["scrim_solid_to_y_px"], c["scrim_clear_at_y_px"])
    y = np.arange(H, dtype=np.float32)
    t = np.clip((y - a * k) / ((b - a) * k), 0, 1)
    return (t * t * (3 - 2 * t))[:, None, None]


def card_alpha(tl, card, frame):
    a, b = card["frames"]
    n = tl["text_cards"]["fade_frames"]
    fi = card.get("fade_in", n)
    fo = card.get("fade_out", n)
    if frame < a or frame > b:
        return 0.0
    up = 1.0 if fi == 0 else min(1.0, (frame - a + 1) / fi)
    down = 1.0 if fo == 0 else min(1.0, (b - frame + 1) / fo)
    v = min(up, down)
    return v * v * (3 - 2 * v)


class Cards:
    """Pre-renders every card once, then stamps them on frames."""

    def __init__(self, prod, tl, size):
        self.tl, self.size = tl, size
        self.scrim = scrim(prod, size)
        self.deep = scrim(prod, size, deep=True)
        self.cards = []
        self.layout = {}
        for card in tl["text_cards"]["cards"]:
            im, lay = card_layer(prod, card, size)
            arr = np.asarray(im).astype(np.float32) / 255.0
            self.cards.append((card, arr[..., :3], arr[..., 3:4]))
            self.layout[card["id"]] = lay

    def apply(self, rgb, frame):
        """rgb: H x W x 3 float array in 0..1 (display-referred) -> same, with scrim and text."""
        vs = [card_alpha(self.tl, card, frame) for card, _, _ in self.cards]
        d = max([v for v, (card, _, _) in zip(vs, self.cards) if card.get("logo")] or [0.0])
        out = rgb * (self.scrim * (1 - d) + self.deep * d)        # the scrim deepens and lifts with the logo card
        for v, (card, col, a) in zip(vs, self.cards):
            if v > 0:
                out = out * (1 - a * v) + col * (a * v)
        return out
