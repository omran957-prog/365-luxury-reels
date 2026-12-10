"""Mechanical behaviour of the watch, as pure functions of the master timeline.

This module has NO Blender dependency.  `animation.py` (picture) and
`sound_design.py` (sound) both import it, so every physical event and its
sound are derived from the same numbers in `config/timeline.json`.

Angles for the hands and bezel are in degrees, clockwise from 12 o'clock as
seen from the dial side.
"""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"


# --------------------------------------------------------------------------- #
# configuration
# --------------------------------------------------------------------------- #
def load_timeline(path: str | Path | None = None) -> dict:
    return json.loads(Path(path or CONFIG / "timeline.json").read_text())


def delivery_timeline(tl: dict | None = None) -> dict:
    """The film as delivered: the master timeline with the shots listed in
    tl["edit"]["removed_shots"] cut out and everything after them moved earlier.

    The master timeline (config/timeline.json) stays the RENDER timeline: the
    scene, the animation and renders/<quality>/frame_####.png use its frame
    numbers.  Sound, compositing and QC use this delivery timeline instead.
    Its frame numbers are OUTPUT frames; every shot carries source_start_frame /
    source_end_frame, the render frames it is made of.  With no "edit" block the
    result equals the master timeline.
    """
    src = tl or load_timeline()
    removed = set((src.get("edit") or {}).get("removed_shots", []))
    out = copy.deepcopy(src)
    beat = src["watch_state"]["seconds_hand"]["beat_interval_frames"]
    shift, shots, cursor = {}, [], 0
    for s in src["shots"]:
        if s["id"] in removed:
            continue
        n = s["end_frame"] - s["start_frame"] + 1
        d = dict(s, source_start_frame=s["start_frame"], source_end_frame=s["end_frame"],
                 start_frame=cursor, end_frame=cursor + n - 1)
        shift[s["id"]] = s["start_frame"] - cursor
        cursor += n
        shots.append(d)
    out["shots"] = shots
    out["total_frames"] = cursor
    out["duration_seconds"] = cursor / src["fps"]
    out["audio"]["total_samples"] = cursor * src["audio"]["samples_per_frame"]
    out["frame_indexing"] = "zero-based OUTPUT frames (after the edit); source_start_frame is the render frame"
    evs = []
    for e in src["mechanical_events"]:
        e = dict(e)
        if e["kind"] == "escapement":
            d = {shift[s["id"]] for s in shots if s["id"] >= e["shot_start"]}
            if len(d) != 1 or (next(iter(d)) / beat) % 1:
                raise ValueError("the edit must move the ticking shots together, by a whole number of beats")
            k = int(round(next(iter(d)) / beat))
            e["first_beat_index"] -= k
            e["last_beat_index"] -= k
            e["source_beat_index_offset"] = k
        elif e["shot"] in removed:
            continue
        else:
            for key in ("frame", "motion_start_frame"):
                if key in e:
                    e["source_" + key] = e[key]
                    e[key] -= shift[e["shot"]]
        evs.append(e)
    out["mechanical_events"] = evs
    ovs = []
    for o in src["overlays"]:
        sid = shot_of(src, o["start_frame"])["id"]
        if sid in removed:
            continue
        ovs.append(dict(o, start_frame=o["start_frame"] - shift[sid], end_frame=o["end_frame"] - shift[sid]))
    out["overlays"] = ovs
    out["edit_applied"] = {"removed_shots": sorted(removed), "frames_removed": src["total_frames"] - cursor}
    return out


def source_frames(tl_delivery: dict) -> list[int]:
    """Render frame number for every output frame of a delivery timeline."""
    return [s["source_start_frame"] + i for s in tl_delivery["shots"] for i in range(s["end_frame"] - s["start_frame"] + 1)]


def load_production(path: str | Path | None = None) -> dict:
    return json.loads(Path(path or CONFIG / "production.json").read_text())


