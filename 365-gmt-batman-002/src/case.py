"""Oyster case middle (lugs, crown guards) and solid screw-down caseback."""
from __future__ import annotations

import math

import numpy as np
from shapely import affinity
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

import materials as M
from watch_geometry import (DIM, MeshBuilder, circle_poly, offset_ring, resample_ring, ring_coords,
                            round_corners, signed_area)


def _smooth(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def case_outline() -> Polygon:
    """Plan view of the case middle: circle + four tapered lugs + crown guards."""
    R = DIM["case_r"]
    th = math.radians(DIM["lug_tangent_deg"])
    tip_y = DIM["lug_to_lug"] / 2
    T = (R * math.cos(th), R * math.sin(th))
    lug = Polygon([T, (DIM["lug_tip_outer_half"], tip_y), (DIM["lug_inner_half"], tip_y), (DIM["lug_inner_half"], 9.0)])
    lug = lug.buffer(-0.55, quad_segs=6).buffer(0.55, quad_segs=6)      # round the tip corners
    lug = unary_union([lug, Polygon([T, (DIM["lug_inner_half"], 9.0), (DIM["lug_inner_half"] + 3, 14.0)])])
    lugs = [lug, affinity.scale(lug, -1, 1, origin=(0, 0)), affinity.scale(lug, 1, -1, origin=(0, 0)),
            affinity.scale(lug, -1, -1, origin=(0, 0))]
    gx, gh, gs = DIM["guard_x"], DIM["guard_half_y"], DIM["guard_slot_half_y"]
    xs = math.sqrt(R * R - gh * gh)
    slot_floor = R + 0.20
    guard = Polygon([(xs - 1.0, gh + 0.4), (gx, gs + 1.65), (gx, gs), (slot_floor, gs), (slot_floor, -gs),
                     (gx, -gs), (gx, -gs - 1.65), (xs - 1.0, -gh - 0.4)])
    guard = round_corners(guard, 0.45, 6)
    return unary_union([circle_poly(R, 360)] + lugs + [guard])


def z_top(x: float, y: float) -> float:
    ay = abs(y)
    z = DIM["case_top_z"]
    y0, y1 = 15.2, DIM["lug_to_lug"] / 2
    if ay > y0:
        z -= (DIM["case_top_z"] - DIM["lug_tip_top_z"]) * ((ay - y0) / (y1 - y0)) ** 1.75
    gx0 = DIM["case_r"] - 0.05
    if x > gx0 and ay < DIM["guard_half_y"] + 1:                        # crown guards taper to a point
        z -= 1.45 * _smooth((x - gx0) / (DIM["guard_x"] - gx0))
    return z


def z_bot(x: float, y: float) -> float:
    ay = abs(y)
    z = DIM["case_bot_z"]
    y0, y1 = 13.0, DIM["lug_to_lug"] / 2
    if ay > y0:
        z -= (DIM["case_bot_z"] - DIM["lug_tip_bot_z"]) * ((ay - y0) / (y1 - y0)) ** 2.0
    gx0 = DIM["case_r"] - 0.05
    if x > gx0 and ay < DIM["guard_half_y"] + 1:
        z += 1.45 * _smooth((x - gx0) / (DIM["guard_x"] - gx0))
    return z


def _strip_cap(mb: MeshBuilder, poly: Polygon, zfun, *, up: bool, mat: int, step: float = 0.7):
    if not poly.is_valid:                      # an inset ring can self-touch in the concave lug corners
        poly = poly.buffer(0)
    if poly.is_empty:
        return
    minx, miny, maxx, maxy = poly.bounds
    y = miny
    while y < maxy - 1e-9:
        piece = poly.intersection(box(minx - 1, y, maxx + 1, min(maxy, y + step)))
        for g in (piece.geoms if hasattr(piece, "geoms") else [piece]):
            if isinstance(g, Polygon) and g.area > 1e-7:
                ext = resample_ring(ring_coords(g.exterior), 0.7)
                holes = [resample_ring(ring_coords(r), 0.7) for r in g.interiors]
                mb.flat_cap(Polygon(ext, holes), 0.0, up=up, mat=mat, zfun=zfun)
        y += step


def build_case(parent=None, collection=None, detail: float = 1.0):
    """Returns the case-middle object.  Materials: 0 brushed top (lengthwise),
    1 polished flanks and chamfers, 2 brushed underside."""
    outline = case_outline()
    ring = resample_ring(ring_coords(outline.exterior), 0.22 / max(detail, 0.4))
    if signed_area(ring) < 0:
        ring = ring[::-1]
    c = 0.20                                                         # polished edge chamfer
    mb = MeshBuilder()
    top_in = offset_ring(ring, c)
    bot_in = offset_ring(ring, c)
    # chamfer top
    mb.ring_wall(ring, 0, top_in, 0, mat=1, z0fun=lambda x, y: z_top(x, y) - c, z1fun=z_top)
    # flank with a slight convex crown (3 intermediate rings)
    levels = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
    prev_ring, prev_t = ring, 0.0
    for t in levels[1:]:
        bulge = 0.16 * math.sin(math.pi * t)
        cur = offset_ring(ring, -bulge) if bulge > 1e-6 else ring

        def zf(x, y, t=t):
            zt, zb = z_top(x, y) - c, z_bot(x, y) + c
            return zt + (zb - zt) * t

        def zf_prev(x, y, t=prev_t):
            zt, zb = z_top(x, y) - c, z_bot(x, y) + c
            return zt + (zb - zt) * t

        mb.ring_wall(cur, 0, prev_ring, 0, mat=1, z0fun=zf, z1fun=zf_prev)
        prev_ring, prev_t = cur, t
    # chamfer bottom
    mb.ring_wall(bot_in, 0, ring, 0, mat=1, z0fun=z_bot, z1fun=lambda x, y: z_bot(x, y) + c)
    # the case middle is a ring: the bezel/crystal assembly sits in the top opening,
    # the caseback closes the bottom one
    _strip_cap(mb, Polygon(top_in).buffer(0).difference(circle_poly(DIM["case_r"] - 1.45, 180)), z_top, up=True, mat=0)
    _strip_cap(mb, Polygon(bot_in).buffer(0).difference(circle_poly(DIM["case_r"] - 1.65, 180)), z_bot, up=False, mat=2)
    ro = DIM["case_r"] - 1.45
    mb.lathe([(ro, DIM["case_top_z"]), (ro, DIM["case_top_z"] - 1.2)], 180, flip=True, mat=1)
    obj = mb.to_object("case_middle", materials=[M.brushed_steel("Y"), M.polished_steel(), M.brushed_steel("Y")],
                       collection=collection, parent=parent, sharp_deg=30.0)
    return obj


def build_caseback(parent=None, collection=None, detail: float = 1.0):
    """Solid screw-down caseback with fine opening flutes (no exhibition back)."""
    n_fl = DIM["back_flute_n"]
    n = int(n_fl * (12 if detail >= 1 else 6))
    zb = DIM["case_bot_z"]
    zo = DIM["back_z"]
    # (r, z, fluted?)
    prof = [(18.95, zb + 0.3, 0), (18.95, zb - 0.28, 0), (18.55, zb - 0.42, 0), (18.25, zb - 0.42, 0),
            (18.15, zb - 0.50, 1), (17.55, zb - 1.18, 1), (17.40, zb - 1.26, 0), (17.05, zb - 1.30, 0),
            (15.9, zb - 1.72, 0), (15.0, zo + 0.42, 0), (13.4, zo + 0.06, 0), (12.9, zo, 0), (0.0005, zo, 0)]
    dr = DIM["case_r"] - 20.35                 # the profile was laid out for a 20.35 mm case radius
    prof = [(r + dr if r > 1 else r, z, f) for r, z, f in prof]
    flags = [p[2] for p in prof]

    def rfun(th, r, z, k):
        if not flags[k]:
            return np.full_like(th, r), np.full_like(th, z)
        ph = (th * n_fl / (2 * math.pi)) % 1.0
        tri = np.abs(ph - 0.5) * 2.0                                # 0..1 triangle wave -> V flutes
        return r - 0.16 * tri, np.full_like(th, z)

    mb = MeshBuilder()
    mb.lathe([(r, z) for r, z, _ in prof], n, rfun=rfun, flip=True)
    mats = [M.brushed_steel("CIRC"), M.polished_steel()]
    # polished: the bevel + concave slope ; brushed: outer ring and flat centre
    rows = len(prof) - 1
    for k in range(rows):
        polished = k in (1, 3, 4, 5, 6, 7, 8, 9)
        for i in range(n):
            mb.mat[k * n + i] = 1 if polished else 0
    return mb.to_object("caseback", materials=mats, collection=collection, parent=parent, sharp_deg=28.0, weld=None)
