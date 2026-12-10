"""Oysterlock folding safety clasp (simplified, documented as estimated).

Layout along the bracelet, in the direction of travel 12-o'clock chain ->
clasp -> 6-o'clock chain:

    12-chain ==[L pin] COVER ......... (R end)   [E pin]== 6-chain
                        \\  blade A (fork)  hinge H1 under the cover
                         \\ hinge H2
                          blade B (centre blade) -> end piece E, which carries
                          the 6-chain pin and the hinged safety flap

All 2-D coordinates are "cover frame" millimetres: x along the cover (L -> R),
z outward (the brushed outer face is at z = +link_t/2), origin at the cover
centre on the pin line.  Every part is its own object whose origin is its
hinge, so the linkage is posed with one location + one angle per part.

Object-local axes (same as the links): X along, Y = pin axis, Z outward.
"""
from __future__ import annotations

import math

import bpy
import numpy as np
from shapely import affinity
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

import materials as M
import mechanisms as mech
from watch_geometry import DIM, MM, MeshBuilder, coronet, round_corners

T = DIM["link_t"]
CL, CW, CH = DIM["cover_len"], DIM["cover_w"], DIM["cover_h"]
PLATE = 0.6
FLAP_L = DIM["flap_len"]
PIN_X = CL / 2 + 1.9                       # |x| of the chain pins at both cover ends (closed)
H1 = (12.0, -0.3)
LA = 22.0                                  # blade A, hinge to hinge
H2_CLOSED = (H1[0] - LA, H1[1])
E_LOCAL = (PIN_X - H2_CLOSED[0], 0.0 - H2_CLOSED[1])            # 6-chain pin in blade-B frame
FLAP_HINGE_C = (CL / 2 + 0.8, T / 2 - 0.3)                      # closed, cover frame
FLAP_HINGE_LOCAL = (FLAP_HINGE_C[0] - H2_CLOSED[0], FLAP_HINGE_C[1] - H2_CLOSED[1])
W_CLASP = DIM["bracelet_w_clasp"]


def _to_local(x, y, z):
    """(along, outward, width) -> object axes (X along, Y pin axis, Z outward)."""
    return (x, -z, y)


def _spans(kind: str, W: float):
    wc = DIM["centre_frac"] * W
    g = 0.035
    return {"C": [(-wc / 2 + g, wc / 2 - g)], "O": [(wc / 2 + g, W / 2), (-W / 2, -wc / 2 - g)]}[kind]


def _other(kind: str) -> str:
    return "O" if kind == "C" else "C"


def _barrel(mb: MeshBuilder, cx: float, cz: float, r: float, w0: float, w1: float, mat: int = 1):
    start = len(mb.v)
    mb.lathe([(0.0005, w0), (r - 0.08, w0), (r, w0 + 0.08), (r, w1 - 0.08), (r - 0.08, w1), (0.0005, w1)], 28, mat=mat)
    mb.transform(lambda x, y, z: (x + cx, -z, y + cz), start)


def _prism(mb: MeshBuilder, prof, w0, w1, *, bevel=0.10, mats=(0, 1, 1), max_seg=0.35, shift=(0.0, 0.0)):
    """Extrude an (along, outward) profile across the width; side = mats[0],
    caps = mats[1], chamfers = mats[2]."""
    start = len(mb.v)
    if shift != (0.0, 0.0):
        prof = affinity.translate(prof, -shift[0], -shift[1])
    mb.prism(prof, w0, w1, bevel_top=bevel, bevel_bot=bevel, mat_side=mats[0], mat_top=mats[1], mat_bot=mats[1],
             mat_bevel=mats[2], max_seg=max_seg)
    mb.transform(_to_local, start)


