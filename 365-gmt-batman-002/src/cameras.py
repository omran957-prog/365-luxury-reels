"""Five takes for the six beats, all driven by pure functions of the frame.

Units: millimetres in the watch frame (origin = dial centre, +X = crown,
+Y = 12 o'clock, +Z = out of the dial).  Cameras are full-frame (36 mm long
side, portrait); the model is true scale, so focal lengths and f-numbers give
physically meaningful macro depth of field.

The film loops: the last frame of shot 6 leads into the first frame of shot 1
at one camera position (HOME) and one speed.  The camera turns round under
the closing card (frame TURN) and is already pushing in when the loop point
comes, so the very first frame of the film is moving; the slow orbit runs
through the loop point at a constant rate.

Every shot is moving on its first frame.  The macro shots slide along the
bezel and close in by about a quarter of their distance; with less than
that they played as stills (measured on the first motion preview).

In the macro shots (2, 3, 4) the frame is turned so that "up" is the
direction in which the 24-hour hand points: the hand rises through the frame,
the bezel numerals read upright above its tip, and the top of the frame is
the dark beyond the watch, which is where the text sits.
"""
from __future__ import annotations

import math

import bpy
from mathutils import Matrix, Vector

import mechanisms as mech
from watch_geometry import DIM, MM

HOME_TARGET = (1.0, 9.5, 0.0)      # the head sits below the middle of the frame; the text band is above it
HOME_DIST = 286.0
FAR_DIST = 306.0                   # the farthest point of the closing take
TURN = 890                         # ... reached on this frame, under the closing card; from here the camera pushes in
PUSH_RATE = 2.0 * (FAR_DIST - HOME_DIST) / (960 - TURN)     # mm per frame at the loop point and all through shot 1
ORBIT_RATE = -0.012                # degrees per frame through the loop point (kept small and on the crown side
                                   # at close range: the Cyclops is a real lens and loses the date off-axis)
TAKES = [(1, 0, 149), (2, 150, 329), (3, 330, 509), (4, 510, 689), (5, 690, 959)]


def _norm(v):
    L = math.sqrt(sum(c * c for c in v))
    return tuple(c / L for c in v)


def _sph(az_deg, el_deg):
    """Front views: azimuth from +Z towards +X about the watch's long axis, elevation towards -Y."""
    az, el = math.radians(az_deg), math.radians(el_deg)
    return (math.sin(az) * math.cos(el), -math.sin(el), math.cos(az) * math.cos(el))


def _out(deg_cw):
    a = math.radians(deg_cw)
    return (math.sin(a), math.cos(a), 0.0)


def _lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def _ease_out(u):
    """Fastest at the start of the shot, at rest at its end: the picture is already moving when the cut
    lands, and it settles on the subject."""
    u = min(1.0, max(0.0, u))
    return 1.0 - (1.0 - u) ** 2


def look_at(loc, target, up):
    f = (Vector(target) - Vector(loc)).normalized()
    r = f.cross(Vector(up)).normalized()
    u = r.cross(f)
    m = Matrix((r, u, -f)).transposed().to_4x4()
    m.translation = Vector(loc)
    return m


def _radial(deg_cw, r, z):
    o = _out(deg_cw)
    return (o[0] * r, o[1] * r, z)


def _macro(hand_deg, view_deg, elev_deg, dist, target_r, target_z=2.0, shift=0.0):
    """Camera on the dial-centre side of the target, looking outwards and down.
    `view_deg` is the clock direction the camera looks along (frame up)."""
    o = _out(view_deg)
    t = (-o[1], o[0], 0.0)                      # anticlockwise tangent
    tg = _radial(hand_deg, target_r, target_z)
    tg = (tg[0] + t[0] * shift, tg[1] + t[1] * shift, tg[2])
    el = math.radians(elev_deg)
    d = (-o[0] * math.cos(el), -o[1] * math.cos(el), math.sin(el))
    return tuple(a + dist * c for a, c in zip(tg, d)), tg, o


