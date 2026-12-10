"""Shared dimensions and procedural mesh helpers for the GMT-Master II 126710BLNR model.

All dimensions are in millimetres.  Meshes are written to Blender in metres
(`MM`), i.e. the watch is built at true physical size so that focal lengths,
f-stops and depth of field behave like a real macro lens.

Watch coordinate frame
----------------------
origin : centre of the dial, on the dial surface
+X     : 3 o'clock (crown)
+Y     : 12 o'clock
+Z     : out of the dial, towards the crystal

Dimension provenance is recorded in `DIM_NOTES` and in the README: "measured"
means taken from the official Rolex images in references/, scaled so that the
bezel's outer diameter equals the published 40 mm case size; "estimated"
means not determinable from the official material available.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from shapely import affinity
from shapely.geometry import MultiPolygon, Polygon, box
from shapely.ops import unary_union

try:  # Blender is only needed for the mesh-writing helpers
    import bpy
    from mathutils import geometry as mgeom
except ImportError:  # pragma: no cover
    bpy = None
    mgeom = None

MM = 0.001

# --------------------------------------------------------------------------- #
# dimension table (mm)
# --------------------------------------------------------------------------- #
DIM = {
    # --- case ---------------------------------------------------------------
    "case_r": 19.85,            # case middle radius at 9 o'clock            (measured)
    "bezel_r": 20.0,            # bezel radius over the teeth = 40.0 mm dia  (published 40 mm)
    "lug_to_lug": 48.0,         # (measured ~48)
    "lug_inner_half": 10.05,    # 20 mm between lugs                         (published lug width)
    "lug_tip_outer_half": 13.1, # half width over lug tips                   (measured)
    "lug_tangent_deg": 20.0,    # lug flank is tangent to the case circle    (as episode 001)
    "case_top_z": 0.40,         # top of case middle under the bezel         (estimated)
    "case_bot_z": -4.90,        # underside of case middle                   (estimated)
    "lug_tip_top_z": -2.60,     # (estimated)
    "lug_tip_bot_z": -5.60,
    "guard_x": 22.16,           # crown-guard reach from centre              (measured)
    "guard_half_y": 7.6,        # where the guards blend into the case       (measured ~7)
    "guard_slot_half_y": 3.70,  # half width of the crown recess
    # --- caseback -----------------------------------------------------------
    "back_z": -7.40,            # outer face of the solid caseback           (estimated)
    "back_flute_n": 90,         # fine opening flutes                        (estimated count)
    # --- bezel --------------------------------------------------------------
    "bezel_bot_z": 0.45,
    "bezel_rim_z": 3.05,        # top of the steel rim
    "bezel_teeth": 60,          # scallops: FFT of the silhouette of the official bezel image
    "bezel_flute_depth": 0.55,  # (measured: silhouette radius 19.75..20.00 from above)
    "bezel_lip_r": 19.15,       # where the fluted slope meets the flat lip  (measured)
    "insert_r_out": 18.87,      # (measured)
    "insert_r_in": 15.37,       # (measured)
    "insert_z_out": 3.05,
    "insert_z_in": 3.56,        # insert rises towards the crystal           (estimated slope)
    "engrave_depth": 0.11,      # recess of the platinum-filled markings     (estimated)
    # --- crystal ------------------------------------------------------------
    "crystal_r": 15.15,
    "crystal_top_z": 4.45,
    "crystal_bot_z": 2.45,      # 2.0 mm sapphire                            (estimated)
    "crystal_chamfer": 0.45,
    "cyclops_x": 9.22,          # centre of the Cyclops from dial centre     (measured)
    "cyclops_w": 7.1,           # (measured)
    "cyclops_h": 5.75,          # (measured)
    "cyclops_sag": 1.10,        # height of the lens above the crystal       (estimated)
    "cyclops_R": 6.1,           # radius of curvature -> 2.5x on the date    (thin-lens estimate)
    # --- dial ---------------------------------------------------------------
    "dial_r": 13.5,             # visible dial radius                        (measured)
    "rehaut_r_top": 14.18,      # (measured)
    "marker_r": 10.95,          # centre radius of round markers             (measured)
    "marker_dot_r": 1.22,       # outer radius of the white-gold surround    (measured)
    "marker_lume_r": 0.98,      # (measured)
    "marker_h": 0.42,           # height of applied markers                  (estimated)
    "baton9_in": 7.96, "baton9_out": 12.54, "baton9_w": 2.00,   # 9 o'clock  (measured)
    "baton6_in": 8.04, "baton6_out": 12.18, "baton6_w": 1.58,   # 6 o'clock is slimmer (measured)
    "tri_base_r": 12.20, "tri_tip_r": 8.05, "tri_base_w": 3.40,  # (measured)
    "track_in": 12.60, "track_out": 13.23,                  # minute track   (measured)
    "date_x_in": 7.71, "date_x_out": 10.55, "date_h": 1.81, # (measured)
    "date_disc_z": -0.55,
    # --- hands --------------------------------------------------------------
    "hour_len": 7.75, "hour_circle_at": 4.98, "hour_circle_r": 1.49,   # (measured)
    "minute_len": 12.35, "second_len": 12.4, "second_dot_at": 7.0, "second_tail": 4.5,
    "gmt_len": 12.80,           # tip of the 24-hour hand                    (measured)
    "gmt_tri_base_at": 9.85,    # base of its arrow head                     (measured)
    "gmt_tri_w": 2.85,          # width of the arrow head                    (measured)
    "gmt_stem_w": 0.40,         # blue stem                                  (measured)
    # stack, from the dial up: hour, 24-hour, minute, seconds (read from the official front view)
    "hand_z_hour": 0.85, "hand_z_gmt": 1.20, "hand_z_minute": 1.55, "hand_z_second": 1.90, "hand_t": 0.17,
    # --- crown --------------------------------------------------------------
    "crown_z": -2.20,           # crown axis height                          (estimated)
    "crown_r": 3.35,            # (measured ~6.7 mm across)
    "crown_len": 3.9,
    "crown_end_x": 23.87,       # end of the screwed-down crown from centre  (measured)
    "crown_teeth": 24,          # (as episode 001, approximate)
    # --- bracelet -----------------------------------------------------------
    "pitch": 3.2,               # pin-to-pin distance (two pins per link)    (estimated)
    "link_t": 3.15,             # link thickness                             (estimated)
    "bracelet_w_lug": 19.9,     # (20 mm lug width)
    "bracelet_w_clasp": 15.6,   # (taper estimated from the official views)
    "centre_frac": 0.48,        # centre link share of the width             (measured)
    "p0_y": 25.75, "p0_z": -4.25,   # first bracelet pin                     (estimated)
    # --- clasp --------------------------------------------------------------
    "cover_len": 33.0, "cover_w": 15.8, "cover_h": 4.3,     # (estimated)
    "blade_len": 24.0, "blade_w": 9.2, "blade_t": 0.8,
    "flap_len": 8.2,
}

DIM_NOTES = {
    "scale": "Official views scaled so the bezel outer diameter = 40.0 mm (47.9 px/mm on the 3969 px images).",
    "verified": ["40 mm case size", "two-colour Cerachrom insert: black from 18 through 24 to 6, blue from 6 through 12 to 18",
                 "24-hour graduation: triangle at 24, numerals on even hours, round dots on odd hours",
                 "60 scallops on the bezel edge", "dial layout, marker shapes and text lines", "Mercedes hour hand",
                 "blue 24-hour hand with a framed luminous arrow head", "hand stack: hour, 24-hour, minute, seconds",
                 "date at 3 with Cyclops", "three-piece Oyster links with polished centre links"],
    "estimated": ["all heights along Z (no dimensioned side elevation is published)", "sapphire thickness",
                  "Cyclops curvature", "link pitch and thickness", "clasp", "number of caseback flutes",
                  "bracelet taper", "bezel detent count (24 assumed: one per hour)"],
}


# --------------------------------------------------------------------------- #
# small maths helpers
# --------------------------------------------------------------------------- #
def polar(r: float, deg_cw_from_12: float) -> tuple[float, float]:
    """Dial polar coordinates: angle clockwise from 12 o'clock."""
    a = math.radians(deg_cw_from_12)
    return (r * math.sin(a), r * math.cos(a))


