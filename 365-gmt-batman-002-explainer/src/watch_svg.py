"""The GMT-Master II as an ink drawing on paper, in SVG.

Geometry comes from assets/gmt_shapes.json (millimetres, measured model);
this module only decides how it is inked: cream fills, a dark outline that
wobbles a little, hatching on the shaded sides, a soft shadow on the paper.
Nothing is written on the dial: the drawing is a diagram of the watch, not
a reproduction of its printing.

    defs(), watch(shapes) -> SVG markup, in millimetres with the dial centre
    at the origin.  The page scales it.

Parts that move carry ids:  w-bezel, w-hand-hour, w-hand-gmt, w-hand-min,
w-hand-sec (all rotate about the origin), w-date (text).
"""
from __future__ import annotations

import math

INK = "#151914"
CREAM = "#F6F2E8"
CASE = "#F3EFE5"
LINK_OUTER = "#EBE5D9"
LINK_CENTRE = "#FAF8F2"
METAL = "#D9D4C7"
DIAL = "#1B1E1C"
BEZEL_BLACK = "#171B18"
BEZEL_BLUE = "#27488A"
HAND_BLUE = "#2F56A6"
SHADOW = "#5C4E38"

LW = 0.25          # main outline, mm (about 2.9 px at the film's scale)
LW_FINE = 0.11


def defs() -> str:
    """Filters, patterns and gradients shared by every drawing on the page."""
    return f"""
<filter id="ink-wobble" x="-5%" y="-5%" width="110%" height="110%">
  <feTurbulence type="fractalNoise" baseFrequency="0.42" numOctaves="2" seed="7" result="n"/>
  <feDisplacementMap in="SourceGraphic" in2="n" scale="0.34" xChannelSelector="R" yChannelSelector="G"/>
</filter>
<filter id="ink-wobble-b" x="-5%" y="-5%" width="110%" height="110%">
  <feTurbulence type="fractalNoise" baseFrequency="0.31" numOctaves="2" seed="23" result="n"/>
  <feDisplacementMap in="SourceGraphic" in2="n" scale="0.46" xChannelSelector="G" yChannelSelector="R"/>
</filter>
<filter id="ink-wobble-fine" x="-5%" y="-5%" width="110%" height="110%">
  <feTurbulence type="fractalNoise" baseFrequency="0.35" numOctaves="1" seed="11" result="n"/>
  <feDisplacementMap in="SourceGraphic" in2="n" scale="0.09" xChannelSelector="R" yChannelSelector="G"/>
</filter>
<filter id="soft-shadow" x="-30%" y="-30%" width="160%" height="160%">
  <feGaussianBlur stdDeviation="1.25"/>
</filter>
<pattern id="hatch" patternUnits="userSpaceOnUse" width="0.62" height="0.62" patternTransform="rotate(-52)">
  <line x1="0" y1="0.31" x2="0.62" y2="0.31" stroke="{INK}" stroke-width="0.055" opacity="0.42"/>
</pattern>
<pattern id="hatch-light" patternUnits="userSpaceOnUse" width="0.74" height="0.74" patternTransform="rotate(-52)">
  <line x1="0" y1="0.37" x2="0.74" y2="0.37" stroke="{INK}" stroke-width="0.05" opacity="0.26"/>
</pattern>
<radialGradient id="dial-grad" cx="0" cy="0" r="13.5" gradientUnits="userSpaceOnUse">
  <stop offset="0" stop-color="#262A27"/><stop offset="0.7" stop-color="{DIAL}"/><stop offset="1" stop-color="#131614"/>
</radialGradient>
<linearGradient id="bracelet-fade" gradientUnits="userSpaceOnUse" x1="0" y1="-58" x2="0" y2="58">
  <stop offset="0" stop-color="#000"/><stop offset="0.07" stop-color="#000"/><stop offset="0.21" stop-color="#fff"/>
  <stop offset="0.79" stop-color="#fff"/><stop offset="0.93" stop-color="#000"/><stop offset="1" stop-color="#000"/>
</linearGradient>
<mask id="bracelet-mask" maskUnits="userSpaceOnUse" x="-30" y="-60" width="60" height="120">
  <rect x="-30" y="-60" width="60" height="120" fill="url(#bracelet-fade)"/>
</mask>
"""