def shot_camera(tl: dict, shot_id: int, frame: float) -> dict:
    """-> {loc, target, up, lens, fstop, focus (point in mm)}"""
    g = mech.gmt_angle(tl, frame)                      # where the 24-hour hand points
    tip_z = DIM["hand_z_gmt"] + DIM["hand_t"]
    if shot_id == 1:                                   # THE QUESTION: whole watch, slow push towards the 24-hour hand
        u = frame / 149.0
        s = mech.smoothstep(u)
        target = _lerp(HOME_TARGET, (-1.2, 1.2, 0.0), s)
        dist = HOME_DIST - PUSH_RATE * frame           # constant speed, carried over from the end of shot 6
        d = _sph(ORBIT_RATE * frame, 2.0)
        loc = tuple(t + dist * c for t, c in zip(target, d))
        return dict(loc=loc, target=target, up=(0, 1, 0), lens=100.0, fstop=11.0, focus=(0.0, 0.0, 1.0))
    if shot_id == 2:                                   # 1959: the arrow head under the bezel scale, rack focus
        u = (frame - 150) / 179.0
        e = _ease_out(u)                               # moving at the cut, settling on the hand
        loc, target, up = _macro(g, g - 4.0 + 5.0 * e, 54.0, 96.0 - 24.0 * e, 13.6, shift=5.0 * (1.0 - e))
        w = mech.smootherstep((frame - 205) / 60.0)
        focus = _lerp(_radial(g, 17.1, 3.3), _radial(g, 11.4, tip_z), w)
        return dict(loc=loc, target=target, up=up, lens=100.0, fstop=10.0, focus=focus)
    if shot_id == 3:                                   # TWO TIMES: the bezel is turned three hours under the hand
        u = (frame - 330) / 179.0
        loc, target, up = _macro(g, g + 9.0 - 8.0 * u, 66.0, 132.0 - 32.0 * u, 13.0, shift=2.6 - 2.0 * u)
        return dict(loc=loc, target=target, up=up, lens=100.0, fstop=14.0, focus=_radial(g, 16.6, 3.2))
    if shot_id == 4:                                   # THE ANSWER: the hand at the change from blue to black
        u = (frame - 510) / 179.0
        e = _ease_out(u)
        loc, target, up = _macro(g, g - 6.0 + 7.0 * e, 48.0, 76.0 - 18.0 * e, 14.6, shift=-2.2 + 2.6 * e)
        return dict(loc=loc, target=target, up=up, lens=100.0, fstop=16.0, focus=_radial(g, 13.8, 2.1))
    # shots 5 and 6: one continuous take, pulling back to HOME
    # The whole bezel is in view under the text band from the first frame (the line on screen is about its two
    # colours), and the camera is already moving when the cut lands.
    if frame <= TURN:
        p = _ease_out((frame - 690) / (TURN - 690.0))  # fastest at the cut, at rest at the turn
        target = _lerp((0.4, 6.4, 0.0), HOME_TARGET, p)
        dist = 214.0 + (FAR_DIST - 214.0) * p
    else:                                              # constant acceleration from rest: HOME_DIST at PUSH_RATE on frame 960
        k = frame - TURN
        target = HOME_TARGET
        dist = FAR_DIST - 0.5 * PUSH_RATE / (960 - TURN) * k * k
    d = _sph(-ORBIT_RATE * (960 - frame), 2.0)         # reaches 0 at the loop point, where shot 1 carries on
    loc = tuple(tg + dist * c for tg, c in zip(target, d))
    return dict(loc=loc, target=target, up=(0, 1, 0), lens=100.0, fstop=11.0, focus=(0.0, 0.0, 1.0))


def build(scene, collection, tl: dict, key):
    """One camera object per take, keyed on every frame; timeline markers bind
    the active camera at each cut."""
    cams = {}
    for sid, a, b in TAKES:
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
            st = shot_camera(tl, 6 if (sid == 5 and f >= 840) else sid, f)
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
    mk = scene.timeline_markers.new("shot6", frame=840)
    mk.camera = cams[5]
    cams[6] = cams[5]
    return cams
