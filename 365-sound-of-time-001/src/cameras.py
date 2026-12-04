"""Six shot cameras, all driven by pure functions of the frame number.

Units: millimetres in the watch frame (origin = dial centre, +X = crown,
+Y = 12 o'clock, +Z = out of the dial); the shot-3 table set sits at
TABLE_ORIGIN.  Cameras are full-frame (36 mm long side, portrait), so the
focal lengths and f-numbers below give physically meaningful macro depth of
field because the model is true scale.
"""
from __future__ import annotations

import math

import bpy
from mathutils import Matrix, Vector

import bracelet as B
import mechanisms as mech
from watch_geometry import DIM, MM, polar

TABLE_ORIGIN = (1000.0, 0.0, 0.0)          # mm


def _norm(v):
    L = math.sqrt(sum(c * c for c in v))
    return tuple(c / L for c in v)


def _sph(az_deg, el_deg, axis="Z"):
    """Unit vector.  axis 'Z': azimuth from -Y towards +X about Z, elevation above the dial plane.
    axis 'Y': azimuth from +Z towards +X about Y (orbit round the watch's long axis), elevation towards -Y."""
    az, el = math.radians(az_deg), math.radians(el_deg)
    if axis == "Z":
        return (math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))
    return (math.sin(az) * math.cos(el), -math.sin(el), math.cos(az) * math.cos(el))


def look_at(loc, target, up):
    f = (Vector(target) - Vector(loc)).normalized()
    r = f.cross(Vector(up)).normalized()
    u = r.cross(f)
    m = Matrix((r, u, -f)).transposed().to_4x4()
    m.translation = Vector(loc)
    return m


def shot_camera(tl: dict, shot_id: int, frame: float) -> dict:
    """-> {loc, target, up, lens, fstop, focus (point in mm)}"""
    if shot_id == 1:                                   # THE WINDING: crown macro, 120 mm
        u = (frame - 0) / 149.0
        target = (24.6, 0.25, -1.9)
        d = _norm((0.79 - 0.05 * u, -0.10 + 0.05 * u, 0.61))
        dist = 118.0 - 9.0 * mech.smoothstep(u)
        loc = tuple(t + dist * c for t, c in zip(target, d))
        return dict(loc=loc, target=target, up=(0.05, 1.0, 0.0), lens=120.0, fstop=14.0, focus=(25.6, 0.0, -0.6))
    if shot_id == 2:                                   # THE PRECISION: bezel macro, 100 mm, low oblique + subtle orbit
        u = (frame - 150) / 179.0
        target = (1.7, 9.0, 3.4)
        d = _sph(152.0 + 8.0 * u, 33.0 - 2.0 * u, "Z")     # from outside the 12-o'clock rim, looking back across the bezel
        dist = 120.0 - 6.0 * u
        loc = tuple(t + dist * c for t, c in zip(target, d))
        return dict(loc=loc, target=target, up=(0, 0, 1), lens=100.0, fstop=11.0, focus=(1.2, 18.3, 3.3))
    if shot_id == 3:                                   # THE CLOSURE: clasp on the table, tracking + rack focus
        u = (frame - 330) / 179.0
        q = mech.clasp_closure(tl, frame)
        st = B.table_state(tl, frame)
        e = st["pose"]["e_pin"]
        s = mech.smoothstep(q)
        tx = 5.0 + 6.5 * s + 2.5 * mech.smoothstep((frame - 440) / 50.0)
        ty = -8.4 + 6.4 * s
        ztop = DIM["cover_w"]
        target = (TABLE_ORIGIN[0] + tx, ty, ztop * 0.5)
        d = _norm((0.0, -math.cos(math.radians(30.0)), math.sin(math.radians(30.0))))
        dist = 172.0 - 14.0 * mech.smoothstep(u)
        loc = tuple(t + dist * c for t, c in zip(target, d))
        # rack focus: 6-o'clock end piece -> blades/cover -> safety catch
        f_e = (TABLE_ORIGIN[0] + e[0], e[1], ztop)
        f_cover = (TABLE_ORIGIN[0] + 12.0, -0.5, ztop)
        fl = st["pose"]["flap"]
        f_flap = (TABLE_ORIGIN[0] + fl[0] - 3.0, fl[1] + 1.0, ztop)
        w1 = mech.smoothstep((frame - 372) / 34.0)
        w2 = mech.smoothstep((frame - 436) / 26.0)
        focus = tuple(a + (b - a) * w1 for a, b in zip(f_e, f_cover))
        focus = tuple(a + (b - a) * w2 for a, b in zip(focus, f_flap))
        return dict(loc=loc, target=target, up=(1.0, 0.0, 0.0), lens=100.0, fstop=10.0, focus=focus)
    if shot_id == 4:                                   # THE HEARTBEAT: dial macro, rack focus marker -> seconds hand
        u = (frame - 510) / 179.0
        tx, ty = polar(10.3, 223.0)
        target = (tx, ty, 0.9)
        d = _norm((-0.25 + 0.04 * u, -0.34, 0.905))
        dist = 96.0 - 7.0 * mech.smoothstep(u)
        loc = tuple(t + dist * c for t, c in zip(target, d))
        mx, my = polar(DIM["marker_r"], 210.0)
        f_marker = (mx, my, DIM["marker_h"])
        _, _, sec = mech.hand_angles(tl, frame)
        hx, hy = polar(9.6, sec)
        f_hand = (hx, hy, DIM["hand_z_second"])
        w = mech.smootherstep((frame - 556) / 44.0)
        focus = tuple(a + (b - a) * w for a, b in zip(f_marker, f_hand))
        return dict(loc=loc, target=target, up=(0, 0, 1), lens=100.0, fstop=9.0, focus=focus)
    # shots 5 and 6: one continuous take (THE REVEAL -> THE SIGNATURE)
    # The Cyclops is a real lens with the date about 6 mm behind it, so the date slides out of the lens
    # once the view is more than ~9 degrees off its axis.  The orbit and the elevation are kept inside that.
    t = frame - 690
    v0 = 8.0 / 120.0                                   # deg per frame: 8 degrees of orbit across shot 5
    if t <= 120:
        az = 1.5 + v0 * t
        push = 0.0
    else:
        s = t - 120
        az = 9.5 + v0 * (s - 0.45 * s * s / 90.0)      # the orbit eases off under the logo
        push = mech.smoothstep(s / 89.0)
    target = (1.0, -7.0, 0.0)
    d = _sph(az, 2.0, "Y")
    dist = 286.0 - 18.0 * push
    loc = tuple(tg + dist * c for tg, c in zip(target, d))
    return dict(loc=loc, target=target, up=(0, 1, 0), lens=100.0, fstop=11.0, focus=(0.0, 0.0, 1.0))


