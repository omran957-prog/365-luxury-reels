"""Dial, applied hour markers, printing, date disc, rehaut, the four hands
(hour, 24-hour, minute, seconds) and the sapphire crystal with its Cyclops
lens.  GMT-Master II 126710BLNR; metrics measured on the official dial image."""
from __future__ import annotations

import math

import bpy
from shapely import affinity
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

import materials as M
from watch_geometry import (DIM, MeshBuilder, circle_poly, coronet, polar, resample_ring, ring_coords,
                            rounded_rect, signed_area, text_glyphs, text_line, text_on_arc)

PRINT_Z = 0.008          # pad-printed lacquer sits a few microns proud of the dial


def _rot_cw(geom, deg):
    return affinity.rotate(geom, -deg, origin=(0, 0))


# --------------------------------------------------------------------------- #
def build_dial(fonts: dict, date: int = 8, parent=None, collection=None, detail: float = 1.0):
    objs = []
    R = DIM["dial_r"]
    win = box(DIM["date_x_in"], -DIM["date_h"] / 2, DIM["date_x_out"], DIM["date_h"] / 2)
    win = win.buffer(-0.12).buffer(0.12, quad_segs=4)
    plate = circle_poly(R + 0.6, 240).difference(win).difference(circle_poly(0.86, 48))
    mb = MeshBuilder()
    mb.prism(plate, -0.40, 0.0, bevel_top=0.07, cap_bot=False)
    objs.append(mb.to_object("dial_plate", materials=[M.dial_black()], collection=collection, parent=parent, sharp_deg=30))

    # ---- date disc + numeral --------------------------------------------------
    zd = DIM["date_disc_z"]
    cxw = (DIM["date_x_in"] + DIM["date_x_out"]) / 2
    mb = MeshBuilder()
    mb.flat_cap(box(DIM["date_x_in"] - 1.2, -2.4, DIM["date_x_out"] + 1.2, 2.4), zd, up=True)
    objs.append(mb.to_object("date_disc", materials=[M.date_disc()], collection=collection, parent=parent))
    num = text_line(str(date), fonts["date"], 1.10, x_scale=1.10, centre=(cxw, 0.0))
    mb = MeshBuilder()
    mb.flat_cap(num, zd + 0.006, up=True)
    objs.append(mb.to_object("date_numeral", materials=[M.print_black()], collection=collection, parent=parent))

    # ---- printing -------------------------------------------------------------
    prints = []
    for m in range(60):
        if m in (28, 29, 30, 31, 32):
            continue                                   # SWISS / coronet / MADE sit here
        w = 0.20 if m % 5 == 0 else 0.095
        mark = box(-w / 2, DIM["track_in"], w / 2, DIM["track_out"])
        prints.append(_rot_cw(mark, m * 6))
    prints.append(text_line("ROLEX", fonts["dial_wordmark"], 1.04, tracking=0.10, width=6.85, centre=(0, 4.415)))
    prints.append(text_line("OYSTER PERPETUAL DATE", fonts["dial_sans"], 0.61, tracking=0.16, width=11.98, centre=(0, 3.32)))
    prints.append(_model_line(fonts, centre_y=-4.07))
    prints.append(text_line("SUPERLATIVE CHRONOMETER", fonts["dial_sans"], 0.54, tracking=0.10, width=8.56, centre=(0, -5.105)))
    prints.append(text_line("OFFICIALLY CERTIFIED", fonts["dial_sans"], 0.52, tracking=0.10, width=6.51, centre=(0, -5.91)))
    prints.append(text_on_arc("SWISS", fonts["dial_sans"], 0.30, 13.07, 187.6, tracking=0.25, tops_out=False))
    prints.append(text_on_arc("MADE", fonts["dial_sans"], 0.30, 13.07, 172.9, tracking=0.25, tops_out=False))
    small = coronet(0.44, open_base=False)
    prints.append(affinity.translate(small, 0, -13.07))    # tiny coronet between SWISS and MADE, upright
    mb = MeshBuilder()
    mb.flat_cap(unary_union([p for p in prints if p is not None]), PRINT_Z, up=True)
    objs.append(mb.to_object("dial_print", materials=[M.print_white()], collection=collection, parent=parent))

    # ---- applied coronet at 12 --------------------------------------------------
    mb = MeshBuilder()
    mb.prism(affinity.translate(coronet(2.19), 0, 5.08), 0.0, 0.16, bevel_top=0.03, cap_bot=False, max_seg=0.12)
    objs.append(mb.to_object("dial_coronet_applied", materials=[M.white_gold()], collection=collection, parent=parent, sharp_deg=30))

    # ---- applied hour markers ---------------------------------------------------
    surround, lume = [], []
    h = DIM["marker_h"]
    for hr in (1, 2, 4, 5, 7, 8, 10, 11):
        x, y = polar(DIM["marker_r"], hr * 30)
        surround.append(circle_poly(DIM["marker_dot_r"], 64, x, y).difference(circle_poly(DIM["marker_lume_r"], 64, x, y)))
        lume.append(circle_poly(DIM["marker_lume_r"] + 0.01, 64, x, y))
    for hr, key in ((6, "baton6"), (9, "baton9")):       # the 6 o'clock baton is slimmer than the 9 o'clock one
        b_in, b_out, b_w = DIM[key + "_in"], DIM[key + "_out"], DIM[key + "_w"]
        L = b_out - b_in
        outer = rounded_rect(b_w, L, 0.10, 4, 0, (b_in + b_out) / 2)
        inner = rounded_rect(b_w - 0.42, L - 0.42, 0.05, 3, 0, (b_in + b_out) / 2)
        surround.append(_rot_cw(outer.difference(inner), hr * 30))
        lume.append(_rot_cw(inner.buffer(0.01), hr * 30))
    tri = Polygon([(-DIM["tri_base_w"] / 2, DIM["tri_base_r"]), (DIM["tri_base_w"] / 2, DIM["tri_base_r"]), (0, DIM["tri_tip_r"])])
    tri = tri.buffer(-0.10).buffer(0.10, quad_segs=4)
    tri_in = tri.buffer(-0.22, join_style="mitre")
    surround.append(tri.difference(tri_in))
    lume.append(tri_in.buffer(0.01, join_style="mitre"))
    mb = MeshBuilder()
    mb.prism(unary_union(surround), 0.0, h, bevel_top=0.045, cap_bot=False, max_seg=0.25)
    objs.append(mb.to_object("hour_markers_surround", materials=[M.white_gold()], collection=collection, parent=parent, sharp_deg=30))
    mb = MeshBuilder()
    for g in lume:
        mb.prism(g, 0.0, h - 0.07, cap_bot=False)
    objs.append(mb.to_object("hour_markers_chromalight", materials=[M.chromalight()], collection=collection, parent=parent, sharp_deg=30))

    # ---- rehaut (inner flange) with engraving -------------------------------------
    r0, r1, z0, z1 = R, DIM["rehaut_r_top"], 0.0, DIM["crystal_bot_z"]
    mb = MeshBuilder()
    mb.lathe([(r0, z0), (r0 + 0.02, z0 + 0.12), (r1, z1 - 0.05), (r1 + 0.02, z1), (DIM["crystal_r"] + 0.05, z1)], 360, flip=True)
    objs.append(mb.to_object("rehaut", materials=[M.polished_steel("steel_rehaut", roughness=0.10)], collection=collection, parent=parent, weld=None))
    objs.append(_rehaut_engraving(fonts, collection, parent))
    return objs


