"""Exports the flat (plan-view) shapes of the measured GMT-Master II model
as SVG path data, in millimetres, for the illustrated film.

    python3 tools/export_shapes.py

Reads the geometry of ../365-gmt-batman-002/src (the measured model of
episode 002: every dimension there was taken from Rolex's own catalogue
images, see that project's README) and writes assets/gmt_shapes.json.
The film itself needs only that JSON, not Blender.

Coordinates: origin at the dial centre, x towards the crown, y DOWN (SVG),
so 12 o'clock is at negative y.  Hands are drawn pointing at 12.
"""
from __future__ import annotations

import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "365-gmt-batman-002", "src"))

from shapely import affinity  # noqa: E402
from shapely.geometry import Polygon, box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

import bezel as B  # noqa: E402
import case as C  # noqa: E402
import dial as D  # noqa: E402
from watch_geometry import DIM, circle_poly, iter_polys, polar, rounded_rect  # noqa: E402


def _ring(coords):
    pts = list(coords)
    if pts[0] == pts[-1]:
        pts = pts[:-1]
    return "M" + " L".join(f"{x:.3f},{-y:.3f}" for x, y in pts) + " Z"


def path(geom, tol: float = 0.006) -> str:
    """Shapely geometry -> SVG path data (fill-rule evenodd), y flipped."""
    if geom is None or geom.is_empty:
        return ""
    out = []
    for poly in iter_polys(geom.simplify(tol)):
        out.append(_ring(poly.exterior.coords))
        out.extend(_ring(r.coords) for r in poly.interiors)
    return " ".join(out)


def rot_cw(geom, deg):
    return affinity.rotate(geom, -deg, origin=(0, 0))


def hands():
    fr = 0.17
    cy, cr, tip = DIM["hour_circle_at"], DIM["hour_circle_r"], DIM["hour_len"]
    shaft = Polygon([(-0.50, 0.9), (0.50, 0.9), (0.56, cy - 0.9), (-0.56, cy - 0.9)])
    circ = circle_poly(cr, 72, 0, cy)
    tipg = Polygon([(-0.62, cy + cr - 0.25), (0.62, cy + cr - 0.25), (0.0, tip)])
    hub = circle_poly(1.38, 48)
    hour_outer = unary_union([shaft, circ, tipg, hub]).buffer(0.04).buffer(-0.04)
    spokes = unary_union([affinity.rotate(box(-0.075, 0, 0.075, cr), a, origin=(0, 0)) for a in (180, 60, -60)])
    spokes = affinity.translate(spokes, 0, cy)
    win_c = circle_poly(cr - fr, 72, 0, cy).difference(spokes)
    win_s = Polygon([(-0.50 + fr, 1.75), (0.50 - fr, 1.75), (0.56 - fr, cy - cr - 0.02), (-0.56 + fr, cy - cr - 0.02)])
    win_t = Polygon([(-0.30, cy + cr + 0.10), (0.30, cy + cr + 0.10), (0.0, tip - 0.42)])
    hour_lume = unary_union([win_c, win_s, win_t])

    L = DIM["minute_len"]
    body = Polygon([(-0.26, 0.6), (-0.64, 1.9), (-0.60, L - 1.9), (0.0, L), (0.60, L - 1.9), (0.64, 1.9), (0.26, 0.6)])
    min_outer = unary_union([body, circle_poly(1.05, 48)]).buffer(0.03).buffer(-0.03)
    min_lume = Polygon([(-0.64 + fr, 2.25), (0.64 - fr, 2.25), (0.60 - fr, L - 2.25), (-0.60 + fr, L - 2.25)])

    L, dot, tail = DIM["second_len"], DIM["second_dot_at"], DIM["second_tail"]
    needle = Polygon([(-0.11, -tail), (0.11, -tail), (0.085, dot), (0.045, L), (-0.045, L), (-0.085, dot)])
    sec_outer = unary_union([needle, circle_poly(0.70, 48, 0, dot), circle_poly(0.62, 40, 0, -tail), circle_poly(0.80, 40)])
    sec_lume = circle_poly(0.52, 48, 0, dot)

    base, gtip, hw, sw = DIM["gmt_tri_base_at"], DIM["gmt_len"], DIM["gmt_tri_w"] / 2, DIM["gmt_stem_w"] / 2
    stem = unary_union([box(-sw, 0.0, sw, base + 0.12), circle_poly(0.98, 48)])
    tri = Polygon([(-hw, base), (hw, base), (0.0, gtip)]).buffer(-0.09).buffer(0.09, quad_segs=5)
    tri_in = tri.buffer(-0.24, join_style="mitre")
    return {
        "hour": {"outer": path(hour_outer), "lume": path(hour_lume), "len": tip},
        "minute": {"outer": path(min_outer), "lume": path(min_lume), "len": DIM["minute_len"]},
        "second": {"outer": path(sec_outer), "lume": path(sec_lume), "len": DIM["second_len"]},
        "gmt": {"stem": path(stem), "tri": path(tri), "tri_lume": path(tri_in), "len": gtip, "tri_base_at": base,
                "stem_w": DIM["gmt_stem_w"]},
    }