def circle_poly(r: float, n: int = 96, cx: float = 0.0, cy: float = 0.0) -> Polygon:
    return Polygon([(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)])


def ellipse_poly(rx: float, ry: float, n: int = 64, cx: float = 0.0, cy: float = 0.0) -> Polygon:
    return Polygon([(cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)])


def rounded_rect(w: float, h: float, r: float, n: int = 10, cx: float = 0.0, cy: float = 0.0) -> Polygon:
    r = max(1e-4, min(r, w / 2 - 1e-4, h / 2 - 1e-4))
    return box(cx - w / 2 + r, cy - h / 2 + r, cx + w / 2 - r, cy + h / 2 - r).buffer(r, quad_segs=n)


def round_corners(poly, r: float, n: int = 8):
    """Round convex and concave corners of a polygon with radius r."""
    return poly.buffer(-r, quad_segs=n).buffer(2 * r, quad_segs=n).buffer(-r, quad_segs=n)


def resample_ring(pts: list[tuple[float, float]], max_seg: float) -> list[tuple[float, float]]:
    """Insert points so no edge of a closed ring is longer than max_seg."""
    out = []
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        L = math.hypot(x1 - x0, y1 - y0)
        k = max(1, int(math.ceil(L / max_seg)))
        for j in range(k):
            t = j / k
            out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
    return out


