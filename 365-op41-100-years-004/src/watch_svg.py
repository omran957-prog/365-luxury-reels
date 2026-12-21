"""The Oyster Perpetual 41, ref. 134303 (Oystersteel and yellow gold, slate dial, "100 YEARS" at 6), as a drawing in SVG.

Case, bracelet and the yellow-gold bezel are inked on paper like the rest of the series.  Case, bracelet,
crown, lugs, markers and lettering reuse the proportions read off Rolex's catalogue images of m134300-0010
for episode "How many times" (same 41 mm Oyster case).  The dial was measured on Rolex's catalogue image of
m134303-0001 (dial radius 448 px = 15 units): slate grey with a sunray, brightest at 3 and 9 (about 115/255)
and darkest at 12 and 6 (about 75); a green square at r = 0.942 R at every hour except 6, about 0.72 units
wide; ROLEX in green (about #097042); "100 YEARS" in the gap of the minute track at 6 (minutes 29 and 31 left out),
about 4.9 units wide.  The image itself is not used.  It is a drawing, not a photograph.

Units: the dial's radius is 15.  Origin at the dial centre, y down.

    defs(), watch() -> SVG markup

Ids:  w-hands (w-hand-hour, w-hand-min, w-hand-sec rotate about the origin), w-crown-knob (moves along x),
      w-knurl with its 18 lines w-knurl-0..17 (the grip of the crown as a cylinder: the effect rewrites y1, y2,
      stroke-width and opacity of each line), w-crown-threads (the thread on the tube, uncovered when the knob moves out),
      w-bezel-shine (rotates), w-sunray-a and w-sunray-b (the two fans of the sunray, rotate about the origin),
      w-dial-hot (a soft pool of light on the dial, cx/cy move), w-six-swiss, w-six-100 (the two texts at 6),
      w-six-hi (a ring round the text at 6), w-drops (water drops on the crystal), w-shadow (a picture, see below).

Every id is written in its REST state: the effects return to it, and the water effect copies the drawing once.

The shadow under the watch is not a live blur (that cost one to two seconds a frame in the close-ups): it is drawn
once here, blurred with numpy, and put into the page as a small PNG.
"""
from __future__ import annotations

import base64
import functools
import io
import math
import re

INK = "#151914"
CREAM = "#F6F2E8"
CASE = "#F3EFE5"
LINK_OUTER = "#EBE5D9"
LINK_CENTRE = "#FAF8F2"
METAL = "#D9D4C7"
GOLD = "#E4C77E"
GOLD_DEEP = "#C9A458"
GREEN_DIAL = "#0A7445"
SHADOW = "#5C4E38"
PAPER = "#EBE6DC"

R = 15.0            # dial
LW = 0.17
LW_FINE = 0.075
# The wedges of the narrow fan are see-through, so they must not reach under their neighbours: an overlap of 0.2 degrees
# doubled the tint there and drew a pinstripe on every degree (seen at 56 px per unit).  They meet edge to edge instead;
# at rest every joint lies under one of the brushing lines.
SUNRAY_B_OVERLAP = 0.0
BEVEL = True               # the hour markers have a bevelled gold frame (light from the upper left)

DIM = {
    "rehaut_r": 16.65, "bezel_r": 19.0, "case_r": 19.3,
    "lug_tip_y": 21.7, "lug_outer_half": 12.7, "lug_inner_half": 10.35,
    "crown_x0": 19.25, "crown_x1": 22.4, "crown_r": 3.15,
    "bracelet_w_lug": 20.7, "bracelet_w_far": 17.2, "centre_frac": 0.42, "pitch": 6.2,
}


def _f(v: float) -> str:
    return f"{v:.3f}".rstrip("0").rstrip(".")


def _pol(r: float, deg_cw: float) -> tuple[float, float]:
    a = math.radians(deg_cw)
    return r * math.sin(a), -r * math.cos(a)


def _rrect(x, y, w, h, r, **kw) -> str:
    attrs = " ".join(f'{k.replace("_", "-")}="{v}"' for k, v in kw.items())
    return f'<rect x="{_f(x)}" y="{_f(y)}" width="{_f(w)}" height="{_f(h)}" rx="{_f(r)}" {attrs}/>'