def _model_line(fonts, centre_y):
    """'GMT-MASTER II': the letters in the dial sans, then a Roman two drawn
    with its top and bottom bars (letter positions measured on the dial image)."""
    cap = 0.65
    word = text_line("GMT-MASTER", fonts["dial_sans"], cap, tracking=0.10, width=6.10, centre=(-0.45, centre_y))
    x0, x1, bar, serif = 2.93, 3.44, 0.115, 0.075
    y0, y1 = centre_y - cap / 2, centre_y + cap / 2
    two = unary_union([box(x0, y1 - serif, x1, y1), box(x0, y0, x1, y0 + serif),
                       box(x0 + 0.075, y0, x0 + 0.075 + bar, y1), box(x1 - 0.075 - bar, y0, x1 - 0.075, y1)])
    return unary_union([word, two])


def _rehaut_engraving(fonts, collection, parent):
    """ROLEX repeated around the flange, coronet at 12.  The serial number that
    a real watch carries at 6 o'clock is deliberately left out (not invented)."""
    R, r1, z1 = DIM["dial_r"], DIM["rehaut_r_top"], DIM["crystal_bot_z"]
    rv, cap = 14.0, 1.0                              # virtual flat layout, then wrapped onto the cone
    parts = []
    for k in range(12):
        ang = 15 + 30 * k
        if 150 < ang < 210:
            continue
        parts.append(text_on_arc("ROLEX", fonts["dial_wordmark"], cap, rv, ang, tracking=0.55, x_scale=1.1))
    parts.append(affinity.translate(coronet(cap * 1.05, open_base=False), 0, rv - 0.02))
    geom = unary_union([p for p in parts if p is not None])
    mb = MeshBuilder()
    mb.flat_cap(geom, 0.0, up=True)

    def wrap(x, y, z):
        rr = math.hypot(x, y) or 1e-9
        t = 0.16 + 0.68 * (rr - rv) / cap             # 0..1 up the slope
        rc = R + (r1 - R) * t - 0.012
        zc = 0.12 + (z1 - 0.17) * t
        return (x / rr * rc, y / rr * rc, zc)

    mb.transform(wrap)
    return mb.to_object("rehaut_engraving", materials=[M.simple("engraving_matte", (0.10, 0.10, 0.105), roughness=0.55, metallic=1.0)],
                        collection=collection, parent=parent)