def _f(v: float) -> str:
    return f"{v:.3f}".rstrip("0").rstrip(".")


def _pol(r: float, deg_cw: float) -> tuple[float, float]:
    a = math.radians(deg_cw)
    return r * math.sin(a), -r * math.cos(a)


def _rrect(x, y, w, h, r, **kw) -> str:
    attrs = " ".join(f'{k.replace("_", "-")}="{v}"' for k, v in kw.items())
    return f'<rect x="{_f(x)}" y="{_f(y)}" width="{_f(w)}" height="{_f(h)}" rx="{_f(r)}" {attrs}/>'


def _half_annulus(r_out: float, r_in: float, lower: bool) -> str:
    """Half of a ring, split along the 18-6 line (horizontal)."""
    s = 1 if lower else 0
    return (f"M{_f(-r_out)},0 A{_f(r_out)},{_f(r_out)} 0 0 {1 - s} {_f(r_out)},0 L{_f(r_in)},0 "
            f"A{_f(r_in)},{_f(r_in)} 0 0 {s} {_f(-r_in)},0 Z")


def _bracelet(dim: dict) -> tuple[str, str]:
    """Flat-laid Oyster bracelet, both sides.  Returns (links markup, silhouette path for the shadow)."""
    w_lug, w_end = dim["bracelet_w_lug"], dim["bracelet_w_clasp"]
    pitch = dim["pitch"] * 2
    cf = dim["centre_frac"]
    gap = 0.28
    out, sil = [], []

    def width(d):
        u = min(1.0, max(0.0, (d - 24.0) / 42.0))
        return w_lug + (w_end - w_lug) * u

    for sgn in (-1, 1):                               # -1: above the case (towards 12), +1: below
        def y_of(d0, d1):
            return (-d1, d1 - d0) if sgn < 0 else (d0, d1 - d0)

        # the solid end link: two shoulders flush with the lugs and the centre knuckle beyond them
        W = w_lug
        cw = W * cf
        ow = (W - cw) / 2
        y, h = y_of(18.3, 24.1)
        for x in (-W / 2, W / 2 - ow):
            out.append(_rrect(x, y, ow, h, 0.5, fill=LINK_OUTER, stroke=INK, stroke_width=LW))
        out.append(_rrect(W / 2 - ow * 0.55, y, ow * 0.55, h, 0.3, fill="url(#hatch-light)"))
        y, h = y_of(18.3, 27.3)
        out.append(_rrect(-cw / 2, y, cw, h, 0.55, fill=LINK_CENTRE, stroke=INK, stroke_width=LW))
        hb = 1.5
        out.append(_rrect(-cw / 2 + 0.25, (y + h - hb - 0.2) if sgn > 0 else (y + h - hb - 0.2), cw - 0.5, hb, 0.2, fill="url(#hatch-light)"))
        sil.append((-W / 2, y_of(18.3, 27.3)[0], W, 9.0))
        # regular links
        k = 0
        while True:
            d0 = 24.35 + k * pitch
            if d0 > 58:
                break
            W = width(d0 + pitch / 2)
            cw = W * cf
            ow = (W - cw) / 2
            L = pitch - gap
            y, h = y_of(d0, d0 + L)
            for i, x in enumerate((-W / 2, W / 2 - ow)):
                out.append(_rrect(x, y, ow, h, 0.62, fill=LINK_OUTER, stroke=INK, stroke_width=LW))
                if i == 1:                             # the shaded side
                    out.append(_rrect(x + ow * 0.42, y + 0.25, ow * 0.58 - 0.2, h - 0.5, 0.3, fill="url(#hatch)"))
                elif k % 2 == 0:
                    out.append(_rrect(x + 0.25, y + h * 0.62, ow - 0.5, h * 0.38 - 0.25, 0.3, fill="url(#hatch-light)"))
            dc = d0 + pitch / 2
            y, h = y_of(dc, dc + L)
            out.append(_rrect(-cw / 2, y, cw, h, 0.62, fill=LINK_CENTRE, stroke=INK, stroke_width=LW))
            out.append(_rrect(-cw / 2 + 0.3, y + h - 1.45, cw - 0.6, 1.2, 0.2, fill="url(#hatch-light)"))
            sil.append((-W / 2, y_of(d0, d0 + pitch)[0], W, pitch))
            k += 1
    silhouette = " ".join(f"M{_f(x)},{_f(y)} h{_f(w)} v{_f(h)} h{_f(-w)} Z" for x, y, w, h in sil)
    return "\n".join(out), silhouette