def markers():
    out = {"dots": [], "batons": [], "triangle": {}}
    for hr in (1, 2, 4, 5, 7, 8, 10, 11):
        x, y = polar(DIM["marker_r"], hr * 30)
        out["dots"].append({"hour": hr, "cx": round(x, 3), "cy": round(-y, 3), "r": DIM["marker_dot_r"], "r_lume": DIM["marker_lume_r"]})
    for hr, key in ((6, "baton6"), (9, "baton9")):
        b_in, b_out, b_w = DIM[key + "_in"], DIM[key + "_out"], DIM[key + "_w"]
        L = b_out - b_in
        outer = rounded_rect(b_w, L, 0.10, 4, 0, (b_in + b_out) / 2)
        inner = rounded_rect(b_w - 0.42, L - 0.42, 0.05, 3, 0, (b_in + b_out) / 2)
        out["batons"].append({"hour": hr, "outer": path(rot_cw(outer, hr * 30)), "lume": path(rot_cw(inner, hr * 30))})
    tri = Polygon([(-DIM["tri_base_w"] / 2, DIM["tri_base_r"]), (DIM["tri_base_w"] / 2, DIM["tri_base_r"]), (0, DIM["tri_tip_r"])])
    tri = tri.buffer(-0.10).buffer(0.10, quad_segs=4)
    out["triangle"] = {"outer": path(tri), "lume": path(tri.buffer(-0.22, join_style="mitre"))}
    return out


def main():
    win = box(DIM["date_x_in"], -DIM["date_h"] / 2, DIM["date_x_out"], DIM["date_h"] / 2).buffer(-0.12).buffer(0.12, quad_segs=4)
    numerals = [{"hour": hr, "text": str(hr), "d": path(B.numeral(str(hr), hr), 0.004)} for hr in range(2, 24, 2)]
    dots = []
    for hr in range(1, 24, 2):
        x, y = polar(B.NUM_R_IN + B.DOT_R, hr * 15.0)
        dots.append({"hour": hr, "cx": round(x, 3), "cy": round(-y, 3), "r": B.DOT_R})
    tri = Polygon([(-B.TRI_HALF_W, B.NUM_R_OUT), (B.TRI_HALF_W, B.NUM_R_OUT), (0, B.NUM_R_IN + 0.08)]).buffer(-0.14).buffer(0.14, quad_segs=5)
    data = {
        "units": "mm; origin at the dial centre; x towards the crown; y down; hands point at 12",
        "source": "365-gmt-batman-002/src (measured from Rolex catalogue images; see that project's README)",
        "dim": {k: DIM[k] for k in (
            "case_r", "bezel_r", "bezel_teeth", "bezel_flute_depth", "bezel_lip_r", "insert_r_out", "insert_r_in", "crystal_r",
            "dial_r", "rehaut_r_top", "track_in", "track_out", "lug_to_lug", "lug_inner_half", "lug_tip_outer_half",
            "guard_x", "guard_slot_half_y", "crown_r", "crown_len", "crown_end_x", "crown_teeth", "pitch",
            "bracelet_w_lug", "bracelet_w_clasp", "centre_frac", "cyclops_x", "cyclops_w", "cyclops_h",
            "date_x_in", "date_x_out", "date_h", "marker_r")},
        "case": path(C.case_outline(), 0.01),
        "bezel": {"numerals": numerals, "dots": dots, "triangle": path(tri),
                  "blue_half": "hours 6 through 12 to 18 (the lower half when the triangle is at 12)"},
        "markers": markers(),
        "date_window": path(win),
        "cyclops": path(D.cyclops_footprint()),
        "hands": hands(),
    }
    out = os.path.join(ROOT, "assets", "gmt_shapes.json")
    json.dump(data, open(out, "w"), indent=1)
    print("wrote", os.path.relpath(out, ROOT), os.path.getsize(out), "bytes;", len(numerals), "numerals")


if __name__ == "__main__":
    main()