# --------------------------------------------------------------------------- #
# hands
# --------------------------------------------------------------------------- #
def _hand_object(name, frame_geom, lume_geom, z, collection, parent, extra=None):
    """Hand = white-gold frame + flush Chromalight infill; origin on the axis."""
    root = bpy.data.objects.new(name, None)
    root.empty_display_size = 0.003
    (collection or bpy.context.scene.collection).objects.link(root)
    root.parent = parent
    root.rotation_mode = "XYZ"
    t = DIM["hand_t"]
    mb = MeshBuilder()
    mb.prism(frame_geom, z, z + t, bevel_top=0.035, bevel_bot=0.02, max_seg=0.3)
    if extra:
        for g, za, zb in extra:
            mb.prism(g, za, zb, bevel_top=0.03, max_seg=0.2)
    mb.to_object(name + "_metal", materials=[M.white_gold()], collection=collection, parent=root, sharp_deg=30)
    if lume_geom is not None and not lume_geom.is_empty:
        mb = MeshBuilder()
        mb.prism(lume_geom, z + 0.02, z + t - 0.03, cap_bot=True)
        mb.to_object(name + "_chromalight", materials=[M.chromalight()], collection=collection, parent=root, sharp_deg=30)
    return root


def build_gmt_hand(parent=None, collection=None):
    """24-hour hand: blue lacquered stem, white-gold framed luminous arrow head.
    It sits above the hour hand and under the minute hand."""
    root = bpy.data.objects.new("hand_gmt", None)
    root.empty_display_size = 0.003
    (collection or bpy.context.scene.collection).objects.link(root)
    root.parent = parent
    root.rotation_mode = "XYZ"
    z, t = DIM["hand_z_gmt"], DIM["hand_t"]
    base, tip, hw, sw = DIM["gmt_tri_base_at"], DIM["gmt_len"], DIM["gmt_tri_w"] / 2, DIM["gmt_stem_w"] / 2
    stem = unary_union([box(-sw, 0.0, sw, base + 0.12), circle_poly(0.98, 48)])
    mb = MeshBuilder()
    mb.prism(stem, z, z + t - 0.03, bevel_top=0.03, bevel_bot=0.02, max_seg=0.3)
    mb.to_object("hand_gmt_stem", materials=[M.gmt_blue()], collection=collection, parent=root, sharp_deg=30)
    tri = Polygon([(-hw, base), (hw, base), (0.0, tip)]).buffer(-0.09).buffer(0.09, quad_segs=5)
    tri_in = tri.buffer(-0.24, join_style="mitre")
    mb = MeshBuilder()
    mb.prism(tri.difference(tri_in), z, z + t, bevel_top=0.035, bevel_bot=0.02, max_seg=0.25)
    mb.to_object("hand_gmt_metal", materials=[M.white_gold()], collection=collection, parent=root, sharp_deg=30)
    mb = MeshBuilder()
    mb.prism(tri_in.buffer(0.012, join_style="mitre"), z + 0.02, z + t - 0.03, cap_bot=True)
    mb.to_object("hand_gmt_chromalight", materials=[M.chromalight()], collection=collection, parent=root, sharp_deg=30)
    return root


