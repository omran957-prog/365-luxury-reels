"""Studio lighting: strip softboxes on a black limbo, one rig per take.

Every softbox is an emissive plane with a soft-edged gradient
(materials.emitter), invisible to the camera but visible in reflections,
which is what actually "lights" polished steel, ceramic and sapphire.

Two looks:
  today  (shots 1, 5, 6)  clean, slightly cool studio light
  1959   (shots 2, 3, 4)  warm amber on the steel and the hands, like
                          instrument lighting in a cockpit at night, over a
                          blue night fill from the camera side; in shot 4
                          the amber and the night fade and neutral daylight
                          comes up.

Front rigs are placed in the watch frame.  Macro rigs are placed in the
frame of the 24-hour hand: `o` millimetres along the direction the hand
points (frame up), `t` across it (frame left), `z` above the dial.

Placement rule for the macro shots: the camera sits on the dial-centre side
at elevation E, so the crystal and dial mirror the sky at elevation E on the
far side, while the bezel insert (a cone leaning 8 degrees outwards) mirrors
elevation E - 17.  Strips near E - 17 light the ceramic and leave the dial
dark; strips well away from both light the steel, flutes and hand bevels.
"""
from __future__ import annotations

import math

import bpy
from mathutils import Matrix, Vector

import materials as M
import mechanisms as mech
from watch_geometry import MM

COOL = (0.93, 0.97, 1.0)
AMBER = (1.0, 0.56, 0.22)
DAY = (1.0, 0.985, 0.96)
PALE = (0.70, 0.82, 1.0)           # the sheen on the ceramic is kept cool so the insert never reads as gold
NIGHT = (0.30, 0.50, 1.0)          # moonlight from the camera side: it gives the blue ceramic its colour
TAKES = {1: (0, 149), 2: (150, 329), 3: (330, 509), 4: (510, 689), 5: (690, 959)}

_FRONT = [
    dict(name="left", loc=(-340, 10, 190), target=(0, 0, 0), size=(120, 640), up=(0, 1, 0), strength=13.0, falloff=2.0),
    dict(name="right", loc=(380, 30, 110), target=(0, 0, 0), size=(90, 560), up=(0, 1, 0), strength=10.0, falloff=2.0),
    dict(name="top", loc=(0, 430, 240), target=(0, 10, 0), size=(120, 520), up=(1, 0, 0), strength=9.0, falloff=2.0),
    dict(name="bottom", loc=(40, -430, 200), target=(0, -20, 0), size=(90, 420), up=(1, 0, 0), strength=4.0, falloff=2.0),
    dict(name="sheen", loc=(-252, 189, 277), target=(0, 0, 3), size=(170, 170), up=(0, 1, 0), strength=5.0, falloff=1.4),
    # a card under the watch, as a table would be: seen from the front, the fluted edge of the bezel and the
    # sides of the case mirror what lies below and around the watch, and with nothing there they render black
    dict(name="floor", loc=(0, 0, -70), target=(0, 0, 0), size=(760, 760), up=(0, 1, 0), strength=0.9, falloff=1.0),
]


def _front(drift):
    """The same rig for shots 1 and 5-6 so the loop point matches; `drift`
    slides the left strip so its reflections travel slowly."""
    rig = [dict(L, color=COOL) for L in _FRONT]
    rig[0] = dict(rig[0], **drift)
    return rig


def _sky(elev, az, dist=420.0):
    """Macro frame position: elevation above the dial on the far side, azimuth towards frame left."""
    e, a = math.radians(elev), math.radians(az)
    return (dist * math.cos(e) * math.cos(a), dist * math.cos(e) * math.sin(a), dist * math.sin(e))