def defs() -> str:
    return f"""
<filter id="ink-wobble" x="-5%" y="-5%" width="110%" height="110%">
  <feTurbulence type="fractalNoise" baseFrequency="0.42" numOctaves="2" seed="7" result="n"/>
  <feDisplacementMap in="SourceGraphic" in2="n" scale="0.3" xChannelSelector="R" yChannelSelector="G"/>
</filter>
<filter id="ink-wobble-b" x="-5%" y="-5%" width="110%" height="110%">
  <feTurbulence type="fractalNoise" baseFrequency="0.31" numOctaves="2" seed="23" result="n"/>
  <feDisplacementMap in="SourceGraphic" in2="n" scale="0.4" xChannelSelector="G" yChannelSelector="R"/>
</filter>
<pattern id="hatch" patternUnits="userSpaceOnUse" width="0.58" height="0.58" patternTransform="rotate(-52)">
  <line x1="0" y1="0.29" x2="0.58" y2="0.29" stroke="{INK}" stroke-width="0.05" opacity="0.42"/>
</pattern>
<pattern id="hatch-light" patternUnits="userSpaceOnUse" width="0.7" height="0.7" patternTransform="rotate(-52)">
  <line x1="0" y1="0.35" x2="0.7" y2="0.35" stroke="{INK}" stroke-width="0.045" opacity="0.26"/>
</pattern>
<linearGradient id="bracelet-fade" gradientUnits="userSpaceOnUse" x1="0" y1="-52" x2="0" y2="52">
  <stop offset="0" stop-color="#000"/><stop offset="0.216" stop-color="#000"/><stop offset="0.262" stop-color="#fff"/>
  <stop offset="0.738" stop-color="#fff"/><stop offset="0.784" stop-color="#000"/><stop offset="1" stop-color="#000"/>
</linearGradient>
<mask id="bracelet-mask" maskUnits="userSpaceOnUse" x="-30" y="-54" width="60" height="108">
  <rect x="-30" y="-54" width="60" height="108" fill="url(#bracelet-fade)"/>
</mask>
<clipPath id="dial-clip"><circle r="{_f(R)}"/></clipPath>
<radialGradient id="dial-edge" gradientUnits="userSpaceOnUse" r="{_f(R)}">
  <stop offset="0.7" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity="0.28"/>
</radialGradient>
<radialGradient id="dial-hot" gradientUnits="objectBoundingBox" cx="0.5" cy="0.5" r="0.5">
  <stop offset="0" stop-color="#FFFFFF" stop-opacity="0.16"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>
</radialGradient>
<radialGradient id="drop" cx="0.35" cy="0.3" r="0.8">
  <stop offset="0" stop-color="#FFFFFF" stop-opacity="0.95"/><stop offset="0.35" stop-color="#FFFFFF" stop-opacity="0.25"/>
  <stop offset="1" stop-color="#9CC6D8" stop-opacity="0.35"/>
</radialGradient>
"""


def _sunray() -> str:
    """Slate grey that catches the light at 3 and 9 and goes dark at 12 and 6, as on Rolex's image.

    Two fans that an effect can turn about the centre (w-sunray-a: the broad light and dark; w-sunray-b: a narrower,
    brighter streak inside it and a deeper dark), the brushing itself, which stays where it is, a soft pool of
    light on the side the light comes from (w-dial-hot), and the darkening toward the edge.
    """
    fan_a, fan_b = [], []
    n = 180
    for i in range(n):
        a0, a1 = i * 360 / n, (i + 1) * 360 / n + 0.4
        mid = math.radians(i * 360 / n + 180 / n)
        v = int(round(93 - 22 * math.cos(2 * mid)))
        x0, y0 = _pol(R + 0.2, a0)
        x1, y1 = _pol(R + 0.2, a1)
        fan_a.append(f'<path d="M0,0 L{_f(x0)},{_f(y0)} L{_f(x1)},{_f(y1)} Z" fill="rgb({v},{v + 1},{v + 2})"/>')
    n = 360
    for i in range(n):
        a0, a1 = i * 360 / n, (i + 1) * 360 / n + SUNRAY_B_OVERLAP
        mid = math.radians(i * 360 / n + 180 / n)
        hi = 0.34 * (0.5 - 0.5 * math.cos(2 * mid)) ** 7
        lo = 0.30 * (0.5 + 0.5 * math.cos(2 * mid)) ** 5
        x0, y0 = _pol(R + 0.2, a0)
        x1, y1 = _pol(R + 0.2, a1)
        d = f"M0,0 L{_f(x0)},{_f(y0)} L{_f(x1)},{_f(y1)} Z"
        if hi > 0.012:
            fan_b.append(f'<path d="{d}" fill="#FFFFFF" opacity="{_f(hi)}"/>')
        if lo > 0.012:
            fan_b.append(f'<path d="{d}" fill="#000000" opacity="{_f(lo)}"/>')
    white, black = [], []
    for i in range(360):
        x0, y0 = _pol(1.2 + 2.0 * ((i * 7) % 10) / 10, i)
        x1, y1 = _pol(R, i)
        (black if i % 2 else white).append(f"M{_f(x0)},{_f(y0)} L{_f(x1)},{_f(y1)}")
    return (f'<g id="w-sunray-a">{"".join(fan_a)}</g><g id="w-sunray-b">{"".join(fan_b)}</g>'
            f'<path d="{" ".join(white)}" stroke="#FFFFFF" stroke-width="0.028" opacity="0.06" fill="none"/>'
            f'<path d="{" ".join(black)}" stroke="#000000" stroke-width="0.028" opacity="0.05" fill="none"/>'
            f'<circle id="w-dial-hot" r="9.5" cx="-4.17" cy="-4.17" fill="url(#dial-hot)"/>'
            f'<circle r="{_f(R)}" fill="url(#dial-edge)"/>')

