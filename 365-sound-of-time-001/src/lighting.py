"""Studio lighting: strip softboxes on a black limbo, one rig per shot.

Every softbox is an emissive plane with a soft-edged gradient (materials.emitter),
invisible to the camera but visible in reflections - which is what actually
"lights" polished steel, ceramic and sapphire.  The placement rule used
throughout: keep the mirror direction of the crystal/dial dark so the dial
stays black, and let the softboxes land on bevels, flutes and flanks.

Positions are millimetres in the watch frame (shot 3: relative to the table
origin).  A light may carry `to` (end position) and `strength_to`; these are
keyed linearly across its shot so the reflections travel slowly.
"""
from __future__ import annotations

import bpy
from mathutils import Matrix, Vector

import materials as M
from watch_geometry import MM

TABLE_ORIGIN = (1000.0, 0.0, 0.0)

# name, loc, target, size (u = soft axis, v), up-hint (direction of v), strength, falloff, optional motion
RIM6 = (24.0, 18.0, 12.0)               # shot-6 rim strips: left, right, top
RIGS = {
    1: [
        # crown teeth and crystal share this mirror direction: one large soft source over the dial side
        dict(name="top", loc=(-229, 32, 193), target=(22, 0, 0), size=(210, 420), up=(0, 1, 0), strength=5.5, falloff=1.6,
             to=(-200, 32, 220)),
        dict(name="cap", loc=(260, 60, -150), target=(24, 0, -2), size=(260, 300), up=(0, 1, 0), strength=1.2, falloff=1.2,
             to=(250, -30, -175)),
        # the polished case flank either side of the crown guards looks down and outwards
        dict(name="under12", loc=(112, 252, -213), target=(22, 6, -2), size=(170, 320), up=(1, 0, 0), strength=2.2, falloff=1.4,
             to=(140, 240, -200)),
        dict(name="under6", loc=(171, -217, -213), target=(22, -6, -2), size=(170, 320), up=(1, 0, 0), strength=1.7, falloff=1.4),
        dict(name="rim12", loc=(70, 330, 60), target=(22, 0, 0), size=(70, 300), up=(1, 0, 0), strength=4.0, falloff=2.0),
    ],
    2: [
        dict(name="sheen", loc=(-150, -190, 380), target=(0, 15, 3), size=(210, 420), up=(1, -0.6, 0), strength=5.0,
             falloff=1.3, to=(-95, -215, 380)),
        dict(name="back", loc=(-60, 480, -70), target=(0, 17, 2), size=(230, 700), up=(1, 0, 0), strength=5.0, falloff=1.6,
             to=(30, 480, -50)),
        dict(name="key", loc=(-300, 110, 250), target=(0, 10, 0), size=(120, 460), up=(0, 1, 0), strength=9.0, falloff=2.0),
        dict(name="side", loc=(330, 200, 60), target=(0, 15, 0), size=(80, 380), up=(0, 1, 0), strength=5.0, falloff=2.0),
    ],
    3: [
        dict(name="under", loc=(-60, -396, -212), target=(8, -6, 8), size=(300, 640), up=(1, 0, 0), strength=1.5, falloff=1.5,
             to=(50, -396, -212)),
        dict(name="back", loc=(60, 400, 212), target=(8, -6, 8), size=(260, 620), up=(1, 0, 0), strength=1.4, falloff=1.3,
             to=(-50, 400, 212)),
        dict(name="top", loc=(0, -120, 420), target=(8, -6, 8), size=(110, 520), up=(1, 0, 0), strength=3.5, falloff=2.0),
        dict(name="end", loc=(-400, -100, 110), target=(0, -6, 8), size=(70, 320), up=(0, 1, 0), strength=4.0, falloff=2.0),
    ],
    4: [
        dict(name="sheen", loc=(215, 300, 250), target=(-6, -7, 0), size=(260, 300), up=(0, 0, 1), strength=0.55, falloff=1.1,
             to=(170, 250, 300)),
        dict(name="key", loc=(-250, 30, 270), target=(-6, -7, 0), size=(100, 440), up=(0, 1, 0), strength=10.0, falloff=2.0),
        dict(name="top", loc=(-120, -210, 330), target=(-6, -7, 0), size=(120, 300), up=(1, 0, 0), strength=6.0, falloff=2.0),
        dict(name="low", loc=(60, -340, 80), target=(-6, -7, 0), size=(70, 360), up=(1, 0, 0), strength=6.0, falloff=2.0),
    ],
    5: [
        dict(name="left", loc=(-340, 10, 190), target=(0, 0, 0), size=(120, 640), up=(0, 1, 0), strength=13.0, falloff=2.0,
             to=(-310, 10, 235)),
        dict(name="right", loc=(380, 30, 110), target=(0, 0, 0), size=(90, 560), up=(0, 1, 0), strength=10.0, falloff=2.0),
        dict(name="top", loc=(0, 430, 240), target=(0, 10, 0), size=(120, 520), up=(1, 0, 0), strength=9.0, falloff=2.0),
        dict(name="bottom", loc=(40, -430, 200), target=(0, -20, 0), size=(90, 420), up=(1, 0, 0), strength=1.5, falloff=2.0),
        dict(name="sheen", loc=(-252, 189, 277), target=(0, 0, 3), size=(170, 170), up=(0, 1, 0), strength=5.0, falloff=1.4),
        # shot 6 only: strips behind the dial plane.  They reach the case flanks, crown,
        # bezel edge and the bracelet as it curves away, but not the dial face.
        dict(name="rim_l", loc=(-430, 20, -70), target=(0, 0, -4), size=(70, 720), up=(0, 1, 0), strength=RIM6[0], falloff=2.0, shot6=True),
        dict(name="rim_r", loc=(430, 20, -70), target=(0, 0, -4), size=(70, 720), up=(0, 1, 0), strength=RIM6[1], falloff=2.0, shot6=True),
        dict(name="rim_t", loc=(0, 470, -110), target=(0, 10, -4), size=(70, 520), up=(1, 0, 0), strength=RIM6[2], falloff=2.0, shot6=True),
    ],
}
# shot 6 is the same take as shot 5: the front rig fades out, the rim strips fade in,
# and the watch is left as an edge-lit silhouette with a dark dial behind the logo
SHOT6_DIM = {"left": 0.025, "right": 0.015, "top": 0.012, "bottom": 0.0, "sheen": 0.0}
SHOT6_KEYS = (806, 820, 838)          # front rig: full -> 30 % of the way down -> final level
SHOT_RANGES = {1: (0, 149), 2: (150, 329), 3: (330, 509), 4: (510, 689), 5: (690, 899)}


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