def ring_coords(ring) -> list[tuple[float, float]]:
    c = list(ring.coords)
    if c[0] == c[-1]:
        c = c[:-1]
    return [(float(x), float(y)) for x, y in c]


def signed_area(pts) -> float:
    a = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        a += x0 * y1 - x1 * y0
    return 0.5 * a


def offset_ring(pts: list[tuple[float, float]], d: float) -> list[tuple[float, float]]:
    """Offset a closed ring by d (positive = towards its left-hand normal for a
    CCW ring, i.e. inwards) keeping the vertex count, so rings can be bridged
    with quads.  Miter length is clamped; intended for small offsets."""
    n = len(pts)
    ccw = signed_area(pts) > 0
    out = []
    for i in range(n):
        xp, yp = pts[i - 1]
        x, y = pts[i]
        xn, yn = pts[(i + 1) % n]
        e0 = (x - xp, y - yp)
        e1 = (xn - x, yn - y)
        l0 = math.hypot(*e0) or 1e-12
        l1 = math.hypot(*e1) or 1e-12
        n0 = (-e0[1] / l0, e0[0] / l0)      # left normals
        n1 = (-e1[1] / l1, e1[0] / l1)
        bx, by = n0[0] + n1[0], n0[1] + n1[1]
        bl = math.hypot(bx, by)
        if bl < 1e-9:
            bx, by, bl = n0[0], n0[1], 1.0
        bx, by = bx / bl, by / bl
        cosh = max(0.35, bx * n0[0] + by * n0[1])   # clamp the miter
        s = d / cosh
        if not ccw:
            s = -s
        out.append((x + bx * s, y + by * s))
    return out


