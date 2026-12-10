"""Checks a composite against the timeline: what a program can measure, and
nothing it cannot.

    python3 src/quality_control.py --quality animatic
    python3 src/quality_control.py --quality final

Measured:
  * the file: size, frame rate, frame count, duration, audio stream
  * rendered frames: none missing
  * motion: mean change between rendered frames in each shot.  A shot whose
    picture hardly changes plays as a slide; this is the check that caught
    the first motion preview.
  * loop: the step from the last rendered frame to frame 0 against the
    steps that follow it
  * sound: the three bezel clicks in the file's audio against the frames on
    which the bezel moves; true peak of the mix
  * text: how many Arabic characters a second each card asks for at full
    strength

Not measured, because a program cannot: whether the film looks or sounds
good.  The report says so.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
import soundfile as sf
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mechanisms as mech  # noqa: E402
import text_cards  # noqa: E402

ROOT = str(mech.ROOT)
MOTION_MIN = 1.0           # mean change per 1/30 s, on a 0-255 scale; below this a shot reads as a still
                           # (a judgement, set between the macro shots of the first preview and their remake)
CHARS_PER_S_MAX = 21.0     # Arabic characters a second at full strength
SYNC_FRAMES_MAX = 1.0


def _probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)["streams"]


def _frame(frames_dir, f, width=270):
    im = Image.open(os.path.join(frames_dir, f"frame_{f:04d}.png")).convert("RGB")
    im = im.resize((width, round(width * im.height / im.width)), Image.BILINEAR)
    return np.asarray(im, dtype=np.float32)


def run(quality: str, hook: str | None = None, frames_dir: str | None = None, mp4: str | None = None) -> dict:
    tl, prod = mech.load_timeline(), mech.load_production()
    o = prod["output"]
    step = prod["quality"][quality]["frame_step"]
    total, fps = tl["total_frames"], tl["fps"]
    tag = f"_hook_{hook}" if hook else ""
    name = (o["final_name"] if quality == "final" else o["animatic_name"]).replace(".mp4", tag + ".mp4")
    mp4 = mp4 or os.path.join(ROOT, "output", name)
    frames_dir = frames_dir or os.path.join(ROOT, "renders", quality)
    rep, fails = {"quality": quality, "file": os.path.relpath(mp4, ROOT)}, []

    # the file
    v = a = None
    for s in _probe(mp4):
        if s["codec_type"] == "video":
            v = s
        elif s["codec_type"] == "audio":
            a = s
    scale = prod["quality"][quality]["resolution_scale"]
    want = [round(o["width"] * scale), round(o["height"] * scale)]
    rep["video"] = {"size": [v["width"], v["height"]], "frame_rate": v["r_frame_rate"], "frames": int(v["nb_frames"]),
                    "duration_s": float(v["duration"]), "codec": v["codec_name"], "pix_fmt": v["pix_fmt"]}
    rep["audio"] = {"codec": a["codec_name"], "sample_rate": int(a["sample_rate"]), "duration_s": float(a["duration"])}
    if [v["width"], v["height"]] != want:
        fails.append(f"size {v['width']}x{v['height']}, expected {want[0]}x{want[1]}")
    if int(v["nb_frames"]) != total or v["r_frame_rate"] != f"{fps}/1":
        fails.append("frame count or frame rate differs from the timeline")
    if abs(float(a["duration"]) - total / fps) > 0.03:
        fails.append("audio length differs from the picture")

    # rendered frames
    expected = list(range(0, total, step))
    missing = [f for f in expected if not os.path.exists(os.path.join(frames_dir, f"frame_{f:04d}.png"))]
    rep["rendered_frames"] = {"expected": len(expected), "missing": missing[:40], "missing_count": len(missing)}
    if missing:
        fails.append(f"{len(missing)} rendered frames missing")

    # motion and loop (frames compared 1/30 s apart whatever the render step)
    if not missing:
        gap = max(step, 2)
        motion = []
        for sh in tl["shots"]:
            fr = [f for f in range(sh["start_frame"], sh["end_frame"] + 1, gap) if f % step == 0]
            prev, d = None, []
            for f in fr:
                cur = _frame(frames_dir, f)
                if prev is not None:
                    d.append(float(np.abs(cur - prev).mean()))
                prev = cur
            m = {"shot": sh["id"], "name": sh["name"], "mean_change": round(float(np.mean(d)), 2),
                 "least_change": round(float(np.min(d)), 2)}
            m["reads_as_still"] = m["mean_change"] < MOTION_MIN
            motion.append(m)
            if m["reads_as_still"]:
                fails.append(f"shot {sh['id']} hardly moves (mean change {m['mean_change']})")
        rep["motion_per_shot"] = motion
        # the loop: the step from the last rendered frame to frame 0 against the steps that follow it.
        # The camera is moving through the loop point, so the step is not zero; it must be an ordinary one.
        last = expected[-1]
        loop = float(np.abs(_frame(frames_dir, last) - _frame(frames_dir, 0)).mean())
        nxt = [float(np.abs(_frame(frames_dir, f + gap) - _frame(frames_dir, f)).mean()) for f in range(0, 5 * gap, gap)]
        rep["loop"] = {"last_rendered_frame": last, "change_to_frame_0": round(loop, 2),
                       "next_steps_of_shot_1": [round(v, 2) for v in nxt],
                       "note": "seamless when the step across the loop point is like the steps after it"}
        if loop > 1.6 * max(nxt) + 0.3:
            fails.append(f"loop point jumps (change {loop:.2f}, following steps {max(nxt):.2f} at most)")

    # sound: clicks in the file against the frames on which the bezel moves
    clicks = [e["frame"] for e in tl["mechanical_events"] if e["kind"] == "bezel_detent"]
    with tempfile.TemporaryDirectory() as td:
        wav = os.path.join(td, "a.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mp4, "-ac", "2", "-ar", "48000", wav], check=True)
        x, sr = sf.read(wav)
    env = np.abs(x).max(axis=1)
    picks = []
    for i in np.argsort(env)[::-1]:
        if all(abs(i - p) > sr // 4 for p in picks):
            picks.append(int(i))
        if len(picks) == len(clicks):
            break
    found = sorted(round(p / sr * fps, 1) for p in picks)
    worst = max(abs(a_ - b_) for a_, b_ in zip(found, sorted(clicks)))
    sound = json.load(open(os.path.join(ROOT, "quality_control", "sound_report.json")))
    rep["sound"] = {"bezel_moves_on_frames": sorted(clicks), "clicks_found_on_frames": found,
                    "worst_offset_frames": round(worst, 2), "mix_true_peak_dbtp": sound["true_peak_dbtp"],
                    "ceiling_dbtp": prod["mastering"]["true_peak_dbtp_max"]}
    if worst > SYNC_FRAMES_MAX:
        fails.append(f"a bezel click is {worst:.1f} frames off the picture")
    if sound["true_peak_dbtp"] > prod["mastering"]["true_peak_dbtp_max"] + 0.05:
        fails.append("mix is above the true-peak ceiling")

    # text: reading speed
    if hook:
        alt = tl["text_cards"]["alternative_hooks"][hook]
        tl["text_cards"]["cards"][0].update(ar=alt["ar"], en=alt["en"])
    cards = []
    for c in tl["text_cards"]["cards"]:
        n = len(" ".join(c["ar"]))
        full = sum(1 for f in range(c["frames"][0], c["frames"][1] + 1) if text_cards.card_alpha(tl, c, f) >= 0.99) / fps
        cps = n / full
        cards.append({"id": c["id"], "frames": c["frames"], "arabic_characters": n, "full_strength_s": round(full, 2),
                      "characters_per_s": round(cps, 1)})
        if cps > CHARS_PER_S_MAX:
            fails.append(f"card '{c['id']}' asks for {cps:.1f} characters a second")
    rep["text_cards"] = cards

    rep["not_checked"] = ("Whether the picture and the sound are good. The program that wrote this report cannot see "
                          "or hear; the picture was inspected on extracted stills, the sound was not listened to.")
    rep["failures"] = fails
    rep["passed"] = not fails
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quality", default="animatic")
    ap.add_argument("--hook", default=None)
    a = ap.parse_args()
    rep = run(a.quality, a.hook)
    tag = f"_hook_{a.hook}" if a.hook else ""
    path = os.path.join(ROOT, "quality_control", f"qc_report_{a.quality}{tag}.json")
    json.dump(rep, open(path, "w"), indent=2, ensure_ascii=False)
    for m in rep.get("motion_per_shot", []):
        print(f"[qc] shot {m['shot']} {m['name']:<14s} mean change {m['mean_change']:5.2f}" + ("   <- reads as a still" if m["reads_as_still"] else ""))
    for c in rep["text_cards"]:
        print(f"[qc] card {c['id']:<10s} {c['characters_per_s']:5.1f} characters/s")
    print(f"[qc] clicks on frames {rep['sound']['clicks_found_on_frames']} (bezel moves on {rep['sound']['bezel_moves_on_frames']})")
    print("[qc]", "PASSED" if rep["passed"] else "FAILED: " + "; ".join(rep["failures"]), "->", os.path.relpath(path, ROOT))
    sys.exit(0 if rep["passed"] else 1)


if __name__ == "__main__":
    main()
