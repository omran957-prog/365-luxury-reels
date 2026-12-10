"""Bakes the master timeline (config/timeline.json via mechanisms.py) into
Blender keyframes.  Nothing here invents timing: every value comes from the
same functions the sound design uses, so picture and sound cannot drift.

Cut handling: Cycles' shutter opens at the frame time (motion_blur_position
START), so the last frame of a shot samples [f, f + shutter].  State that
jumps at a cut is therefore keyed with CONSTANT interpolation on the last
frame before the cut, and each take has its own camera and lights.
"""
from __future__ import annotations

import math

import bpy

import materials as M
import mechanisms as mech

LAST = 959
MACRO = (150, 689)               # shots 2-4


def key(target, path: str, frame: float, interp: str = "LINEAR"):
    bpy.context.preferences.edit.keyframe_new_interpolation_type = interp
    target.keyframe_insert(data_path=path, frame=frame)


def key_visibility(obj, ranges, last_frame: int = LAST):
    """Render the object only inside the given inclusive frame ranges."""
    events = {0: True}
    for a, b in ranges:
        events[a] = False
        if b + 1 <= last_frame:
            events[b + 1] = True
    for f in sorted(events):
        obj.hide_render = events[f]
        obj.hide_viewport = events[f]
        key(obj, "hide_render", f, "CONSTANT")
        key(obj, "hide_viewport", f, "CONSTANT")


def bake_hands(tl, hour, minute, second, gmt, last_frame=LAST):
    for f in (0, last_frame + 1):
        h, m, _ = mech.hand_angles(tl, f)
        hour.rotation_euler = (0, 0, -math.radians(h))
        minute.rotation_euler = (0, 0, -math.radians(m))
        gmt.rotation_euler = (0, 0, -math.radians(mech.gmt_angle(tl, f)))
        key(hour, "rotation_euler", f)
        key(minute, "rotation_euler", f)
        key(gmt, "rotation_euler", f)
    for f, ang in mech.seconds_hand_keys(tl, 0, last_frame + 8):
        second.rotation_euler = (0, 0, -math.radians(ang))
        key(second, "rotation_euler", f, "CONSTANT")       # 8 discrete advances per second, sub-frame accurate


def bake_bezel(tl, bezel):
    a, b = tl["watch_state"]["bezel"]["turned_frames"]
    bezel.rotation_euler = (0, 0, -math.radians(mech.bezel_angle(tl, 0)))
    key(bezel, "rotation_euler", 0, "CONSTANT")
    for f in range(a, b + 1):
        bezel.rotation_euler = (0, 0, -math.radians(mech.bezel_angle(tl, f)))
        key(bezel, "rotation_euler", f, "CONSTANT" if f == b else "LINEAR")     # no smear into the cut
    bezel.rotation_euler = (0, 0, -math.radians(mech.bezel_angle(tl, b + 1)))
    key(bezel, "rotation_euler", b + 1, "CONSTANT")


def bake_brushing():
    """Micro-relief of the brushing is only resolved in the macro shots; in the
    wide takes it is switched off so it cannot alias into shimmer."""
    for node in M.BRUSH_VALUE_NODES:
        sock = node.outputs[0]
        for f, v in ((0, 0.0), (MACRO[0], 0.12), (MACRO[1] + 1, 0.0)):
            sock.default_value = v
            key(sock, "default_value", f, "CONSTANT")
