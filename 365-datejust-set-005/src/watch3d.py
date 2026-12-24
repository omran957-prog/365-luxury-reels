"""The two watches as 3D models, built from numbers and rendered with Blender's Cycles.

    python src/watch3d.py --watch 41 --part body --out build/r --width 1200 [--samples 96] [--turn DEG] [--flat]

Needs the bpy module (pip install bpy).  Units are millimetres, dial centre at the origin, 12 o'clock at +y,
the camera looks straight down.  Every measure below was read off Rolex's catalogue pictures of m126334-0036 and
m278274-0010; the pictures themselves are not in the repository and not in the film.  Nothing here is a photograph
and no picture is used as a texture: shapes, materials and the studio light are all computed.

parts   body    everything but the seconds hand        second  the seconds hand alone
        bezel   body rendered, only the bezel visible to the camera (for the travelling glint, with --turn)
--turn  turns the studio light about the watch         --flat  normals and height as colours (for the ink lines)
"""
import argparse, math, os, sys
import bpy
import numpy as np

W = {
 "41": dict(
  N=74, bz_out=20.08, bz_in=16.95, reh=15.25, track=True,
  num=(11.2, 14.1), stroke=0.62, serif=False, cor=(12.1, 3.5, 3.2),
  text=[("ROLEX", 7.62, 5.7, .84, "serif"), ("OYSTER PERPETUAL", 6.55, 10.5, .60, "sans"), ("DATEJUST", 5.57, 6.9, .68, "sans"),
        ("SUPERLATIVE CHRONOMETER", -6.2, 9.0, .56, "cond"), ("OFFICIALLY CERTIFIED", -6.98, 6.95, .56, "cond")],
  swiss=(14.85, .42, 5.6), date=(10.45, -.2, 4.8, 3.2), cyc=(10.5, -.1, 7.5, 5.95), hour=(8.75, .95), minute=(13.8, .84), sec=(14.2, 4.4), tail=2.9, hub=.95,
  case=[(0, 20.55), (4, 20.2), (7.75, 19.4), (12.1, 18.0), (16.5, 16.4), (20.9, 14.75), (24.1, 13.4)], lug_in=10.95, crown=(20.4, 23.25, 3.05),
  br=dict(half=10.9, inner=3.05, pitch=4.85, taper=(42.8, 8.9), start=17.6), bend=400, ext=47, half_w=24.6),
 "31": dict(
  N=68, bz_out=14.97, bz_in=13.0, reh=11.85, track=False,
  num=(8.45, 10.8), stroke=0.55, serif=True, cor=(9.05, 3.1, 3.05),
  text=[("ROLEX", 5.62, 4.9, .72, "serif"), ("OYSTER PERPETUAL", 4.71, 8.5, .52, "sans"), ("DATEJUST", 3.88, 5.7, .58, "sans"),
        ("SUPERLATIVE CHRONOMETER", -4.5, 8.7, .50, "cond"), ("OFFICIALLY CERTIFIED", -5.2, 6.7, .50, "cond")],
  swiss=(11.28, .32, 4.3), date=(9.07, -.2, 4.0, 2.76), cyc=(9.05, -.1, 6.1, 4.75), hour=(7.1, .80), minute=(10.55, .70), sec=(10.4, 2.9), tail=2.4, hub=.85,
  case=[(0, 15.6), (4, 15.1), (7.4, 14.1), (11.65, 12.3), (15.9, 10.7), (18.8, 10.0)], lug_in=8.12, crown=(15.45, 18.05, 2.6),
  br=dict(half=8.07, inner=2.3, pitch=3.82, taper=(41.4, 7.0), start=13.0), bend=400, ext=37, half_w=19.2),
}
FONTS = {"serif": "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", "sans": "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
         "cond": "/usr/share/fonts/truetype/freefont/FreeSans.ttf"}