def build_clasp(root, collection, chain_kind_at_cover: str = "C", chain_kind_at_e: str = "C", prefix: str = "clasp"):
    """Build the four rigid parts.  `chain_kind_at_*` is the kind ('O' outer
    pair / 'C' centre link) of the chain body that meets the clasp at each end;
    the clasp carries the complementary knuckles."""
    mats = [M.brushed_steel("X"), M.polished_steel()]
    parts = {}

    # ---------------------------------------------------------------- cover
    mb = MeshBuilder()
    zt = T / 2
    x_step = CL / 2 - FLAP_L
    plate = Polygon([(-CL / 2, zt), (x_step, zt), (x_step, zt - PLATE), (CL / 2, zt - PLATE), (CL / 2, zt - 2 * PLATE),
                     (x_step - PLATE, zt - 2 * PLATE), (x_step - PLATE, zt - PLATE), (-CL / 2, zt - PLATE)])
    _prism(mb, plate, -CW / 2 + PLATE - 0.02, CW / 2 - PLATE + 0.02, bevel=0.0)
    zb = zt - CH
    wall = Polygon([(CL / 2, zt - PLATE), (CL / 2, -1.5), (CL / 2 - 3.4, zb), (-CL / 2 + 3.4, zb), (-CL / 2, -1.5),
                    (-CL / 2, zt), (x_step, zt), (x_step, zt - PLATE)])
    wall = wall.buffer(-0.25, quad_segs=5).buffer(0.25, quad_segs=5)
    for w0, w1 in ((CW / 2 - PLATE, CW / 2), (-CW / 2, -CW / 2 + PLATE)):
        _prism(mb, wall, w0, w1, bevel=0.12)
    # knuckles for the 12-o'clock chain pin
    tab = box(-PIN_X - DIM["pitch"] / 2 + 0.03, -T / 2, -CL / 2 + 0.6, T / 2)
    tab = round_corners(tab, 1.2, 8)
    for w0, w1 in _spans(_other(chain_kind_at_cover), W_CLASP):
        _prism(mb, tab, w0, w1, bevel=0.14)
    # hinge knuckles for blade A under the cover
    for sgn in (1, -1):
        w0, w1 = sorted((sgn * 4.75, sgn * (CW / 2 - PLATE)))
        _barrel(mb, H1[0], H1[1], 0.75, w0, w1)
    parts["cover"] = mb.to_object(f"{prefix}_cover", materials=mats, collection=collection, parent=root, sharp_deg=30)

    # ---------------------------------------------------------------- blade A (fork)
    mb = MeshBuilder()
    rail = round_corners(box(-0.6, -0.4, LA + 0.6, 0.4), 0.3, 5)
    for sgn in (1, -1):
        w0, w1 = sorted((sgn * 2.75, sgn * 4.6))
        _prism(mb, rail, w0, w1, bevel=0.07, mats=(0, 1, 1))
    bar = round_corners(box(1.3, -0.4, 4.6, 0.4), 0.3, 5)
    _prism(mb, bar, -2.76, 2.76, bevel=0.07, mats=(0, 1, 1))
    _barrel(mb, 0.0, 0.0, 0.7, -4.6, 4.6)
    for sgn in (1, -1):
        w0, w1 = sorted((sgn * 2.75, sgn * 4.6))
        _barrel(mb, LA, 0.0, 0.7, w0, w1)
    parts["blade_a"] = mb.to_object(f"{prefix}_blade_a", materials=mats, collection=collection, parent=root, sharp_deg=30)

    # ---------------------------------------------------------------- blade B + end piece E
    mb = MeshBuilder()
    zB = -1.2                                         # blade-B plane relative to its hinge (clears blade A)
    x_e0 = 13.2 - H2_CLOSED[0]
    blade = unary_union([box(-0.55, -0.4, 1.7, 0.4), box(0.9, zB - 0.4, 1.7, 0.4), box(0.9, zB - 0.4, x_e0 + 0.3, zB + 0.4)])
    blade = round_corners(blade, 0.18, 4)
    _prism(mb, blade, -2.2, 2.2, bevel=0.07, mats=(0, 1, 1))
    _barrel(mb, 0.0, 0.0, 0.7, -2.6, 2.6)
    block = box(x_e0, -1.9 - H2_CLOSED[1], 17.6 - H2_CLOSED[0], 0.25 - H2_CLOSED[1])
    block = round_corners(block, 0.3, 5)
    _prism(mb, block, -6.4, 6.4, bevel=0.12, mats=(0, 1, 1))
    tab = box(17.3 - H2_CLOSED[0], -T / 2 - H2_CLOSED[1], PIN_X + DIM["pitch"] / 2 - 0.03 - H2_CLOSED[0], T / 2 - H2_CLOSED[1])
    tab = round_corners(tab, 1.2, 8)
    for w0, w1 in _spans(_other(chain_kind_at_e), W_CLASP):
        _prism(mb, tab, w0, w1, bevel=0.14)
    _barrel(mb, FLAP_HINGE_LOCAL[0], FLAP_HINGE_LOCAL[1], 0.32, -CW / 2, CW / 2)
    parts["blade_b"] = mb.to_object(f"{prefix}_blade_b", materials=mats, collection=collection, parent=root, sharp_deg=30)

    # ---------------------------------------------------------------- safety flap (flap frame: x to the free end, outer face at -z)
    mb = MeshBuilder()
    plate = Polygon([(0.0, -0.3), (FLAP_L - 0.5, -0.3), (FLAP_L, -0.05), (FLAP_L, 0.3), (0.0, 0.3)])
    plate = plate.buffer(-0.08, quad_segs=3).buffer(0.08, quad_segs=3)
    _prism(mb, plate, -CW / 2, CW / 2, bevel=0.10)
    # crown-shaped lever applied at the free end (overhangs the flap, proud of the cover)
    start = len(mb.v)
    cor = coronet(3.5, open_base=False)
    mb.prism(cor, 0.28, 0.85, bevel_top=0.06, mat_side=1, mat_top=1, cap_bot=False, max_seg=0.2)
    mb.transform(lambda px, py, pz: (py + FLAP_L - 2.75, px, -pz), start)
    parts["flap"] = mb.to_object(f"{prefix}_flap", materials=mats, collection=collection, parent=root, sharp_deg=30)
    for o in parts.values():
        o.rotation_mode = "XYZ"
    return parts