def build_hands(parent=None, collection=None):
    """Returns (hour, minute, second, gmt) roots.  Each is drawn pointing at 12
    (+Y) and is rotated clockwise about Z by the animation."""
    fr = 0.17                                          # frame width around the lume
    # ---- hour hand (Mercedes) ----
    cy, cr, tip = DIM["hour_circle_at"], DIM["hour_circle_r"], DIM["hour_len"]
    shaft = Polygon([(-0.50, 0.9), (0.50, 0.9), (0.56, cy - 0.9), (-0.56, cy - 0.9)])
    circ = circle_poly(cr, 72, 0, cy)
    tipg = Polygon([(-0.62, cy + cr - 0.25), (0.62, cy + cr - 0.25), (0.0, tip)])
    hub = circle_poly(1.38, 48)
    outer = unary_union([shaft, circ, tipg, hub]).buffer(0.04).buffer(-0.04)
    spokes = unary_union([affinity.rotate(box(-0.075, 0, 0.075, cr), a, origin=(0, 0)) for a in (180, 60, -60)])
    spokes = affinity.translate(spokes, 0, cy)
    win_c = circle_poly(cr - fr, 72, 0, cy).difference(spokes)
    win_s = Polygon([(-0.50 + fr, 1.75), (0.50 - fr, 1.75), (0.56 - fr, cy - cr - 0.02), (-0.56 + fr, cy - cr - 0.02)])
    win_t = Polygon([(-0.30, cy + cr + 0.10), (0.30, cy + cr + 0.10), (0.0, tip - 0.42)])
    lume = unary_union([win_c, win_s, win_t])
    hour = _hand_object("hand_hour", outer.difference(lume.buffer(0.012)), lume, DIM["hand_z_hour"], collection, parent,
                        extra=[(circle_poly(0.5, 32), 0.0, DIM["hand_z_hour"])])
    # ---- minute hand ----
    L = DIM["minute_len"]
    body = Polygon([(-0.26, 0.6), (-0.64, 1.9), (-0.60, L - 1.9), (0.0, L), (0.60, L - 1.9), (0.64, 1.9), (0.26, 0.6)])
    outer = unary_union([body, circle_poly(1.05, 48)]).buffer(0.03).buffer(-0.03)
    lume = Polygon([(-0.64 + fr, 2.25), (0.64 - fr, 2.25), (0.60 - fr, L - 2.25), (-0.60 + fr, L - 2.25)])
    minute = _hand_object("hand_minute", outer.difference(lume.buffer(0.012)), lume, DIM["hand_z_minute"], collection, parent)
    # ---- seconds hand ----
    L, dot, tail = DIM["second_len"], DIM["second_dot_at"], DIM["second_tail"]
    needle = Polygon([(-0.11, -tail), (0.11, -tail), (0.085, dot), (0.045, L), (-0.045, L), (-0.085, dot)])
    ring = circle_poly(0.70, 48, 0, dot)
    lume = circle_poly(0.52, 48, 0, dot)
    outer = unary_union([needle, ring, circle_poly(0.62, 40, 0, -tail), circle_poly(0.80, 40)])
    zs = DIM["hand_z_second"]
    second = _hand_object("hand_second", outer.difference(lume.buffer(0.012)), lume, zs, collection, parent,
                          extra=[(circle_poly(0.42, 32), zs + DIM["hand_t"], zs + DIM["hand_t"] + 0.16),
                                 (circle_poly(0.13, 16), zs + DIM["hand_t"] + 0.16, zs + DIM["hand_t"] + 0.24)])
    return hour, minute, second, build_gmt_hand(parent, collection)