# ------------------------------------------------------------------ studio
def studio(path, turn=0.0):
    """The light: a big white panel overhead, bands in front and behind, bright and black cards round the horizon."""
    h, w = 512, 1024
    el = (np.arange(h) + .5) / h * 180 - 90                     # row 0 of a Blender image is the bottom
    az = (np.arange(w) + .5) / w * 360
    E, A = np.meshgrid(el, az, indexing="ij")
    def smooth(x, a, b): u = np.clip((x - a) / (b - a), 0, 1); return u * u * (3 - 2 * u)
    img = np.full((h, w), .30)
    # horizon cards (seen by the flutes)
    rng = np.random.default_rng(41)
    a, card = 0.0, np.zeros(w)
    k = 0
    while a < 360:
        d = rng.uniform(9, 24); v = [1.75, .02, .75, 1.5, .03, .45][k % 6]
        card += v * (smooth(az, a - 1.2, a + 1.2) - smooth(az, a + d - 1.2, a + d + 1.2)); a += d; k += 1
    hor = 1 - smooth(E, 26, 34)
    img = img * (1 - hor) + card[None, :] * hor
    # bands by elevation (seen by the rounded links and the edges of the case)
    bands = np.interp(E, [30, 36, 38, 45, 47, 54, 56, 63, 66, 90], [.35, .55, 1.6, 1.5, .02, .03, 1.25, .75, 1.02, 1.12])
    # from half height up to the panel the room is dark towards 6 o'clock and lit towards 12: one face of a hand is black, the other white
    south = smooth(np.sin(np.radians(A)) * -1, -.12, .30); mid = smooth(E, 33, 37) * (1 - smooth(E, 55, 59))
    img = img * hor + bands * (1 - hor)
    img = img * (1 - mid * south) + mid * south * np.interp(E, [36, 42, 44, 50, 52, 58], [.03, .03, .35, .30, .03, .05])
    img[E < -2] = .12
    img = np.roll(img, int(round(turn / 360 * w)), axis=1) if turn else img
    px = np.ones((h, w, 4), np.float32); px[..., :3] = img[..., None] * np.array([1.0, .995, .985])
    im = bpy.data.images.new("studio", w, h, float_buffer=True); im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(px.ravel()); im.update()
    wd = bpy.data.worlds.new("w"); bpy.context.scene.world = wd; wd.use_nodes = True
    nt = wd.node_tree; bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    t = nt.nodes.new("ShaderNodeTexEnvironment"); t.image = im; nt.links.new(t.outputs[0], bg.inputs[0])


# ------------------------------------------------------------------ materials
def mat(name, col, metal=1.0, rough=.06, coat=0.0, brush=0.0, glow=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    if coat: b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = .02
    if glow: b.inputs["Emission Color"].default_value = (1, 1, 1, 1); b.inputs["Emission Strength"].default_value = glow
    if brush:                                                    # brushed along the bracelet: very fine lines, long in y
        tc = nt.nodes.new("ShaderNodeNewGeometry"); mp = nt.nodes.new("ShaderNodeMapping"); no = nt.nodes.new("ShaderNodeTexNoise"); bu = nt.nodes.new("ShaderNodeBump")
        mp.inputs["Scale"].default_value = (11, .35, 1); no.inputs["Scale"].default_value = 1.6; no.inputs["Detail"].default_value = 5
        bu.inputs["Strength"].default_value = brush; bu.inputs["Distance"].default_value = .05
        nt.links.new(tc.outputs["Position"], mp.inputs[0]); nt.links.new(mp.outputs[0], no.inputs[0]); nt.links.new(no.outputs[0], bu.inputs["Height"]); nt.links.new(bu.outputs[0], b.inputs["Normal"])
        rr = nt.nodes.new("ShaderNodeMapRange"); rr.inputs["To Min"].default_value = rough - .08; rr.inputs["To Max"].default_value = rough + .12
        nt.links.new(no.outputs[0], rr.inputs[0]); nt.links.new(rr.outputs[0], b.inputs["Roughness"])
    return m


def glass(name, tint=.06):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial"); mx = nt.nodes.new("ShaderNodeMixShader"); tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    gl = nt.nodes.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = .03; lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .35
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = tint; mr.inputs["To Max"].default_value = .75
    tr.inputs[0].default_value = (.975, .98, .985, 1)
    nt.links.new(lw.outputs["Facing"], mr.inputs[0]); nt.links.new(mr.outputs[0], mx.inputs[0]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(gl.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], o.inputs[0])
    return m


# ------------------------------------------------------------------ shapes
def mesh(name, v, f, m, smooth=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, p)) for p in v], [], [tuple(map(int, q)) for q in f]); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); me.materials.append(m)
    if smooth is not None:
        me.shade_smooth()
        if smooth < 180: me.set_sharp_from_angle(angle=math.radians(smooth))
    return o