def _crown(dim: dict) -> str:
    x0 = dim["crown_end_x"] - dim["crown_len"] + 0.35
    x1 = dim["crown_end_x"]
    r = dim["crown_r"]
    parts = [_rrect(x0 - 0.9, -1.7, 1.2, 3.4, 0.2, fill=CASE, stroke=INK, stroke_width=LW_FINE),
             _rrect(x0, -r, x1 - x0, 2 * r, 0.55, fill=CASE, stroke=INK, stroke_width=LW)]
    n = 6
    for i in range(1, n):                              # flutes run along the crown's axis
        y = -r + 2 * r * i / n
        parts.append(f'<line x1="{_f(x0 + 0.35)}" y1="{_f(y)}" x2="{_f(x1 - 0.3)}" y2="{_f(y)}" stroke="{INK}" stroke-width="{LW_FINE}" stroke-linecap="round"/>')
    parts.append(_rrect(x0 + (x1 - x0) * 0.55, -r + 0.3, (x1 - x0) * 0.45 - 0.25, 2 * r - 0.6, 0.3, fill="url(#hatch-light)"))
    return "\n".join(parts)


def _bezel(shapes: dict) -> str:
    dim, bz = shapes["dim"], shapes["bezel"]
    R, lip, ro, ri = dim["bezel_r"], dim["bezel_lip_r"], dim["insert_r_out"], dim["insert_r_in"]
    n = int(dim["bezel_teeth"])
    # scalloped edge: 60 shallow flutes
    pts = []
    for i in range(n * 8):
        a = 360.0 * i / (n * 8)
        r = R - 0.26 * (0.5 - 0.5 * math.cos(math.radians(a * n)))
        x, y = _pol(r, a)
        pts.append(f"{_f(x)},{_f(y)}")
    parts = [f'<path d="M{" L".join(pts)} Z" fill="{CASE}" stroke="{INK}" stroke-width="{LW}" stroke-linejoin="round"/>']
    ticks = []
    for i in range(n * 2):
        a = 360.0 * i / (n * 2) + 1.5
        x0, y0 = _pol(lip + 0.08, a)
        x1, y1 = _pol(R - 0.32, a)
        ticks.append(f"M{_f(x0)},{_f(y0)} L{_f(x1)},{_f(y1)}")
    parts.append(f'<path d="{" ".join(ticks)}" stroke="{INK}" stroke-width="0.085" stroke-linecap="round" opacity="0.8" fill="none"/>')
    parts.append(f'<circle r="{_f(lip)}" fill="{CASE}" stroke="{INK}" stroke-width="{LW_FINE}"/>')
    parts.append(f'<path id="w-insert-night" d="{_half_annulus(ro, ri, False)}" fill="{BEZEL_BLACK}"/>')
    parts.append(f'<path id="w-insert-day" d="{_half_annulus(ro, ri, True)}" fill="{BEZEL_BLUE}"/>')
    parts.append(f'<circle r="{_f(ro)}" fill="none" stroke="{INK}" stroke-width="{LW}"/>')
    marks = [f'<path d="{bz["triangle"]}"/>']
    marks += [f'<circle cx="{_f(d["cx"])}" cy="{_f(d["cy"])}" r="{_f(d["r"])}"/>' for d in bz["dots"]]
    marks += [f'<path d="{nm["d"]}" fill-rule="evenodd"/>' for nm in bz["numerals"]]
    parts.append(f'<g fill="{CREAM}">' + "".join(marks) + "</g>")
    return "\n".join(parts)