# --------------------------------------------------------------------------- what sits on the dial
_GOLD_TONES = ((0.0, GOLD_DEEP), (0.5, GOLD), (1.0, "#FFF6D2"))


def _tone(v: float) -> str:
    """A yellow-gold tone: 0 = turned away from the light, 0.5 = the flat gold of the drawing, 1 = facing the light."""
    v = min(1.0, max(0.0, v))
    for (v0, c0), (v1, c1) in zip(_GOLD_TONES, _GOLD_TONES[1:]):
        if v <= v1:
            u = (v - v0) / (v1 - v0)
            return "#" + "".join(f"{round(int(c0[k:k + 2], 16) + (int(c1[k:k + 2], 16) - int(c0[k:k + 2], 16)) * u):02X}" for k in (1, 3, 5))
    return _GOLD_TONES[-1][1]


def _bevel(x: float, y: float, w: float, h: float, rim: float, rot: float) -> str:
    """Four faces between a rectangle and the same one set in by `rim`; each takes the tone of the way it faces.

    rot = how far the rectangle itself is turned (degrees clockwise); the light comes from 315 (upper left).
    """
    e = 0.012                                                # the outer corners stay under the ink outline
    o = [(x + e, y + e), (x + w - e, y + e), (x + w - e, y + h - e), (x + e, y + h - e)]
    i = [(x + rim, y + rim), (x + w - rim, y + rim), (x + w - rim, y + h - rim), (x + rim, y + h - rim)]
    out = []
    for k in range(4):                                       # top, right, bottom, left: facing 0, 90, 180, 270
        tone = _tone(0.5 + 0.42 * math.cos(math.radians(rot + 90 * k - 315)))
        pts = (o[k], o[(k + 1) % 4], i[(k + 1) % 4], i[k])
        out.append(f'<path d="M{" L".join(f"{_f(px)},{_f(py)}" for px, py in pts)} Z" fill="{tone}"/>')
    return "".join(out)


def _baton(h: int, r0: float, r1: float, w: float, dx: float = 0.0) -> str:
    """An applied marker: metal surround with a white fill, pointing at hour h."""
    if not BEVEL:
        rim = 0.19
        return (f'<g transform="rotate({h * 30})">'
                f'{_rrect(dx - w / 2 + 0.1, -r1 + 0.14, w, r1 - r0, 0.08, fill=INK, opacity=0.32)}'
                f'{_rrect(dx - w / 2, -r1, w, r1 - r0, 0.08, fill=GOLD, stroke=INK, stroke_width=0.055)}'
                f'{_rrect(dx - w / 2 + rim, -r1 + rim, w - 2 * rim, r1 - r0 - 2 * rim, 0.04, fill="#FFFFFF")}</g>')
    rim = 0.21
    return (f'<g transform="rotate({h * 30})">'
            f'{_rrect(dx - w / 2 + 0.1, -r1 + 0.14, w, r1 - r0, 0.08, fill=INK, opacity=0.32)}'
            f'{_bevel(dx - w / 2, -r1, w, r1 - r0, rim, h * 30)}'
            f'{_rrect(dx - w / 2, -r1, w, r1 - r0, 0.08, fill="none", stroke=INK, stroke_width=0.055)}'
            f'{_rrect(dx - w / 2 + rim, -r1 + rim, w - 2 * rim, r1 - r0 - 2 * rim, 0.04, fill="#FFFFFF")}</g>')


def _crown() -> str:
    """A five-pointed coronet where the dial carries one, drawn plainly."""
    # points: tips at r = 13.1, base oval at r = 10.2
    tips = [(-1.42, -12.05), (-0.74, -12.75), (0.0, -13.05), (0.74, -12.75), (1.42, -12.05)]
    base_y, half = -10.55, 0.86
    d = f"M{_f(-half)},{_f(base_y)} "
    for i, (x, y) in enumerate(tips):
        d += f"L{_f(x)},{_f(y)} "
        if i < 4:
            nx = (x + tips[i + 1][0]) / 2
            d += f"L{_f(nx * 0.62)},{_f(base_y - 0.55)} "
    d += f"L{_f(half)},{_f(base_y)} Z"
    balls = "".join(f'<circle cx="{_f(x)}" cy="{_f(y)}" r="0.2"/>' for x, y in tips)
    return (f'<g fill="{GOLD}" stroke="{INK}" stroke-width="0.07" stroke-linejoin="round"><path d="{d}"/>{balls}'
            f'<ellipse cx="0" cy="-10.22" rx="0.86" ry="0.36"/><ellipse cx="0" cy="-10.22" rx="0.5" ry="0.15" fill="{INK}" stroke="none" opacity="0.55"/></g>')