# --------------------------------------------------------------------------- #
# triangulation
# --------------------------------------------------------------------------- #
def triangulate_polygon(poly: Polygon) -> tuple[list[tuple[float, float]], list[tuple[int, int, int]]]:
    """Triangulate a shapely polygon (with holes) -> (points, triangles)."""
    loops = [ring_coords(poly.exterior)] + [ring_coords(r) for r in poly.interiors]
    loops = [lp for lp in loops if len(lp) >= 3]
    pts = [p for lp in loops for p in lp]
    tris = mgeom.tessellate_polygon([[(x, y, 0.0) for x, y in lp] for lp in loops])
    return pts, [tuple(t) for t in tris]


def iter_polys(geom):
    if geom is None or geom.is_empty:
        return
    if isinstance(geom, Polygon):
        yield geom
    elif hasattr(geom, "geoms"):
        for g in geom.geoms:
            yield from iter_polys(g)


class MeshBuilder:
    """Accumulates vertices (mm) and faces, then writes a Blender mesh."""

    def __init__(self):
        self.v: list[tuple[float, float, float]] = []
        self.f: list[tuple[int, ...]] = []
        self.mat: list[int] = []

    # -- primitives ---------------------------------------------------------
    def add(self, verts, faces, mat: int = 0):
        base = len(self.v)
        self.v.extend(verts)
        for face in faces:
            self.f.append(tuple(base + i for i in face))
            self.mat.append(mat)

    def flat_cap(self, geom, z, *, up: bool = True, mat: int = 0, zfun=None):
        """Triangulated cap of a (multi)polygon at height z (or zfun(x, y))."""
        for poly in iter_polys(geom):
            if poly.area < 1e-9:
                continue
            pts, tris = triangulate_polygon(poly)
            verts = [(x, y, zfun(x, y) if zfun else z) for x, y in pts]
            faces = []
            for a, b, c in tris:
                ax, ay = pts[a]
                bx, by = pts[b]
                cx, cy = pts[c]
                ccw = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) > 0
                faces.append((a, b, c) if ccw == up else (a, c, b))
            self.add(verts, faces, mat)

    def ring_wall(self, ring0, z0, ring1, z1, *, outward_ccw: bool = True, mat: int = 0, z0fun=None, z1fun=None):
        """Quad strip between two closed rings with equal vertex counts."""
        n = len(ring0)
        verts = [(x, y, z0fun(x, y) if z0fun else z0) for x, y in ring0] + \
                [(x, y, z1fun(x, y) if z1fun else z1) for x, y in ring1]
        faces = []
        for i in range(n):
            j = (i + 1) % n
            q = (i, j, n + j, n + i)
            faces.append(q if outward_ccw else q[::-1])
        self.add(verts, faces, mat)

    def prism(self, geom, z0, z1, *, bevel_top: float = 0.0, bevel_bot: float = 0.0,
              mat_top: int = 0, mat_side: int = 0, mat_bot: int | None = None, max_seg: float | None = None,
              cap_bot: bool = True, cap_top: bool = True, mat_bevel: int | None = None):
        """Extrude a (multi)polygon from z0 to z1 with optional flat chamfers."""
        mat_bot = mat_side if mat_bot is None else mat_bot
        mat_bevel = mat_side if mat_bevel is None else mat_bevel
        for poly in iter_polys(geom):
            if poly.area < 1e-9:
                continue
            rings = [(ring_coords(poly.exterior), True)] + [(ring_coords(r), False) for r in poly.interiors]
            top_rings, bot_rings = [], []
            for pts, is_ext in rings:
                if max_seg:
                    pts = resample_ring(pts, max_seg)
                if signed_area(pts) < 0:
                    pts = pts[::-1]                         # make every ring CCW
                # inward (into the material) is +offset for the exterior, -offset for a hole
                sgn = 1.0 if is_ext else -1.0
                top = offset_ring(pts, sgn * bevel_top) if bevel_top > 0 else pts
                bot = offset_ring(pts, sgn * bevel_bot) if bevel_bot > 0 else pts
                ow = is_ext                                  # CCW exterior -> outward-facing quads
                zb = z0 + bevel_bot
                zt = z1 - bevel_top
                if bevel_bot > 0:
                    self.ring_wall(bot, z0, pts, zb, outward_ccw=ow, mat=mat_bevel)
                self.ring_wall(pts, zb, pts, zt, outward_ccw=ow, mat=mat_side)
                if bevel_top > 0:
                    self.ring_wall(pts, zt, top, z1, outward_ccw=ow, mat=mat_bevel)
                top_rings.append(top)
                bot_rings.append(bot)
            if cap_top:
                self.flat_cap(Polygon(top_rings[0], top_rings[1:]), z1, up=True, mat=mat_top)
            if cap_bot:
                self.flat_cap(Polygon(bot_rings[0], bot_rings[1:]), z0, up=False, mat=mat_bot)

    def lathe(self, profile, n: int = 256, *, mat: int = 0, closed: bool = False, flip: bool = False,
              rfun=None):
        """Revolve a (r, z) profile about Z.  `rfun(theta_array, r, z, k)` may
        modulate each profile point around the circumference (teeth, flutes);
        it must return (r_array, z_array)."""
        th = np.linspace(0.0, 2.0 * math.pi, n, endpoint=False)
        ct, st = np.cos(th), np.sin(th)
        base = len(self.v)
        m = len(profile)
        for k, (r, z) in enumerate(profile):
            if rfun is not None:
                rr, zz = rfun(th, r, z, k)
            else:
                rr, zz = np.full(n, r), np.full(n, z)
            self.v.extend(zip((rr * ct).tolist(), (rr * st).tolist(), np.broadcast_to(zz, (n,)).tolist()))
        segs = m if closed else m - 1
        for k in range(segs):
            k2 = (k + 1) % m
            for i in range(n):
                j = (i + 1) % n
                q = (base + k * n + i, base + k * n + j, base + k2 * n + j, base + k2 * n + i)
                self.f.append(q[::-1] if flip else q)
                self.mat.append(mat)

    def transform(self, fn, start: int = 0):
        """Apply fn(x, y, z) -> (x, y, z) to vertices from index `start`."""
        self.v[start:] = [fn(*p) for p in self.v[start:]]

    # -- output -------------------------------------------------------------
    def to_object(self, name: str, *, materials=None, smooth: bool = True, sharp_deg: float | None = 32.0,
                  collection=None, parent=None, weld: float | None = 1e-4, recalc: bool = False):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(x * MM, y * MM, z * MM) for x, y, z in self.v], [], self.f)
        if weld or recalc:
            import bmesh
            bm = bmesh.new()
            bm.from_mesh(mesh)
            if weld:
                bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld * MM)
            if recalc:                       # closed shells (glass) need consistent outward normals
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(mesh)
            bm.free()
            welded = bool(weld)
        else:
            welded = False
        mesh.update()
        for m in (materials or []):
            mesh.materials.append(m)
        if materials and len(set(self.mat)) > 1 and not welded:
            mesh.polygons.foreach_set("material_index", self.mat)
        elif materials and len(set(self.mat)) > 1:
            # welding can drop degenerate faces; re-derive indices only if counts still match
            if len(mesh.polygons) == len(self.mat):
                mesh.polygons.foreach_set("material_index", self.mat)
            else:
                _reassign_materials_after_weld(mesh, self)
        if smooth:
            mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
            if sharp_deg is not None:
                mesh.set_sharp_from_angle(angle=math.radians(sharp_deg))
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        (collection or bpy.context.scene.collection).objects.link(obj)
        if parent is not None:
            obj.parent = parent
        return obj