def _dial(shapes: dict, date: int) -> str:
    dim, mk = shapes["dim"], shapes["markers"]
    parts = [f'<circle r="{_f(dim["crystal_r"] + 0.22)}" fill="#E4DFD2" stroke="{INK}" stroke-width="{LW}"/>',
             f'<circle r="{_f(dim["dial_r"] + 0.25)}" fill="url(#dial-grad)" stroke="{INK}" stroke-width="{LW_FINE}"/>']
    ticks5, ticks1 = [], []
    for m in range(60):
        x0, y0 = _pol(dim["track_in"], m * 6)
        x1, y1 = _pol(dim["track_out"], m * 6)
        (ticks5 if m % 5 == 0 else ticks1).append(f"M{_f(x0)},{_f(y0)} L{_f(x1)},{_f(y1)}")
    parts.append(f'<path d="{" ".join(ticks1)}" stroke="{CREAM}" stroke-width="0.10" fill="none"/>')
    parts.append(f'<path d="{" ".join(ticks5)}" stroke="{CREAM}" stroke-width="0.21" fill="none"/>')
    # applied markers: a metal surround and the luminous fill
    for d in mk["dots"]:
        parts.append(f'<circle cx="{_f(d["cx"])}" cy="{_f(d["cy"])}" r="{_f(d["r"])}" fill="{METAL}" stroke="{INK}" stroke-width="0.07"/>')
        parts.append(f'<circle cx="{_f(d["cx"])}" cy="{_f(d["cy"])}" r="{_f(d["r_lume"] - 0.04)}" fill="{CREAM}"/>')
    for b in mk["batons"] + [mk["triangle"]]:
        parts.append(f'<path d="{b["outer"]}" fill="{METAL}" stroke="{INK}" stroke-width="0.07"/>')
        parts.append(f'<path d="{b["lume"]}" fill="{CREAM}"/>')
    # the date as it is seen through the Cyclops: enlarged, filling most of the lens
    cx, cw, ch = dim["cyclops_x"], dim["cyclops_w"], dim["cyclops_h"]
    parts.append(_rrect(cx - cw * 0.39, -ch * 0.34, cw * 0.78, ch * 0.68, 0.35, fill="#FBF9F4", stroke=INK, stroke_width="0.09"))
    parts.append(f'<text id="w-date" x="{_f(cx)}" y="1.02" text-anchor="middle" font-family="JetBrains Mono" font-weight="800" '
                 f'font-size="2.9" fill="{INK}">{date}</text>')
    parts.append(f'<path d="{shapes["cyclops"]}" fill="#FFFFFF" fill-opacity="0.07" stroke="{CREAM}" stroke-opacity="0.55" stroke-width="0.12"/>')
    return "\n".join(parts)