def _text(y: float, s: str, size: float, width: float, weight: int = 800, tid: str = "", fill: str = "#FFFFFF") -> str:
    i = f' id="{tid}"' if tid else ""
    return (f'<text{i} x="0" y="{_f(y)}" text-anchor="middle" font-family="JetBrains Mono" font-weight="{weight}" font-size="{_f(size)}" '
            f'textLength="{_f(width)}" lengthAdjust="spacingAndGlyphs" fill="{fill}" stroke="{INK}" stroke-opacity="0.5" stroke-width="0.1" '
            f'paint-order="stroke" stroke-linejoin="round">{s}</text>')


def _furniture() -> str:
    parts = []
    dashes = []
    for m in range(60):
        if m % 5 and m not in (29, 31):
            x0, y0 = _pol(0.912 * R, m * 6)
            x1, y1 = _pol(0.963 * R, m * 6)
            dashes.append(f"M{_f(x0)},{_f(y0)} L{_f(x1)},{_f(y1)}")
    parts.append(f'<path d="{" ".join(dashes)}" stroke="#FFFFFF" stroke-width="0.15" fill="none"/>')
    for h in range(12):
        if h != 6:
            parts.append(f'<g transform="rotate({h * 30})">{_rrect(-0.36, -0.942 * R - 0.36, 0.72, 0.72, 0.06, fill=GREEN_DIAL, stroke=INK, stroke_width=0.03)}</g>')
    for h in (1, 2, 4, 5, 7, 8, 10, 11):
        parts.append(_baton(h, 0.62 * R, 0.876 * R, 1.12))
    for h in (3, 6, 9):
        parts.append(_baton(h, 0.60 * R, 0.88 * R, 1.1, -0.66))
        parts.append(_baton(h, 0.60 * R, 0.88 * R, 1.1, 0.66))
    parts.append(_crown())
    parts.append(f'<g id="w-name">{_text(-0.404 * R, "ROLEX", 1.02, 5.3, fill=GREEN_DIAL)}</g>')
    parts.append(_text(-0.33 * R, "OYSTER PERPETUAL", 0.82, 9.5, 700))
    parts.append(_text(0.372 * R, "SUPERLATIVE CHRONOMETER", 0.62, 9.1, 700))
    parts.append(_text(0.432 * R, "OFFICIALLY CERTIFIED", 0.62, 7.1, 700))
    parts.append(f'<g id="w-six-swiss" opacity="0">{_text(14.22, "SWISS MADE", 0.6, 4.4, 700)}</g>')
    parts.append(f'<g id="w-six-100">{_text(14.22, "100 YEARS", 0.62, 4.9, 700)}</g>')
    return "\n".join(parts)


def _hand(hid: str, length: float, width: float, tail: float) -> str:
    rim = 0.13
    return (f'<g id="{hid}">'
            f'{_rrect(-width / 2 + 0.16, -length + 0.2, width, length + tail, 0.1, fill=INK, opacity=0.3)}'
            f'{_rrect(-width / 2, -length, width, length + tail, 0.1, fill=GOLD, stroke=INK, stroke_width=0.06)}'
            f'{_rrect(-width / 2 + rim, -length + rim + 0.1, width - 2 * rim, length * 0.62, 0.05, fill="#FFFFFF")}'
            f'{_rrect(-width / 2 + rim, -length * 0.36, width - 2 * rim, length * 0.36 + tail - rim, 0.05, fill=INK)}</g>')


def _hands() -> str:
    sec = (f'<g id="w-hand-sec"><rect x="-0.06" y="{_f(-0.93 * R)}" width="0.12" height="{_f(0.93 * R + 4.2)}" fill="{GOLD}" stroke="{INK}" stroke-width="0.035"/>'
           f'<circle cx="0" cy="3.4" r="0.42" fill="{GOLD}" stroke="{INK}" stroke-width="0.05"/></g>')
    return (f'{_hand("w-hand-hour", 0.58 * R, 1.12, 1.7)}{_hand("w-hand-min", 0.93 * R, 0.86, 1.7)}{sec}'
            f'<circle r="0.62" fill="{GOLD}" stroke="{INK}" stroke-width="0.06"/><circle r="0.2" fill="{INK}"/>')