def _reassign_materials_after_weld(mesh, mb: "MeshBuilder"):
    """Fallback: match welded polygons to original faces by centroid."""
    import numpy as _np
    cents = _np.array([_np.mean([mb.v[i] for i in f], axis=0) for f in mb.f]) * MM
    from scipy.spatial import cKDTree
    tree = cKDTree(cents)
    pc = _np.array([p.center[:] for p in mesh.polygons])
    _, idx = tree.query(pc)
    mesh.polygons.foreach_set("material_index", [mb.mat[i] for i in idx])


def set_vertex_normals(obj, normal_fn):
    """Assign analytic normals: normal_fn(x_mm, y_mm, z_mm) -> (nx, ny, nz)."""
    mesh = obj.data
    normals = []
    for v in mesh.vertices:
        x, y, z = v.co.x / MM, v.co.y / MM, v.co.z / MM
        nx, ny, nz = normal_fn(x, y, z)
        l = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        normals.append((nx / l, ny / l, nz / l))
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.normals_split_custom_set_from_vertices(normals)
    mesh.update()


# --------------------------------------------------------------------------- #
# typography: glyph outlines -> shapely polygons
# --------------------------------------------------------------------------- #
@lru_cache(maxsize=16)
def _font(path: str):
    from fontTools.ttLib import TTFont
    f = TTFont(path)
    return f, f.getGlyphSet(), f.getBestCmap(), f["hmtx"]