def events(tl: dict, kind: str) -> list[dict]:
    return [e for e in tl["mechanical_events"] if e["kind"] == kind]


def shot_of(tl: dict, frame: float) -> dict:
    for s in tl["shots"]:
        if s["start_frame"] <= frame <= s["end_frame"] + 0.999:
            return s
    return tl["shots"][-1]


def shot_by_id(tl: dict, shot_id: int) -> dict:
    return next(s for s in tl["shots"] if s["id"] == shot_id)


def frame_to_seconds(tl: dict, frame: float) -> float:
    return frame / tl["fps"]


def frame_to_sample(tl: dict, frame: float) -> int:
    return int(round(frame * tl["audio"]["samples_per_frame"]))


# --------------------------------------------------------------------------- #
# easing
# --------------------------------------------------------------------------- #
def clamp01(u: float) -> float:
    return 0.0 if u < 0.0 else 1.0 if u > 1.0 else u


def smoothstep(u: float) -> float:
    u = clamp01(u)
    return u * u * (3.0 - 2.0 * u)


def smootherstep(u: float) -> float:
    u = clamp01(u)
    return u * u * u * (u * (6.0 * u - 15.0) + 10.0)


def ease_in(u: float, p: float = 2.0) -> float:
    return clamp01(u) ** p


def ease_out(u: float, p: float = 2.0) -> float:
    return 1.0 - (1.0 - clamp01(u)) ** p


# --------------------------------------------------------------------------- #
# hands  (calibre 3235: 28,800 vph = 8 beats per second)
# --------------------------------------------------------------------------- #
def beat_index(tl: dict, frame: float) -> int:
    """Number of escapement beats completed at `frame` (may be fractional)."""
    bps = tl["watch_state"]["seconds_hand"]["beats_per_second"]
    return int(math.floor(frame / tl["fps"] * bps + 1e-9))


def displayed_seconds(tl: dict, frame: float) -> float:
    """Seconds shown by the seconds hand: advances in 1/8 s steps."""
    s0 = tl["watch_state"]["time_at_frame_0"]["seconds"]
    bps = tl["watch_state"]["seconds_hand"]["beats_per_second"]
    return s0 + beat_index(tl, frame) / bps


def hand_angles(tl: dict, frame: float) -> tuple[float, float, float]:
    """(hour, minute, second) hand angles in degrees clockwise from 12."""
    t0 = tl["watch_state"]["time_at_frame_0"]
    sec = displayed_seconds(tl, frame)
    minutes = t0["minutes"] + sec / 60.0
    hours = (t0["hours"] % 12) + minutes / 60.0
    return (hours * 30.0) % 360.0, (minutes * 6.0) % 360.0, (sec * 6.0) % 360.0


def gmt_angle(tl: dict, frame: float) -> float:
    """24-hour hand: one turn a day, clockwise from 12.  It is geared to the
    hour hand, so it shows the same minutes in a second time zone."""
    t0 = tl["watch_state"]["time_at_frame_0"]
    minutes = t0["minutes"] + displayed_seconds(tl, frame) / 60.0
    hours24 = (t0["hours"] + tl["watch_state"].get("reference_time_offset_hours", 0)) % 24 + minutes / 60.0
    return (hours24 * 15.0) % 360.0


def seconds_hand_keys(tl: dict, first_frame: float = 0.0, last_frame: float | None = None) -> list[tuple[float, float]]:
    """Sub-frame (frame, angle) keys for the seconds hand, one per beat.

    Keys sit at n * 7.5 frames and are meant to be held (constant
    interpolation): the hand steps 0.75 degrees eight times a second.
    The angle is unwrapped (monotonic) so interpolation never spins backwards.
    """
    sh = tl["watch_state"]["seconds_hand"]
    last = tl["total_frames"] if last_frame is None else last_frame
    s0 = tl["watch_state"]["time_at_frame_0"]["seconds"]
    keys = []
    n = int(math.floor(first_frame / sh["beat_interval_frames"]))
    while True:
        f = n * sh["beat_interval_frames"]
        if f > last + sh["beat_interval_frames"]:
            break
        keys.append((f, s0 * 6.0 + n * sh["degrees_per_beat"]))
        n += 1
    return keys