def grid(P):
    n, k = P.shape[:2]; idx = np.arange(n * k).reshape(n, k)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    return P.reshape(-1, 3), q


def lathe(name, prof, m, n=720, smooth=35):
    th = np.linspace(0, 2 * np.pi, n + 1); r = np.array([p[0] for p in prof]); z = np.array([p[1] for p in prof])
    P = np.stack([np.outer(r, np.cos(th)), np.outer(r, np.sin(th)), np.repeat(z[:, None], n + 1, 1)], -1)
    v, q = grid(P); o = mesh(name, v, q[:, ::-1], m, smooth)
    return o


def curve(name, polys, m, z=0, ext=.12, bev=.05, seg=2):
    c = bpy.data.curves.new(name, "CURVE"); c.dimensions = "2D"; c.fill_mode = "BOTH"; c.extrude = ext; c.bevel_depth = bev; c.bevel_resolution = seg; c.offset = -bev
    for p in polys:
        s = c.splines.new("POLY"); s.points.add(len(p) - 1); s.use_cyclic_u = True
        for i, (x, y) in enumerate(p): s.points[i].co = (x, y, 0, 1)
    c.materials.append(m); o = bpy.data.objects.new(name, c); o.location.z = z; bpy.context.collection.objects.link(o); return o


def text(s, x, y, width, cap, font, m, z=.012, rot=0.0):
    c = bpy.data.curves.new(s, "FONT"); c.body = s; c.font = bpy.data.fonts.load(FONTS[font], check_existing=True); c.align_x = "CENTER"; c.size = 1; c.extrude = .004
    if font != "serif": c.offset = .016
    c.materials.append(m); o = bpy.data.objects.new(s, c); bpy.context.collection.objects.link(o); bpy.context.view_layer.update()
    d = o.dimensions; sx = width / d.x; sy = cap / .54
    sy = cap / (d.y); o.scale = (sx, sy, 1); o.location = (x - math.sin(rot) * 0, y - cap / 2 if not rot else y, z); o.rotation_euler.z = rot
    return o


def roof(name, L0, L1, w, m, z, h=.22, tip=.86):
    """A hand: two bevelled faces meeting on a ridge."""
    a = w / 2; b = a * tip
    v = [(-a, L0, 0), (0, L0, h), (a, L0, 0), (-b, L1, 0), (0, L1, h), (b, L1, 0), (-a, L0, -.12), (a, L0, -.12), (-b, L1, -.12), (b, L1, -.12)]
    f = [(0, 1, 4, 3), (1, 2, 5, 4), (0, 3, 8, 6), (2, 7, 9, 5), (3, 4, 5, 9, 8), (0, 6, 7, 2, 1)]
    o = mesh(name, v, [q[::-1] for q in f], m); o.location.z = z; return o