def _glyph_contours(glyphset, name: str, steps: int = 10) -> list[list[tuple[float, float]]]:
    from fontTools.pens.basePen import BasePen

    class Flat(BasePen):
        def __init__(self, gs):
            super().__init__(gs)
            self.contours, self.cur = [], []

        def _moveTo(self, p):
            if self.cur:
                self.contours.append(self.cur)
            self.cur = [p]

        def _lineTo(self, p):
            self.cur.append(p)

        def _curveToOne(self, p1, p2, p3):
            p0 = self.cur[-1]
            for i in range(1, steps + 1):
                t = i / steps
                mt = 1 - t
                self.cur.append((mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
                                 mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t ** 3 * p3[1]))

        def _qCurveToOne(self, p1, p2):
            p0 = self.cur[-1]
            for i in range(1, steps + 1):
                t = i / steps
                mt = 1 - t
                self.cur.append((mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0],
                                 mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]))

        def _closePath(self):
            if self.cur:
                self.contours.append(self.cur)
            self.cur = []

        _endPath = _closePath

    pen = Flat(glyphset)
    glyphset[name].draw(pen)
    if pen.cur:
        pen.contours.append(pen.cur)
    return [c for c in pen.contours if len(c) >= 3]


def _contours_to_geom(contours):
    polys = []
    for c in contours:
        p = Polygon(c)
        if not p.is_valid:
            p = p.buffer(0)
        if not p.is_empty and p.area > 0:
            polys.append(p)
    polys.sort(key=lambda p: -p.area)
    geom = None
    for p in polys:                       # even-odd fill
        geom = p if geom is None else geom.symmetric_difference(p)
    return geom


def text_glyphs(text: str, font_path: str, cap_height: float, *, tracking: float = 0.0, x_scale: float = 1.0):
    """Lay out `text` on a baseline.  Returns ([(geom, x_centre, advance)], total_width).
    `cap_height` in mm, `tracking` as a fraction of the cap height added per glyph."""
    font, gs, cmap, hmtx = _font(font_path)
    try:
        cap_units = font["OS/2"].sCapHeight or 0
    except Exception:
        cap_units = 0
    if not cap_units:
        ys = [y for c in _glyph_contours(gs, cmap[ord("H")]) for _, y in c]
        cap_units = max(ys) - min(ys)
    s = cap_height / cap_units
    out, x = [], 0.0
    for ch in text:
        name = cmap.get(ord(ch))
        if name is None:
            x += 0.3 * cap_height
            continue
        adv = hmtx[name][0] * s * x_scale
        geom = _contours_to_geom(_glyph_contours(gs, name))
        if geom is not None and not geom.is_empty:
            geom = affinity.scale(geom, s * x_scale, s, origin=(0, 0))
            geom = affinity.translate(geom, x, 0)
        else:
            geom = None
        out.append((geom, x + adv / 2, adv))
        x += adv + tracking * cap_height
    total = x - tracking * cap_height if out else 0.0
    return out, total