RIGS = {
    # the left strip is at the same place on the last frame of take 5 as on the first frame of take 1
    1: _front(dict(loc=(-325, 10, 212), to=(-300, 10, 245))),
    5: _front(dict(loc=(-370, 10, 150), to=(-325, 10, 212))),
    2: [
        dict(name="insert", macro=True, loc=_sky(37, -12), size=(30, 300), up="t", strength=1.6, falloff=2.0, color=PALE,
             to=_sky(37, 6)),
        dict(name="key", macro=True, loc=_sky(22, 62), size=(110, 420), up="z", strength=16.0, falloff=2.0, color=AMBER),
        dict(name="edge", macro=True, loc=_sky(12, -75), size=(70, 380), up="z", strength=9.0, falloff=2.0, color=AMBER),
        dict(name="warm", macro=True, loc=_sky(48, 180, 400), size=(260, 260), up="t", strength=4.5, falloff=1.2, color=AMBER),
        dict(name="night", macro=True, loc=_sky(70, 180, 400), size=(260, 260), up="t", strength=1.8, falloff=1.2, color=NIGHT),
    ],
    3: [
        # the sheen stays on the blue side of the scale, so the black half arrives black as the bezel turns
        dict(name="insert", macro=True, loc=_sky(49, 8), size=(32, 340), up="t", strength=1.6, falloff=2.0, color=PALE,
             to=_sky(49, 24)),
        dict(name="key", macro=True, loc=_sky(24, 70), size=(120, 460), up="z", strength=17.0, falloff=2.0, color=AMBER),
        dict(name="edge", macro=True, loc=_sky(14, -70), size=(70, 400), up="z", strength=10.0, falloff=2.0, color=AMBER),
        dict(name="warm", macro=True, loc=_sky(56, 180, 400), size=(260, 260), up="t", strength=4.5, falloff=1.2, color=AMBER),
        dict(name="night", macro=True, loc=_sky(80, 180, 400), size=(260, 260), up="t", strength=1.8, falloff=1.2, color=NIGHT),
    ],
    4: [
        dict(name="key", macro=True, loc=_sky(22, 66), size=(110, 420), up="z", strength=15.0, falloff=2.0, color=AMBER,
             strength_to=7.0, ramp=(585, 680)),
        dict(name="edge", macro=True, loc=_sky(12, -72), size=(70, 380), up="z", strength=8.0, falloff=2.0, color=AMBER,
             strength_to=4.0, ramp=(585, 680)),
        dict(name="warm", macro=True, loc=_sky(44, 180, 400), size=(260, 260), up="t", strength=4.5, falloff=1.2, color=AMBER,
             strength_to=1.0, ramp=(585, 680)),
        dict(name="night", macro=True, loc=_sky(66, 180, 400), size=(260, 260), up="t", strength=1.8, falloff=1.2, color=NIGHT,
             strength_to=0.0, ramp=(585, 680)),
        # daylight arrives: a narrow neutral strip travels through the mirror direction of the insert
        # (a band of light crosses the bezel), and a neutral fill from the camera side comes up, so the
        # blue and the black show true by the end of the shot
        dict(name="day", macro=True, loc=_sky(31, -42), size=(34, 420), up="t", strength=5.0, falloff=2.0, color=DAY,
             to=_sky(31, 42)),
        dict(name="dayfill", macro=True, loc=_sky(56, 176, 395), size=(300, 300), up="t", strength=0.0, falloff=1.2, color=DAY,
             strength_to=7.0, ramp=(585, 680)),
    ],
}


def _orient(loc, target, up):
    f = (Vector(target) - Vector(loc)).normalized()           # the plane emits along its -Z
    y = Vector(up) - f * Vector(up).dot(f)
    y.normalize()
    x = y.cross(-f)
    m = Matrix((x, y, -f)).transposed().to_4x4()
    m.translation = Vector(loc)
    return m


def world(scene, ambient: float = 0.05):
    """Black limbo for the camera; a faint neutral ambient for reflections so
    polished steel between the softboxes never clips to pure black."""
    w = bpy.data.worlds.new("limbo")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (ambient, ambient, ambient * 1.03, 1.0)
    mix.inputs["B"].default_value = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0


def _macro_frame(tl, frame):
    g = math.radians(mech.gmt_angle(tl, frame))
    o = Vector((math.sin(g), math.cos(g), 0.0))                # the way the hand points
    t = Vector((-o.y, o.x, 0.0))                               # frame left
    z = Vector((0, 0, 1))
    centre = o * 14.0 + z * 2.5                                # between the arrow head and the scale
    return o, t, z, centre


def build(scene, collection, key, key_visibility, tl):
    out = {}
    plane = bpy.data.meshes.new("softbox_plane")
    plane.from_pydata([(-0.5, -0.5, 0), (0.5, -0.5, 0), (0.5, 0.5, 0), (-0.5, 0.5, 0)], [], [(0, 1, 2, 3)])
    plane.uv_layers.new(name="UVMap")
    for i, uv in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        plane.uv_layers[0].data[i].uv = uv
    for take, rig in RIGS.items():
        a, b = TAKES[take]
        o, t, z, centre = _macro_frame(tl, a)
        for L in rig:
            name = f"s{take}_{L['name']}"
            me = plane.copy()
            ob = bpy.data.objects.new(name, me)
            collection.objects.link(ob)
            mat = M.emitter(name + "_mat", L["strength"], falloff=L["falloff"], color=L.get("color", (1, 1, 1)))
            me.materials.append(mat)
            ob.scale = (L["size"][0] * MM, L["size"][1] * MM, 1.0)
            ob.visible_camera = False
            ob.visible_shadow = False
            ob.rotation_mode = "QUATERNION"

            def place(p):
                if L.get("macro"):
                    loc = centre + o * p[0] + t * p[1] + z * p[2]
                    up = {"t": t, "z": z, "o": o}[L["up"]]
                    return _orient(loc * MM, centre * MM, up)
                return _orient(Vector(p) * MM, Vector(L["target"]) * MM, L["up"])

            ends = [(a, L["loc"])] + ([(b, L["to"])] if "to" in L else [])
            for f, p in ends:
                m = place(p)
                ob.location = m.translation
                ob.rotation_quaternion = m.to_quaternion()
                if len(ends) > 1:
                    key(ob, "location", f)
                    key(ob, "rotation_quaternion", f)
            if "strength_to" in L:
                node = mat.node_tree.nodes["STRENGTH"]
                f0, f1 = L.get("ramp", (a, b))                     # frames over which the strength changes
                for f, v in ((a, L["strength"]), (f0, L["strength"]), (f1, L["strength_to"]), (b, L["strength_to"])):
                    node.inputs[1].default_value = v
                    key(node.inputs[1], "default_value", f)
            key_visibility(ob, [(a, b)])
            out[name] = ob
    return out