def bezel(p, m):
    N, ro, ri = p["N"], p["bz_out"], p["bz_in"]
    n = N * 2; th = np.arange(n + 1) * np.pi / N + np.pi / N / 2
    tri = np.where(np.arange(n + 1) % 2 == 0, 1.0, -1.0)
    amp = (2 * np.pi * ((ro + ri) / 2) / N) / 4 * math.tan(math.radians(37)) 
    # ridge and valley lines: the slope is cut straight, so ridges reach a little further out and in than valleys
    rows = []
    for u in (0, 1):                                            # each flute is two flat faces, from the inner edge to the outer
        rr = ri + (ro - ri) * u + tri * (-.16 * (1 - u) + .14 * u); zc = 2.15 - .75 * (rr - ri) / (ro - ri)       # straight lines through one point: the faces come out flat
        rows.append(np.stack([rr * np.cos(th), rr * np.sin(th), zc + tri * amp * rr / ro], -1))
    lip = rows[-1].copy(); lip[:, 2] = -.2; rows.append(lip)
    P = np.stack(rows); v, q = grid(P); o = mesh("bezel", v, q[:, ::-1], m)
    lathe("bz_low", [(ro + .10, -.9), (ro + .10, .15), (ro - .02, .42), (ro - .5, .55)], m)
    lathe("bz_top", [(ri + .25, 1.7), (ri + .02, 2.25), (ri - .12, 2.42), (ri - .34, 2.42), (ri - .46, 2.25), (ri - .5, 1.6)], m)
    return o


def case(p, m):
    ys, xs = zip(*p["case"]); H = ys[-1]; xin = p["lug_in"]
    yy = np.unique(np.r_[np.linspace(-H, H, 161), H - .02, H - .12, H - .3, H - .6, -H + .02, -H + .12, -H + .3, -H + .6])
    g = np.linspace(-H, H, 401); raw = np.interp(abs(g), ys, xs)
    for _ in range(3): raw = np.convolve(np.pad(raw, 20, mode="reflect", reflect_type="odd"), np.ones(41) / 41, "valid")
    X = np.interp(yy, g, raw)
    over = np.clip((abs(yy) - H * .55) / (H * .45), 0, 1)
    top = -.15 - 2.6 * over ** 2.2 - 1.1 * np.clip((abs(yy) - H + .75) / .75, 0, 1) ** 2
    ch = .50 - .1 * over
    for sgn in (1, -1):
        cols = []
        for u, dz in ((None, -3.2), (0.0, -.10), (.10, 0), (.35, .02), (.7, .02), (1.0, 0)):
            x = xin + (0 if u is None else (X - ch - xin) * u); cols.append(np.stack([sgn * np.broadcast_to(x, yy.shape), yy, top + dz], -1))
        for f, dz in ((.10, -.03), (.90, -.27), (1.0, -.36)): cols.append(np.stack([sgn * (X - ch + ch * f), yy, top + dz], -1))
        cols.append(np.stack([sgn * (X + .02), yy, top - 4], -1))
        P = np.stack(cols, 1); v, q = grid(P)
        q = q[np.hypot(v[q][:, :, 0], v[q][:, :, 1]).min(1) > p["bz_in"] - 1.2]        # nothing of the case under the dial
        mesh("case", v, q if sgn > 0 else q[:, ::-1], m, 28)
        for e in (0, -1):                                        # the ends of the lugs
            r = P[e]; low = r.copy(); low[:, 2] = -9; vv, qq = grid(np.stack([r, low])); mesh("lugend", vv, qq, m)


def link(cx, cy, w, L, z, h, m, name, tilt=0.0, flat=.45):
    """One bracelet link: a rounded bar lying across, softened at its two ends."""
    a = np.linspace(-1, 1, 25); y = np.sign(a) * np.abs(a) ** .9 * L / 2
    prof = (1 - np.abs(a) ** 2.6) ** flat * h
    e = min(.16, w * .08); xs = np.array([-w / 2, -w / 2 + e * .15, -w / 2 + e * .5, -w / 2 + e, w / 2 - e, w / 2 - e * .5, w / 2 - e * .15, w / 2]); k = np.array([-.35, .55, .86, 1, 1, .86, .55, -.35])
    P = np.stack([np.broadcast_to(cx + xs[None, :], (25, 8)), np.broadcast_to(cy + y[:, None] * math.cos(tilt), (25, 8)),
                  z + prof[:, None] - (1 - k)[None, :] * e * 1.2 + (y * math.sin(tilt))[:, None]], -1)
    v, q = grid(P); mesh(name, v, q, m, 60)


