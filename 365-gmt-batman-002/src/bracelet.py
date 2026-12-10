"""Oyster bracelet (brushed outer links, polished centre links): three-piece
links, solid end links, and the closed loop used in the film.

Kinematic model.  Pivot pins are DIM['pitch'] apart.  Rigid bodies alternate
between an outer-link pair ('O') and a centre link ('C'); every body spans two
consecutive pins and overhangs each by half a pitch, so neighbouring bodies of
the same kind butt end to end exactly as on the real bracelet.

"Chain space" is 2-D: (a, b) in millimetres, embedded as (a, 0, b) under a
layout root whose local Y is the pin axis.  A body travelling in direction
theta has its outer face on the left of travel:  rotation_euler = (0, -theta, 0).

Layouts
  loop   closed bracelet around an elliptical path, parented to the watch
         (shots 1, 2, 4, 5, 6).  The ellipse is solved so that a whole number
         of exact-pitch links closes on the clasp.
  table  bracelet lying on its side on the studio table with the Oysterlock
         open (shot 3).  The 6-o'clock chain is re-fitted every frame.
"""
from __future__ import annotations

import math

import bpy
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

import clasp as C
import materials as M
import mechanisms as mech
from watch_geometry import DIM, MM, MeshBuilder, round_corners

P = DIM["pitch"]
T = DIM["link_t"]
N_PINS = 17                      # pins per side, lug pin ... clasp pin  (16 bodies = 8 links)
ELLIPSE_A = 34.0


def kind_of(i: int) -> str:
    """Body i counted from the lug: outer pair first (the end link carries the centre knuckle)."""
    return "O" if i % 2 == 0 else "C"


def width_at(i: int, n_bodies: int) -> float:
    w0, w1 = DIM["bracelet_w_lug"], DIM["bracelet_w_clasp"]
    u = min(1.0, (i + 0.5) / (n_bodies * 0.82))        # the taper is complete a few links before the clasp
    return w0 + (w1 - w0) * u


def link_mesh(kind: str, W: float, name: str):
    prof = round_corners(box(-P + 0.03, -T / 2, P - 0.03, T / 2), 1.22, 8)
    mb = MeshBuilder()
    for w0, w1 in C._spans(kind, W):
        C._prism(mb, prof, w0, w1, bevel=0.17, max_seg=0.3)
    return mb


def pose_body(obj, pa, pb, y_c: float = 0.0, frame: int | None = None, prev_angle: float | None = None):
    th = math.atan2(pb[1] - pa[1], pb[0] - pa[0])
    if prev_angle is not None:                           # keep the angle continuous for interpolation
        while th - prev_angle > math.pi:
            th -= 2 * math.pi
        while th - prev_angle < -math.pi:
            th += 2 * math.pi
    obj.location = ((pa[0] + pb[0]) / 2 * MM, y_c * MM, (pa[1] + pb[1]) / 2 * MM)
    obj.rotation_euler = (0.0, -th, 0.0)
    if frame is not None:
        obj.keyframe_insert("location", frame=frame)
        obj.keyframe_insert("rotation_euler", frame=frame)
    return th


def build_chain(name: str, n_bodies: int, kinds, widths, root, collection):
    mats = [M.brushed_steel("X"), M.polished_steel()]
    mats_centre = [M.polished_steel(), M.polished_steel()]     # centre links are polished on this bracelet
    objs = []
    for i in range(n_bodies):
        mb = link_mesh(kinds[i], widths[i], f"{name}_{i:02d}")
        o = mb.to_object(f"{name}_{i:02d}_{kinds[i]}", materials=mats_centre if kinds[i] == "C" else mats, collection=collection, parent=root, sharp_deg=30)
        o.rotation_mode = "XYZ"
        objs.append(o)
    return objs


# --------------------------------------------------------------------------- #
# loop layout
# --------------------------------------------------------------------------- #
def _ellipse_poly(b: float, n: int = 1400):
    """Path from the 12-o'clock lug pin down and round to the 6-o'clock side."""
    a = ELLIPSE_A
    y0, z0 = DIM["p0_y"], DIM["p0_z"]
    phi0 = math.acos(y0 / a)
    zc = z0 - b * math.sin(phi0)
    pts = []
    for i in range(n + 1):
        phi = phi0 - (phi0 + math.pi + phi0) * i / n      # phi0 -> -(pi + phi0): the mirrored lug pin
        pts.append((a * math.cos(phi), zc + b * math.sin(phi)))
    return pts