def build(scene, collection, tl: dict, key):
    """One camera object per take, keyed on every frame; timeline markers bind
    the active camera at each cut."""
    cams = {}
    takes = [(1, 0, 149), (2, 150, 329), (3, 330, 509), (4, 510, 689), (5, 690, 899)]
    for sid, a, b in takes:
        cd = bpy.data.cameras.new(f"cam_shot{sid}")
        cd.sensor_fit = "AUTO"
        cd.sensor_width = 36.0
        cd.clip_start, cd.clip_end = 0.004, 4.0
        cd.dof.use_dof = True
        co = bpy.data.objects.new(f"cam_shot{sid}", cd)
        co.rotation_mode = "QUATERNION"
        collection.objects.link(co)
        prev_q = None
        for f in range(a, b + 1):
            st = shot_camera(tl, 6 if (sid == 5 and f >= 810) else sid, f)
            m = look_at([c * MM for c in st["loc"]], [c * MM for c in st["target"]], st["up"])
            q = m.to_quaternion()
            if prev_q is not None and q.dot(prev_q) < 0:
                q.negate()
            prev_q = q.copy()
            co.location = m.translation
            co.rotation_quaternion = q
            key(co, "location", f)
            key(co, "rotation_quaternion", f)
            cd.lens = st["lens"]
            cd.dof.aperture_fstop = st["fstop"]
            cd.dof.focus_distance = (Vector(st["focus"]) * MM - m.translation).dot(-(m.to_3x3() @ Vector((0, 0, 1))))
            key(cd, "dof.focus_distance", f)
        cams[sid] = co
        mk = scene.timeline_markers.new(f"shot{sid}", frame=a)
        mk.camera = co
    mk = scene.timeline_markers.new("shot6", frame=810)
    mk.camera = cams[5]
    cams[6] = cams[5]
    return cams