def bracelet(p, brushed, polished, dark):
    b = p["br"]; half, inn, pt = b["half"], b["inner"], b["pitch"]; yT, hT = b["taper"]; H = p["case"][-1][0]; y0, Rb = H * .95, p["bend"]
    for s in (1, -1):
        def place(d):                                            # the band leaves flat, then bends away from the eye
            u = max(0, d - y0); ang = min(1.55, u / Rb); return min(d, y0) + Rb * math.sin(ang), -1.5 - Rb * (1 - math.cos(ang)), ang
        d = b["start"]; i = 0
        while d < min(y0 + Rb * 1.5, p["ext"] + 6):
            y, z, an = place(d); hw = np.interp(y, [H, yT, yT + 20], [half, hT, hT - .6]); ow = hw - inn * 1.5 - .06
            L = pt * .985; t = -an * s
            for q in (1, -1): link(q * (inn * 1.5 + .06 + ow / 2), s * y, ow, L, z, .95, brushed, "outer", t, .38)
            for q in (1, -1): link(q * inn, s * y, inn - .07, L, z - .05, 1.12, polished, "inner", t, .5)
            y2, z2, a2 = place(d + pt / 2); link(0, s * y2, inn - .07, L, z2 - .05, 1.16, polished, "inner", -a2 * s, .5)
            ya, za, _ = place(d - pt * .5); yb, zb, _ = place(d + pt * .5); g = hw - .12          # the dark gap under the links
            mesh("under", [(-g, s * ya, za - .1), (g, s * ya, za - .1), (g, s * yb, zb - .1), (-g, s * yb, zb - .1)], [(0, 1, 2, 3)], dark)
            d += pt; i += 1
        y2 = b["start"] - pt / 2; link(0, s * y2, inn - .07, pt, -1.55, 1.1, polished, "inner")
        v = [(-half + .3, s * (H * .5), -2.3), (half - .3, s * (H * .5), -2.3), (half - .3, s * H, -2.3), (-half + .3, s * H, -2.3)]; mesh("under", v, [(0, 1, 2, 3)], dark)


def crown(p, m):
    x0, x1, R = p["crown"]; N = 30; n = N * 6; th = np.arange(n + 1) * 2 * np.pi / n
    saw = np.array([0, .55, 1, 1, .55, 0])[np.arange(n + 1) % 6]
    rows = []
    for x, r, k in ((x0 - .6, R * .55, 0), (x0, R * .6, 0), (x0 + .02, R * .86, .3), (x0 + .22, R * .95, 1), (x1 - .75, R * .97, 1), (x1 - .5, R * .9, .4), (x1 - .28, R * .86, 0), (x1 - .08, R * .72, 0), (x1, R * .55, 0), (x1, 0, 0)):
        rr = r + saw * k * R * .065; rows.append(np.stack([np.full(n + 1, x), rr * np.cos(th), rr * np.sin(th) - 2.2], -1))
    v, q = grid(np.stack(rows)); mesh("crown", v, q[:, ::-1], m, 30)


# ------------------------------------------------------------------ dial furniture
def bar(cx, w, h): return [(cx - w / 2, 0), (cx + w / 2, 0), (cx + w / 2, h), (cx - w / 2, h)]


