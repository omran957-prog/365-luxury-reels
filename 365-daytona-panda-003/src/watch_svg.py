"""The Cosmograph Daytona 126500LN, white dial ("Panda"), as a drawing in SVG.

Same hand as the rest of the series: case, bezel and bracelet inked on paper.  Positions of the three sub-dials,
the markers and the lettering were measured on Rolex's catalogue image of m126500ln-0001 and redrawn; the image
itself is not used.  Units: the dial's radius is 15.

    defs(), watch() -> SVG markup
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



def _baton(h: int, r0: float, r1: float, w: float, dx: float = 0.0) -> str:
    """An applied marker: metal surround with a white fill, pointing at hour h."""
    rim = 0.14
    return (f'<g transform="rotate({h * 30})">'
            f'{_rrect(dx - w / 2 + 0.1, -r1 + 0.14, w, r1 - r0, 0.08, fill=INK, opacity=0.32)}'
            f'{_rrect(dx - w / 2, -r1, w, r1 - r0, 0.08, fill=METAL, stroke=INK, stroke_width=0.055)}'
            f'{_rrect(dx - w / 2 + rim, -r1 + rim, w - 2 * rim, r1 - r0 - 2 * rim, 0.04, fill="#FFFFFF")}</g>')



def _text(y: float, s: str, size: float, width: float, weight: int = 800, tid: str = "") -> str:
    """Printing on the white dial: plain ink."""
    i = f' id="{tid}"' if tid else ""
    return (f'<text{i} x="0" y="{_f(y)}" text-anchor="middle" font-family="JetBrains Mono" font-weight="{weight}" font-size="{_f(size)}" '
            f'textLength="{_f(width)}" lengthAdjust="spacingAndGlyphs" fill="{INK}">{s}</text>')


def _hand(hid: str, length: float, width: float, tail: float) -> str:
    rim = 0.13
    return (f'<g id="{hid}">'
            f'{_rrect(-width / 2 + 0.16, -length + 0.2, width, length + tail, 0.1, fill=INK, opacity=0.3)}'
            f'{_rrect(-width / 2, -length, width, length + tail, 0.1, fill=METAL, stroke=INK, stroke_width=0.06)}'
            f'{_rrect(-width / 2 + rim, -length + rim + 0.1, width - 2 * rim, length * 0.62, 0.05, fill="#FFFFFF")}'
            f'{_rrect(-width / 2 + rim, -length * 0.36, width - 2 * rim, length * 0.36 + tail - rim, 0.05, fill=INK)}</g>')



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



# --------------------------------------------------------------------------- the Daytona dial
# Positions were measured on Rolex's catalogue image of m126500ln-0001 (dial radius 449.5 px = 15 units).
SUB = {"hr": (-7.16, -0.9), "min": (7.16, -0.9), "sec": (0.0, 7.2)}     # left, right, bottom
SUB_OUT, SUB_IN = 4.74, 3.46
RED = "#C0281C"


def _sub_ring(key: str) -> str:
    """One sub-dial: black ring with its scale and numerals, white centre."""
    cx, cy = SUB[key]
    ticks, nums = [], []
    if key == "sec":
        n, major, labels = 60, 5, {0: "60", 20: "20", 40: "40"}
        step = 6.0
    elif key == "min":
        n, major, labels = 30, 5, {0: "30", 10: "10", 20: "20"}
        step = 12.0
    else:
        n, major, labels = 12, 1, {0: "12", 3: "3", 6: "6", 9: "9"}
        step = 30.0
    rt = (SUB_OUT + SUB_IN) / 2
    for i in range(n):
        a = i * step
        if i in labels:
            continue
        if key == "sec" and i % 10:                         # the seconds ring carries one mark every ten seconds
            continue
        r0 = SUB_IN + 0.08
        r1 = SUB_IN + (0.62 if (i % major == 0 or key == "sec") else 0.34)
        x0, y0 = _pol(r0, a)
        x1, y1 = _pol(r1, a)
        ticks.append(f"M{_f(x0)},{_f(y0)} L{_f(x1)},{_f(y1)}")
    for i, s in labels.items():
        a = i * step
        x, y = _pol(rt + 0.02, a)
        y += 0.08
        rot = 0.0 if (key == "hr" and i in (0, 6)) else a
        nums.append(f'<text x="{_f(x)}" y="{_f(y + 0.3)}" text-anchor="middle" font-family="JetBrains Mono" font-weight="800" '
                    f'font-size="1.2" fill="#FFFFFF" transform="rotate({_f(rot)},{_f(x)},{_f(y)})">{s}</text>')
    return (f'<g id="w-sub-{key}-ring" transform="translate({_f(cx)},{_f(cy)})">'
            f'<circle r="{_f(SUB_OUT + 0.1)}" fill="{INK}" opacity="0.22" transform="translate(0.12,0.16)"/>'
            f'<circle r="{_f(SUB_OUT)}" fill="{INK}"/>'
            + "".join(f'<circle r="{_f(SUB_IN + 0.09 + 0.085 * i)}" fill="none" stroke="#FFFFFF" stroke-width="0.022" opacity="0.22"/>' for i in range(14))
            + f'<circle r="{_f(SUB_IN)}" fill="#FFFFFF" stroke="{INK}" stroke-width="0.07"/>'
            f'<path d="{" ".join(ticks)}" stroke="#FFFFFF" stroke-width="0.11" fill="none" stroke-linecap="butt"/>'
            f'{"".join(nums)}</g>')


def _needle(hid: str, key: str, length: float, tail: float = 0.9) -> str:
    cx, cy = SUB[key]
    return (f'<g transform="translate({_f(cx)},{_f(cy)})"><g id="{hid}">'
            f'<rect x="-0.11" y="{_f(-length)}" width="0.22" height="{_f(length + tail)}" fill="{METAL}" stroke="{INK}" stroke-width="0.05"/>'
            f'<circle r="0.3" fill="{METAL}" stroke="{INK}" stroke-width="0.06"/></g><circle r="0.1" fill="{INK}"/></g>')


def _pencil(h: int, r0: float, r1: float, w: float) -> str:
    """An applied hour marker as on the Daytona dial: a bar with a flat outer end and a point towards the centre."""
    tip = w * 0.85
    pts = [(-w / 2, -r1), (w / 2, -r1), (w / 2, -r0 - tip), (0, -r0), (-w / 2, -r0 - tip)]
    d = "M" + " L".join(f"{_f(x)},{_f(y)}" for x, y in pts) + " Z"
    k = 0.16
    pin = [(-w / 2 + k, -r1 + k), (w / 2 - k, -r1 + k), (w / 2 - k, -r0 - tip + k * 0.4), (0, -r0 - k * 1.3), (-w / 2 + k, -r0 - tip + k * 0.4)]
    di = "M" + " L".join(f"{_f(x)},{_f(y)}" for x, y in pin) + " Z"
    return (f'<g transform="rotate({h * 30})">'
            f'<path d="{d}" fill="{INK}" opacity="0.28" transform="translate(0.1,0.14)"/>'
            f'<path d="{d}" fill="{METAL}" stroke="{INK}" stroke-width="0.06" stroke-linejoin="round"/>'
            f'<path d="{di}" fill="#FFFFFF" stroke="{INK}" stroke-width="0.025" stroke-opacity="0.5" stroke-linejoin="round"/></g>')


def _block(h: int, r0: float, r1: float, w: float) -> str:
    """The short rectangular markers at 3, 6 and 9."""
    rim = 0.15
    return (f'<g transform="rotate({h * 30})">'
            f'{_rrect(-w / 2 + 0.1, -r1 + 0.14, w, r1 - r0, 0.16, fill=INK, opacity=0.28)}'
            f'{_rrect(-w / 2, -r1, w, r1 - r0, 0.16, fill=METAL, stroke=INK, stroke_width=0.06)}'
            f'{_rrect(-w / 2 + rim, -r1 + rim, w - 2 * rim, r1 - r0 - 2 * rim, 0.08, fill="#FFFFFF", stroke=INK, stroke_width=0.025, stroke_opacity=0.5)}</g>')


def _crown() -> str:
    """The coronet at 12: five prongs with a ball at each tip on an oval base, drawn as a line drawing."""
    base = (0.0, -11.35)
    tips = [(-1.5, -13.0), (-0.78, -13.75), (0.0, -14.05), (0.78, -13.75), (1.5, -13.0)]
    feet = [(-0.62, -11.75), (-0.3, -11.85), (0.0, -11.88), (0.3, -11.85), (0.62, -11.75)]
    prongs = []
    for (tx, ty), (fx, fy) in zip(tips, feet):
        nx, ny = ty - fy, -(tx - fx)
        n = (nx * nx + ny * ny) ** 0.5
        ux, uy = nx / n, ny / n
        wb, wt = 0.2, 0.08
        prongs.append(f"M{_f(fx - ux * wb)},{_f(fy - uy * wb)} L{_f(tx - ux * wt)},{_f(ty - uy * wt)} L{_f(tx + ux * wt)},{_f(ty + uy * wt)} L{_f(fx + ux * wb)},{_f(fy + uy * wb)} Z")
    balls = "".join(f'<circle cx="{_f(x)}" cy="{_f(y - 0.05)}" r="0.24"/>' for x, y in tips)
    return (f'<g fill="{METAL}" stroke="{INK}" stroke-width="0.06" stroke-linejoin="round">'
            f'<path d="{" ".join(prongs)}"/>{balls}'
            f'<path d="M-0.95,-11.75 Q0,-12.25 0.95,-11.75 L0.75,-11.2 Q0,-11.5 -0.75,-11.2 Z"/>'
            f'<ellipse cx="0" cy="{_f(base[1])}" rx="0.78" ry="0.32"/><ellipse cx="0" cy="{_f(base[1])}" rx="0.46" ry="0.14" fill="#FFFFFF" stroke-width="0.04"/></g>')


def _furniture() -> str:
    parts = []
    fine, sec, fat = [], [], []
    for k in range(300):                                    # fifths of a second, as on the dial
        a = k * 1.2
        if k % 25 == 0:
            r0, r1, lst = 0.925, 0.978, fat
        elif k % 5 == 0:
            r0, r1, lst = 0.935, 0.978, sec
        else:
            r0, r1, lst = 0.955, 0.978, fine
        x0, y0 = _pol(r0 * R, a)
        x1, y1 = _pol(r1 * R, a)
        lst.append(f"M{_f(x0)},{_f(y0)} L{_f(x1)},{_f(y1)}")
    parts.append(f'<path d="{" ".join(fine)}" stroke="{INK}" stroke-width="0.035" fill="none" opacity="0.8"/>')
    parts.append(f'<path d="{" ".join(sec)}" stroke="{INK}" stroke-width="0.065" fill="none"/>')
    parts.append(f'<path d="{" ".join(fat)}" stroke="{INK}" stroke-width="0.13" fill="none"/>')
    for h in (1, 2, 4, 5, 7, 8, 10, 11):
        parts.append(_pencil(h, 0.735 * R, 0.915 * R, 0.9))
    for h in (3, 9):
        parts.append(_block(h, 0.832 * R, 0.915 * R, 1.05))
    parts.append(_block(6, 0.85 * R, 0.915 * R, 0.8))
    parts.append(_crown())
    for key in SUB:
        parts.append(_sub_ring(key))
    parts.append(f'<g id="w-name">{_text(-0.63 * R, "ROLEX", 1.1, 5.7)}</g>')
    parts.append(_text(-0.56 * R, "OYSTER PERPETUAL", 0.68, 8.0, 700))
    parts.append(_text(-0.49 * R, "SUPERLATIVE CHRONOMETER", 0.6, 9.6, 700))
    parts.append(_text(-0.427 * R, "OFFICIALLY CERTIFIED", 0.6, 7.3, 700))
    parts.append(_text(-0.37 * R, "COSMOGRAPH", 0.66, 6.1, 800))
    cx, cy = SUB["sec"]
    ra = SUB_OUT + 0.42
    parts.append(f'<path id="daytona-arc" d="M{_f(cx + ra * math.sin(math.radians(-48)))},{_f(cy - ra * math.cos(math.radians(-48)))} '
                 f'A{_f(ra)},{_f(ra)} 0 0 1 {_f(cx + ra * math.sin(math.radians(48)))},{_f(cy - ra * math.cos(math.radians(48)))}" fill="none"/>')
    parts.append(f'<text font-family="JetBrains Mono" font-weight="800" font-size="0.78" fill="{RED}" letter-spacing="0.05">'
                 f'<textPath href="#daytona-arc" startOffset="50%" text-anchor="middle">DAYTONA</textPath></text>')
    parts.append(f'<text x="-1.45" y="{_f(0.935 * R)}" text-anchor="middle" font-family="JetBrains Mono" font-weight="700" font-size="0.4" fill="{INK}">SWISS</text>')
    parts.append(f'<text x="1.45" y="{_f(0.935 * R)}" text-anchor="middle" font-family="JetBrains Mono" font-weight="700" font-size="0.4" fill="{INK}">MADE</text>')
    return "\n".join(parts)


def _hands() -> str:
    """Hour, minute and the centre seconds hand of the chronograph; the three sub-dial hands are drawn with their dials."""
    chrono = (f'<g id="w-hand-chrono"><rect x="-0.07" y="{_f(-0.93 * R)}" width="0.14" height="{_f(0.93 * R + 4.4)}" fill="{METAL}" stroke="{INK}" stroke-width="0.04"/>'
              f'<rect x="-0.07" y="{_f(-0.93 * R)}" width="0.14" height="{_f(0.2 * R)}" fill="{RED}" stroke="none"/>'
              f'<circle cx="0" cy="3.5" r="0.42" fill="{METAL}" stroke="{INK}" stroke-width="0.05"/>'
              f'<g id="w-hi-hand" opacity="0"><rect x="-0.3" y="{_f(-0.93 * R - 0.2)}" width="0.6" height="{_f(0.93 * R + 4.9)}" rx="0.3" fill="none" stroke="#FFFFFF" stroke-width="0.34"/>'
              f'<rect x="-0.3" y="{_f(-0.93 * R - 0.2)}" width="0.6" height="{_f(0.93 * R + 4.9)}" rx="0.3" fill="none" stroke="{BLUE}" stroke-width="0.16"/></g></g>')
    return (f'{_hand("w-hand-hour", 0.5 * R, 1.1, 1.7)}{_hand("w-hand-min", 0.8 * R, 0.84, 1.7)}{chrono}'
            f'<circle r="0.62" fill="{METAL}" stroke="{INK}" stroke-width="0.06"/><circle r="0.2" fill="{INK}"/>')


def _sub_hands() -> str:
    return (_needle("w-sub-hr", "hr", 3.0) + _needle("w-sub-min", "min", 3.0) + _needle("w-sub-sec", "sec", 3.1))


# --------------------------------------------------------------------------- crown, guard, pushers
def _crown_knob() -> str:
    d = DIM
    x0, x1, r = d["crown_x0"], d["crown_x1"], d["crown_r"]
    guard = _rrect(x0 - 1.0, -4.3, 2.9, 8.6, 0.7, fill=CASE, stroke=INK, stroke_width=LW)
    out = [guard, _rrect(x0 + 1.5, -r + 0.2, x1 - x0 - 0.9, 2 * r - 0.4, 0.5, fill=CASE, stroke=INK, stroke_width=LW)]
    for i in range(1, 7):
        y = -r + 0.2 + (2 * r - 0.4) * i / 7
        out.append(f'<line x1="{_f(x0 + 1.8)}" y1="{_f(y)}" x2="{_f(x1 - 0.3)}" y2="{_f(y)}" stroke="{INK}" stroke-width="{LW_FINE}" stroke-linecap="round"/>')
    out.append(_rrect(x0 - 0.7, -3.9, 1.1, 7.8, 0.4, fill="url(#hatch-light)"))
    return "\n".join(out)


def _pusher(pid: str, sign: int) -> str:
    """A pusher at 2 or 4 o'clock: a round button on a screw-down tube (id, so the film can press it)."""
    a = 21 * sign
    return (f'<g transform="rotate({a})"><g id="{pid}">'
            f'{_rrect(18.4, -1.55, 2.8, 3.1, 0.35, fill=CASE, stroke=INK, stroke_width=LW)}'
            f'{_rrect(21.0, -1.9, 1.5, 3.8, 0.45, fill=CASE, stroke=INK, stroke_width=LW)}'
            f'<line x1="21.75" y1="-1.3" x2="21.75" y2="1.3" stroke="{INK}" stroke-width="{LW_FINE}"/>'
            f'{_rrect(18.5, 0.0, 2.4, 1.45, 0.3, fill="url(#hatch-light)")}</g></g>')


