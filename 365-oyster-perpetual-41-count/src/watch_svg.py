"""The Oyster Perpetual 41 with the Jubilee-motif dial, as a drawing in SVG.

Case, bezel and bracelet are inked on paper like the rest of the series.  The dial is the subject of
this film, so it is drawn in full: every square of the motif with the letter and the two colours measured
from Rolex's catalogue image (assets/dial_tiles.json, tools/measure_dial.py).  The image itself is not used.

Units: the dial's radius is 15, so one square of the motif is 2.5.  Origin at the dial centre, y down.
Proportions of case, bezel, crown, lugs, markers and lettering were read off Rolex's catalogue images of
m134300-0010; they are proportions of a drawing, not dimensions of the watch.

    defs(), watch(tiles, words) -> SVG markup

Ids:  w-hands (w-hand-hour, w-hand-min, w-hand-sec rotate about the origin), w-veil, w-name-hi,
      wd-a0 .. wd-a9 (words across), wd-d0 .. wd-d9 (words down).
"""
from __future__ import annotations

import math

INK = "#151914"
CREAM = "#F6F2E8"
CASE = "#F3EFE5"
LINK_OUTER = "#EBE5D9"
LINK_CENTRE = "#FAF8F2"
METAL = "#D9D4C7"
SHADOW = "#5C4E38"
PAPER = "#EBE6DC"