# --------------------------------------------------------------------------- case, bezel, bracelet
def case_path() -> str:
    d = DIM
    Rc, ty, ox, ix = d["case_r"], d["lug_tip_y"], d["lug_outer_half"], d["lug_inner_half"]
    th = math.radians(24.0)
    tx, tyy = Rc * math.cos(th), Rc * math.sin(th)
    iy = math.sqrt(Rc * Rc - ix * ix)
    p = []
    p.append(f"M{_f(tx)},{_f(-tyy)} A{_f(Rc)},{_f(Rc)} 0 0 1 {_f(tx)},{_f(tyy)}")                       # flank at 3
    p.append(f"L{_f(ox + 0.3)},{_f(ty - 0.75)} Q{_f(ox + 0.12)},{_f(ty)} {_f(ox - 0.5)},{_f(ty)}")      # lower right lug
    p.append(f"L{_f(ix + 0.5)},{_f(ty)} Q{_f(ix)},{_f(ty)} {_f(ix)},{_f(ty - 0.5)} L{_f(ix)},{_f(iy)}")
    p.append(f"A{_f(Rc)},{_f(Rc)} 0 0 1 {_f(-ix)},{_f(iy)}")
    p.append(f"L{_f(-ix)},{_f(ty - 0.5)} Q{_f(-ix)},{_f(ty)} {_f(-ix - 0.5)},{_f(ty)} L{_f(-ox + 0.5)},{_f(ty)}")
    p.append(f"Q{_f(-ox - 0.12)},{_f(ty)} {_f(-ox - 0.3)},{_f(ty - 0.75)} L{_f(-tx)},{_f(tyy)}")
    p.append(f"A{_f(Rc)},{_f(Rc)} 0 0 1 {_f(-tx)},{_f(-tyy)}")
    p.append(f"L{_f(-ox - 0.3)},{_f(-ty + 0.75)} Q{_f(-ox - 0.12)},{_f(-ty)} {_f(-ox + 0.5)},{_f(-ty)}")
    p.append(f"L{_f(-ix - 0.5)},{_f(-ty)} Q{_f(-ix)},{_f(-ty)} {_f(-ix)},{_f(-ty + 0.5)} L{_f(-ix)},{_f(-iy)}")
    p.append(f"A{_f(Rc)},{_f(Rc)} 0 0 1 {_f(ix)},{_f(-iy)}")
    p.append(f"L{_f(ix)},{_f(-ty + 0.5)} Q{_f(ix)},{_f(-ty)} {_f(ix + 0.5)},{_f(-ty)} L{_f(ox - 0.5)},{_f(-ty)}")
    p.append(f"Q{_f(ox + 0.12)},{_f(-ty)} {_f(ox + 0.3)},{_f(-ty + 0.75)} Z")
    return " ".join(p)


def _lug_lines() -> str:
    d = DIM
    Rc, th = d["case_r"], math.radians(24.0)
    tx, ty = Rc * math.cos(th), Rc * math.sin(th)
    out = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            a = (sx * (tx - 1.1), sy * (ty + 1.5))
            b = (sx * (d["lug_outer_half"] - 1.0), sy * (d["lug_tip_y"] - 0.8))
            out.append(f'<path d="M{_f(a[0])},{_f(a[1])} L{_f(b[0])},{_f(b[1])}" stroke="{INK}" stroke-width="{LW_FINE}" stroke-linecap="round" fill="none"/>')
            if sx > 0:
                c = (sx * (tx - 0.05), sy * (ty + 0.9))
                e = (sx * (d["lug_outer_half"] + 0.05), sy * (d["lug_tip_y"] - 0.7))
                out.append(f'<path d="M{_f(a[0])},{_f(a[1])} L{_f(b[0])},{_f(b[1])} L{_f(e[0])},{_f(e[1])} L{_f(c[0])},{_f(c[1])} Z" fill="url(#hatch-light)"/>')
    return "\n".join(out)


