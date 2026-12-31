"""The two watches as 3D models, built from numbers and rendered with Blender's Cycles.

    python src/watch3d.py --watch gmt --part body --out build/r.png --width 1200 [--samples 96] [--flat]

Needs the bpy module (pip install bpy) and shapely.  Units are millimetres, dial centre at the origin, 12 o'clock
at +y, the camera looks straight down.  Every measure below was read off Rolex's catalogue pictures of m126710blro-0001
(GMT-Master II, red and blue) and m126600-0002 (Sea-Dweller); and m134300-0010 (Oyster Perpetual 41, the dial of ten colours, whose pattern here is laid out by a
seeded random choice, not copied square by square); the pictures themselves are not in the repository and not in the film.  Nothing here is a photograph and no picture is used as a texture: shapes, materials and the studio
light are all computed.

parts   body    everything but the seconds hand        second  the seconds hand alone
--flat  normals and height as colours (for the ink lines)
"""
import argparse, math, os, sys
import bpy
import numpy as np

W = {
 "gmt": dict(
  teeth=60, bz_out=20.0, tooth=19.2, ins=(15.25, 18.85), reh=13.45, reh_out=14.1, colours=("blue", "red"), scale="24h", num=(15.95, 18.35),
  tri=(8.0, 12.0, 3.45), dot=(10.85, 1.2), bars=(8.3, 12.3, 1.6), cor=(6.0, 2.0, 2.0),
  text=[("ROLEX", 4.15, 6.7, .9, "serif", "w"), ("OYSTER PERPETUAL DATE", 3.1, 12.0, .55, "sans", "w"), ("GMT-MASTER II", -4.3, 6.9, .62, "sans", "w"),
        ("SUPERLATIVE CHRONOMETER", -5.35, 8.6, .5, "sans", "w"), ("OFFICIALLY CERTIFIED", -6.12, 6.55, .5, "sans", "w")],
  swiss=(13.02, .30, 5.0), ticks=(12.35, 13.0), date=(9.1, -.5, 4.6, 3.0), cyc=(9.2, 0.0, 7.1, 5.6),
  hour=(7.6, 4.85, 1.22), minute=(12.3, 1.35), sec=(12.8, 4.6, 6.9), gmt=(12.8, 2.8, 2.7, 152.5), hub=1.05,
  case=[(0, 20.0), (4, 19.6), (8, 18.4), (12, 16.9), (16, 15.5), (20, 14.1), (24, 12.9)], lug_in=10.0, crown=(21.3, 23.9, 2.85), guard=(22.15, 7.3),
  br=dict(kind="jubilee", half=9.8, inner=2.93, pitch=5.3, taper=(46, 7.5), start=17.1), bend=400, ext=47, half_w=26.2),
 "sd": dict(
  teeth=60, bz_out=21.4, tooth=20.35, ins=(15.8, 20.0), reh=13.55, reh_out=14.35, colours=("black", "black"), scale="60", num=(16.4, 19.4),
  tri=(8.2, 12.2, 3.4), dot=(11.1, 1.2), bars=(8.5, 12.5, 1.6), cor=(6.3, 2.0, 2.0),
  text=[("ROLEX", 4.45, 6.8, .9, "serif", "w"), ("OYSTER PERPETUAL DATE", 3.48, 12.2, .55, "sans", "w"), ("SEA-DWELLER", -3.88, 8.1, .65, "sans", "r"),
        ("4000 ft = 1220 m", -5.05, 7.5, .6, "sans", "w"), ("SUPERLATIVE CHRONOMETER", -5.98, 9.5, .55, "sans", "w"), ("OFFICIALLY CERTIFIED", -6.88, 7.3, .55, "sans", "w")],
  swiss=(13.2, .30, 5.0), ticks=(12.8, 13.4), date=(9.2, -.5, 4.6, 3.0), cyc=(9.3, 0.0, 7.1, 5.6),
  hour=(7.7, 5.0, 1.22), minute=(12.5, 1.35), sec=(12.9, 4.6, 7.0), gmt=None, hub=1.05,
  case=[(0, 21.5), (4, 21.1), (8, 20.0), (12, 18.2), (16, 16.7), (20, 15.1), (24.3, 13.8)], lug_in=11.0, crown=(22.6, 25.4, 2.95), guard=(23.45, 7.3),
  br=dict(kind="oyster", half=10.7, inner=4.6, pitch=8.4, taper=(48, 8.2), start=20.5), bend=400, ext=47, half_w=26.2),
 "op": dict(
  teeth=0, bz_out=20.0, ins=(15.9, 19.9), reh=15.25, reh_out=15.9, motif=2.7, cor=(11.4, 3.0, 3.0),
  text=[("ROLEX", 6.7, 5.8, .85, "serif", "w"), ("OYSTER PERPETUAL", 5.55, 10.6, .62, "sans", "w"),
        ("SUPERLATIVE CHRONOMETER", -5.85, 10.0, .55, "sans", "w"), ("OFFICIALLY CERTIFIED", -6.8, 7.7, .55, "sans", "w")],
  swiss=(14.95, .36, 5.6), ticks=(14.6, 15.2), date=None, cyc=None, batons=(9.3, 13.4, 1.45), hour=(9.0, 1.5), minute=(14.0, 1.2), sec=(14.6, 4.2, 0), gmt=None, hub=1.0,
  case=[(0, 20.55), (4, 20.2), (7.75, 19.4), (12.1, 18.0), (16.5, 16.4), (20.9, 14.75), (24.1, 13.4)], lug_in=10.95, crown=(20.4, 23.25, 3.05), guard=None,
  br=dict(kind="oyster", half=10.6, inner=4.5, pitch=8.2, taper=(46, 8.2), start=20.3), bend=400, ext=47, half_w=26.2),
}
PALETTE = [(232, 65, 75), (242, 140, 40), (255, 208, 30), (124, 154, 45), (31, 165, 138), (55, 169, 225), (15, 45, 122), (142, 91, 181), (17, 17, 17), (176, 38, 30)]
FONTS = {"serif": "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", "sans": "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
         "num": "/usr/share/fonts/opentype/urw-base35/NimbusSansNarrow-Bold.otf", "block": "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"}
