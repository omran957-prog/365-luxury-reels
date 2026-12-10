"""Bidirectional rotatable 24-hour bezel of the GMT-Master II 126710BLNR:
fluted Oystersteel ring and a two-colour Cerachrom insert (black from 18
through 24 to 6, blue from 6 through 12 to 18) with recessed platinum-coated
graduations: a triangle at 24, numerals on the even hours and a round dot on
every odd hour.

Every metric below was measured on the official bezel image (see
tools/measure_bezel.py); the numerals are drawn from those measurements, not
traced or copied from the photograph.

Everything returned is parented to one empty ("bezel") that rotates about Z,
so the steel ring, insert and graduations always turn together while the dial
stays fixed to the case.
"""
from __future__ import annotations

import math

import bpy
import numpy as np
from shapely import affinity
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

import materials as M
from watch_geometry import (DIM, MM, MeshBuilder, circle_poly, iter_polys, resample_ring, ring_coords,
                            rounded_rect, set_vertex_normals, signed_area)

# numeral metrics (mm)
SH, SV = 0.36, 0.45                     # horizontal / vertical stroke widths
K = SV / SH                             # strokes are drawn in a compressed frame, then widened by K
DIG_H = 2.58
DIG_W = {"0": 2.78, "1": 1.27, "2": 2.70, "4": 2.95, "6": 2.70, "8": 2.70}
GAP, GAP_AFTER_1 = 0.33, 0.56
NUM_R_IN, NUM_R_OUT = 15.80, 18.38
DOT_R = 0.45
TRI_HALF_W = 2.69


def _fillet(pts, radii, n: int = 8):
    """Polyline with each interior corner replaced by an arc of the given radius."""
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[i + 1]
        r = radii[i]
        ax, ay, bx, by = x0 - x1, y0 - y1, x2 - x1, y2 - y1
        la, lb = math.hypot(ax, ay), math.hypot(bx, by)
        ax, ay, bx, by = ax / la, ay / la, bx / lb, by / lb
        ang = math.acos(max(-1.0, min(1.0, ax * bx + ay * by)))
        if r <= 1e-6 or ang > math.pi - 1e-3:
            out.append((x1, y1))
            continue
        d = min(r / math.tan(ang / 2), 0.499 * la, 0.499 * lb)
        r = d * math.tan(ang / 2)
        t0, t1 = (x1 + ax * d, y1 + ay * d), (x1 + bx * d, y1 + by * d)
        hx, hy = ax + bx, ay + by
        hl = math.hypot(hx, hy)
        c = (x1 + hx / hl * r / math.sin(ang / 2), y1 + hy / hl * r / math.sin(ang / 2))
        a0 = math.atan2(t0[1] - c[1], t0[0] - c[0])
        a1 = math.atan2(t1[1] - c[1], t1[0] - c[0])
        da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        for k in range(n + 1):
            a = a0 + da * k / n
            out.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
    out.append(pts[-1])
    return out


def _path(pts, radii):
    """Stroke of height SH on horizontals and SV on verticals, round corners."""
    comp = [(x / K, y) for x, y in pts]
    g = LineString(_fillet(comp, radii)).buffer(SH / 2, cap_style="flat", join_style="round", quad_segs=8)
    return affinity.scale(g, K, 1.0, origin=(0, 0))


def _loop(w, h, r, cy=0.0):
    """Rounded rectangular ring, outer size w x h, centred on (0, cy)."""
    outer = rounded_rect(w / K, h, r, 10, 0, cy)
    inner = rounded_rect(w / K - 2 * SH, h - 2 * SH, max(0.05, r - SH), 8, 0, cy)
    return affinity.scale(outer.difference(inner), K, 1.0, origin=(0, 0))


def digit(ch: str) -> Polygon:
    """Extended, square-shouldered numerals of the 24-hour scale, centred on the origin."""
    w, h = DIG_W[ch], DIG_H
    xl, yl = w / 2 - SV / 2, h / 2 - SH / 2
    if ch == "0":
        g = _loop(w, h, 0.58)
    elif ch == "8":
        hb = 1.50
        ht = h - hb + SH
        g = unary_union([_loop(w, hb, 0.52, -h / 2 + hb / 2), _loop(w - 0.30, ht, 0.50, h / 2 - ht / 2)])
    elif ch == "6":
        ym = -yl + 1.16
        # the top bar ends in a short downward hook
        g = _path([(xl, yl - 0.30), (xl, yl), (-xl, yl), (-xl, -yl), (xl, -yl), (xl, ym), (-xl, ym)],
                  [0, 0.26, 0.40, 0.40, 0.40, 0.40, 0])
    elif ch == "2":
        # hooked terminal at the top left, as on the official insert
        g = _path([(-xl, yl - 0.36), (-xl, yl), (xl, yl), (xl, 0.12), (-xl, -0.06), (-xl, -yl), (w / 2, -yl)],
                  [0, 0.24, 0.40, 0.34, 0.34, 0.10, 0])
    elif ch == "4":
        xs, yc = 0.70, -0.44
        stem = box(xs - SV / 2, -h / 2, xs + SV / 2, h / 2)
        bar = box(-w / 2, yc - SH / 2, w / 2, yc + SH / 2)
        # the slanted stroke: its outer edge runs from the left end of the bar to a flat top left of the stem
        p2, p3 = (-w / 2, yc + SH / 2 + 0.30), (xs - 0.98, h / 2)
        dx, dy = p3[0] - p2[0], p3[1] - p2[1]
        dl = math.hypot(dx, dy)
        nx, ny = dy / dl * 0.20, -dx / dl * 0.20
        diag = LineString([(p2[0] + nx - dx, p2[1] + ny - dy), (p3[0] + nx + dx, p3[1] + ny + dy)]).buffer(0.20, cap_style="flat")
        diag = diag.intersection(box(-w / 2, yc - SH / 2, xs, h / 2))
        g = unary_union([stem, bar, diag])
    elif ch == "1":
        sl = w / 2 - SV
        stem = box(sl, -h / 2, w / 2, h / 2)
        flag = Polygon([(sl + 0.02, h / 2), (-w / 2, h / 2 - 0.60), (-w / 2, h / 2 - 1.00), (sl + 0.02, h / 2 - 0.46)])
        g = unary_union([stem, flag])
    else:
        raise ValueError(ch)
    return g.buffer(-0.035, quad_segs=4).buffer(0.035, quad_segs=4)