def escapement_beats(tl: dict) -> list[dict]:
    """Audible ticks: index, time, sample position, shot and gain."""
    ev = events(tl, "escapement")[0]
    sh = tl["watch_state"]["seconds_hand"]
    out = []
    for n in range(ev["first_beat_index"], ev["last_beat_index"] + 1):
        frame = n * sh["beat_interval_frames"]
        shot = shot_of(tl, frame)
        out.append({
            "index": n,
            "source_index": n + ev.get("source_beat_index_offset", 0),      # beat number on the render timeline
            "time_s": n * sh["beat_interval_seconds"],
            "sample": n * sh["beat_interval_samples"],
            "frame": frame,
            "shot": shot["id"],
            "gain_db": ev["gain_db_by_shot"].get(str(shot["id"]), 0.0),
            "phase": "tick" if n % 2 == 0 else "tock",
        })
    return out


# --------------------------------------------------------------------------- #
# crown
# --------------------------------------------------------------------------- #
def _wind_progress(u: float) -> float:
    """Finger-driven stroke: brisk start, long smooth run-out."""
    u = clamp01(u)
    return 0.35 * smoothstep(u) + 0.65 * ease_out(u, 2.2) * smoothstep(min(1.0, u * 2.5))


def crown_angle(tl: dict, frame: float) -> float:
    """Cumulative winding rotation of the crown in degrees (clockwise seen
    from the crown end, i.e. the winding direction)."""
    a = 0.0
    for e in events(tl, "crown_wind"):
        u = (frame - e["frame"]) / e["duration_frames"]
        a += e["angle_deg"] * _wind_progress(u) / _wind_progress(1.0)
    return a


def crown_extension(tl: dict, frame: float) -> float:
    """How far (mm) the crown stands out from its screwed-down position."""
    cw = tl["watch_state"]["crown"]
    return cw["unscrewed_extension_mm"] if shot_of(tl, frame)["id"] in cw["shots_unscrewed"] else 0.0


def crown_click_times(tl: dict) -> list[dict]:
    """Ratchet clicks produced while winding.

    A click fires each time the crown passes another `ratchet_click_pitch_deg`
    of rotation, so the click train speeds up and slows down exactly as the
    animated crown does.
    """
    pitch = tl["watch_state"]["crown"]["ratchet_click_pitch_deg"]
    fps = tl["fps"]
    out = []
    for e in events(tl, "crown_wind"):
        total = e["angle_deg"]
        first = 0.15 * pitch                                  # pawl is close to the next tooth at rest
        n_clicks = int(math.floor((total - first) / pitch)) + 1
        norm = _wind_progress(1.0)
        for k in range(n_clicks):
            target = (first + k * pitch) / total             # fraction of the stroke
            lo, hi = 0.0, 1.0
            for _ in range(48):                                # bisection on the easing curve
                mid = 0.5 * (lo + hi)
                if _wind_progress(mid) / norm < target:
                    lo = mid
                else:
                    hi = mid
            u = 0.5 * (lo + hi)
            du = 1e-3
            speed = (_wind_progress(min(1.0, u + du)) - _wind_progress(max(0.0, u - du))) / (2 * du) / norm
            frame = e["frame"] + u * e["duration_frames"]
            out.append({
                "event": e["id"], "click": k, "frame": frame, "time_s": frame / fps,
                "sample": int(round(frame * tl["audio"]["samples_per_frame"])),
                "speed": speed,          # normalised angular speed at the click (1 = mean speed)
            })
    return out