def _crown_knob() -> str:
    """The screw-down crown: a tube with its thread, and the knurled knob that an effect moves out along x.

    The knob is drawn as a cylinder seen from the side: 18 grip lines round it, the nine that face us are seen,
    crowded toward the top and bottom edges, with a band of light above the middle and a deeper tone below.
    """
    d = DIM
    x0, x1, r = d["crown_x0"], d["crown_x1"], d["crown_r"]
    tube = _rrect(x0 - 0.5, -1.7, 1.75, 3.4, 0.2, fill=CASE, stroke=INK, stroke_width=LW_FINE)
    # the knob covers the thread when it is screwed down and uncovers it as it moves out
    thread = " ".join(f"M{_f(19.27 + 0.2 * i)},-1.7 L{_f(19.27 + 0.2 * i + 0.16)},1.7" for i in range(9))
    threads = f'<path id="w-crown-threads" d="{thread}" stroke="{INK}" stroke-width="0.06" opacity="0.7" fill="none"/>'
    n = 18
    lines = []
    for i in range(n):
        a = i * 2 * math.pi / n
        y, c = r * math.sin(a), math.cos(a)
        lines.append(f'<line id="w-knurl-{i}" x1="19.55" y1="{_f(y)}" x2="22.1" y2="{_f(y)}" stroke="{INK}" '
                     f'stroke-width="{_f(0.05 + 0.07 * max(c, 0.0))}" stroke-linecap="round" opacity="{_f(0.25 + 0.75 * c) if c > 0.04 else 0}"/>')
    bx, bw = x0 + LW / 2, x1 - x0 - LW                       # inside the ink outline of the knob
    bands = (f'<rect x="{_f(bx)}" y="-1.95" width="{_f(bw)}" height="1.32" fill="#FFF8E2" opacity="0.55"/>'
             f'<rect x="{_f(bx)}" y="1.4" width="{_f(bw)}" height="1.75" fill="{GOLD_DEEP}" opacity="0.6"/>')
    knob = (_rrect(x0, -r, x1 - x0, 2 * r, 0.5, fill=GOLD, stroke=INK, stroke_width=LW)
            + f'<clipPath id="knurl-clip">{_rrect(x0, -r + 0.2, x1 - x0, 2 * r - 0.4, 0.4)}</clipPath>'
            + f'<g clip-path="url(#knurl-clip)">{bands}<g id="w-knurl">{"".join(lines)}</g></g>'
            + _rrect(x0 + (x1 - x0) * 0.55, -r + 0.25, (x1 - x0) * 0.45 - 0.2, 2 * r - 0.5, 0.3, fill="url(#hatch-light)"))
    return tube + threads + f'<g id="w-crown-knob">{knob}</g>'


def _bracelet() -> tuple[str, list[tuple[float, float, float, float]]]:
    """The links, and the rectangles (x, y, w, h) that make the bracelet's silhouette for the shadow."""
    d = DIM
    w_lug, w_far, cf, pitch = d["bracelet_w_lug"], d["bracelet_w_far"], d["centre_frac"], d["pitch"]
    gap = 0.24
    out, sil = [], []

    def width(dist):
        u = min(1.0, max(0.0, (dist - 22.0) / 34.0))
        return w_lug + (w_far - w_lug) * u

    for sgn in (-1, 1):
        def y_of(d0, d1):
            return (-d1, d1 - d0) if sgn < 0 else (d0, d1 - d0)
        W = w_lug
        cw = W * cf
        ow = (W - cw) / 2
        y, h = y_of(16.6, 21.9)
        for x in (-W / 2, W / 2 - ow):
            out.append(_rrect(x, y, ow, h, 0.45, fill=LINK_OUTER, stroke=INK, stroke_width=LW))
        out.append(_rrect(W / 2 - ow * 0.55, y, ow * 0.55, h, 0.3, fill="url(#hatch-light)"))
        y, h = y_of(16.6, 24.9)
        out.append(_rrect(-cw / 2, y, cw, h, 0.5, fill=LINK_CENTRE, stroke=INK, stroke_width=LW))
        sil.append((-W / 2, y_of(16.6, 24.9)[0], W, 8.3))
        k = 0
        while True:
            d0 = 22.15 + k * pitch
            if d0 > 52:
                break
            W = width(d0 + pitch / 2)
            cw = W * cf
            ow = (W - cw) / 2
            L = pitch - gap
            y, h = y_of(d0, d0 + L)
            for i, x in enumerate((-W / 2, W / 2 - ow)):
                out.append(_rrect(x, y, ow, h, 0.55, fill=LINK_OUTER, stroke=INK, stroke_width=LW))
                if i == 1:
                    out.append(_rrect(x + ow * 0.42, y + 0.25, ow * 0.58 - 0.2, h - 0.5, 0.3, fill="url(#hatch)"))
                elif k % 2 == 0:
                    out.append(_rrect(x + 0.25, y + h * 0.62, ow - 0.5, h * 0.38 - 0.25, 0.3, fill="url(#hatch-light)"))
            dc = d0 + pitch / 2
            y, h = y_of(dc, dc + L)
            out.append(_rrect(-cw / 2, y, cw, h, 0.55, fill=LINK_CENTRE, stroke=INK, stroke_width=LW))
            out.append(_rrect(-cw / 2 + 0.3, y + h - 1.4, cw - 0.6, 1.15, 0.2, fill="url(#hatch-light)"))
            sil.append((-W / 2, y_of(d0, d0 + pitch)[0], W, pitch))
            k += 1
    return "\n".join(out), sil


def _arc(r: float, a0: float, a1: float) -> str:
    x0, y0 = _pol(r, a0)
    x1, y1 = _pol(r, a1)
    return f"M{_f(x0)},{_f(y0)} A{_f(r)},{_f(r)} 0 {1 if a1 - a0 > 180 else 0} 1 {_f(x1)},{_f(y1)}"


