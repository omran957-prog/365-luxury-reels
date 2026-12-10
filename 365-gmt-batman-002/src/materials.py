"""Physically based Cycles materials for the 126610LN model.

Eight principal materials (brief section 08) plus a few supporting ones:
  1 brushed Oystersteel      (anisotropic GGX + procedural brushing, per direction)
  2 polished Oystersteel
  3 black Cerachrom ceramic  (high-index dielectric, not a plastic)
  4 platinum-coated bezel markings (matte PVD on a blasted recess)
  5 white-gold marker surrounds and hands
  6 sapphire crystal         (IOR 1.77, shadow-transparent so the dial is lit)
  7 black lacquer dial
  8 Chromalight luminous material (daylight appearance)

Texture coordinates are object space in metres (the model is true scale), so
texture scales are large numbers.
"""
from __future__ import annotations

import bpy

STEEL = (0.60, 0.61, 0.635, 1.0)          # 904L family stainless, slightly cool
STEEL_POLISHED = (0.66, 0.67, 0.69, 1.0)
WHITE_GOLD = (0.88, 0.86, 0.82, 1.0)
PLATINUM = (0.78, 0.77, 0.75, 1.0)

_cache: dict[str, bpy.types.Material] = {}
BRUSH_VALUE_NODES: list[bpy.types.Node] = []     # animated per shot (bump strength of the brushing)