# --------------------------------------------------------------------------- the bezel with the tachymetre
TACHY = [400, 300, 240, 200, 180, 140, 130, 120, 110, 100, 90, 85, 80, 75, 70, 65, 60]


def _tachy_angle(n: float) -> float:
    return 21600.0 / n          # a unit per hour: 3600 / n seconds for one unit, 6 degrees to the second


def _bezel() -> str:
    d = DIM
    Rb, Rr = d["bezel_r"], d["rehaut_r"]
    ring_o, ring_i = Rb - 0.28, Rr + 0.1
    ring = (f'<path fill="{INK}" fill-rule="evenodd" d="M{_f(ring_o)},0 A{_f(ring_o)},{_f(ring_o)} 0 1 0 {_f(-ring_o)},0 A{_f(ring_o)},{_f(ring_o)} 0 1 0 {_f(ring_o)},0 Z '
            f'M{_f(ring_i)},0 A{_f(ring_i)},{_f(ring_i)} 0 1 1 {_f(-ring_i)},0 A{_f(ring_i)},{_f(ring_i)} 0 1 1 {_f(ring_i)},0 Z"/>')
    ticks = []
    for n in list(range(60, 140, 5)) + list(range(140, 200, 10)) + list(range(200, 401, 20)):
        a = _tachy_angle(n)
        x0, y0 = _pol(ring_i + 0.12, a)
        x1, y1 = _pol(ring_i + 0.55, a)
        ticks.append(f"M{_f(x0)},{_f(y0)} L{_f(x1)},{_f(y1)}")
    nums = []
    for n in TACHY:
        a = _tachy_angle(n)
        x, y = _pol(18.0, a)
        nums.append(f'<text x="{_f(x)}" y="{_f(y + 0.33)}" text-anchor="middle" font-family="JetBrains Mono" font-weight="800" font-size="0.98" '
                    f'fill="#FFFFFF" transform="rotate({_f(a)},{_f(x)},{_f(y)})">{n}</text>')
    shine = (f'<path d="{_arc(Rb - 0.55, 292, 350)}" fill="none" stroke="#FFFFFF" stroke-width="0.11" stroke-linecap="round" opacity="0.5"/>')
    upr = (f'<path id="tachy-arc" d="{_arc(17.55, 8, 50)}" fill="none"/>'
           f'<text font-family="JetBrains Mono" font-weight="800" font-size="0.62" fill="#FFFFFF" letter-spacing="0.08">'
           f'<textPath href="#tachy-arc" startOffset="50%" text-anchor="middle">UNITS PER HOUR</textPath></text>')
    return (f'<circle r="{_f(Rb)}" fill="{CASE}" stroke="{INK}" stroke-width="{LW}"/>{ring}'
            f'<path d="{" ".join(ticks)}" stroke="#FFFFFF" stroke-width="0.1" fill="none"/>{"".join(nums)}{upr}{shine}'
            f'<circle r="{_f(Rr)}" fill="#DDD8CB" stroke="{INK}" stroke-width="{LW}"/>'
            f'<circle r="{_f((Rr + R) / 2)}" fill="none" stroke="{INK}" stroke-width="0.05" stroke-dasharray="0.5 0.42" opacity="0.4"/>'
            f'<g id="w-bezel-hi" opacity="0"><circle r="{_f(Rb - 0.14)}" fill="none" stroke="#FFFFFF" stroke-width="0.34"/>'
            f'<circle r="{_f(Rb - 0.14)}" fill="none" stroke="{BLUE}" stroke-width="0.16"/></g>')


