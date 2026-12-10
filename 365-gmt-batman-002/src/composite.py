"""Assembles rendered frames, the on-screen text, the supplied logo and the
sound mix into an MP4.

    python3 src/composite.py --quality animatic     # motion preview from renders/animatic
    python3 src/composite.py --quality final        # the film, and a half-size preview

Frames are read from renders/<quality>, the scrim and text cards are laid on
in Python (src/text_cards.py) and the result is piped to FFmpeg as raw RGB.
Nothing but rendered frames, the text and the supplied logo reaches the
picture.  A missing frame is replaced by the nearest earlier one and counted
in the report: the animatic is rendered on every second frame, so there
each frame is expected to be held once.
"""
from __future__ import annotations

import argparse
import bisect
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mechanisms as mech  # noqa: E402
import text_cards  # noqa: E402

ROOT = str(mech.ROOT)


def encode(quality: str, out_path: str, size=None, crf=None, hook=None, log=print) -> dict:
    tl, prod = mech.load_timeline(), mech.load_production()
    if hook:                                             # an alternative first card: same picture, other words
        alt = tl["text_cards"]["alternative_hooks"][hook]
        tl["text_cards"]["cards"][0].update(ar=alt["ar"], en=alt["en"])
    o = prod["output"]
    total = tl["total_frames"]
    frames_dir = os.path.join(ROOT, "renders", quality)
    have = sorted(int(f[6:10]) for f in os.listdir(frames_dir) if f.startswith("frame_") and f.endswith(".png"))
    if not have:
        raise SystemExit(f"no frames in {frames_dir}")
    step = prod["quality"][quality]["frame_step"]
    W, H = size or Image.open(os.path.join(frames_dir, f"frame_{have[0]:04d}.png")).size
    cards = text_cards.Cards(prod, tl, (W, H))
    wav = os.path.join(ROOT, "output", o["wav_name"])
    c = o["colour"]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-framerate", str(o["fps"]), "-i", "-", "-i", wav,
           "-vf", "scale=in_range=full:out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=yuv420p",
           "-c:v", o["codec"], "-preset", o["preset"], "-crf", str(crf if crf is not None else o["crf"]),
           "-pix_fmt", o["pix_fmt"], "-r", str(o["fps"]), "-g", str(o["fps"]), "-bf", "2",
           "-colorspace", c["matrix"], "-color_primaries", c["primaries"], "-color_trc", c["transfer"], "-color_range", c["range"],
           "-c:a", o["audio_codec"], "-b:a", o["audio_bitrate"], "-ar", str(o["audio_sample_rate"]), "-ac", "2",
           "-t", f"{total / o['fps']:.6f}", "-movflags", "+faststart", out_path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    held, missing = 0, []
    cur, cur_idx = None, None
    for f in range(total):
        i = bisect.bisect_right(have, f) - 1
        src = have[max(i, 0)]
        if src != f:
            held += 1
            if f - src >= step or src > f:
                missing.append(f)
        if src != cur_idx:
            im = Image.open(os.path.join(frames_dir, f"frame_{src:04d}.png")).convert("RGB")
            if im.size != (W, H):
                im = im.resize((W, H), Image.LANCZOS)
            cur, cur_idx = np.asarray(im).astype(np.float32) / 255.0, src
        out = cards.apply(cur, f)
        p.stdin.write((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit("ffmpeg failed")
    rep = {"output": os.path.relpath(out_path, ROOT), "quality": quality, "size": [W, H], "frames_written": total,
           "rendered_frames_available": len(have), "frames_held_from_previous": held,
           "frames_missing_unexpectedly": missing[:50], "frames_missing_count": len(missing),
           "audio": os.path.relpath(wav, ROOT), "hook": hook or "as scripted",
           "cards": [{"id": cd["id"], "frames": cd["frames"], **cards.layout[cd["id"]]} for cd in tl["text_cards"]["cards"]]}
    log(f"[composite] {rep['output']}  {W}x{H}  held={held}  missing={len(missing)}")
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quality", default="animatic")
    ap.add_argument("--hook", default=None, help="key in timeline.json text_cards.alternative_hooks")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    o = mech.load_production()["output"]
    out_dir = os.path.join(ROOT, "output")
    os.makedirs(out_dir, exist_ok=True)
    tag = f"_hook_{a.hook}" if a.hook else ""
    reports = []
    if a.quality == "final":
        name = o["final_name"].replace(".mp4", tag + ".mp4")
        reports.append(encode("final", a.out or os.path.join(out_dir, name), hook=a.hook))
        if not a.hook:
            reports.append(encode("final", os.path.join(out_dir, o["preview_name"]),
                                  size=(o["width"] // 2, o["height"] // 2), crf=18))
    else:
        name = o["animatic_name"].replace(".mp4", tag + ".mp4")
        reports.append(encode(a.quality, a.out or os.path.join(out_dir, name), crf=20, hook=a.hook))
    q = os.path.join(ROOT, "quality_control")
    os.makedirs(q, exist_ok=True)
    path = os.path.join(q, f"composite_report_{a.quality}{tag}.json")
    json.dump(reports, open(path, "w"), indent=2, ensure_ascii=False)
    print("[composite] report ->", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    main()