def text_line(text: str, font_path: str, cap_height: float, *, tracking: float = 0.0, x_scale: float = 1.0,
              width: float | None = None, centre=(0.0, 0.0)):
    """Text as one geometry centred on `centre` (x centre, cap-height centre).
    If `width` is given the line is scaled horizontally to that width."""
    glyphs, total = text_glyphs(text, font_path, cap_height, tracking=tracking, x_scale=x_scale)
    geoms = [g for g, _, _ in glyphs if g is not None]
    if not geoms:
        return None
    geom = unary_union(geoms)
    minx, _, maxx, _ = geom.bounds
    geom = affinity.translate(geom, -(minx + maxx) / 2, -cap_height / 2)
    if width:
        geom = affinity.scale(geom, width / (maxx - minx), 1.0, origin=(0, 0))
    return affinity.translate(geom, centre[0], centre[1])


def text_on_arc(text: str, font_path: str, cap_height: float, radius: float, centre_deg_cw: float, *,
                tracking: float = 0.0, x_scale: float = 1.0, tops_out: bool = True, baseline_at_radius: bool = True):
    """Text following a circle about the origin.  `centre_deg_cw` is the
    clockwise angle from 12 of the middle of the text.  With tops_out the
    glyph tops point away from the centre (reads clockwise)."""
    glyphs, total = text_glyphs(text, font_path, cap_height, tracking=tracking, x_scale=x_scale)
    parts = []
    for geom, xc, adv in glyphs:
        if geom is None:
            continue
        g = affinity.translate(geom, -xc, 0.0 if baseline_at_radius else -cap_height / 2)
        off = (xc - total / 2) / radius                      # radians along the arc
        if tops_out:
            ang_cw = math.radians(centre_deg_cw) + off
            g = affinity.translate(g, 0, radius)
            g = affinity.rotate(g, -math.degrees(ang_cw), origin=(0, 0))
        else:
            ang_cw = math.radians(centre_deg_cw) - off
            g = affinity.translate(g, 0, -radius)
            g = affinity.rotate(g, 180 - math.degrees(ang_cw), origin=(0, 0))
        parts.append(g)
    return unary_union(parts) if parts else None


# --------------------------------------------------------------------------- #
# the Rolex coronet, drawn procedurally from the official dial image
# --------------------------------------------------------------------------- #
def coronet(height: float = 2.16, *, open_base: bool = True) -> Polygon:
    """Five-pointed crown emblem, base centred on x=0 with its bottom at y=0."""
    s = height / 2.16
    parts = []
    base_c = (0.0, 0.30)
    tips = [(-0.93, 1.47), (-0.50, 1.88), (0.0, 2.05), (0.50, 1.88), (0.93, 1.47)]
    roots = [(-0.40, 0.44), (-0.21, 0.50), (0.0, 0.52), (0.21, 0.50), (0.40, 0.44)]
    for (tx, ty), (rx, ry) in zip(tips, roots):
        dx, dy = tx - rx, ty - ry
        L = math.hypot(dx, dy)
        nx, ny = -dy / L, dx / L
        wb, wt = 0.105, 0.038
        parts.append(Polygon([(rx - nx * wb, ry - ny * wb), (rx + nx * wb, ry + ny * wb),
                              (tx + nx * wt, ty + ny * wt), (tx - nx * wt, ty - ny * wt)]))
        parts.append(circle_poly(0.105, 20, tx, ty))
    outer = ellipse_poly(0.56, 0.30, 48, *base_c)
    if open_base:
        outer = outer.difference(ellipse_poly(0.34, 0.125, 32, base_c[0], base_c[1] - 0.02))
    parts.append(outer)
    g = unary_union(parts).buffer(0.012).buffer(-0.012)
    return affinity.scale(g, s, s, origin=(0, 0))