def _on_ring(geom, r_centre: float, deg_cw: float):
    """Move a shape drawn about the origin (top = +Y) to a radius and a
    clockwise angle from the triangle, tops outward."""
    return affinity.rotate(affinity.translate(geom, 0, r_centre), -deg_cw, origin=(0, 0))


def numeral(text: str, hour: float):
    """A numeral on the 24-hour scale: each digit sits on the arc on its own."""
    rc = (NUM_R_IN + NUM_R_OUT) / 2
    widths = [DIG_W[c] for c in text]
    gaps = [GAP_AFTER_1 if c == "1" else GAP for c in text[:-1]]
    total = sum(widths) + sum(gaps)
    x = -total / 2
    parts = []
    for i, (c, wd) in enumerate(zip(text, widths)):
        xc = x + wd / 2
        parts.append(_on_ring(digit(c), rc, hour * 15.0 + math.degrees(xc / rc)))
        x += wd + (gaps[i] if i < len(gaps) else 0.0)
    return unary_union(parts)


def graduations():
    """All engraved markings as one 2-D geometry (bezel frame, 24 at +Y)."""
    parts = []
    tri = Polygon([(-TRI_HALF_W, NUM_R_OUT), (TRI_HALF_W, NUM_R_OUT), (0, NUM_R_IN + 0.08)])
    parts.append(tri.buffer(-0.14).buffer(0.14, quad_segs=5))
    for hr in range(1, 24, 2):
        parts.append(_on_ring(circle_poly(DOT_R, 40), NUM_R_IN + DOT_R, hr * 15.0))
    for hr in range(2, 24, 2):
        parts.append(numeral(str(hr), hr))
    return unary_union(parts)


def is_blue(x: float, y: float) -> bool:
    """Blue half of the insert in the bezel frame: hours 6 through 12 to 18,
    i.e. everything below the 18-6 line when the triangle is at 12 o'clock."""
    return y < 0.0


def _insert_z(r: float) -> float:
    t = (r - DIM["insert_r_in"]) / (DIM["insert_r_out"] - DIM["insert_r_in"])
    return DIM["insert_z_in"] + (DIM["insert_z_out"] - DIM["insert_z_in"]) * t