R = 15.0            # dial
T = 2.5             # one square
LW = 0.17
LW_FINE = 0.075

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
<filter id="soft-shadow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="1.2"/></filter>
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
"""


# --------------------------------------------------------------------------- the motif
def letter(L: str, fig: str) -> str:
    """The figure of one square, in a unit square.  tools/measure_dial.py fits the same shapes to the image."""
    if L == "R":
        return (f'<path fill="{fig}" fill-rule="evenodd" d="M0,0 H0.7 A0.3,0.3 0 0 1 0.7,0.6 H0 Z M0,0.2 H0.7 A0.1,0.1 0 0 1 0.7,0.4 H0 Z"/>'
                f'<path fill="{fig}" d="M0,0.59 H0.2 V1 H0 Z M0.5,0.59 H0.72 L1,1 H0.78 Z"/>')
    if L == "O":
        return f'<circle cx="0.5" cy="0.5" r="0.3" fill="{fig}"/>'
    if L == "L":
        return f'<path fill="{fig}" d="M0,0 H0.2 V0.8 H1 V1 H0 Z"/>'
    if L == "E":
        return f'<path fill="{fig}" d="M0.2,0.2 H1 V0.4 H0.2 Z M0.2,0.6 H1 V0.8 H0.2 Z"/>'
    if L == "X":
        return f'<path fill="{fig}" d="M0,0 H0.18 L1,0.82 V1 H0.82 L0,0.18 Z M1,0 V0.18 L0.18,1 H0 V0.82 L0.82,0 Z"/>'
    raise ValueError(L)


def square(t: dict, pal: dict) -> str:
    g, fg = pal[t["ground"]], pal[t["figure"]]
    return (f'<g transform="translate({_f(t["c"] * T)},{_f(t["r"] * T)}) scale({T})">'
            f'<rect x="-0.004" y="-0.004" width="1.008" height="1.008" fill="{g}"/>{letter(t["letter"], fg)}</g>')


def _cells(w: dict) -> list[tuple[int, int]]:
    return [(w["line"], w["start"] + k) if w["way"] == "across" else (w["start"] + k, w["line"]) for k in range(5)]


def word_groups(tiles: dict, words: dict) -> tuple[str, str]:
    """One group per counted word: its five squares again (to stand out of the veil) and a frame.

    The numbers are returned separately: they go above the markers.
    """
    by = {(t["r"], t["c"]): t for t in tiles["tiles"]}
    pal = tiles["palette"]
    out, badges = [], []
    n = {"across": 0, "down": 0}
    for w in words["counted"]:
        k = n[w["way"]]
        n[w["way"]] += 1
        cells = _cells(w)
        r0, c0 = cells[0]
        wd, ht = (5 * T, T) if w["way"] == "across" else (T, 5 * T)
        sq = "".join(square(by[rc], pal) for rc in cells)
        inset = 0.1
        frame = (_rrect(c0 * T + inset, r0 * T + inset, wd - 2 * inset, ht - 2 * inset, 0.22, fill="none", stroke=INK, stroke_width=0.5)
                 + _rrect(c0 * T + inset, r0 * T + inset, wd - 2 * inset, ht - 2 * inset, 0.22, fill="none", stroke="#FFFFFF", stroke_width=0.26))
        bx, by_ = (c0 * T, r0 * T + T / 2) if w["way"] == "across" else (c0 * T + T / 2, r0 * T)
        badges.append(f'<g id="wb-{w["way"][0]}{k}" opacity="0" data-at="translate({_f(bx)},{_f(by_)})" transform="translate({_f(bx)},{_f(by_)})"><circle r="0.95" fill="{INK}" stroke="#FFFFFF" stroke-width="0.14"/>'
                      f'<text x="0" y="0.46" text-anchor="middle" font-family="JetBrains Mono" font-weight="800" font-size="1.25" fill="#FFFFFF">{k + 1}</text></g>')
        out.append(f'<g id="wd-{w["way"][0]}{k}" opacity="0"><g clip-path="url(#dial-clip)">{sq}</g>{frame}</g>')
    return "\n".join(out), "\n".join(badges)


# --------------------------------------------------------------------------- what sits on the dial
def _baton(h: int, r0: float, r1: float, w: float, dx: float = 0.0) -> str:
    """An applied marker: metal surround with a white fill, pointing at hour h."""
    rim = 0.14
    return (f'<g transform="rotate({h * 30})">'
            f'{_rrect(dx - w / 2 + 0.1, -r1 + 0.14, w, r1 - r0, 0.08, fill=INK, opacity=0.32)}'
            f'{_rrect(dx - w / 2, -r1, w, r1 - r0, 0.08, fill=METAL, stroke=INK, stroke_width=0.055)}'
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
    return (f'<g fill="#FFFFFF" stroke="{INK}" stroke-width="0.07" stroke-linejoin="round"><path d="{d}"/>{balls}'
            f'<ellipse cx="0" cy="-10.22" rx="0.86" ry="0.36"/><ellipse cx="0" cy="-10.22" rx="0.5" ry="0.15" fill="{INK}" stroke="none" opacity="0.55"/></g>')


def _text(y: float, s: str, size: float, width: float, weight: int = 800, tid: str = "") -> str:
    i = f' id="{tid}"' if tid else ""
    return (f'<text{i} x="0" y="{_f(y)}" text-anchor="middle" font-family="JetBrains Mono" font-weight="{weight}" font-size="{_f(size)}" '
            f'textLength="{_f(width)}" lengthAdjust="spacingAndGlyphs" fill="#FFFFFF" stroke="{INK}" stroke-opacity="0.5" stroke-width="0.1" '
            f'paint-order="stroke" stroke-linejoin="round">{s}</text>')


def _furniture() -> str:
    parts = []
    dashes = []
    for m in range(60):
        if m % 5:
            x0, y0 = _pol(0.912 * R, m * 6)
            x1, y1 = _pol(0.963 * R, m * 6)
            dashes.append(f"M{_f(x0)},{_f(y0)} L{_f(x1)},{_f(y1)}")
    parts.append(f'<path d="{" ".join(dashes)}" stroke="#FFFFFF" stroke-width="0.15" fill="none"/>')
    for h in range(12):
        if h != 6:
            parts.append(f'<g transform="rotate({h * 30})">{_rrect(-0.375, -0.965 * R, 0.75, 0.75, 0.07, fill="#FFFFFF", stroke=INK, stroke_width=0.045)}</g>')
    for h in (1, 2, 4, 5, 7, 8, 10, 11):
        parts.append(_baton(h, 0.62 * R, 0.876 * R, 0.96))
    for h in (3, 6, 9):
        parts.append(_baton(h, 0.60 * R, 0.88 * R, 1.02, -0.63))
        parts.append(_baton(h, 0.60 * R, 0.88 * R, 1.02, 0.63))
    parts.append(_crown())
    parts.append(f'<g id="w-name">{_text(-0.404 * R, "ROLEX", 1.02, 5.3)}</g>')
    parts.append(_text(-0.33 * R, "OYSTER PERPETUAL", 0.82, 9.5, 700))
    parts.append(_text(0.372 * R, "SUPERLATIVE CHRONOMETER", 0.62, 9.1, 700))
    parts.append(_text(0.432 * R, "OFFICIALLY CERTIFIED", 0.62, 7.1, 700))
    parts.append(_text(0.948 * R, "SWISS  MADE", 0.4, 4.6, 700))
    return "\n".join(parts)


def _hand(hid: str, length: float, width: float, tail: float) -> str:
    rim = 0.13
    return (f'<g id="{hid}">'
            f'{_rrect(-width / 2 + 0.16, -length + 0.2, width, length + tail, 0.1, fill=INK, opacity=0.3)}'
            f'{_rrect(-width / 2, -length, width, length + tail, 0.1, fill=METAL, stroke=INK, stroke_width=0.06)}'
            f'{_rrect(-width / 2 + rim, -length + rim + 0.1, width - 2 * rim, length * 0.62, 0.05, fill="#FFFFFF")}'
            f'{_rrect(-width / 2 + rim, -length * 0.36, width - 2 * rim, length * 0.36 + tail - rim, 0.05, fill=INK)}</g>')


def _hands() -> str:
    sec = (f'<g id="w-hand-sec"><rect x="-0.06" y="{_f(-0.93 * R)}" width="0.12" height="{_f(0.93 * R + 4.2)}" fill="{METAL}" stroke="{INK}" stroke-width="0.035"/>'
           f'<circle cx="0" cy="3.4" r="0.42" fill="{METAL}" stroke="{INK}" stroke-width="0.05"/></g>')
    return (f'{_hand("w-hand-hour", 0.58 * R, 1.12, 1.7)}{_hand("w-hand-min", 0.93 * R, 0.86, 1.7)}{sec}'
            f'<circle r="0.62" fill="{METAL}" stroke="{INK}" stroke-width="0.06"/><circle r="0.2" fill="{INK}"/>')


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
    d = DIM
    x0, x1, r = d["crown_x0"], d["crown_x1"], d["crown_r"]
    parts = [_rrect(x0 - 0.5, -1.7, 1.0, 3.4, 0.2, fill=CASE, stroke=INK, stroke_width=LW_FINE),
             _rrect(x0, -r, x1 - x0, 2 * r, 0.5, fill=CASE, stroke=INK, stroke_width=LW)]
    n = 7
    for i in range(1, n):
        y = -r + 2 * r * i / n
        parts.append(f'<line x1="{_f(x0 + 0.3)}" y1="{_f(y)}" x2="{_f(x1 - 0.3)}" y2="{_f(y)}" stroke="{INK}" stroke-width="{LW_FINE}" stroke-linecap="round"/>')
    parts.append(_rrect(x0 + (x1 - x0) * 0.55, -r + 0.25, (x1 - x0) * 0.45 - 0.2, 2 * r - 0.5, 0.3, fill="url(#hatch-light)"))
    return "\n".join(parts)


def _bracelet() -> tuple[str, str]:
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
    silhouette = " ".join(f"M{_f(x)},{_f(y)} h{_f(w)} v{_f(h)} h{_f(-w)} Z" for x, y, w, h in sil)
    return "\n".join(out), silhouette


def _arc(r: float, a0: float, a1: float) -> str:
    x0, y0 = _pol(r, a0)
    x1, y1 = _pol(r, a1)
    return f"M{_f(x0)},{_f(y0)} A{_f(r)},{_f(r)} 0 {1 if a1 - a0 > 180 else 0} 1 {_f(x1)},{_f(y1)}"


def _bezel() -> str:
    d = DIM
    Rb, Rr = d["bezel_r"], d["rehaut_r"]
    shade = (f'M{_f(_pol(Rb - 0.3, 95)[0])},{_f(_pol(Rb - 0.3, 95)[1])} A{_f(Rb - 0.3)},{_f(Rb - 0.3)} 0 0 1 {_f(_pol(Rb - 0.3, 205)[0])},{_f(_pol(Rb - 0.3, 205)[1])} '
             f'L{_f(_pol(Rr + 0.9, 205)[0])},{_f(_pol(Rr + 0.9, 205)[1])} A{_f(Rr + 0.9)},{_f(Rr + 0.9)} 0 0 0 {_f(_pol(Rr + 0.9, 95)[0])},{_f(_pol(Rr + 0.9, 95)[1])} Z')
    return (f'<circle r="{_f(Rb)}" fill="{CASE}" stroke="{INK}" stroke-width="{LW}"/>'
            f'<path d="{shade}" fill="url(#hatch-light)"/>'
            f'<path d="{_arc(Rb - 0.75, 286, 352)}" fill="none" stroke="{INK}" stroke-width="{LW_FINE}" stroke-linecap="round" opacity="0.7"/>'
            f'<path d="{_arc(Rr + 0.55, 110, 190)}" fill="none" stroke="{INK}" stroke-width="{LW_FINE}" stroke-linecap="round" opacity="0.7"/>'
            f'<circle r="{_f(Rr)}" fill="#DDD8CB" stroke="{INK}" stroke-width="{LW}"/>'
            f'<circle r="{_f((Rr + R) / 2)}" fill="none" stroke="{INK}" stroke-width="0.05" stroke-dasharray="0.5 0.42" opacity="0.4"/>')


def watch(tiles: dict, words: dict) -> str:
    pal = tiles["palette"]
    links, sil = _bracelet()
    cp = case_path()
    shadow = (f'<g id="w-shadow" transform="translate(1.1,1.35)" opacity="0.2" filter="url(#soft-shadow)" fill="{SHADOW}">'
              f'<path d="{cp}"/><circle r="{_f(DIM["bezel_r"])}"/><g mask="url(#bracelet-mask)"><path d="{sil}"/></g></g>')
    squares = "".join(square(t, pal) for t in tiles["tiles"])
    lit, numbers = word_groups(tiles, words)
    return f"""<g id="w">
{shadow}
<g id="w-bracelet" mask="url(#bracelet-mask)"><g filter="url(#ink-wobble)">{links}</g></g>
<g id="w-case">
  <g filter="url(#ink-wobble)"><path d="{cp}" fill="{CASE}" stroke="{INK}" stroke-width="{LW}" stroke-linejoin="round"/>
  {_lug_lines()}{_crown_knob()}</g>
  <g filter="url(#ink-wobble-b)" opacity="0.38"><path d="{cp}" fill="none" stroke="{INK}" stroke-width="0.07" stroke-linejoin="round"/></g>
</g>
<g id="w-bezel">{_bezel()}</g>
<g id="w-dial">
  <circle r="{_f(R)}" fill="{pal['navy']}"/>
  <g clip-path="url(#dial-clip)">{squares}</g>
  <circle id="w-veil" r="{_f(R)}" fill="{PAPER}" opacity="0"/>
  {lit}
  <circle r="{_f(R)}" fill="none" stroke="{INK}" stroke-width="{LW_FINE}"/>
  <g id="w-furniture">{_furniture()}</g>
  <g id="w-name-hi" opacity="0">{_rrect(-3.35, -0.404 * R - 1.2, 6.7, 1.75, 0.35, fill="none", stroke=INK, stroke_width=0.5)}{_rrect(-3.35, -0.404 * R - 1.2, 6.7, 1.75, 0.35, fill="none", stroke="#FFFFFF", stroke_width=0.26)}</g>
  <circle r="0.9" fill="{METAL}" stroke="{INK}" stroke-width="0.06"/>
  {numbers}
</g>
<g id="w-hands">{_hands()}</g>
</g>"""
