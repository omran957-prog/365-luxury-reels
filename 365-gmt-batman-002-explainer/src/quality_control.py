"""Checks the finished file against what the film is meant to be.

    python3 src/quality_control.py [path/to/film.mp4]

What it measures (it does not watch the film and cannot hear it):
    file       size, frame rate, frame count, duration against the timeline
    stillness  the quietest half second of each scene: mean change between frames
    first      whether the first frame already carries the picture and a word
    words      time each phrase stays on screen against its length
    edges      text kept clear of the parts of the screen Instagram covers

Writes quality_control/qc_report.json and exits 1 if a check fails.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT = os.path.join(ROOT, "output", "365_The_Pilots_Watch_002_Explainer_silent.mp4")

# Mean change per frame (0-255, 270x480 grey) in a scene's quietest half second.  The limit is set from the
# reference reel measured the same way: its own quiet half seconds run from 0.014 to 0.054, and its closing
# card does not move at all (0.000).  A scene here may not be quieter than the top of that range.
STILL_MIN = 0.054
CHARS_PER_S_MAX = 21    # Arabic letters per second a phrase may ask of a reader
SAFE = {"top": 130, "bottom": 1560, "right": 1000}   # px; outside this Instagram draws its own interface


def probe(path: str) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                          "stream=width,height,r_frame_rate,nb_read_frames,pix_fmt:format=duration", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    st = j["streams"][0]
    num, den = st["r_frame_rate"].split("/")
    audio = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_name", "-of", "csv=p=0", path],
                           capture_output=True, text=True).stdout.strip()
    return {"width": st["width"], "height": st["height"], "fps": int(num) / int(den), "frames": int(st["nb_read_frames"]),
            "duration": float(j["format"]["duration"]), "pix_fmt": st["pix_fmt"], "audio": audio or None}


def grey_frames(path: str, w: int = 270, h: int = 480) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={w}:{h}", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w)


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    tl = json.load(open(os.path.join(ROOT, "build", "timeline.json"), encoding="utf-8"))
    fps = tl["fps"]
    rep: dict = {"file": os.path.relpath(path, ROOT), "timing": tl["timing"], "checks": {}}
    ok = True

    p = probe(path)
    want = round(tl["duration"] * fps)
    file_ok = (p["width"], p["height"]) == (1080, 1920) and abs(p["fps"] - fps) < 1e-6 and p["frames"] == want
    rep["checks"]["file"] = {**p, "frames_expected": want, "ok": file_ok}
    ok &= file_ok

    g = grey_frames(path).astype(np.int16)
    d = np.abs(np.diff(g, axis=0)).mean(axis=(1, 2))                     # change from frame i to i+1
    win = fps // 2
    scenes = []
    for sc in tl["scenes"] + [{"id": "end", "t0": tl["end0"], "t1": tl["duration"]}]:
        a, b = int(round(sc["t0"] * fps)), min(len(d), int(round(sc["t1"] * fps)) - 1)
        seg = d[a:b]
        roll = np.convolve(seg, np.ones(win) / win, mode="valid") if len(seg) >= win else seg
        k = int(roll.argmin())
        judged = sc["id"] != "end"                                        # the closing card is reported, not judged
        scenes.append({"scene": sc["id"], "mean_change": round(float(seg.mean()), 3), "quietest_half_second": round(float(roll.min()), 3),
                       "at_s": round((a + k) / fps, 2), "judged": judged, "ok": bool(roll.min() >= STILL_MIN) or not judged})
    still_ok = all(s["ok"] for s in scenes)
    rep["checks"]["stillness"] = {"threshold": STILL_MIN, "reference_reel": {"mean_change": 0.57, "quiet_half_seconds": [0.014, 0.054],
                                  "closing_card": 0.0}, "scenes": scenes, "ok": still_ok}
    ok &= still_ok

    f0 = g[0]
    cap = f0[80:140, 20:250]                                             # caption band at quarter size
    art = f0[230:380, 40:200]
    first = {"caption_ink_px": int((cap < 120).sum()), "drawing_dark_px": int((art < 90).sum())}
    first["ok"] = first["caption_ink_px"] > 40 and first["drawing_dark_px"] > 2000
    rep["checks"]["first_frame"] = first
    ok &= first["ok"]

    letters = re.compile(r"[ء-ي0-9]")
    rows = []
    for sc in tl["scenes"]:
        for ph in sc["phrases"]:
            text = " ".join(w["text"] for line in ph["lines"] for w in line)
            n = len(letters.findall(text))
            last = [w for line in ph["lines"] for w in line][-1]["t"]
            whole = ph["t1"] - 0.25 - last                                # how long the complete phrase is readable
            rate = n / (ph["t1"] - 0.25 - ph["t0"])
            rows.append({"phrase": text, "letters": n, "on_screen_s": round(ph["t1"] - ph["t0"], 2), "complete_for_s": round(whole, 2),
                         "letters_per_s": round(rate, 1), "ok": rate <= CHARS_PER_S_MAX})
    words_ok = all(r["ok"] for r in rows)
    rep["checks"]["words"] = {"max_letters_per_s": CHARS_PER_S_MAX, "phrases": rows, "ok": words_ok}
    ok &= words_ok

    # text boxes of the page, as laid out by the browser (written by render.js --layout)
    lay = os.path.join(ROOT, "build", "layout.json")
    if os.path.exists(lay):
        boxes = json.load(open(lay))
        bad = [b for b in boxes if b["y0"] < SAFE["top"] or b["y1"] > SAFE["bottom"] or b["x1"] > SAFE["right"] and b["y0"] > 1150]
        rep["checks"]["edges"] = {"safe": SAFE, "text_boxes": len(boxes), "outside": bad, "ok": not bad}
        ok &= not bad

    rep["passed"] = bool(ok)
    rep["not_checked"] = ["how it looks to a person", "sound (the file is silent)", "the wording of the Arabic"]
    os.makedirs(os.path.join(ROOT, "quality_control"), exist_ok=True)
    out = os.path.join(ROOT, "quality_control", "qc_report.json")
    json.dump(rep, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"file      {p['width']}x{p['height']}  {p['fps']:.0f} fps  {p['frames']} frames  {p['duration']:.2f} s  audio: {p['audio']}  {'ok' if file_ok else 'FAIL'}")
    for s in scenes:
        print(f"motion    {s['scene']:4s} mean {s['mean_change']:5.2f}   quietest 0.5 s {s['quietest_half_second']:5.2f} at {s['at_s']:5.2f} s  {('ok' if s['ok'] else 'FAIL') if s['judged'] else 'reported only'}")
    print(f"first     caption ink {first['caption_ink_px']} px, drawing {first['drawing_dark_px']} px  {'ok' if first['ok'] else 'FAIL'}")
    for r in rows:
        print(f"words     {r['letters_per_s']:5.1f} letters/s  whole phrase readable {r['complete_for_s']:4.2f} s  {'ok' if r['ok'] else 'FAIL'}   {r['phrase']}")
    if "edges" in rep["checks"]:
        e = rep["checks"]["edges"]
        print(f"edges     {e['text_boxes']} text boxes, {len(e['outside'])} outside the safe area  {'ok' if e['ok'] else 'FAIL'}")
        for b in e["outside"]:
            print("            ", b)
    print("PASSED" if ok else "FAILED", "->", os.path.relpath(out, ROOT))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