# --------------------------------------------------------------------------- #
def clasp_pose(alpha_deg: float, beta_deg: float, flap_deg: float, origin=(0.0, 0.0), theta_deg: float = 0.0):
    """2-D pose of every part in chain space.  Returns {name: (x, z, angle_deg)}
    plus 'l_pin', 'e_pin' (points) and 'e_dir' (unit vector of the 6-chain)."""
    def out(p, ang=0.0):
        x, z = mech.rot2(p, theta_deg)
        return (origin[0] + x, origin[1] + z)

    a, b = math.radians(alpha_deg), math.radians(beta_deg)
    h2 = (H1[0] - LA * math.cos(a), H1[1] - LA * math.sin(a))
    th_b = alpha_deg - beta_deg
    ex, ez = mech.rot2(E_LOCAL, th_b)
    fx, fz = mech.rot2(FLAP_HINGE_LOCAL, th_b)
    pose = {
        "cover": (*out((0.0, 0.0)), theta_deg),
        "blade_a": (*out(H1), theta_deg + 180.0 + alpha_deg),
        "blade_b": (*out(h2), theta_deg + th_b),
        "flap": (*out((h2[0] + fx, h2[1] + fz)), theta_deg + th_b + 180.0 - flap_deg),
        "l_pin": out((-PIN_X, 0.0)),
        "e_pin": out((h2[0] + ex, h2[1] + ez)),
        "e_dir": mech.rot2((1.0, 0.0), theta_deg + th_b),
    }
    return pose


def apply_pose(parts: dict, pose: dict, y_c: float = 0.0, frame: int | None = None):
    for name, obj in parts.items():
        x, z, ang = pose[name]
        obj.location = (x * MM, y_c * MM, z * MM)
        obj.rotation_euler = (0.0, -math.radians(ang), 0.0)
        if frame is not None:
            obj.keyframe_insert("location", frame=frame)
            obj.keyframe_insert("rotation_euler", frame=frame)