BLUE, RED = (.006, .022, .13), (.20, .004, .010)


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
def mat(name, col, metal=1.0, rough=.06, coat=0.0, brush=0.0, glow=0.0, spec=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    if coat: b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = .02
    if glow: b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = glow
    if spec is not None: b.inputs["Specular IOR Level"].default_value = spec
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


def rings(g):
    """A shapely shape as closed rings of points (outlines, then holes)."""
    gs = list(g.geoms) if hasattr(g, "geoms") else [g]
    return [r for a in gs if not a.is_empty for r in [list(a.exterior.coords)[:-1]] + [list(i.coords)[:-1] for i in a.interiors]]


def turned(o, ang):
    o.rotation_euler.z = -math.radians(ang); return o


def sector(name, prof, a0, a1, m, n=360):
    th = np.linspace(a0, a1, n + 1); r = np.array([q[0] for q in prof]); z = np.array([q[1] for q in prof])
    P = np.stack([np.outer(r, np.cos(th)), np.outer(r, np.sin(th)), np.repeat(z[:, None], n + 1, 1)], -1)
    v, q = grid(P); return mesh(name, v, q[:, ::-1], m, 35)


def bezel(p, steel, ceramic, plat):
    """A ceramic ring with its scale, held in a steel ring with a toothed edge."""
    import shapely.geometry as sg
    if not p["teeth"]:                                           # a plain domed ring of polished steel
        ri, ro = p["ins"]; lathe("bz_dome", [(p["reh_out"], 1.75), (ri + .1, 2.2), (ri + .9, 2.42), (ri + 2.0, 2.3), (ro - .9, 1.75), (ro - .15, .9), (ro + .1, -.2), (ro + .1, -.9)], steel); return
    ri, ro = p["ins"]; N, R, rt = p["teeth"], p["bz_out"], p["tooth"]; top = 1.9
    prof = [(ri, top - .3), (ri + .07, top), (ro - .07, top), (ro, top - .3)]
    sector("bz_up", prof, 0, math.pi, ceramic[p["colours"][0]]); sector("bz_low", prof, math.pi, 2 * math.pi, ceramic[p["colours"][1]])
    n = N * 16; th = np.arange(n + 1) * 2 * np.pi / n; g = (.5 + .5 * np.cos(N * th)) ** 4          # 1 in a groove, 0 on a tooth
    rows = [np.stack([(r - .45 * g * k) * np.cos(th), (r - .45 * g * k) * np.sin(th), z - .30 * g * k], -1)
            for r, z, k in ((ro, top - .05, 0), (rt, top, 0), (rt + .22, top - .06, .3), (R - .14, top - .42, 1), (R, top - .8, 1), (R, -.7, 1))]
    v, q = grid(np.stack(rows)); mesh("bz_teeth", v, q[:, ::-1], steel, 50)
    lathe("bz_in", [(p["reh_out"], 1.75), (p["reh_out"] + .14, 2.02), (ri - .12, 2.02), (ri, top - .1)], steel)
    a, b = p["num"]; cap = b - a; z = top + .012
    def tri(base, tip, w): return [(-w / 2, base), (w / 2, base), (0, tip)]
    if p["scale"] == "24h":
        curve("bz_tri", [tri(b + .05, a - .05, 3.4)], plat, z, .01, 0)
        for h in range(2, 24, 2):
            s = str(h); wd = sum(1.05 if c == "1" else 1.95 for c in s) + .32 * (len(s) - 1); an = math.radians(h * 15)
            text(s, a * math.sin(an), a * math.cos(an), wd, cap, "num", plat, z, -an).name = "bz_n"
        for h in range(1, 24, 2):
            an = math.radians(h * 15); c = sg.Point(16.45 * math.sin(an), 16.45 * math.cos(an)).buffer(.36, 12); curve("bz_dot", rings(c), plat, z, .01, 0)
    else:
        t = sg.Polygon(tri(b - .1, a + .1, 3.5)); pip = sg.Point(0, b - 1.25).buffer(.78, 24)
        curve("bz_tri", rings(t.difference(pip.buffer(.12))), plat, z, .01, 0); curve("bz_pip", rings(pip), plat, z + .05, .05, .04)
        for i in range(1, 60):
            an = math.radians(i * 6)
            if i % 10 == 0:
                o = text(str(i), a * math.sin(an), a * math.cos(an), 4.3, cap, "num", plat, z, -an if i != 30 else math.pi); o.name = "bz_n"; continue
            lo, hi, k = (a + .1, b, .26) if i % 5 == 0 else (a, a + .95, .15)
            o = curve("bz_tick", [[(-k, lo), (k, lo), (k, hi), (-k, hi)]], plat, z, .01, 0); turned(o, i * 6)


def case(p, m):
    ys, xs = zip(*p["case"]); H = ys[-1]; xin = p["lug_in"]
    yy = np.unique(np.r_[np.linspace(-H, H, 161), H - .02, H - .12, H - .3, H - .6, -H + .02, -H + .12, -H + .3, -H + .6])
    g = np.linspace(-H, H, 401); raw = np.interp(abs(g), ys, xs)
    for _ in range(3): raw = np.convolve(np.pad(raw, 20, mode="reflect", reflect_type="odd"), np.ones(41) / 41, "valid")
    X0 = np.interp(yy, g, raw)
    over = np.clip((abs(yy) - H * .55) / (H * .45), 0, 1)
    top = -.15 - 2.6 * over ** 2.2 - 1.1 * np.clip((abs(yy) - H + .75) / .75, 0, 1) ** 2
    ch = .50 - .1 * over
    gx, gh = p["guard"] or (0, -9); u = np.clip((gh + 1.3 - abs(yy + .4)) / 1.5, 0, 1); shoulder = u * u * (3 - 2 * u)
    for sgn in (1, -1):
        X = X0 + (gx - X0) * shoulder if sgn > 0 else X0          # the shoulders that guard the crown
        cols = []
        for u, dz in ((None, -3.2), (0.0, -.10), (.10, 0), (.35, .02), (.7, .02), (1.0, 0)):
            x = xin + (0 if u is None else (X - ch - xin) * u); cols.append(np.stack([sgn * np.broadcast_to(x, yy.shape), yy, top + dz], -1))
        for f, dz in ((.10, -.03), (.90, -.27), (1.0, -.36)): cols.append(np.stack([sgn * (X - ch + ch * f), yy, top + dz], -1))
        cols.append(np.stack([sgn * (X + .02), yy, top - 4], -1))
        P = np.stack(cols, 1); v, q = grid(P)
        q = q[np.hypot(v[q][:, :, 0], v[q][:, :, 1]).min(1) > p["ins"][0] - 1.2]        # nothing of the case under the dial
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


def oyster(p, brushed, dark):
    """Three flat brushed links across; the middle row is half a link out of step."""
    b = p["br"]; half, cw, pt = b["half"], b["inner"], b["pitch"]; yT, hT = b["taper"]; H = p["case"][-1][0]
    for s in (1, -1):
        d = b["start"]
        while d < p["ext"] + pt:
            hw = np.interp(d, [H, yT, yT + 20], [half, hT, hT - .6]); ow = hw - cw - .07
            for q in (1, -1): link(q * (cw + .07 + ow / 2), s * d, ow, pt * .985, -1.5, 1.0, brushed, "outer", 0, .26)
            link(0, s * (d + pt / 2), 2 * cw - .07, pt * .985, -1.5, 1.04, brushed, "inner", 0, .26)
            g = hw - .12; mesh("under", [(-g, s * (d - pt / 2), -1.6), (g, s * (d - pt / 2), -1.6), (g, s * (d + pt / 2), -1.6), (-g, s * (d + pt / 2), -1.6)], [(0, 1, 2, 3)], dark)
            d += pt
        link(0, s * (b["start"] - pt / 2), 2 * cw - .07, pt, -1.55, 1.0, brushed, "inner", 0, .26)
        v = [(-half + .3, s * (H * .5), -2.3), (half - .3, s * (H * .5), -2.3), (half - .3, s * H, -2.3), (-half + .3, s * H, -2.3)]; mesh("under", v, [(0, 1, 2, 3)], dark)


def crown(p, m):
    x0, x1, R = p["crown"]; N = 30; n = N * 6; th = np.arange(n + 1) * 2 * np.pi / n
    saw = np.array([0, .55, 1, 1, .55, 0])[np.arange(n + 1) % 6]
    rows = []
    for x, r, k in ((x0 - .6, R * .55, 0), (x0, R * .6, 0), (x0 + .02, R * .86, .3), (x0 + .22, R * .95, 1), (x1 - .75, R * .97, 1), (x1 - .5, R * .9, .4), (x1 - .28, R * .86, 0), (x1 - .08, R * .72, 0), (x1, R * .55, 0), (x1, 0, 0)):
        rr = r + saw * k * R * .065; rows.append(np.stack([np.full(n + 1, x), rr * np.cos(th), rr * np.sin(th) - 2.2], -1))
    v, q = grid(np.stack(rows)); mesh("crown", v, q[:, ::-1], m, 30)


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


def motif(p, R):
    """The dial of ten colours: squares, each with one letter of the name, the rows out of step."""
    import shapely.geometry as sg
    c = p["motif"]; disc = sg.Point(0, 0).buffer(R, 90); lin = lambda v: tuple(((x / 255 + .055) / 1.055) ** 2.4 for x in v)
    M = [mat(f"c{i}", lin(v), 0, .4, spec=.25) for i, v in enumerate(PALETTE)]; n = int(R / c) + 2; rng = np.random.default_rng(134300); last = -1
    for j in range(-n, n + 1):
        for i in range(-n, n + 1):
            x, y = (i + .12) * c, (j + .2) * c; sq = sg.box(x - c / 2, y - c / 2, x + c / 2, y + c / 2).intersection(disc)
            if sq.is_empty: continue
            h = int(rng.choice([k for k in range(10) if k != last])); last = h; g = int(rng.choice([k for k in range(10) if k != h and abs(k - h) != 9 and (k, h) not in ((0, 9), (9, 0), (6, 8), (8, 6))])); ch = "ROLEX"[(i - 2 * j) % 5]
            curve("cell", rings(sq), M[h], -.004, .004, 0)
            if math.hypot(x, y) > R - c * .2: continue
            if ch == "O": lt = sg.Point(x, y).buffer(c * .30, 24).intersection(disc); curve("letter", rings(lt), M[g], .006, .003, 0)
            elif math.hypot(x, y) < R - c * .75: text(ch, x, y, c * .74, c * .84, "block", M[g], .004)


def dial(p, black, white, red, lume, steel, ink, paper):
    import shapely.geometry as sg
    R = p["reh"] + .1
    def marker(shape, ang=0):                                    # a white gold frame filled with luminous paint
        turned(curve("frame", rings(shape), steel, .16, .13, .07, 3), ang); turned(curve("lume", rings(shape.buffer(-.24)), lume, .30, .02, 0), ang)
    if p["date"]:
        dx, dy, dw, dh = p["date"]
        win = sg.box(dx - dw / 2, dy - dh / 2, dx + dw / 2, dy + dh / 2).buffer(-.25).buffer(.25)
        whole = sg.Point(0, 0).buffer(R, 90).difference(win)          # in two halves, so that neither has a hole
        for bx in (sg.box(-R - 1, -R - 1, dx, R + 1), sg.box(dx, -R - 1, R + 1, R + 1)): curve("dial", rings(whole.intersection(bx)), black, -.1, .1, 0)
        curve("disc", [[(dx - 4, -3 + dy), (dx + 4, -3 + dy), (dx + 4, 3 + dy), (dx - 4, 3 + dy)]], paper, -.42, .02, 0)
        text("28", dx, dy + .05, dw * .64, dh * .66, "sans", ink, -.395)
        lo, hi, w = p["tri"]; marker(sg.Polygon([(-w / 2, hi), (w / 2, hi), (0, lo)]).buffer(-.12).buffer(.12))
        lo, hi, w = p["bars"]
        for ang in (180, 270): marker(sg.box(-w / 2, lo, w / 2, hi).buffer(-.1).buffer(.1), ang)
        r, k = p["dot"]
        for h in (1, 2, 4, 5, 7, 8, 10, 11): marker(sg.Point(0, r).buffer(k, 32), h * 30)
    else:
        curve("dial", rings(sg.Point(0, 0).buffer(R, 90)), black, -.12, .1, 0); motif(p, R)
        lo, hi, w = p["batons"]
        for h in range(1, 12):
            if h % 3: marker(sg.box(-w / 2, lo, w / 2, hi).buffer(-.1).buffer(.1), h * 30)
            else:
                for q in (-.68, .68): marker(sg.box(q - .56, lo + .3, q + .56, hi + .35).buffer(-.08).buffer(.08), h * 30)
        for h in range(12): turned(curve("pip", [[(-.27, hi + .85), (.27, hi + .85), (.27, hi + 1.4), (-.27, hi + 1.4)]], white, .02, .01, 0), h * 30)
    coronet(p, steel)
    for s, y, w, cap, f, c in p["text"]: text(s, 0, y, w, cap, f, red if c == "r" else white)
    r, cap, w = p["swiss"]                                        # on the arc under 6
    for word, c0 in (("SWISS", -1), ("MADE", 1)):
        n = len(word); span = w * .36
        for i, ch in enumerate(word):
            x = c0 * w * .32 + (i - (n - 1) / 2) * span / n; a0 = x / r; o = text(ch, 0, 0, cap * (.13 if ch == "I" else .95 if ch in "WM" else .68), cap, "sans", white, .012, a0 + 1e-6); o.location = (math.sin(a0) * r, -math.cos(a0) * r - cap / 2, .012)
    lo, hi = p["ticks"]
    for i in range(60):
        if abs(i - 30) <= 1: continue
        k = .045 if i % 5 else .085; turned(curve("tick", [[(-k, lo), (k, lo), (k, hi), (-k, hi)]], white, .008, .004, 0), i * 6)
    lathe("rehaut", [(p["reh"], -.05), (p["reh"] + .1, .3), (p["reh_out"] - .1, 1.6), (p["reh_out"], 1.75)], steel)


def hands(p, steel, lume, red):
    import shapely.geometry as sg
    from shapely.ops import unary_union as U
    def lay(name, shape, m, z, ang, ext=.07, bev=.05): return turned(curve(name, rings(shape), m, z, ext, bev, 2), ang)
    if p["gmt"]:                                                 # the 24 hour hand: a red stem and an arrow head
        L, tl, tw, ang = p["gmt"]; head = sg.Polygon([(-tw / 2, L - tl), (tw / 2, L - tl), (0, L)]).buffer(-.1).buffer(.1)
        lay("gmt", sg.box(-.17, 0, .17, L - tl + .1), red, .52, ang, .03, .02); lay("gmt", head, steel, .55, ang); lay("gmtl", head.buffer(-.36), lume, .66, ang, .01, 0)
    if len(p["hour"]) == 2:                                      # plain baton hands
        for (L, w), ang, z in ((p["hour"], 305, .86), (p["minute"], 63.2, 1.22)):
            lay("hand", sg.box(-w / 2, -2.6, w / 2, L).buffer(-.08).buffer(.08), steel, z, ang); lay("handl", sg.box(-w / 2 + .32, 2.4 if L < 10 else 5.2, w / 2 - .32, L - .4), lume, z + .11, ang, .01, 0)
        h = p["hub"]; lathe("hub", [(h, .9), (h, 1.5), (h - .2, 1.56), (.001, 1.58)], steel, 128); return
    L, c, r = p["hour"]                                          # the hour hand with its ring cut in three
    body = U([sg.box(-.52, -1.3, .52, c), sg.Point(0, c).buffer(r, 40), sg.Polygon([(-.5, c + r * .7), (.5, c + r * .7), (0, L)])])
    spokes = U([sg.LineString([(0, c), (c * 0 + 1.6 * math.sin(a), c + 1.6 * math.cos(a))]).buffer(.11) for a in (0, 2.094, 4.189)])
    glow = U([sg.Point(0, c).buffer(r - .24, 40).difference(spokes), sg.box(-.27, 1.5, .27, c - r - .12), sg.Polygon([(-.27, c + r + .08), (.27, c + r + .08), (0, L - .8)])])
    lay("hour", body, steel, .86, 305); lay("hourl", glow, lume, .97, 305, .01, 0)
    L, w = p["minute"]
    lay("minute", sg.Polygon([(-w / 2, -1.5), (w / 2, -1.5), (w / 2, L - 2.5), (0, L), (-w / 2, L - 2.5)]), steel, 1.22, 63.2)
    lay("minutel", sg.Polygon([(-.38, 2.7), (.38, 2.7), (.38, L - 2.7), (0, L - 1.3), (-.38, L - 2.7)]), lume, 1.33, 63.2, .01, 0)
    h = p["hub"]; lathe("hub", [(h, .9), (h, 1.5), (h - .2, 1.56), (.001, 1.58)], steel, 128)


def second(p, steel, lume):
    import shapely.geometry as sg
    from shapely.ops import unary_union as U
    L, tail, d = p["sec"]
    s = [sg.Polygon([(-.11, -tail), (.11, -tail), (.055, L), (-.055, L)])] + ([sg.Point(0, -tail).buffer(.5, 24), sg.Point(0, d).buffer(.72, 24)] if d else [])
    curve("sec", rings(U(s)), steel, 1.75, .04, .03, 2)
    if d: curve("secl", rings(sg.Point(0, d).buffer(.5, 24)), lume, 1.83, .01, 0)
    lathe("cap", [(.5, 1.6), (.5, 1.9), (.4, 1.98), (.001, 1.98)], steel, 96)


def cyclops(p, g):
    from shapely.geometry import box, Point
    cx, cy, w, h = p["cyc"]; s = Point(cx, cy).buffer(w / 2, 64).intersection(box(cx - w, cy - h / 2, cx + w, cy + h / 2)).buffer(-.3).buffer(.3)
    rows = []; ring = np.array(s.exterior.coords); c = np.array([cx, cy])
    for k, z in ((1, 2.35), (.985, 2.55), (.955, 2.68), (.90, 2.74), (.6, 2.86), (.3, 2.92), (.001, 2.94)): rows.append(np.c_[c + (ring - c) * k, np.full(len(ring), z)])
    v, q = grid(np.stack(rows)); mesh("cyclops", v, q, g, 40)


# ------------------------------------------------------------------ render
def scene(sc, a):
    """An experiment: the watch photographed at night on a wet road. Physically based materials, a wet ground that mirrors,
    thin fog that shows the light, a long lens wide open, cold shadows and warm light (the grade is finished in grade_scene.py)."""
    from mathutils import Vector
    z0 = min((o.matrix_world @ Vector(c)).z for o in sc.objects if o.type in ("MESH", "CURVE", "FONT") for c in o.bound_box)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = .10
    # the road: dark, rough where it is dry, a mirror where water stands
    m = bpy.data.materials.new("road"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.012, .013, .016, 1)
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = .012; n.inputs["Detail"].default_value = 3
    r = nt.nodes.new("ShaderNodeMapRange"); r.inputs[1].default_value = .50; r.inputs[2].default_value = .60; r.inputs[3].default_value = .012; r.inputs[4].default_value = .36
    g = nt.nodes.new("ShaderNodeTexNoise"); g.inputs["Scale"].default_value = 1.6; g.inputs["Detail"].default_value = 6
    bm = nt.nodes.new("ShaderNodeBump"); bm.inputs["Distance"].default_value = .25
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    nt.links.new(n.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], b.inputs["Roughness"]); nt.links.new(r.outputs[0], mul.inputs[0]); mul.inputs[1].default_value = 1.6
    nt.links.new(mul.outputs[0], bm.inputs["Strength"]); nt.links.new(g.outputs[0], bm.inputs["Height"]); nt.links.new(bm.outputs[0], b.inputs["Normal"])
    bpy.ops.mesh.primitive_plane_add(size=6000, location=(0, 0, z0 - .02)); bpy.context.object.data.materials.append(m)
    # thin fog
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 300, 200)); fog = bpy.context.object; fog.scale = (1600, 1800, 420)
    fm = bpy.data.materials.new("fog"); fm.use_nodes = True; ft = fm.node_tree; ft.nodes.clear(); v = ft.nodes.new("ShaderNodeVolumePrincipled"); o = ft.nodes.new("ShaderNodeOutputMaterial")
    v.inputs["Density"].default_value = .00010; v.inputs["Anisotropy"].default_value = .45; ft.links.new(v.outputs[0], o.inputs["Volume"]); fog.data.materials.append(fm)
    def lamp(name, kind, loc, col, energy, size, aim=(0, 0, 0), spot=None):
        d = bpy.data.lights.new(name, kind); d.color = col; d.energy = energy
        if kind == "AREA": d.size = size
        else: d.shadow_soft_size = size
        if spot: d.spot_size = math.radians(spot); d.spot_blend = .5
        q = bpy.data.objects.new(name, d); sc.collection.objects.link(q); q.location = loc
        q.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); return q
    W_, C_ = (1.0, .62, .30), (.30, .50, 1.0)
    lamp("street", "SPOT", (-230, 420, 330), W_, 4e7, 10, (0, 20, 0), 34)         # a street lamp behind, to the left: the beam shows in the fog
    lamp("key", "AREA", (150, -210, 260), (1.0, .82, .62), 5e6, 150)                # warm light on the dial
    lamp("fill", "AREA", (-260, -60, 120), C_, 1.0e6, 220)                            # cold light in the shadows
    lamp("rim", "AREA", (240, 300, 90), C_, 2.5e6, 90)
    # lights of the street far behind, out of focus
    rng = np.random.default_rng(7)
    for i in range(110):
        col = [(1, .55, .2), (1, .25, .12), (.25, .5, 1), (1, .85, .6), (.2, 1, .7)][rng.integers(5)]
        em = bpy.data.materials.new("l"); em.use_nodes = True; e = em.node_tree.nodes["Principled BSDF"]; e.inputs["Emission Color"].default_value = (*col, 1); e.inputs["Emission Strength"].default_value = rng.uniform(40, 150)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=rng.uniform(2.5, 6), location=(rng.uniform(-700, 700), rng.uniform(900, 1700), rng.uniform(10, 330)), segments=12, ring_count=6); bpy.context.object.data.materials.append(em)
    # 85 mm lens, wide open; the watch is small, so the aperture is given in the scene's own units (1 unit = 1 mm)
    tgt = bpy.data.objects.new("t", None); sc.collection.objects.link(tgt); tgt.location = (0, -2, 4)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 85; cam.data.sensor_width = 36; cam.data.sensor_fit = "VERTICAL"; cam.data.sensor_height = 36; cam.data.clip_end = 6000
    el, az, d = math.radians(29), math.radians(-14), 250
    cam.location = (d * math.cos(el) * math.sin(az), -d * math.cos(el) * math.cos(az), d * math.sin(el) + 4)
    cam.rotation_euler = (Vector((0, 26, 6)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.dof.use_dof = True; cam.data.dof.focus_object = tgt; cam.data.dof.aperture_fstop = 85e-3 / (2 * 4.2); cam.data.dof.aperture_blades = 9
    r = sc.render; r.resolution_x = a.width; r.resolution_y = a.width * 16 // 9; r.engine = "CYCLES"; sc.cycles.samples = a.samples; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 8; sc.cycles.volume_bounces = 1
    sc.cycles.volume_step_rate = 4; r.film_transparent = False; sc.view_settings.view_transform = "Filmic"; sc.view_settings.look = "Medium High Contrast"
    r.use_motion_blur = True; r.motion_blur_shutter = .5                              # a 180 degree shutter; a still of a still watch shows none of it
    r.image_settings.file_format = "PNG"; r.filepath = os.path.abspath(a.out); bpy.ops.render.render(write_still=True)


def main():
    ap = argparse.ArgumentParser(); A = ap.add_argument
    A("--watch", default="gmt"); A("--part", default="body"); A("--out", default="build/r.png"); A("--width", type=int, default=900); A("--samples", type=int, default=64); A("--turn", type=float, default=0); A("--flat", action="store_true"); A("--scene", action="store_true"); A("--crop", type=float, nargs=4)
    a = ap.parse_args(); p = W[a.watch]
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    studio(None, a.turn)
    steel = mat("steel", (.83, .835, .84), 1, .05); brushed = mat("brushed", (.74, .745, .75), 1, .30, brush=.35); dark = mat("dark", (.02, .02, .02), 0, .6)
    black = mat("lacquer", (.006, .006, .007), 0, .25, spec=.25); ink = mat("ink", (.012, .012, .014), 0, .4); paper = mat("paper", (.86, .86, .85), 0, .6)
    white = mat("print", (.9, .9, .9), 0, .6, glow=.6); redp = mat("redprint", (.72, .02, .02), 0, .5, glow=.5, spec=.2); lume = mat("lume", (.90, .91, .88), 0, .7, glow=.3)
    plat = mat("platinum", (.78, .78, .77), 0, .55, glow=.22)
    ceramic = {"blue": mat("blue", BLUE, 0, .12, spec=.3), "red": mat("red", RED, 0, .12, spec=.3), "black": mat("blackc", (.005, .005, .006), 0, .12, spec=.3)}
    if a.part == "second": second(p, steel, lume)
    else:
        bezel(p, steel, ceramic, plat); case(p, steel); crown(p, steel)
        bracelet(p, brushed, steel, dark) if p["br"]["kind"] == "jubilee" else oyster(p, brushed, dark)
        dial(p, black, white, redp, lume, steel, ink, paper); hands(p, steel, lume, redp)
        if p["cyc"]: cyclops(p, glass("lens"))
    if a.flat:
        m = bpy.data.materials.new("n"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); g = nt.nodes.new("ShaderNodeNewGeometry"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); s2 = nt.nodes.new("ShaderNodeSeparateXYZ"); cb = nt.nodes.new("ShaderNodeCombineXYZ"); em = nt.nodes.new("ShaderNodeEmission"); o = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(g.outputs["Normal"], sx.inputs[0]); nt.links.new(g.outputs["Position"], s2.inputs[0])
        for i, src in enumerate((sx.outputs[0], sx.outputs[1], s2.outputs[2])):
            r = nt.nodes.new("ShaderNodeMapRange"); r.inputs[1].default_value = -1 if i < 2 else -30; r.inputs[2].default_value = 1 if i < 2 else 4; nt.links.new(src, r.inputs[0]); nt.links.new(r.outputs[0], cb.inputs[i])
        nt.links.new(cb.outputs[0], em.inputs[0]); nt.links.new(em.outputs[0], o.inputs[0]); sc.view_layers[0].material_override = m
        for q in list(sc.objects):
            if q.name.startswith("cyclops"): q.hide_render = True
    if a.scene: return scene(sc, a)
    # one small hard light from the upper left: the hands and the markers throw a shadow on the dial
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