def _new(name: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (300, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf, out


def _set(bsdf, **kw):
    for k, v in kw.items():
        key = k.replace("_", " ")
        for cand in (key, key.title(), key.upper()):
            if cand in bsdf.inputs:
                bsdf.inputs[cand].default_value = v
                break
        else:
            names = {i.name.lower(): i for i in bsdf.inputs}
            if key.lower() in names:
                names[key.lower()].default_value = v
            else:
                raise KeyError(f"Principled BSDF has no input {key!r}")


def _obj_vector(nt, vec):
    """Constant object-space direction -> world space (for anisotropy tangents)."""
    c = nt.nodes.new("ShaderNodeCombineXYZ")
    c.inputs[0].default_value, c.inputs[1].default_value, c.inputs[2].default_value = vec
    t = nt.nodes.new("ShaderNodeVectorTransform")
    t.vector_type = "VECTOR"
    t.convert_from, t.convert_to = "OBJECT", "WORLD"
    nt.links.new(c.outputs[0], t.inputs[0])
    return t.outputs[0]


def brushed_steel(groove: str = "X", *, roughness: float = 0.30, aniso: float = 0.72, name: str | None = None):
    """Brushed Oystersteel.  `groove` is the object-space direction of the
    brushing lines: 'X', 'Y', 'Z' or 'CIRC' (concentric about object Z)."""
    key = name or f"steel_brushed_{groove}"
    if key in _cache:
        return _cache[key]
    mat, nt, bsdf, _ = _new(key)
    _set(bsdf, base_color=STEEL, metallic=1.0, roughness=roughness, anisotropic=aniso)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    # --- anisotropy tangent: highlights stretch ACROSS the grooves -----------
    if groove == "CIRC":
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep.inputs[0])
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(sep.outputs[0], comb.inputs[0])
        nt.links.new(sep.outputs[1], comb.inputs[1])
        nrm = nt.nodes.new("ShaderNodeVectorMath")
        nrm.operation = "NORMALIZE"
        nt.links.new(comb.outputs[0], nrm.inputs[0])
        vt = nt.nodes.new("ShaderNodeVectorTransform")
        vt.vector_type = "VECTOR"
        vt.convert_from, vt.convert_to = "OBJECT", "WORLD"
        nt.links.new(nrm.outputs[0], vt.inputs[0])
        nt.links.new(vt.outputs[0], bsdf.inputs["Tangent"])
        # streak coordinate = radius
        ln = nt.nodes.new("ShaderNodeVectorMath")
        ln.operation = "LENGTH"
        nt.links.new(comb.outputs[0], ln.inputs[0])
        streak = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(ln.outputs["Value"], streak.inputs[0])
        coord = streak.outputs[0]
        scale = (26000.0, 1.0, 1.0)
    else:
        across = {"X": (0, 1, 0), "Y": (1, 0, 0), "Z": (1, 0, 0)}[groove]
        nt.links.new(_obj_vector(nt, across), bsdf.inputs["Tangent"])
        coord = tc.outputs["Object"]
        fine, coarse = 26000.0, 260.0          # ~40 micron lines, several mm long
        scale = {"X": (coarse, fine, fine), "Y": (fine, coarse, fine), "Z": (fine, fine, coarse)}[groove]

    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = scale
    nt.links.new(coord, mp.inputs["Vector"])
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.0
    noise.inputs["Detail"].default_value = 3.0
    noise.inputs["Roughness"].default_value = 0.6
    nt.links.new(mp.outputs[0], noise.inputs["Vector"])

    # roughness breakup
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.25, 0.75
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = roughness - 0.05, roughness + 0.06
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs[0], bsdf.inputs["Roughness"])

    # micro relief of the brushing (strength is keyed per shot: off for wide shots to avoid shimmer)
    val = nt.nodes.new("ShaderNodeValue")
    val.name = val.label = "BRUSH_BUMP"
    val.outputs[0].default_value = 0.12
    BRUSH_VALUE_NODES.append(val)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 2.0e-6
    nt.links.new(val.outputs[0], bump.inputs["Strength"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    _cache[key] = mat
    return mat


def polished_steel(name: str = "steel_polished", color=STEEL_POLISHED, roughness: float = 0.045):
    if name in _cache:
        return _cache[name]
    mat, nt, bsdf, _ = _new(name)
    _set(bsdf, base_color=color, metallic=1.0, roughness=roughness)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 900.0       # ~1 mm soft polishing variation
    noise.inputs["Detail"].default_value = 2.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = roughness * 0.8, roughness * 1.25
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs[0], bsdf.inputs["Roughness"])
    _cache[name] = mat
    return mat


def white_gold():
    return polished_steel("white_gold_polished", WHITE_GOLD, 0.05)


def ceramic():
    """Black Cerachrom: zirconia-type ceramic, IOR ~2.1, mirror-polished.
    High Fresnel reflectance is what separates it from black plastic."""
    if "cerachrom_black" in _cache:
        return _cache["cerachrom_black"]
    mat, nt, bsdf, _ = _new("cerachrom_black")
    _set(bsdf, base_color=(0.0045, 0.0045, 0.005, 1.0), metallic=0.0, roughness=0.03, ior=2.05)
    _cache["cerachrom_black"] = mat
    return mat


def ceramic_blue():
    """Blue half of the two-colour Cerachrom insert.  Same glaze-like surface
    as the black half; the colour was sampled from the unlit blue of the
    official bezel image (sRGB 28, 63, 109)."""
    if "cerachrom_blue" in _cache:
        return _cache["cerachrom_blue"]
    mat, nt, bsdf, _ = _new("cerachrom_blue")
    _set(bsdf, base_color=(0.0116, 0.0497, 0.153, 1.0), metallic=0.0, roughness=0.03, ior=2.05)
    _cache["cerachrom_blue"] = mat
    return mat


def gmt_blue():
    """Blue lacquer of the 24-hour hand (sampled from the official front view)."""
    return simple("gmt_hand_blue", (0.010, 0.115, 0.50), roughness=0.22, coat=1.0)


def platinum():
    """Platinum PVD on the blasted floor of the engraved graduations."""
    if "platinum_coating" in _cache:
        return _cache["platinum_coating"]
    mat, nt, bsdf, _ = _new("platinum_coating")
    _set(bsdf, base_color=PLATINUM, metallic=1.0, roughness=0.46)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 30000.0      # ~30 micron grain
    noise.inputs["Detail"].default_value = 1.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 3.0e-6
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    _cache["platinum_coating"] = mat
    return mat


def sapphire():
    """Sapphire crystal, IOR 1.77.  Shadow rays pass through (no caustics
    needed to light the dial); camera/reflection rays refract physically."""
    if "sapphire" in _cache:
        return _cache["sapphire"]
    mat, nt, bsdf, out = _new("sapphire")
    _set(bsdf, base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.0, roughness=0.0, ior=1.77)
    bsdf.inputs["Transmission Weight"].default_value = 1.0
    lp = nt.nodes.new("ShaderNodeLightPath")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.93, 0.93, 0.93, 1.0)   # ~7% Fresnel loss per pass
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    _cache["sapphire"] = mat
    return mat