def roman(s, h, st, serif):
    """The numeral as outlines, foot at y = 0.  41 mm: plain strokes.  31 mm: thick and thin strokes with serifs."""
    out, x = [], 0.0; thin = st * (.5 if serif else 1); sh = .20; sw = st * (.55 if serif else 0)
    vw, xw = h * (.80 if not serif else .78), h * (1.02 if not serif else .92)
    for ch in s:
        if ch == "I":
            w = st; out.append(bar(x + w / 2 + sw * .55, w, h))
            if serif: out += [[(x - .02, 0), (x + w + sw * 1.1 + .02, 0), (x + w + sw * 1.1 + .02, sh), (x - .02, sh)], [(x - .02, h - sh), (x + w + sw * 1.1 + .02, h - sh), (x + w + sw * 1.1 + .02, h), (x - .02, h)]]
            x += w + sw * 1.1 + (st * .72 if not serif else .16)
        elif ch == "V":
            c = x + vw / 2 + sw * .3
            a = st * 1.12; b = thin * 1.12
            out.append([(c - vw / 2, h), (c - vw / 2 + a, h), (c + .04, h * .27 if not serif else h * .16), (c + vw / 2 - b, h), (c + vw / 2, h), (c + a * .42, 0), (c - a * .42, 0)])
            if serif:
                out += [[(c - vw / 2 - .2, h - sh), (c - vw / 2 + a + .2, h - sh), (c - vw / 2 + a + .2, h), (c - vw / 2 - .2, h)], [(c + vw / 2 - b - .2, h - sh), (c + vw / 2 + .2, h - sh), (c + vw / 2 + .2, h), (c + vw / 2 - b - .2, h)]]
            x += vw + sw * .6 + (st * .55 if not serif else .22)
        elif ch == "X":
            c = x + xw / 2 + sw * .3; a = st * 1.22; b = thin * 1.22; q = xw / 2
            out.append([(c - q, h), (c - q + a, h), (c + q, 0), (c + q - a, 0)]); out.append([(c + q, h), (c + q - b, h), (c - q, 0), (c - q + b, 0)])
            if serif:
                for yy in (0, h - sh):
                    for e, wd in ((-q, b if yy == 0 else a), (q - (a if yy == 0 else b), a if yy == 0 else b)): out.append([(c + e - .17, yy), (c + e + wd + .17, yy), (c + e + wd + .17, yy + sh), (c + e - .17, yy + sh)])
            x += xw + sw * .6 + (st * .5 if not serif else .2)
    w = max(q[0] for pl in out for q in pl); lo = min(q[0] for pl in out for q in pl)
    return [[(a - (w + lo) / 2, b) for a, b in pl] for pl in out]


def union(polys):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    g = unary_union([Polygon(q).buffer(0) for q in polys]); gs = list(g.geoms) if hasattr(g, "geoms") else [g]
    return [r for a in gs for r in [list(a.exterior.coords)[:-1]] + [list(i.coords)[:-1] for i in a.interiors]]


def coronet(p, m):
    r, h, w = p["cor"]; k = h / 3.5; kx = w / 3.2
    tips = [(-1.42, 1.02), (-.76, 1.42), (0, 1.60), (.76, 1.42), (1.42, 1.02)]; polys = []
    for i, (x, y) in enumerate(tips):                            # five tapering points
        bx = (i - 2) * .36; polys.append([(bx - .27, -1.15), (bx + .27, -1.15), (x + .055, y), (x - .055, y)])
        polys.append([(x + .15 * math.cos(a), y + .15 * math.sin(a)) for a in np.linspace(0, 2 * np.pi, 20)[:-1]])
    polys.append([(-.98, -.95), (.98, -.95), (.86, -1.3)] + [(.86 * math.cos(a), -1.42 - .30 * math.sin(a)) for a in np.linspace(0, np.pi, 16)] + [(-.86, -1.3)])
    out = union([[(a * kx, r + b * k) for a, b in q] for q in polys])
    hole = [(.52 * kx * math.cos(a), r + (-1.38 + .13 * math.sin(a)) * k) for a in np.linspace(0, 2 * np.pi, 24)[:-1]]
    curve("coronet", out + [hole], m, .16, .10, .06, 3)