def solve_loop():
    """Find the ellipse depth b for which pin N_PINS-1 lands exactly on the
    clasp's 12-side pin (a = +PIN_X).  Returns (b, pins12)."""
    target = C.PIN_X

    def err(b):
        pins = mech.chain_on_polyline(_ellipse_poly(b), P, N_PINS)
        return pins[-1][0] - target, pins

    lo, hi = 14.0, 40.0
    elo, _ = err(lo)
    ehi, _ = err(hi)
    if elo * ehi > 0:
        raise RuntimeError(f"bracelet loop cannot close: err({lo})={elo:.2f}, err({hi})={ehi:.2f}")
    for _ in range(60):
        mid = (lo + hi) / 2
        em, pins = err(mid)
        if elo * em <= 0:
            hi, ehi = mid, em
        else:
            lo, elo = mid, em
    return mid, pins


def end_link(sign: int, parent, collection):
    """Solid end link filling the lugs (watch frame).  sign = +1 at 12 o'clock."""
    y0, z0 = DIM["p0_y"], DIM["p0_z"]
    W = 2 * DIM["lug_inner_half"] - 0.12
    wc = DIM["centre_frac"] * DIM["bracelet_w_lug"]
    top = [(18.6, 0.22), (20.2, 0.02), (21.6, -0.52), (22.8, -1.30), (23.7, -2.15), (24.2, -2.75)]
    body = Polygon(top + [(24.35, -4.3), (24.0, -5.75), (21.5, -5.35), (18.6, -4.95)])
    body = body.buffer(-0.25, quad_segs=5).buffer(0.25, quad_segs=5)
    knuckle = round_corners(box(22.6, z0 - T / 2, y0 + P / 2 - 0.03, z0 + T / 2), 1.2, 8)
    mb = MeshBuilder()
    # profile is (y, z); extrude along x.  (y, z, x) -> watch (x, y, z)
    # brushed shoulders, polished centre (three pieces across the width, as on the links)
    for w0, w1, ms in ((-W / 2, -wc / 2, 0), (-wc / 2, wc / 2, 1), (wc / 2, W / 2, 0)):
        mb.prism(body, w0, w1, bevel_top=0.05 if abs(w0) < W / 2 - 1e-6 else 0.15, bevel_bot=0.05 if abs(w1) < W / 2 - 1e-6 else 0.15,
                 mat_side=ms, mat_top=1, mat_bot=1, mat_bevel=1, max_seg=0.4)
    mb.prism(knuckle, -wc / 2 + 0.035, wc / 2 - 0.035, bevel_top=0.15, bevel_bot=0.15, mat_side=1, mat_top=1, mat_bot=1,
             mat_bevel=1, max_seg=0.3)
    mb.transform(lambda py, pz, px: (px, sign * py, pz))
    o = mb.to_object(f"end_link_{'12' if sign > 0 else '6'}", materials=[M.brushed_steel("Y"), M.polished_steel()],
                     collection=collection, parent=parent, sharp_deg=30, recalc=sign < 0)
    return o


def build_loop(watch_root, collection):
    """Closed bracelet + closed clasp, parented to the watch."""
    b, pins12 = solve_loop()
    root = bpy.data.objects.new("bracelet_loop", None)
    collection.objects.link(root)
    root.parent = watch_root
    root.rotation_euler = (0.0, 0.0, math.radians(90.0))      # chain (a, b) -> watch (y, z); pin axis -> watch x
    nb = N_PINS - 1
    kinds = [kind_of(i) for i in range(nb)]
    widths = [width_at(i, nb) for i in range(nb)]
    c12 = build_chain("link12", nb, kinds, widths, root, collection)
    c6 = build_chain("link6", nb, kinds, widths, root, collection)
    pins6 = [(-x, z) for x, z in pins12]                      # mirror image, lug -> clasp
    for i in range(nb):
        pose_body(c12[i], pins12[i], pins12[i + 1])           # travel lug -> clasp: outer face on the left
        pose_body(c6[i], pins6[i + 1], pins6[i])              # travel clasp -> lug on the other side
    parts = C.build_clasp(root, collection, kinds[-1], kinds[-1], prefix="clasp")
    pose = C.clasp_pose(0.0, 0.0, 0.0, origin=(0.0, pins12[-1][1]), theta_deg=180.0)
    C.apply_pose(parts, pose)
    ends = [end_link(+1, watch_root, collection), end_link(-1, watch_root, collection)]
    return {"root": root, "links12": c12, "links6": c6, "clasp": parts, "end_links": ends, "ellipse_b": b,
            "pins12": pins12, "pins6": pins6}