def _bezel() -> str:
    """The domed bezel in yellow gold: a gold ring, a shine that can turn, and the steel rehaut inside."""
    d = DIM
    Rb, Rr = d["bezel_r"], d["rehaut_r"]
    shade = (f'M{_f(_pol(Rb - 0.3, 95)[0])},{_f(_pol(Rb - 0.3, 95)[1])} A{_f(Rb - 0.3)},{_f(Rb - 0.3)} 0 0 1 {_f(_pol(Rb - 0.3, 205)[0])},{_f(_pol(Rb - 0.3, 205)[1])} '
             f'L{_f(_pol(Rr + 0.9, 205)[0])},{_f(_pol(Rr + 0.9, 205)[1])} A{_f(Rr + 0.9)},{_f(Rr + 0.9)} 0 0 0 {_f(_pol(Rr + 0.9, 95)[0])},{_f(_pol(Rr + 0.9, 95)[1])} Z')
    return (f'<circle r="{_f(Rb)}" fill="{GOLD}" stroke="{INK}" stroke-width="{LW}"/>'
            f'<circle r="{_f(Rb - 0.55)}" fill="none" stroke="{GOLD_DEEP}" stroke-width="0.5" opacity="0.6"/>'
            f'<path d="{shade}" fill="url(#hatch)"/>'
            f'<g id="w-bezel-shine"><path d="{_arc(Rb - 1.0, 290, 350)}" fill="none" stroke="#FFF8E2" stroke-width="0.55" stroke-linecap="round" opacity="0.85"/>'
            f'<path d="{_arc(Rb - 1.0, 110, 150)}" fill="none" stroke="#FFF8E2" stroke-width="0.35" stroke-linecap="round" opacity="0.6"/></g>'
            f'<path d="{_arc(Rb - 0.75, 286, 352)}" fill="none" stroke="{INK}" stroke-width="{LW_FINE}" stroke-linecap="round" opacity="0.5"/>'
            f'<circle r="{_f(Rr)}" fill="#DDD8CB" stroke="{INK}" stroke-width="{LW}"/>'
            f'<circle r="{_f((Rr + R) / 2)}" fill="none" stroke="{INK}" stroke-width="0.05" stroke-dasharray="0.5 0.42" opacity="0.4"/>')


def _drops() -> str:
    """Water left on the crystal after the water goes down: fixed places, so every frame agrees."""
    import random
    rnd = random.Random(1926)
    out = []
    for _ in range(26):
        r = 16.0 * math.sqrt(rnd.random())
        a = rnd.random() * 360
        x, y = _pol(r, a)
        s = 0.25 + rnd.random() * 0.7
        out.append(f'<ellipse cx="{_f(x)}" cy="{_f(y)}" rx="{_f(s)}" ry="{_f(s * (0.8 + rnd.random() * 0.4))}" fill="url(#drop)" stroke="{INK}" stroke-width="0.035" stroke-opacity="0.35"/>')
    return "".join(out)


# --------------------------------------------------------------------------- the shadow on the paper
SHADOW_BOX = (-34.0, -60.0, 68.0, 120.0)     # x, y, width, height in watch units
SHADOW_PPU = 10                              # pixels per unit of the picture
SHADOW_SIGMA = 1.2                           # blur, in units
SHADOW_ALPHA = 0.2
_FADE = ((0.0, 0.0), (0.216, 0.0), (0.262, 1.0), (0.738, 1.0), (0.784, 0.0), (1.0, 0.0))   # the stops of #bracelet-fade, y -52..52


def _case_outline(step_deg: float = 2.0) -> list[tuple[float, float]]:
    """The outline of the case as a polygon, read from case_path() itself so the two can never disagree."""
    Rc = DIM["case_r"]
    tok = re.findall(r"[MLAQZ]|-?\d+\.?\d*", case_path())
    pts: list[tuple[float, float]] = []
    k = 0
    while k < len(tok):
        c = tok[k]
        if c in "ML":
            pts.append((float(tok[k + 1]), float(tok[k + 2])))
            k += 3
        elif c == "Q":
            (x0, y0), cx, cy, x1, y1 = pts[-1], *map(float, tok[k + 1:k + 5])
            for j in range(1, 9):
                u = j / 8
                pts.append(((1 - u) ** 2 * x0 + 2 * u * (1 - u) * cx + u * u * x1, (1 - u) ** 2 * y0 + 2 * u * (1 - u) * cy + u * u * y1))
            k += 5
        elif c == "A":                                       # always: radius case_r about the centre, the short way, clockwise
            (x0, y0), x1, y1 = pts[-1], float(tok[k + 6]), float(tok[k + 7])
            assert tok[k + 4] == "0" and tok[k + 5] == "1" and abs(math.hypot(x1, y1) - Rc) < 0.01
            a0, a1 = math.atan2(y0, x0), math.atan2(y1, x1)
            if a1 < a0:
                a1 += 2 * math.pi
            m = max(1, int(math.ceil(math.degrees(a1 - a0) / step_deg)))
            for j in range(1, m + 1):
                a = a0 + (a1 - a0) * j / m
                pts.append((Rc * math.cos(a), Rc * math.sin(a)))
            k += 8
        else:
            k += 1
    return pts