def dial(p, white, ink, mark, dark):
    R = p["reh"] + .1; dx, dy, dw, dh = p["date"]
    import shapely.geometry as sg
    win = sg.box(dx - dw / 2, dy - dh / 2, dx + dw / 2, dy + dh / 2).buffer(-.25).buffer(.25)
    c = [(R * math.cos(a), R * math.sin(a)) for a in np.linspace(0, 2 * np.pi, 361)[:-1]]
    whole = sg.Polygon(c).difference(win)                         # in two halves, so that neither has a hole
    for bx in (sg.box(-R - 1, -R - 1, dx, R + 1), sg.box(dx, -R - 1, R + 1, R + 1)):
        g = whole.intersection(bx)
        for q in (g.geoms if hasattr(g, "geoms") else [g]): curve("dial", [list(q.exterior.coords)[:-1]], white, -.1, .1, 0)
    curve("disc", [[(dx - 4, -3), (dx + 4, -3), (dx + 4, 3), (dx - 4, 3)]], white, -.42, .02, 0)
    text("28", dx, dy + .1, dw * .66, dh * .68, "sans", ink, -.395)
    a, b = p["num"]; h = b - a
    for i, s in enumerate(["I", "II", None, "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI"], 1):
        if s is None: continue
        o = curve(s, union(roman(s, h, p["stroke"], p["serif"])), mark, .20, .09, .10, 4); ang = -i * math.pi / 6; o.rotation_euler.z = ang; o.location.x = -math.sin(ang) * a; o.location.y = math.cos(ang) * a
    coronet(p, mark)
    for s, y, w, cap, f in p["text"]: text(s, 0, y, w, cap, f, ink)
    r, cap, w = p["swiss"]                                        # on the arc under 6
    for word, c0 in (("SWISS", -1), ("MADE", 1)):
        n = len(word); span = w * .36
        for i, ch in enumerate(word):
            x = c0 * w * .32 + (i - (n - 1) / 2) * span / n; a0 = x / r; o = text(ch, 0, 0, cap * (.13 if ch == "I" else .95 if ch in "WM" else .68), cap, "sans", ink, .012, a0 + 1e-6); o.location = (math.sin(a0) * r, -math.cos(a0) * r - cap / 2, .012)
    if p["track"]:
        lo, hi, t = 14.62, 15.12, .035; gap = .20
        for rr in (lo, hi):
            aa = np.linspace(-math.pi / 2 + gap, 1.5 * math.pi - gap, 300)
            curve("trk", [[((rr + t) * math.cos(a), (rr + t) * math.sin(a)) for a in aa] + [((rr - t) * math.cos(a), (rr - t) * math.sin(a)) for a in aa[::-1]]], ink, .008, .004, 0)
        for i in range(60):
            if abs(i - 30) <= 1: continue
            an = -i * math.pi / 30; k = .05 if i % 5 else .09; c, s = math.cos(an), math.sin(an)
            curve("tick", [[(x * c - y * s, x * s + y * c) for x, y in ((-k, lo), (k, lo), (k, hi), (-k, hi))]], ink, .008, .004, 0)
    lathe("rehaut", [(p["reh"], -.05), (p["reh"] + .1, .25), (p["bz_in"] - .75, 1.7), (p["bz_in"] - .4, 2.2)], mat("reh", (.50, .50, .51), .8, .32))


def cyclops(p, g):
    from shapely.geometry import box, Point
    cx, cy, w, h = p["cyc"]; s = Point(cx, cy).buffer(w / 2, 64).intersection(box(cx - w, cy - h / 2, cx + w, cy + h / 2)).buffer(-.3).buffer(.3)
    rows = []; ring = np.array(s.exterior.coords); c = np.array([cx, cy])
    for k, z in ((1, 2.35), (.985, 2.55), (.955, 2.68), (.90, 2.74), (.6, 2.86), (.3, 2.92), (.001, 2.94)): rows.append(np.c_[c + (ring - c) * k, np.full(len(ring), z)])
    v, q = grid(np.stack(rows)); mesh("cyclops", v, q, g, 40)