BLUE = "#27488A"


def watch() -> str:
    links, sil = _bracelet()
    cp = case_path()
    shadow = (f'<g id="w-shadow" transform="translate(1.1,1.35)" opacity="0.2" filter="url(#soft-shadow)" fill="{SHADOW}">'
              f'<path d="{cp}"/><circle r="{_f(DIM["bezel_r"])}"/><g mask="url(#bracelet-mask)"><path d="{sil}"/></g></g>')
    hi = "".join(
        f'<g id="w-hi-{k}" opacity="0" transform="translate({_f(c[0])},{_f(c[1])})">'
        f'<circle r="{_f(SUB_OUT + 0.35)}" fill="none" stroke="#FFFFFF" stroke-width="0.46"/><circle r="{_f(SUB_OUT + 0.35)}" fill="none" stroke="{BLUE}" stroke-width="0.24"/></g>'
        for k, c in SUB.items())
    pushhi = "".join(
        f'<g id="w-hi-push-{k}" opacity="0" transform="translate({_f(19.9 * math.cos(math.radians(21)))},{_f(sg * 19.9 * math.sin(math.radians(21)))})">'
        f'<circle r="3.1" fill="none" stroke="#FFFFFF" stroke-width="0.46"/><circle r="3.1" fill="none" stroke="{BLUE}" stroke-width="0.24"/></g>'
        for k, sg in (("top", -1), ("bot", 1)))
    return f"""<g id="w">
{shadow}
<g id="w-bracelet" mask="url(#bracelet-mask)"><g filter="url(#ink-wobble)">{links}</g></g>
<g id="w-case">
  <g filter="url(#ink-wobble)"><path d="{cp}" fill="{CASE}" stroke="{INK}" stroke-width="{LW}" stroke-linejoin="round"/>
  {_lug_lines()}{_pusher("w-push-top", -1)}{_pusher("w-push-bot", 1)}{_crown_knob()}</g>
  <g filter="url(#ink-wobble-b)" opacity="0.38"><path d="{cp}" fill="none" stroke="{INK}" stroke-width="0.07" stroke-linejoin="round"/></g>
</g>
<g id="w-bezel">{_bezel()}</g>
{pushhi}
<g id="w-dial">
  <circle r="{_f(R)}" fill="#FBFAF4" stroke="{INK}" stroke-width="{LW_FINE}"/>
  <g id="w-furniture">{_furniture()}</g>
  {hi}
  {_sub_hands()}
</g>
<g id="w-hands">{_hands()}</g>
</g>"""