def build_bezel(parent=None, collection=None, detail: float = 1.0):
    scene_coll = collection or bpy.context.scene.collection
    root = bpy.data.objects.new("bezel", None)
    root.empty_display_size = 0.005
    scene_coll.objects.link(root)
    root.parent = parent
    root.rotation_mode = "XYZ"

    # ------------------------------------------------------------------ steel ring
    nt = DIM["bezel_teeth"]
    per = 24 if detail >= 1 else 10
    n = nt * per
    z0, zr = DIM["bezel_bot_z"], DIM["bezel_rim_z"]
    z_run0, z_run1 = 0.78, 1.28            # flutes run out here (U-shaped ends)
    d_fl = 0.30
    rc = DIM["bezel_r"] + 0.03             # crest radius
    lip, r_out = DIM["bezel_lip_r"], DIM["insert_r_out"]
    # crest profile (r, z, fluted): the flank leans in towards a flat lip around the insert
    prof = [(rc - 1.23, z0, 0), (rc - 0.25, z0, 0), (rc - 0.11, z0 + 0.12, 0), (rc, z0 + 0.30, 0)]
    for zz in np.linspace(z_run0, z_run1, 9):
        prof.append((rc, float(zz), 1))
    for t in np.linspace(0.0, 1.0, 11)[1:]:
        zz = z_run1 + (zr - z_run1) * t
        prof.append((rc - (rc - lip) * (t ** 1.15), float(zz), 1))
    prof += [(lip - 0.03, zr, 0), (r_out + 0.035, zr, 0), (r_out + 0.02, zr - 0.25, 0)]
    flags = [p[2] for p in prof]

    def rfun(th, r, z, k):
        fl = flags[k]
        if fl == 0:
            return np.full_like(th, r), np.full_like(th, z)
        ph = (th * nt / (2 * math.pi) + 0.5) % 1.0 - 0.5          # -0.5..0.5 within a tooth
        u = min(1.0, max(0.0, (z - z_run0) / (z_run1 - z_run0)))
        a = 0.41 * math.sqrt(u)
        depth = d_fl * (0.35 + 0.65 * u)
        if a < 1e-4:
            return np.full_like(th, r), np.full_like(th, z)
        s = np.clip(1.0 - (ph / a) ** 2, 0.0, None)
        return r - depth * s, np.full_like(th, z)

    mb = MeshBuilder()
    mb.lathe([(r, z) for r, z, _ in prof], n, rfun=rfun, flip=False)
    mb.to_object("bezel_ring", materials=[M.polished_steel()], collection=scene_coll, parent=root,
                 sharp_deg=24.0, weld=None)

    # ------------------------------------------------------------------ ceramic insert
    r_in, depth = DIM["insert_r_in"], DIM["engrave_depth"]
    marks = graduations()
    nseg = 720
    ring_poly = Polygon([(r_out * math.cos(2 * math.pi * i / nseg), r_out * math.sin(2 * math.pi * i / nseg)) for i in range(nseg)],
                        [[(r_in * math.cos(2 * math.pi * i / nseg), r_in * math.sin(2 * math.pi * i / nseg)) for i in range(nseg)]])
    ceramic_top = ring_poly.difference(marks)

    def zfun(x, y):
        return _insert_z(math.hypot(x, y))

    slope = (DIM["insert_z_in"] - DIM["insert_z_out"]) / (r_out - r_in)

    def cone_normal(x, y, z):
        r = math.hypot(x, y) or 1.0
        return (slope * x / r, slope * y / r, 1.0)

    ceramics = [M.ceramic(), M.ceramic_blue()]
    mb = MeshBuilder()
    sectors = 240 if detail >= 1 else 120                 # the colour change at 6 and 18 falls on a sector edge
    for i in range(sectors):
        a0, a1 = 2 * math.pi * i / sectors, 2 * math.pi * (i + 1) / sectors
        am = (a0 + a1) / 2
        wedge = Polygon([(0, 0), (30 * math.cos(a0), 30 * math.sin(a0)), (30 * math.cos(a1), 30 * math.sin(a1))])
        piece = ceramic_top.intersection(wedge)
        mb.flat_cap(piece, 0.0, up=True, zfun=zfun, mat=1 if is_blue(math.cos(am), math.sin(am)) else 0)
    top = mb.to_object("bezel_insert_ceramic", materials=ceramics, collection=scene_coll, parent=root, sharp_deg=None)
    set_vertex_normals(top, cone_normal)

    # engraving walls + platinum floor
    mb = MeshBuilder()
    for poly in iter_polys(marks):
        for ring_pts, outward in [(ring_coords(poly.exterior), False)] + [(ring_coords(r), True) for r in poly.interiors]:
            pts = resample_ring(ring_pts, 0.25)
            if signed_area(pts) < 0:
                pts = pts[::-1]
            mb.ring_wall(pts, 0, pts, 0, outward_ccw=outward, z0fun=lambda x, y: zfun(x, y) - depth, z1fun=zfun)
        minx, miny, maxx, maxy = poly.bounds
        for i in range(sectors // 2):                     # floor in fine strips so it follows the cone
            a0, a1 = 4 * math.pi * i / sectors, 4 * math.pi * (i + 1) / sectors
            wedge = Polygon([(0, 0), (30 * math.cos(a0), 30 * math.sin(a0)), (30 * math.cos(a1), 30 * math.sin(a1))])
            wx0, wy0, wx1, wy1 = wedge.bounds
            if wx1 < minx or wx0 > maxx or wy1 < miny or wy0 > maxy:
                continue
            piece = poly.intersection(wedge)
            mb.flat_cap(piece, 0.0, up=True, zfun=lambda x, y: zfun(x, y) - depth)
    mb.to_object("bezel_graduations_platinum", materials=[M.platinum()], collection=scene_coll, parent=root, sharp_deg=40.0)

    # inner and outer edges of the insert (ceramic, two colours), with a fine polished break
    mb = MeshBuilder()
    ne = 360
    mb.lathe([(r_in, DIM["insert_z_in"]), (r_in - 0.05, DIM["insert_z_in"] - 0.06), (r_in - 0.05, 2.3)], ne, flip=False)
    mb.lathe([(r_out, DIM["insert_z_out"]), (r_out + 0.012, DIM["insert_z_out"] - 0.03), (r_out + 0.012, 2.6)], ne, flip=True)
    for fi in range(len(mb.f)):
        am = 2 * math.pi * ((fi % ne) + 0.5) / ne
        mb.mat[fi] = 1 if is_blue(math.cos(am), math.sin(am)) else 0
    mb.to_object("bezel_insert_edges", materials=ceramics, collection=scene_coll, parent=root, weld=None)
    return root