def build(scene, collection, key, key_visibility):
    out = {}
    plane = bpy.data.meshes.new("softbox_plane")
    plane.from_pydata([(-0.5, -0.5, 0), (0.5, -0.5, 0), (0.5, 0.5, 0), (-0.5, 0.5, 0)], [], [(0, 1, 2, 3)])
    plane.uv_layers.new(name="UVMap")
    for i, uv in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        plane.uv_layers[0].data[i].uv = uv
    for shot, rig in RIGS.items():
        a, b = SHOT_RANGES[shot]
        org = Vector(TABLE_ORIGIN) if shot == 3 else Vector((0, 0, 0))
        for L in rig:
            name = f"s{shot}_{L['name']}"
            me = plane.copy()
            o = bpy.data.objects.new(name, me)
            collection.objects.link(o)
            mat = M.emitter(name + "_mat", L["strength"], falloff=L["falloff"])
            me.materials.append(mat)
            o.scale = (L["size"][0] * MM, L["size"][1] * MM, 1.0)
            o.visible_camera = False
            o.visible_shadow = False
            o.rotation_mode = "QUATERNION"
            ends = [(a, L["loc"])] + ([(b, L["to"])] if "to" in L else [])
            for f, p in ends:
                m = _orient((Vector(p) + org) * MM, (Vector(L["target"]) + org) * MM, L["up"])
                o.location = m.translation
                o.rotation_quaternion = m.to_quaternion()
                if len(ends) > 1:
                    key(o, "location", f)
                    key(o, "rotation_quaternion", f)
            node = mat.node_tree.nodes["STRENGTH"]
            f0, f1, f2 = SHOT6_KEYS
            if shot == 5 and L.get("shot6"):                   # rim strips: off until the hand-over
                for f, v in ((f0, 0.0), (f1, 0.55), (f2, 1.0), (899, 1.0)):
                    node.inputs[1].default_value = L["strength"] * v
                    key(node.inputs[1], "default_value", f)
                key_visibility(o, [(f0, b)])
                out[name] = o
                continue
            if shot == 5:                                      # front rig dims through shot 6
                dim = SHOT6_DIM[L["name"]]
                for f, v in ((690, 1.0), (f0, 1.0), (f1, dim + (1 - dim) * 0.30), (f2, dim), (899, dim)):
                    node.inputs[1].default_value = L["strength"] * v
                    key(node.inputs[1], "default_value", f)
            key_visibility(o, [(a, b)])
            out[name] = o
    return out


def table(collection, key_visibility):
    """Black studio table for shot 3: satin-black acrylic."""
    me = bpy.data.meshes.new("studio_table")
    s = 0.6
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new("studio_table", me)
    o.location = [c * MM for c in TABLE_ORIGIN]
    me.materials.append(M.simple("studio_table_black", (0.0035, 0.0035, 0.004), roughness=0.22, ior=1.49))
    collection.objects.link(o)
    key_visibility(o, [SHOT_RANGES[3]])
    return o
