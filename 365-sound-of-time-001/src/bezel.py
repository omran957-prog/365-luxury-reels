"""Unidirectional rotatable bezel: fluted Oystersteel ring, black Cerachrom
insert with recessed platinum-coated graduations, luminous zero capsule.

Everything returned is parented to one empty ("bezel") that rotates about Z,
so the steel ring, insert, graduations and pearl always turn together while
the dial stays fixed to the case.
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
                            rounded_rect, round_corners, set_vertex_normals, signed_area)

# numeral metrics measured on the official bezel image (mm)
DIG_W, DIG_H, STROKE, DIG_GAP = 1.62, 2.85, 0.37, 0.50
NUM_R_IN, NUM_R_OUT = 16.15, 19.00
SMALL_R_IN, SMALL_R_OUT, SMALL_W = 16.20, 17.45, 0.36
BAR_W = 1.05


def _stroke(points, width=STROKE):
    return LineString(points).buffer(width / 2, cap_style="flat", join_style="round", quad_segs=6)


def digit(ch: str) -> Polygon:
    """Squared, round-cornered numerals drawn from the official insert image."""
    w, h, s = DIG_W, DIG_H, STROKE
    L, R, T, B = -w / 2 + s / 2, w / 2 - s / 2, h / 2 - s / 2, -h / 2 + s / 2
    if ch == "0":
        return rounded_rect(w, h, 0.46).difference(rounded_rect(w - 2 * s, h - 2 * s, 0.17))
    if ch == "1":
        return box(-0.21, -h / 2, 0.21, h / 2)
    if ch == "2":
        return _stroke([(-w / 2, T), (R, T), (R, 0.20 * h), (L, B), (w / 2, B)])
    if ch == "3":
        return unary_union([_stroke([(-w / 2, T), (R, T), (R, B), (-w / 2, B)]),
                            _stroke([(-w / 2 + 0.40, 0.02 * h), (R, 0.02 * h)])])
    if ch == "4":
        xv, yc = R - 0.16, -0.21 * h
        return unary_union([_stroke([(xv, h / 2), (xv, -h / 2)]),
                            _stroke([(xv, T + s * 0.1), (L, yc), (w / 2, yc)])]).intersection(box(-w, -h / 2, w, h / 2))
    if ch == "5":
        return _stroke([(w / 2, T), (L, T), (L, 0.10 * h), (R, 0.10 * h), (R, B), (-w / 2, B)])
    raise ValueError(ch)


def numeral(text: str) -> Polygon:
    widths = [0.42 if c == "1" else DIG_W for c in text]
    total = sum(widths) + DIG_GAP * (len(text) - 1)
    x = -total / 2
    parts = []
    for c, wd in zip(text, widths):
        parts.append(affinity.translate(digit(c), x + wd / 2, 0))
        x += wd + DIG_GAP
    return unary_union(parts)


def _place(geom, r_centre: float, minute: float):
    """Move a shape drawn about the origin (top = +Y) to radius/minute, tops outward."""
    g = affinity.translate(geom, 0, r_centre)
    return affinity.rotate(g, -minute * 6.0, origin=(0, 0))


def graduations():
    """All engraved markings as one 2-D geometry (bezel frame, zero at +Y)."""
    rc = (NUM_R_IN + NUM_R_OUT) / 2
    parts = []
    # zero triangle (base outward) with the capsule seat left as ceramic-free area
    tri = Polygon([(-2.22, NUM_R_OUT), (2.22, NUM_R_OUT), (0, NUM_R_IN - 0.05)])
    tri = tri.buffer(-0.14).buffer(0.14, quad_segs=5)
    parts.append(tri)
    for m in range(1, 15):
        if m in (5, 10):
            continue
        parts.append(_place(box(-SMALL_W / 2, -(SMALL_R_OUT - SMALL_R_IN) / 2, SMALL_W / 2, (SMALL_R_OUT - SMALL_R_IN) / 2),
                            (SMALL_R_IN + SMALL_R_OUT) / 2, m))
    for m in (5, 15, 25, 35, 45, 55):
        parts.append(_place(box(-BAR_W / 2, -(NUM_R_OUT - 16.2) / 2, BAR_W / 2, (NUM_R_OUT - 16.2) / 2),
                            (16.2 + NUM_R_OUT) / 2, m))
    for m in (10, 20, 30, 40, 50):
        parts.append(_place(numeral(str(m)), rc, m))
    return unary_union(parts)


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
    # crest profile (r, z, fluted)
    prof = [(19.3, z0, 0), (20.28, z0, 0), (20.42, z0 + 0.12, 0), (20.53, z0 + 0.30, 0)]
    for zz in np.linspace(z_run0, z_run1, 9):
        prof.append((20.53, float(zz), 1))
    for t in np.linspace(0.0, 1.0, 9)[1:]:
        zz = z_run1 + (zr - z_run1) * t
        prof.append((20.53 - 0.47 * (t ** 1.15), float(zz), 1))
    prof += [(19.70, zr, 0), (19.60, zr, 0), (19.585, zr - 0.25, 0)]
    flags = [p[2] for p in prof]

    def rfun(th, r, z, k):
        fl = flags[k]
        if fl == 0:
            return np.full_like(th, r), np.full_like(th, z)
        ph = (th * nt / (2 * math.pi) + 0.5) % 1.0 - 0.5          # -0.5..0.5 within a tooth
        u = min(1.0, max(0.0, (z - z_run0) / (z_run1 - z_run0)))
        a = 0.41 * math.sqrt(u) if fl == 1 else 0.41
        depth = d_fl * (0.35 + 0.65 * u) if fl == 1 else d_fl * 0.55
        if a < 1e-4:
            return np.full_like(th, r), np.full_like(th, z)
        s = np.clip(1.0 - (ph / a) ** 2, 0.0, None)
        return r - depth * s, np.full_like(th, z)

    mb = MeshBuilder()
    mb.lathe([(r, z) for r, z, _ in prof], n, rfun=rfun, flip=False)
    ring = mb.to_object("bezel_ring", materials=[M.polished_steel()], collection=scene_coll, parent=root,
                        sharp_deg=24.0, weld=None)

    # ------------------------------------------------------------------ ceramic insert
    r_in, r_out, depth = DIM["insert_r_in"], DIM["insert_r_out"], DIM["engrave_depth"]
    marks = graduations()
    seat = circle_poly(DIM["pearl_r"] + 0.17, 48, 0, DIM["pearl_r_centre"])
    marks_cut = marks.difference(seat)
    nseg = 720
    ring_poly = Polygon([(r_out * math.cos(2 * math.pi * i / nseg), r_out * math.sin(2 * math.pi * i / nseg)) for i in range(nseg)],
                        [[(r_in * math.cos(2 * math.pi * i / nseg), r_in * math.sin(2 * math.pi * i / nseg)) for i in range(nseg)]])
    ceramic_top = ring_poly.difference(marks_cut)

    def zfun(x, y):
        return _insert_z(math.hypot(x, y))

    slope = (DIM["insert_z_in"] - DIM["insert_z_out"]) / (r_out - r_in)

    def cone_normal(x, y, z):
        r = math.hypot(x, y) or 1.0
        return (slope * x / r, slope * y / r, 1.0)

    mb = MeshBuilder()
    sectors = 240 if detail >= 1 else 120
    for i in range(sectors):
        a0, a1 = 2 * math.pi * i / sectors, 2 * math.pi * (i + 1) / sectors
        wedge = Polygon([(0, 0), (30 * math.cos(a0), 30 * math.sin(a0)), (30 * math.cos(a1), 30 * math.sin(a1))])
        piece = ceramic_top.intersection(wedge)
        mb.flat_cap(piece, 0.0, up=True, zfun=zfun)
    top = mb.to_object("bezel_insert_ceramic", materials=[M.ceramic()], collection=scene_coll, parent=root, sharp_deg=None)
    set_vertex_normals(top, cone_normal)

    # engraving walls + platinum floor
    mb = MeshBuilder()
    for poly in iter_polys(marks_cut):
        for ring_pts, outward in [(ring_coords(poly.exterior), False)] + [(ring_coords(r), True) for r in poly.interiors]:
            pts = resample_ring(ring_pts, 0.25)
            if signed_area(pts) < 0:
                pts = pts[::-1]
            mb.ring_wall(pts, 0, pts, 0, outward_ccw=outward, z0fun=lambda x, y: zfun(x, y) - depth, z1fun=zfun)
        # floor of each recess (fine strips so it follows the cone)
        for i in range(sectors // 2):
            a0, a1 = 4 * math.pi * i / sectors, 4 * math.pi * (i + 1) / sectors
            wedge = Polygon([(0, 0), (30 * math.cos(a0), 30 * math.sin(a0)), (30 * math.cos(a1), 30 * math.sin(a1))])
            piece = poly.intersection(wedge)
            mb.flat_cap(piece, 0.0, up=True, zfun=lambda x, y: zfun(x, y) - depth)
    mb.to_object("bezel_graduations_platinum", materials=[M.platinum()], collection=scene_coll, parent=root, sharp_deg=40.0)

    # inner and outer edges of the insert (ceramic), with a fine polished break
    mb = MeshBuilder()
    mb.lathe([(r_in, DIM["insert_z_in"]), (r_in - 0.05, DIM["insert_z_in"] - 0.06), (r_in - 0.05, 2.3)], 360, flip=False)
    mb.lathe([(r_out, DIM["insert_z_out"]), (r_out + 0.012, DIM["insert_z_out"] - 0.03), (r_out + 0.012, 2.6)], 360, flip=True)
    mb.to_object("bezel_insert_edges", materials=[M.ceramic()], collection=scene_coll, parent=root, weld=None)

    # ------------------------------------------------------------------ luminous capsule at zero
    pr, pc = DIM["pearl_r"], DIM["pearl_r_centre"]
    zc = _insert_z(pc)
    mb = MeshBuilder()
    cup = [(pr + 0.17, zc - depth), (pr + 0.17, zc + 0.10), (pr + 0.10, zc + 0.19), (pr + 0.0, zc + 0.19), (pr, zc + 0.02)]
    mb.lathe(cup, 64, flip=False)
    mb.transform(lambda x, y, z: (x, y + pc, z))
    mb.to_object("bezel_pearl_cup", materials=[M.white_gold()], collection=scene_coll, parent=root, weld=None)
    mb = MeshBuilder()
    dome = [(pr, zc + 0.02)]
    for i in range(1, 9):
        a = i / 8 * math.pi / 2
        dome.append((pr * math.cos(a) if i < 8 else 0.0005, zc + 0.02 + 0.40 * math.sin(a)))
    mb.lathe(dome, 64, flip=False)
    mb.transform(lambda x, y, z: (x, y + pc, z))
    mb.to_object("bezel_pearl_lume", materials=[M.pearl()], collection=scene_coll, parent=root, weld=None)
    return root