@functools.lru_cache(maxsize=1)
def _shadow_png() -> bytes:
    """The soft shadow of case, bezel and bracelet as a picture: what the blur filter used to compute on every frame."""
    import numpy as np
    from PIL import Image, ImageDraw

    bx, by, bw, bh = SHADOW_BOX
    ss = 4                                                   # drawn four times as large, then averaged
    k = SHADOW_PPU * ss
    W, H = round(bw * SHADOW_PPU), round(bh * SHADOW_PPU)

    def px(p):
        return ((p[0] - bx) * k, (p[1] - by) * k)

    body = Image.new("L", (W * ss, H * ss), 0)
    dr = ImageDraw.Draw(body)
    dr.polygon([px(p) for p in _case_outline()], fill=255)
    rb = DIM["bezel_r"]
    dr.ellipse([px((-rb, -rb)), px((rb, rb))], fill=255)
    brace = Image.new("L", (W * ss, H * ss), 0)
    dr = ImageDraw.Draw(brace)
    for x, y, w, h in _bracelet()[1]:
        dr.rectangle([px((x, y)), px((x + w, y + h))], fill=255)

    def small(im):
        return np.asarray(im.resize((W, H), Image.BOX), np.float64) / 255.0

    # the bracelet fades out along its length exactly as the drawing of it does (mask #bracelet-mask)
    yy = by + (np.arange(H) + 0.5) / SHADOW_PPU
    fade = np.interp((yy + 52.0) / 104.0, [s[0] for s in _FADE], [s[1] for s in _FADE])
    fade[(yy < -54.0) | (yy > 54.0)] = 0.0
    cov = 1.0 - (1.0 - small(body)) * (1.0 - small(brace) * fade[:, None])

    sig = SHADOW_SIGMA * SHADOW_PPU
    rad = int(math.ceil(sig * 4))
    ker = np.exp(-0.5 * (np.arange(-rad, rad + 1) / sig) ** 2)
    ker /= ker.sum()
    for axis in (0, 1):
        pad = [(rad, rad) if a == axis else (0, 0) for a in (0, 1)]
        p = np.pad(cov, pad)
        cov = sum(ker[j] * (p[j:j + H, :] if axis == 0 else p[:, j:j + W]) for j in range(2 * rad + 1))

    rgba = np.empty((H, W, 4), np.uint8)
    rgba[..., :3] = [int(SHADOW[j:j + 2], 16) for j in (1, 3, 5)]
    rgba[..., 3] = np.clip(np.round(cov * SHADOW_ALPHA * 255.0), 0, 255).astype(np.uint8)
    out = io.BytesIO()
    Image.fromarray(rgba).save(out, "PNG", optimize=True)
    return out.getvalue()


def _shadow() -> str:
    bx, by, bw, bh = SHADOW_BOX
    return (f'<g id="w-shadow" transform="translate(1.1,1.35)"><image x="{_f(bx)}" y="{_f(by)}" width="{_f(bw)}" height="{_f(bh)}" '
            f'preserveAspectRatio="none" href="data:image/png;base64,{base64.b64encode(_shadow_png()).decode()}"/></g>')


def watch() -> str:
    links, _ = _bracelet()
    cp = case_path()
    shadow = _shadow()
    return f"""<g id="w">
{shadow}
<g id="w-bracelet" mask="url(#bracelet-mask)"><g filter="url(#ink-wobble)">{links}</g></g>
<g id="w-case">
  <g filter="url(#ink-wobble)"><path d="{cp}" fill="{CASE}" stroke="{INK}" stroke-width="{LW}" stroke-linejoin="round"/>
  {_lug_lines()}</g>
  {_crown_knob()}
  <g filter="url(#ink-wobble-b)" opacity="0.38"><path d="{cp}" fill="none" stroke="{INK}" stroke-width="0.07" stroke-linejoin="round"/></g>
</g>
<g id="w-bezel">{_bezel()}</g>
<g id="w-dial">
  <g clip-path="url(#dial-clip)">{_sunray()}</g>
  <circle r="{_f(R)}" fill="none" stroke="{INK}" stroke-width="{LW_FINE}"/>
  <g id="w-furniture">{_furniture()}</g>
  <g id="w-six-hi" opacity="0">{_rrect(-3.0, 13.45, 6.0, 1.15, 0.5, fill="none", stroke="#FFFFFF", stroke_width=0.16)}</g>
  <circle r="0.9" fill="{GOLD}" stroke="{INK}" stroke-width="0.06"/>
</g>
<g id="w-hands">{_hands()}</g>
<g id="w-drops" opacity="0">{_drops()}</g>
</g>"""
