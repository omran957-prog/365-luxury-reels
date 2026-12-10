"""Triplock screw-down winding crown and its case tube.

The crown is built around its own axis and parented to an empty ("crown")
whose local +X is the winding axis.  Animation slides the empty along X
(unscrewed / screwed down) and rotates it about X (winding).
"""
from __future__ import annotations

import math

import bpy
import numpy as np
from shapely import affinity
from shapely.ops import unary_union

import materials as M
from watch_geometry import DIM, MM, MeshBuilder, circle_poly, coronet


def _axis_to_x(x, y, z):
    """Lathe axis (Z) -> crown axis (+X), keeping handedness."""
    return (z, x, y)


def crown_base_x() -> float:
    """X of the crown's inner face when screwed down."""
    return DIM["crown_end_x"] - DIM["crown_len"]


def build_crown(parent=None, collection=None, detail: float = 1.0):
    coll = collection or bpy.context.scene.collection
    root = bpy.data.objects.new("crown", None)
    root.empty_display_size = 0.004
    coll.objects.link(root)
    root.parent = parent
    root.rotation_mode = "XYZ"
    root.location = (crown_base_x() * MM, 0.0, DIM["crown_z"] * MM)

    nt = DIM["crown_teeth"]
    per = 20 if detail >= 1 else 10
    n = nt * per
    rs = DIM["crown_r"] / 3.5                   # the profile below is laid out for a 7.0 mm crown
    R, Ln = 3.5, DIM["crown_len"]
    root_r = R - 0.36
    # (r, s, fluted) -- s runs outwards along the crown axis
    prof = [(2.75, 0.0, 0), (3.02, 0.0, 0), (3.10, 0.08, 0), (root_r, 0.22, 0)]
    prof += [(R, 0.34, 1), (R, 0.60, 1), (R, 1.20, 1), (R, 1.80, 1), (R, 2.36, 1), (root_r + 0.05, 2.52, 0)]
    prof += [(3.36, 2.62, 0), (3.40, 2.80, 0), (3.30, 3.08, 0), (3.02, 3.38, 0), (2.52, 3.62, 0),
             (1.80, 3.78, 0), (0.95, 3.87, 0), (0.0005, Ln, 0)]
    flags = [p[2] for p in prof]

    def rfun(th, r, s, k):
        if not flags[k]:
            return np.full_like(th, r), np.full_like(th, s)
        ph = (th * nt / (2 * math.pi)) % 1.0
        # trapezoidal gear tooth: flat crest 26 %, flanks 22 % each, root 30 %
        d = np.abs(ph - 0.5)                         # 0 at crest centre ... 0.5 at root centre
        prof_t = np.clip((0.35 - d) / 0.22, 0.0, 1.0)
        return root_r + (r - root_r) * prof_t, np.full_like(th, s)

    mb = MeshBuilder()
    mb.lathe([(r, s) for r, s, _ in prof], n, rfun=rfun, flip=False)
    mb.transform(lambda x, y, z: (x * rs, y * rs, z))
    mb.transform(_axis_to_x)
    body = mb.to_object("crown_body", materials=[M.polished_steel()], collection=coll, parent=root, sharp_deg=26.0, weld=None)

    # emblem: coronet over three dots (Triplock, Oystersteel) in relief on the cap
    emb = coronet(2.55 * rs)
    emb = affinity.translate(emb, 0, -0.55 * rs)
    dots = [circle_poly(0.17 * rs, 20, dx * rs, -1.18 * rs) for dx in (-0.62, 0.0, 0.62)]
    mb = MeshBuilder()
    mb.prism(unary_union([emb] + dots), Ln - 0.30, Ln + 0.05, bevel_top=0.035, cap_bot=False, max_seg=0.12)
    # prism is drawn in (x, y) with +Z out of the cap: map (x, y, z) -> crown axis X, emblem up = +Z world
    mb.transform(lambda x, y, z: (z, -x, y))
    mb.to_object("crown_emblem", materials=[M.polished_steel()], collection=coll, parent=root, sharp_deg=30)

    # inner stem / seal shoulder that shows when the crown is unscrewed
    mb = MeshBuilder()
    mb.lathe([(2.60 * rs, -2.2), (2.60 * rs, 0.02)], 96, flip=False)
    mb.transform(_axis_to_x)
    mb.to_object("crown_inner_skirt", materials=[M.polished_steel()], collection=coll, parent=root, weld=None)
    return root


def build_crown_tube(parent=None, collection=None):
    """Threaded case tube the crown screws onto (fixed to the case)."""
    coll = collection or bpy.context.scene.collection
    x0, x1 = DIM["case_r"] - 0.4, crown_base_x() + 1.55
    prof = []
    s = 0.0
    n_thread = 7
    Ltot = x1 - x0
    for i in range(n_thread * 4 + 1):
        s = Ltot * i / (n_thread * 4)
        r = 2.30 + (0.13 if i % 4 in (1, 2) else 0.0)
        prof.append((r, s))
    prof.append((0.0005, Ltot))
    mb = MeshBuilder()
    mb.lathe(prof, 96, flip=False)
    mb.transform(lambda x, y, z: (z + x0, x, y + DIM["crown_z"]))
    return mb.to_object("crown_tube", materials=[M.polished_steel("steel_satin_tube", roughness=0.22)], collection=coll,
                        parent=parent, sharp_deg=40.0, weld=None)