def _hands(shapes: dict) -> str:
    h = shapes["hands"]
    out = []
    for key, hid in (("hour", "w-hand-hour"),):
        out.append(f'<g id="{hid}"><path d="{h[key]["outer"]}" fill="{METAL}" stroke="{INK}" stroke-width="0.09" stroke-linejoin="round"/>'
                   f'<path d="{h[key]["lume"]}" fill="{CREAM}" fill-rule="evenodd"/></g>')
    g = h["gmt"]
    out.append(f'<g id="w-hand-gmt"><path d="{g["stem"]}" fill="{HAND_BLUE}" stroke="{INK}" stroke-width="0.07"/>'
               f'<path d="{g["tri"]}" fill="{METAL}" stroke="{INK}" stroke-width="0.10" stroke-linejoin="round"/>'
               f'<path d="{g["tri_lume"]}" fill="{CREAM}"/></g>')
    out.append(f'<g id="w-hand-min"><path d="{h["minute"]["outer"]}" fill="{METAL}" stroke="{INK}" stroke-width="0.09" stroke-linejoin="round"/>'
               f'<path d="{h["minute"]["lume"]}" fill="{CREAM}"/></g>')
    out.append(f'<g id="w-hand-sec"><path d="{h["second"]["outer"]}" fill="{METAL}" stroke="{INK}" stroke-width="0.07" stroke-linejoin="round"/>'
               f'<path d="{h["second"]["lume"]}" fill="{CREAM}"/></g>')
    out.append(f'<circle r="0.46" fill="{METAL}" stroke="{INK}" stroke-width="0.07"/><circle r="0.14" fill="{INK}"/>')
    return "\n".join(out)


def _lug_lines(dim: dict) -> str:
    """The chamfer along each lug: a second line inside the flank, hatched on the shaded side."""
    R, th = dim["case_r"], math.radians(20.0)
    tip_y, ox, ix = dim["lug_to_lug"] / 2, dim["lug_tip_outer_half"], dim["lug_inner_half"]
    tx, ty = R * math.cos(th), R * math.sin(th)
    out = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            a = (sx * (tx - 1.0), sy * (ty + 1.6))
            b = (sx * (ox - 1.15), sy * (tip_y - 0.9))
            out.append(f'<path d="M{_f(a[0])},{_f(a[1])} L{_f(b[0])},{_f(b[1])}" stroke="{INK}" stroke-width="{LW_FINE}" stroke-linecap="round" fill="none"/>')
            if sx > 0:
                c = (sx * (tx + 0.1), sy * (ty + 1.0))
                d = (sx * (ox - 0.15), sy * (tip_y - 0.75))
                out.append(f'<path d="M{_f(a[0])},{_f(a[1])} L{_f(b[0])},{_f(b[1])} L{_f(d[0])},{_f(d[1])} L{_f(c[0])},{_f(c[1])} Z" fill="url(#hatch-light)"/>')
    return "\n".join(out)


def watch(shapes: dict, date: int = 23) -> str:
    """The whole watch as one group, in millimetres about the dial centre."""
    dim = shapes["dim"]
    links, sil = _bracelet(dim)
    shadow = (f'<g id="w-shadow" transform="translate(1.25,1.5)" opacity="0.2" filter="url(#soft-shadow)" fill="{SHADOW}">'
              f'<path d="{shapes["case"]}"/><circle r="{_f(dim["bezel_r"])}"/>'
              f'<g mask="url(#bracelet-mask)"><path d="{sil}"/></g></g>')
    return f"""<g id="w">
{shadow}
<g id="w-bracelet" mask="url(#bracelet-mask)"><g filter="url(#ink-wobble)">{links}</g></g>
<g id="w-case">
  <g filter="url(#ink-wobble)"><path d="{shapes["case"]}" fill="{CASE}" stroke="{INK}" stroke-width="{LW}" stroke-linejoin="round"/>
  {_lug_lines(dim)}{_crown(dim)}</g>
  <g filter="url(#ink-wobble-b)" opacity="0.38"><path d="{shapes["case"]}" fill="none" stroke="{INK}" stroke-width="0.09" stroke-linejoin="round"/></g>
</g>
<g id="w-bezel"><g filter="url(#ink-wobble-fine)">{_bezel(shapes)}</g></g>
<g id="w-dial"><g filter="url(#ink-wobble-fine)">{_dial(shapes, date)}</g></g>
<g id="w-hands" filter="url(#ink-wobble-fine)">{_hands(shapes)}</g>
</g>"""