def dial_black():
    """Gloss black lacquer dial."""
    if "dial_black_lacquer" in _cache:
        return _cache["dial_black_lacquer"]
    mat, nt, bsdf, _ = _new("dial_black_lacquer")
    _set(bsdf, base_color=(0.006, 0.006, 0.007, 1.0), metallic=0.0, roughness=0.16, ior=1.5)
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.035
    _cache["dial_black_lacquer"] = mat
    return mat


def chromalight():
    """Chromalight luminous compound as it appears in white light: a dense,
    faintly grainy off-white.  (Its blue emission in the dark is not shown:
    the brief restricts the palette to neutral studio light.)"""
    if "chromalight" in _cache:
        return _cache["chromalight"]
    mat, nt, bsdf, _ = _new("chromalight")
    _set(bsdf, base_color=(0.86, 0.875, 0.85, 1.0), metallic=0.0, roughness=0.62, ior=1.5)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 22000.0
    noise.inputs["Detail"].default_value = 1.5
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 4.0e-6
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    _cache["chromalight"] = mat
    return mat


def simple(name: str, color, *, roughness: float = 0.5, metallic: float = 0.0, ior: float = 1.5, coat: float = 0.0):
    if name in _cache:
        return _cache[name]
    mat, nt, bsdf, _ = _new(name)
    _set(bsdf, base_color=(*color, 1.0), metallic=metallic, roughness=roughness, ior=ior)
    if coat:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.03
    _cache[name] = mat
    return mat


def print_white():
    return simple("dial_print_white", (0.90, 0.90, 0.885), roughness=0.5)


def date_disc():
    return simple("date_disc_white", (0.88, 0.88, 0.86), roughness=0.55)


def print_black():
    return simple("print_black", (0.006, 0.006, 0.006), roughness=0.4)


def gasket():
    return simple("gasket_black", (0.012, 0.012, 0.012), roughness=0.6)


def pearl():
    return simple("bezel_pearl_lume", (0.87, 0.885, 0.86), roughness=0.3, coat=1.0)


def acrylic_black():
    return simple("studio_black_acrylic", (0.0025, 0.0025, 0.003), roughness=0.07, ior=1.49)


def emitter(name: str, strength: float = 10.0, *, falloff: float = 2.0, color=(1.0, 1.0, 1.0)):
    """Softbox face: emission that falls off smoothly towards the long edges,
    like the diffusion panel of a real strip box (uses the plane's UVs)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1.0)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs[0])

    def window(sock, power):
        # 1 - |2u - 1|^power  -> soft edge
        a = nt.nodes.new("ShaderNodeMath"); a.operation = "MULTIPLY_ADD"
        a.inputs[1].default_value, a.inputs[2].default_value = 2.0, -1.0
        nt.links.new(sock, a.inputs[0])
        b = nt.nodes.new("ShaderNodeMath"); b.operation = "ABSOLUTE"
        nt.links.new(a.outputs[0], b.inputs[0])
        c = nt.nodes.new("ShaderNodeMath"); c.operation = "POWER"
        c.inputs[1].default_value = power
        nt.links.new(b.outputs[0], c.inputs[0])
        d = nt.nodes.new("ShaderNodeMath"); d.operation = "SUBTRACT"
        d.inputs[0].default_value = 1.0
        nt.links.new(c.outputs[0], d.inputs[1])
        return d.outputs[0]

    wx = window(sep.outputs[0], falloff)
    wy = window(sep.outputs[1], 6.0)
    m = nt.nodes.new("ShaderNodeMath"); m.operation = "MULTIPLY"
    nt.links.new(wx, m.inputs[0]); nt.links.new(wy, m.inputs[1])
    s = nt.nodes.new("ShaderNodeMath"); s.operation = "MULTIPLY"
    s.name = s.label = "STRENGTH"
    s.inputs[1].default_value = strength
    nt.links.new(m.outputs[0], s.inputs[0])
    nt.links.new(s.outputs[0], em.inputs["Strength"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return mat


def reset():
    _cache.clear()
    BRUSH_VALUE_NODES.clear()