# --------------------------------------------------------------------------- #
# bezel
# --------------------------------------------------------------------------- #
def _detent_progress(frame: float, e: dict) -> float:
    """0 -> 1 across one detent.  The click spring is loaded on the way up the
    tooth, then throws the bezel into the next valley: the motion accelerates
    into the engagement frame, overshoots a hair and settles."""
    f0 = e["frame"] - e["lead_frames"]
    if frame <= f0:
        return 0.0
    if frame < e["frame"]:
        u = (frame - f0) / e["lead_frames"]
        return 0.22 * u + 0.78 * u ** 3.2
    v = frame - e["frame"]
    if v >= e["settle_frames"]:
        return 1.0
    return 1.0 + 0.045 * math.exp(-1.6 * v) * math.cos(math.pi * v)


def bezel_angle(tl: dict, frame: float) -> float:
    """Bezel rotation in degrees clockwise from the 12 o'clock position."""
    bz = tl["watch_state"]["bezel"]
    a = bz["start_offset_deg_clockwise"]
    turned = bz.get("turned_frames")
    if turned and not (turned[0] <= frame < turned[1] + 1):
        return a                                             # outside the section in which the bezel is turned
    for e in events(tl, "bezel_detent"):
        a += e["angle_deg"] * _detent_progress(frame, e)     # angle_deg is negative = counterclockwise
    return a


# --------------------------------------------------------------------------- #
# clasp
# --------------------------------------------------------------------------- #
CLASP_OPEN = {"alpha_deg": 31.0, "beta_deg": 47.0, "flap_deg": 118.0}


def clasp_closure(tl: dict, frame: float) -> float:
    """0 = folding clasp open (shot-3 start pose), 1 = cover seated."""
    art = events(tl, "bracelet_articulation")[0]
    fold = events(tl, "clasp_fold")[0]
    pre = 0.055                                   # links take up slack before the fold starts
    snap0 = fold["frame"] - fold["snap_frames"]
    if frame <= art["frame"]:
        return 0.0
    if frame <= fold["motion_start_frame"]:
        u = (frame - art["frame"]) / (fold["motion_start_frame"] - art["frame"])
        return pre * smoothstep(u)
    if frame <= snap0:
        u = (frame - fold["motion_start_frame"]) / (snap0 - fold["motion_start_frame"])
        return pre + (0.905 - pre) * smootherstep(u)
    if frame <= fold["frame"]:
        u = (frame - snap0) / fold["snap_frames"]
        return 0.905 + 0.095 * ease_in(u, 1.6)
    v = frame - fold["frame"]
    return 1.0 - 0.012 * math.exp(-1.4 * v) * abs(math.sin(math.pi * v * 0.5)) if v < 4 else 1.0


def safety_catch_angle(tl: dict, frame: float) -> float:
    """Opening angle of the Oysterlock safety catch in degrees (0 = shut)."""
    e = events(tl, "safety_catch")[0]
    open_deg = CLASP_OPEN["flap_deg"]
    snap0 = e["frame"] - e["snap_frames"]
    hold = 13.0                                    # angle at which the catch goes over-centre
    if frame <= e["motion_start_frame"]:
        return open_deg
    if frame <= snap0:
        u = (frame - e["motion_start_frame"]) / (snap0 - e["motion_start_frame"])
        return open_deg + (hold - open_deg) * smootherstep(u)
    if frame <= e["frame"]:
        u = (frame - snap0) / e["snap_frames"]
        return hold * (1.0 - ease_in(u, 1.5))
    v = frame - e["frame"]
    return 0.7 * math.exp(-1.8 * v) * abs(math.sin(math.pi * v * 0.5)) if v < 4 else 0.0


def clasp_angles(q: float) -> tuple[float, float]:
    """(alpha, beta) in degrees for closure q.  alpha: blade A away from the
    cover about hinge H1.  beta: blade B away from blade A about hinge H2."""
    return CLASP_OPEN["alpha_deg"] * (1.0 - q), CLASP_OPEN["beta_deg"] * (1.0 - q)