# --------------------------------------------------------------------------- #
# sapphire crystal + Cyclops
# --------------------------------------------------------------------------- #
def cyclops_footprint() -> Polygon:
    w, h = DIM["cyclops_w"], DIM["cyclops_h"]
    # straight sides, gently bowed top and bottom, as on the official image
    base = rounded_rect(w, h - 0.5, 1.25, 10, DIM["cyclops_x"], 0)
    bow = affinity.scale(circle_poly(1.0, 120), w * 0.62, h / 2, origin=(0, 0))
    bow = affinity.translate(bow, DIM["cyclops_x"], 0)
    return base.union(bow.intersection(box(DIM["cyclops_x"] - w / 2, -h, DIM["cyclops_x"] + w / 2, h))).buffer(0.05).buffer(-0.05)


def build_crystal(parent=None, collection=None, detail: float = 1.0):
    rc, zt, zb, ch = DIM["crystal_r"], DIM["crystal_top_z"], DIM["crystal_bot_z"], DIM["crystal_chamfer"]
    n = 360
    mb = MeshBuilder()
    # underside, cylindrical edge, chamfer (lathed); the flat top is cut for the lens
    mb.lathe([(0.0005, zb), (rc, zb), (rc, zt - ch), (rc - ch, zt)], n, flip=False)
    fp = cyclops_footprint()
    top = Polygon([((rc - ch) * math.cos(2 * math.pi * i / n), (rc - ch) * math.sin(2 * math.pi * i / n)) for i in range(n)])
    ring = resample_ring(ring_coords(fp.exterior), 0.12)
    if signed_area(ring) < 0:
        ring = ring[::-1]
    fp_dense = Polygon(ring)
    mb.flat_cap(top.difference(fp_dense), zt, up=True)
    # the lens: spherical cap of radius R over the footprint, with a short wall
    cx, R, sag = DIM["cyclops_x"], DIM["cyclops_R"], DIM["cyclops_sag"]

    def lens_z(x, y):
        d2 = (x - cx) ** 2 + y ** 2
        return zt + max(0.0, sag - (R - math.sqrt(max(1e-9, R * R - d2))))

    K = 22 if detail >= 1 else 10
    rings = []
    for k in range(K + 1):
        s = 1.0 - (k / K) ** 1.15 * 0.998 if k else 1.0
        rings.append([(cx + (x - cx) * s, y * s) for x, y in ring])
    wall_top = [(cx + (x - cx) * 0.985, y * 0.985) for x, y in ring]
    mb.ring_wall(ring, zt, wall_top, 0, outward_ccw=True, z1fun=lens_z)
    prev = wall_top
    for k in range(1, K + 1):
        mb.ring_wall(prev, 0, rings[k], 0, outward_ccw=True, z0fun=lens_z, z1fun=lens_z)
        prev = rings[k]
    mb.flat_cap(Polygon(prev), 0, up=True, zfun=lens_z)
    obj = mb.to_object("crystal_sapphire", materials=[M.sapphire()], collection=collection, parent=parent,
                       sharp_deg=25.0, recalc=True)
    # seat ring and gasket visible through the crystal edge
    mb = MeshBuilder()
    mb.lathe([(rc + 0.03, zb - 0.02), (rc + 0.03, DIM["insert_z_in"] - 0.10), (DIM["insert_r_in"] - 0.05, DIM["insert_z_in"] - 0.10)], 240, flip=False)
    gasket = mb.to_object("crystal_gasket", materials=[M.gasket()], collection=collection, parent=parent, weld=None)
    return obj, gasket