# --------------------------------------------------------------------------- #
# table layout (shot 3)
# --------------------------------------------------------------------------- #
TABLE_N_BODIES = N_PINS - 1
FAR_12 = ((-64.0, -27.0), (-0.74, -0.67))
FAR_6_OPEN = ((66.0, -47.0), (0.70, -0.71))
FAR_6_CLOSED = ((69.0, -30.0), (0.78, -0.63))


def table_state(tl: dict, frame: float):
    """Everything that moves in shot 3 at `frame`: clasp pose and 6-chain pins."""
    q = mech.clasp_closure(tl, frame)
    alpha, beta = mech.clasp_angles(q)
    flap = mech.safety_catch_angle(tl, frame)
    pose = C.clasp_pose(alpha, beta, flap)
    e, d = pose["e_pin"], pose["e_dir"]
    (fo, to), (fc, tc) = FAR_6_OPEN, FAR_6_CLOSED
    s = mech.smoothstep(q)
    far = (fo[0] + (fc[0] - fo[0]) * s, fo[1] + (fc[1] - fo[1]) * s)
    tf = (to[0] + (tc[0] - to[0]) * s, to[1] + (tc[1] - to[1]) * s)
    k0, k1 = 46.0, 60.0
    curve = mech.hermite(e, (d[0] * k0, d[1] * k0), far, (tf[0] * k1, tf[1] * k1), 500)
    pins = mech.chain_on_polyline(curve, P, TABLE_N_BODIES + 1, start=e)
    return {"q": q, "alpha": alpha, "beta": beta, "flap": flap, "pose": pose, "pins6": pins}


def build_table(collection, tl: dict, location=(1.0, 0.0, 0.0)):
    """Bracelet on its side on the table, clasp open.  Chain (a, b) -> world
    (X, Y); the pin axis is vertical."""
    root = bpy.data.objects.new("bracelet_table", None)
    collection.objects.link(root)
    root.rotation_euler = (math.radians(-90.0), 0.0, 0.0)
    root.location = (location[0], location[1], location[2] + (DIM["cover_w"] / 2 + 0.02) * MM)
    nb = TABLE_N_BODIES
    # body 0 is next to the clasp here
    kinds = [kind_of(N_PINS - 2 - i) for i in range(nb)]
    widths = [width_at(N_PINS - 2 - i, N_PINS - 1) for i in range(nb)]
    c12 = build_chain("t_link12", nb, kinds, widths, root, collection)
    c6 = build_chain("t_link6", nb, kinds, widths, root, collection)
    parts = C.build_clasp(root, collection, kinds[0], kinds[0], prefix="t_clasp")
    st = table_state(tl, 0)
    lpin = st["pose"]["l_pin"]
    (f12, t12) = FAR_12
    curve = mech.hermite(lpin, (-50.0, 0.0), f12, (t12[0] * 55, t12[1] * 55), 500)
    pins12 = mech.chain_on_polyline(curve, P, nb + 1, start=lpin)
    yc = [-(w - DIM["cover_w"]) / 2 for w in widths]         # every edge rests on the table
    for i in range(nb):
        pose_body(c12[i], pins12[i + 1], pins12[i], y_c=yc[i])   # travel towards the clasp
    return {"root": root, "links12": c12, "links6": c6, "clasp": parts, "y_c": yc, "pins12": pins12}


def pose_table(tab: dict, tl: dict, frame: float, key_frame: int | None = None, prev: list | None = None):
    st = table_state(tl, frame)
    C.apply_pose(tab["clasp"], st["pose"], frame=key_frame)
    pins = st["pins6"]
    angles = []
    for i, o in enumerate(tab["links6"]):
        angles.append(pose_body(o, pins[i], pins[i + 1], y_c=tab["y_c"][i], frame=key_frame,
                                prev_angle=prev[i] if prev else None))
    return angles