# ------------------------------------------------------------------ render
def main():
    ap = argparse.ArgumentParser(); A = ap.add_argument
    A("--watch", default="41"); A("--part", default="body"); A("--out", default="build/r.png"); A("--width", type=int, default=900); A("--samples", type=int, default=64); A("--turn", type=float, default=0); A("--flat", action="store_true"); A("--crop", type=float, nargs=4)
    a = ap.parse_args(); p = W[a.watch]
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    studio(None, a.turn)
    steel = mat("steel", (.83, .835, .84), 1, .05); wg = mat("whitegold", (.86, .845, .83), 1, .035); brushed = mat("brushed", (.74, .745, .75), 1, .30, brush=.35)
    white = mat("lacquer", (.80, .80, .795), 0, .5, coat=.10, glow=.02); ink = mat("ink", (.012, .012, .014), 0, .4); dark = mat("dark", (.02, .02, .02), 0, .6); mark = mat("applied", (.30, .305, .32), 1, .08)
    ha, ma = 60 - 0 + 0, 0
    if a.part == "second":
        o = [roof("sec", 0, p["sec"][0], .16, steel, 1.7, .08, .6), roof("sectail", -p["sec"][1], 0, .52, steel, 1.7, .12, .9)]
        lathe("cap", [(.42, 1.6), (.42, 1.86), (.34, 1.94), (.001, 1.94)], steel, 96)
    else:
        bezel(p, wg); case(p, steel); bracelet(p, brushed, steel, dark); crown(p, steel); dial(p, white, ink, mark, dark)
        for (L, w), ang, z in ((p["hour"], 305, .75), (p["minute"], 63.2, 1.15)):
            for y0, y1 in ((0, L), (-p["tail"], 0)): o = roof("hand", y0, y1, w, steel, z, .2, .9 if y0 == 0 else 1); o.rotation_euler.z = -math.radians(ang)
        h = p["hub"]; lathe("hub", [(h, .9), (h, 1.44), (h - .2, 1.475), (.001, 1.49)], steel, 128); cyclops(p, glass("lens"))
        if a.part == "bezel":
            for o in sc.objects:
                if not o.name.startswith(("bezel", "bz_")): o.is_holdout = True
    if a.flat:
        m = bpy.data.materials.new("n"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); g = nt.nodes.new("ShaderNodeNewGeometry"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); s2 = nt.nodes.new("ShaderNodeSeparateXYZ"); cb = nt.nodes.new("ShaderNodeCombineXYZ"); em = nt.nodes.new("ShaderNodeEmission"); o = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(g.outputs["Normal"], sx.inputs[0]); nt.links.new(g.outputs["Position"], s2.inputs[0])
        for i, src in enumerate((sx.outputs[0], sx.outputs[1], s2.outputs[2])):
            r = nt.nodes.new("ShaderNodeMapRange"); r.inputs[1].default_value = -1 if i < 2 else -30; r.inputs[2].default_value = 1 if i < 2 else 4; nt.links.new(src, r.inputs[0]); nt.links.new(r.outputs[0], cb.inputs[i])
        nt.links.new(cb.outputs[0], em.inputs[0]); nt.links.new(em.outputs[0], o.inputs[0]); sc.view_layers[0].material_override = m
        for q in list(sc.objects):
            if q.name.startswith("cyclops"): q.hide_render = True
    # one small hard light from the upper left: the hands and the numerals throw a shadow on the dial
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun); sun.data.energy = 0 if a.flat else 2.2; sun.data.angle = math.radians(2.5)
    sun.rotation_euler = (math.radians(38), 0, math.radians(38))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.location = (0, 0, 60); cam.data.type = "ORTHO"; cam.data.clip_end = 200
    hw, hh = p["half_w"], p["ext"]; cx = cy = 0
    if a.crop: cx, cy, hw, hh = a.crop; cam.location = (cx, cy, 60)
    r = sc.render; r.resolution_x = a.width; r.resolution_y = int(round(a.width * hh / hw)); cam.data.ortho_scale = 2 * max(hw, hh); cam.data.sensor_fit = "AUTO"
    r.engine = "CYCLES"; sc.cycles.samples = 4 if a.flat else a.samples; sc.cycles.use_denoising = not a.flat; sc.cycles.use_adaptive_sampling = not a.flat; sc.cycles.max_bounces = 6; r.film_transparent = True; r.filter_size = 1.2
    sc.view_settings.view_transform = "Raw" if a.flat else "Standard"; r.image_settings.file_format = "PNG"; r.image_settings.color_mode = "RGBA"; r.image_settings.color_depth = "16" if a.flat else "8"
    r.filepath = os.path.abspath(a.out); bpy.ops.render.render(write_still=True)


main()
