"""Checks the finished file against what the film is meant to be.

    python3 src/quality_control.py [path/to/film.mp4]

What it measures (it does not watch the film and cannot hear it):
    file       size, frame rate, frame count, duration against the timeline
    stillness  the quietest half second of each scene: mean change between frames
    first      whether the first frame already carries the picture and a word
    words      time each phrase stays on screen against its length
    edges      text kept clear of the parts of the screen Instagram covers
    sound      (when the file has sound) format and length, loudness and true peak by EBU R 128,
               and whether a caption word starts where the sound resumes after each pause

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
sys.path.insert(0, os.path.join(ROOT, "tools"))
DEFAULT = os.path.join(ROOT, "output", "365_Datejust_Set_005.mp4")

# Sound.  The reference reel measures -15.4 LUFS with a true peak of -1.4 dBFS; the mix aims at -15.5.
LUFS_RANGE = (-16.5, -14.5)
TRUE_PEAK_MAX = -1.5
SYNC_MAX_S = 0.05       # a caption word may start this far from the sound it belongs to (1.5 frames)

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
    audio = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name,sample_rate,channels,duration",
                            "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip()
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
    first = {"caption_ink_px": int((cap < 120).sum()), "drawing_dark_px": int((art < 170).sum())}   # white watches on light paper: anything clearly darker than the sheet
    first["ok"] = first["caption_ink_px"] > 40 and first["drawing_dark_px"] > 2000
    rep["checks"]["first_frame"] = first
    ok &= first["ok"]

    letters = re.compile(r"[ء-يA-Za-z0-9]")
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

    sound = None
    if p["audio"]:
        import mix
        import voice
        codec, rate, channels, adur = p["audio"].split(",")[:4]
        fmt_ok = codec == "aac" and int(rate) == 48000 and abs(float(adur) - p["duration"]) <= 0.05
        lv = mix.loudness(path)
        loud_ok = LUFS_RANGE[0] <= lv["lufs"] <= LUFS_RANGE[1] and lv["true_peak_dbfs"] <= TRUE_PEAK_MAX
        # where the sound starts, and where it resumes after each pause, in the delivered file
        # with sound effects in the file the pause detector hears them too, so the captions are timed against
        # the voice as it went into the mix (same gain, same limiter), which build/mix_voice_only.wav holds
        vo = os.path.join(ROOT, "build", "mix_voice_only.wav")
        x = voice.decode(vo if os.path.exists(vo) else path)
        chunks = voice.speech_chunks(x)
        words = [w for sc in tl["scenes"] for ph in sc["phrases"] for line in ph["lines"] for w in line]
        starts = np.array([w["t"] for w in words])
        places = []
        for i, (s0, e0) in enumerate(chunks):
            k = int(np.argmin(np.abs(starts - s0)))
            d = round(float(starts[k] - s0), 3)
            between = i == 0 or abs(d) <= 0.12                           # otherwise the closure of a consonant inside a word
            places.append({"sound_starts_s": round(float(s0), 3), "pause_before_s": round(float(s0 - chunks[i - 1][1]), 2) if i else None,
                           "where": "word start" if between else "inside a word", "word": words[k]["text"] if between else None,
                           "caption_minus_sound_s": d if between else None})
        judged = [c for c in places if c["where"] == "word start"]
        worst = max(abs(c["caption_minus_sound_s"]) for c in judged)
        tail = x[int((chunks[-1][1] + 0.3) * voice.SR):]
        tail_db = float(20 * np.log10(np.sqrt((tail ** 2).mean()) + 1e-9)) if len(tail) else -180.0
        sync_ok = worst <= SYNC_MAX_S and chunks[-1][1] <= tl["end0"]
        sound = {"format": {"codec": codec, "sample_rate": int(rate), "channels": int(channels), "duration": float(adur), "ok": bool(fmt_ok)},
                 "loudness": {**lv, "wanted_lufs": LUFS_RANGE, "true_peak_max": TRUE_PEAK_MAX, "ok": bool(loud_ok)},
                 "sync": {"word_starts_checked": len(judged), "of_words": len(words), "worst_s": float(worst), "allowed_s": SYNC_MAX_S,
                          "speech_ends_s": round(float(chunks[-1][1]), 2), "closing_card_from_s": tl["end0"], "level_after_speech_dbfs": round(tail_db, 1),
                          "places": places, "ok": bool(sync_ok),
                          "note": "the same detector set these word starts when the voice was aligned; this shows that nothing moved on the "
                                  "way into the delivered file, not that the alignment is right. The other words were placed from the "
                                  "voice service's own word boundaries and are not checked here."},
                 "voice": tl.get("voice"), "music": None, "sound_effects": None}
        rep["checks"]["sound"] = sound
        ok &= fmt_ok and loud_ok and sync_ok

    rep["passed"] = bool(ok)
    rep["not_checked"] = ["how it looks to a person",
                          "how it sounds to a person: pronunciation, dialect, tone, whether the limiter is audible" if sound else "sound (the file is silent)",
                          "the wording of the Arabic"]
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
    if sound:
        f, l, y = sound["format"], sound["loudness"], sound["sync"]
        print(f"sound     {f['codec']} {f['sample_rate']} Hz {f['channels']} ch  {f['duration']:.2f} s  {'ok' if f['ok'] else 'FAIL'}")
        print(f"loudness  {l['lufs']:.1f} LUFS  true peak {l['true_peak_dbfs']:.1f} dBFS  {'ok' if l['ok'] else 'FAIL'}")
        print(f"sync      {y['word_starts_checked']} word starts at pauses: caption within {y['worst_s']:.3f} s of the sound, at worst; "
              f"speech ends {y['speech_ends_s']:.2f} s, closing card from {y['closing_card_from_s']:.2f} s  {'ok' if y['ok'] else 'FAIL'}")
    print("PASSED" if ok else "FAILED", "->", os.path.relpath(out, ROOT))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