# --------------------------------------------------------------------------- #
# generic 2-D helpers used for the chain and the clasp linkage
# --------------------------------------------------------------------------- #
def rot2(v: tuple[float, float], deg: float) -> tuple[float, float]:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (c * v[0] - s * v[1], s * v[0] + c * v[1])


def chain_on_polyline(poly: list[tuple[float, float]], pitch: float, n_pins: int,
                      start: tuple[float, float] | None = None) -> list[tuple[float, float]]:
    """Place `n_pins` pivot pins on a polyline so that consecutive pins are
    exactly `pitch` apart (chord distance), starting at `start` (default: the
    first polyline vertex).  This is how a rigid-link chain actually sits on a
    curve, as opposed to equal arc-length spacing."""
    pins = [start or poly[0]]
    seg = 0
    while len(pins) < n_pins:
        cx, cy = pins[-1]
        found = None
        i = seg
        while i < len(poly) - 1:
            (x0, y0), (x1, y1) = poly[i], poly[i + 1]
            dx, dy = x1 - x0, y1 - y0
            fx, fy = x0 - cx, y0 - cy
            a = dx * dx + dy * dy
            b = 2.0 * (fx * dx + fy * dy)
            c = fx * fx + fy * fy - pitch * pitch
            disc = b * b - 4.0 * a * c
            if a > 0.0 and disc >= 0.0:
                t = (-b + math.sqrt(disc)) / (2.0 * a)       # far intersection = forward along the curve
                if -1e-9 <= t <= 1.0 + 1e-9:
                    found = (x0 + t * dx, y0 + t * dy)
                    seg = i
                    break
            i += 1
        if found is None:                                     # ran off the end: continue straight
            (x0, y0), (x1, y1) = poly[-2], poly[-1]
            L = math.hypot(x1 - x0, y1 - y0)
            found = (cx + pitch * (x1 - x0) / L, cy + pitch * (y1 - y0) / L)
            seg = len(poly) - 2
        pins.append(found)
    return pins


def hermite(p0, t0, p1, t1, n: int = 200) -> list[tuple[float, float]]:
    """Cubic Hermite curve sampled as a polyline (tangents are full vectors)."""
    out = []
    for i in range(n + 1):
        s = i / n
        h00 = 2 * s ** 3 - 3 * s ** 2 + 1
        h10 = s ** 3 - 2 * s ** 2 + s
        h01 = -2 * s ** 3 + 3 * s ** 2
        h11 = s ** 3 - s ** 2
        out.append((h00 * p0[0] + h10 * t0[0] + h01 * p1[0] + h11 * t1[0],
                    h00 * p0[1] + h10 * t0[1] + h01 * p1[1] + h11 * t1[1]))
    return out


if __name__ == "__main__":      # quick self-check of the event maths
    tl = load_timeline()
    print("hands @0  :", [round(a, 3) for a in hand_angles(tl, 0)])
    print("hands @899:", [round(a, 3) for a in hand_angles(tl, 899)])
    print("bezel     :", [round(bezel_angle(tl, f), 3) for f in (0, 174, 178, 180, 181, 183, 210, 240, 282, 330)])
    print("crown     :", [round(crown_angle(tl, f), 2) for f in (0, 12, 20, 36, 72, 85, 98, 149)])
    ck = crown_click_times(tl)
    print("crown clicks:", len(ck), "first", round(ck[0]["time_s"], 4), "last", round(ck[-1]["time_s"], 4))
    print("clasp q   :", [round(clasp_closure(tl, f), 3) for f in (330, 354, 360, 366, 390, 412, 413, 414, 415, 420)])
    print("catch deg :", [round(safety_catch_angle(tl, f), 2) for f in (440, 450, 465, 478, 479, 480, 481, 485)])
    b = escapement_beats(tl)
    print("ticks     :", len(b), b[0]["time_s"], b[-1]["time_s"], "sample", b[0]["sample"], b[-1]["sample"])
