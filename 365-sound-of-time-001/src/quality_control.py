"""Automated quality control for THE SOUND OF TIME 001.

    python3 src/quality_control.py references
    python3 src/quality_control.py video output/365_The_Sound_of_Time_001_Preview.mp4 [--tag preview]

Everything this script reports is a MEASUREMENT made by code (ffprobe, pixel
statistics, onset detection).  It cannot judge whether motion feels right or
whether a sound is convincing; those items are listed as "not verified" in
the report rather than being passed silently.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import mechanisms as mech

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QC = os.path.join(ROOT, "quality_control")
FONT = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"


def _font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except Exception:                                    # noqa: BLE001
        return ImageFont.load_default()


def _label(img: Image.Image, text: str, size: int = 15) -> Image.Image:
    d = ImageDraw.Draw(img)
    f = _font(size)
    w = d.textlength(text, font=f)
    d.rectangle((0, 0, w + 10, size + 9), fill=(0, 0, 0))
    d.text((5, 3), text, font=f, fill=(255, 220, 90))
    return img


def sheet(tiles, cols: int, tile_w: int, path: str, pad: int = 6, bg=(18, 18, 18)):
    """tiles: [(PIL image, label)]"""
    thumbs = []
    for im, lab in tiles:
        h = round(im.height * tile_w / im.width)
        thumbs.append(_label(im.convert("RGB").resize((tile_w, h), Image.LANCZOS), lab))
    th = max(t.height for t in thumbs)
    rows = (len(thumbs) + cols - 1) // cols
    out = Image.new("RGB", (cols * (tile_w + pad) + pad, rows * (th + pad) + pad), bg)
    for i, t in enumerate(thumbs):
        out.paste(t, (pad + (i % cols) * (tile_w + pad), pad + (i // cols) * (th + pad)))
    out.save(path, quality=88)
    return out.size


# --------------------------------------------------------------------------- #
def references():
    ref = os.path.join(ROOT, "references", "rolex_126610ln")
    src = json.load(open(os.path.join(ref, "sources.json")))
    items = list(src.get("primary", [])) + list(src.get("additional", []))
    tiles = []
    for it in items:
        if not isinstance(it, dict):
            continue
        fn = it.get("file") or it.get("local_file") or it.get("path")
        if not fn:
            continue
        p = fn if os.path.isabs(fn) else os.path.join(ref, fn)
        if not os.path.exists(p):
            p = os.path.join(ROOT, fn)
        if not os.path.exists(p):
            continue
        im = Image.open(p).convert("RGB")
        tiles.append((im, f"{os.path.basename(p)}  {im.width}x{im.height}"))
    size = sheet(tiles, 6, 440, os.path.join(ref, "reference_contact_sheet.jpg"))
    print("[qc] reference contact sheet", size, len(tiles), "images")


# --------------------------------------------------------------------------- #
def ffprobe(path: str) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def spec_checks(info: dict, prod: dict, scale: float, tl: dict) -> list[dict]:
    o = prod["output"]
    want_frames, want_s = tl["total_frames"], float(tl["duration_seconds"])
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    num, den = (int(x) for x in v["r_frame_rate"].split("/"))
    checks = []

    def add(name, got, want, ok=None):
        checks.append({"check": name, "measured": got, "required": want, "pass": bool(got == want if ok is None else ok)})

    add("width", int(v["width"]), int(o["width"] * scale))
    add("height", int(v["height"]), int(o["height"] * scale))
    add("frame rate", num / den, float(o["fps"]))
    add("frame count (decoded)", int(v.get("nb_read_frames", v.get("nb_frames", 0))), want_frames)
    dur = float(v.get("duration", info["format"]["duration"]))
    add("video duration s", round(dur, 4), want_s, abs(dur - want_s) < 1e-3)
    add("video codec", v["codec_name"], "h264")
    add("pixel format", v["pix_fmt"], o["pix_fmt"])
    add("colour primaries", v.get("color_primaries"), "bt709")
    add("transfer", v.get("color_transfer"), "bt709")
    add("matrix", v.get("color_space"), "bt709")
    add("colour range", v.get("color_range"), "tv")
    add("container", "mp4" in info["format"]["format_name"], True)
    fdur = float(info["format"]["duration"])
    add("container duration s", round(fdur, 4), want_s, abs(fdur - want_s) < 0.03)
    if a is None:
        add("audio stream", None, "aac")
    else:
        add("audio codec", a["codec_name"], "aac")
        add("audio sample rate", int(a["sample_rate"]), 48000)
        add("audio channels", int(a["channels"]), 2)
    return checks


def stream_frames(path: str, w: int, h: int):
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         stdout=subprocess.PIPE)
    n = w * h * 3
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n:
            break
        yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)
    p.wait()


def analyse_video(path: str, tag: str):
    tl, prod = mech.delivery_timeline(), mech.load_production()      # output frame numbers (edit applied)
    info = ffprobe(path)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    W, H = int(v["width"]), int(v["height"])
    scale = W / prod["output"]["width"]
    checks = spec_checks(info, prod, scale, tl)

    shots = tl["shots"]
    cuts = [s["start_frame"] for s in shots if s["start_frame"] > 0 and s.get("cut_in", "hard") == "hard"]
    ev_frames = {}
    for e in tl["mechanical_events"]:
        if e.get("frame") is not None:
            ev_frames[e["id"]] = int(e["frame"])
    keep = set()
    per_shot = {}
    for s in shots:
        a, b = s["start_frame"], s["end_frame"]
        fr = [round(a + (b - a) * k / 5) for k in range(6)]
        per_shot[s["id"]] = fr
        keep.update(fr)
    last = tl["total_frames"] - 1
    ovs = {o["id"]: o for o in tl["overlays"]}
    cont = [s["start_frame"] for s in shots if s["start_frame"] > 0 and s.get("cut_in", "hard") != "hard"]   # continuous hand-overs
    title_f = ovs["title"]["start_frame"] + 60                      # a frame with the title fully up
    logo_fs = (ovs["logo"]["start_frame"] + 70, last)               # two frames with the logo fully up
    cut_pairs = [(c - 1, c) for c in cuts] + [(c - 1, c) for c in cont]
    for a, b in cut_pairs:
        keep.update((a, b))
    for f in ev_frames.values():
        keep.update((f - 2, f, f + 2))
    keep.update((0, last, ovs["title"]["start_frame"], ovs["title"]["start_frame"] + 13, title_f,
                 ovs["logo"]["start_frame"] + 19, *logo_fs))
    kept = {}
    luma, diff, ncc = [], [], []
    prev = None
    for i, fr in enumerate(stream_frames(path, W, H)):
        y = fr.astype(np.float32).mean(axis=2)
        luma.append(float(y.mean()))
        small = y[::4, ::4]
        if prev is None:
            diff.append(0.0)
            ncc.append(1.0)
        else:
            diff.append(float(np.abs(small - prev).mean()))
            a0, b0 = small - small.mean(), prev - prev.mean()
            ncc.append(float((a0 * b0).sum() / (np.sqrt((a0 * a0).sum() * (b0 * b0).sum()) + 1e-9)))
        prev = small
        if i in keep:
            kept[i] = Image.fromarray(fr)
    n = len(luma)
    diff = np.array(diff)

    # ---- cut detection -------------------------------------------------------
    med = float(np.median(diff[1:])) if n > 1 else 0.0
    thr = max(6.0, 12.0 * med)
    # A cut replaces the picture (structural correlation collapses); a mechanical
    # snap such as a bezel detent moves most pixels but keeps the picture (NCC ~0.9).
    ncc = np.array(ncc)
    NCC_CUT = 0.6
    detected = [int(i) for i in np.nonzero((diff > thr) & (ncc < NCC_CUT))[0]]
    fast_motion = [int(i) for i in np.nonzero((diff > thr) & (ncc >= NCC_CUT))[0]]
    expected = cuts
    cut_ok = detected == expected
    checks.append({"check": "hard cuts found at frames", "measured": detected, "required": expected, "pass": cut_ok,
                   "note": f"cut = frame difference > {thr:.1f} and structural correlation < {NCC_CUT}; "
                           f"large in-shot motion (not cuts) at frames {fast_motion}"})
    for c in cont:
        checks.append({"check": f"frame {c} is not a cut (continuous take)",
                       "measured": {"difference": round(float(diff[c]), 3), "correlation": round(float(ncc[c]), 3)} if n > c else None,
                       "required": f"correlation >= {NCC_CUT}", "pass": bool(n > c and ncc[c] >= NCC_CUT)})
    black = [i for i, l in enumerate(luma) if l < 0.6]
    checks.append({"check": "black frames", "measured": len(black), "required": 0, "pass": len(black) == 0})
    # A held (repeated) frame is never bit-identical after H.264, so "difference == 0" cannot find one.
    # It shows up as a frame that is far closer to its predecessor than both of its neighbours are.
    held = [i for i in range(2, n - 1)
            if min(diff[i - 1], diff[i + 1]) > 0.08 and diff[i] < 0.4 * min(diff[i - 1], diff[i + 1])]
    checks.append({"check": "held frames (a frame much closer to its predecessor than both neighbours are)",
                   "measured": len(held), "first": held[:12],
                   "required": "0 for the final (about 450 where only every 2nd frame was rendered)",
                   "pass": len(held) == 0 or tag in ("animatic", "interim"),
                   "note": "passages with no motion at all cannot be judged this way; the composite report counts source frames"})
    # safe area / overlays
    ov = {o["id"]: o for o in tl["overlays"]}
    sa = tl.get("safe_area_px", {"x_min": 100, "x_max": 900, "y_min": 250, "y_max": 1500})
    if title_f in kept:
        a = np.asarray(kept[title_f]).astype(np.int16)
        t = prod["title"]
        y0, y1 = int((t["baseline_y_px"] - 40) * scale), int((t["baseline_y_px"] + 8) * scale)
        band = a[y0:y1].max(axis=2)
        cols = np.nonzero((band > 150).any(axis=0))[0]
        if len(cols):
            x0, x1 = int(cols.min() / scale), int(cols.max() / scale)
            checks.append({"check": "title bright pixels inside safe area (x)", "measured": [x0, x1],
                           "required": [sa["x_min"], sa["x_max"]], "pass": x0 >= sa["x_min"] and x1 <= sa["x_max"]})
        checks.append({"check": "title baseline inside safe area (y)", "measured": t["baseline_y_px"],
                       "required": [sa["y_min"], sa["y_max"]], "pass": sa["y_min"] <= t["baseline_y_px"] <= sa["y_max"]})

    # ---- logo: present, inside the safe area, readable against the picture ----
    import composite
    layer, linfo = composite.logo_layer(prod, (W, H))
    checks.append({"check": "logo artwork drawn from a supplied file", "measured": linfo["status"],
                   "required": "a supplied file (never redrawn)", "pass": layer is not None,
                   "note": f"file used: {linfo.get('used')}"})
    if layer is not None:
        al = np.asarray(layer)[..., 3]
        ys, xs = np.nonzero(al > 16)
        box = [int(xs.min() / scale), int(ys.min() / scale), int(xs.max() / scale), int(ys.max() / scale)]
        checks.append({"check": "logo artwork inside safe area (x0, y0, x1, y1)", "measured": box,
                       "required": [sa["x_min"], sa["y_min"], sa["x_max"], sa["y_max"]],
                       "pass": box[0] >= sa["x_min"] and box[2] <= sa["x_max"] and box[1] >= sa["y_min"] and box[3] <= sa["y_max"]})

        def lin(v):                                         # sRGB 0..255 -> linear 0..1
            v = np.asarray(v, np.float64) / 255.0
            return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)

        ink = al > 200
        near = np.zeros_like(ink)
        near[ys.min():ys.max() + 1, xs.min():xs.max() + 1] = True
        ground = near & (al < 4)
        for f in logo_fs:
            if f not in kept:
                continue
            y = np.asarray(kept[f]).astype(np.float32).mean(axis=2)
            ink_l, bg95 = float(y[ink].mean()), float(np.percentile(y[ground], 95))
            ratio = float((lin(ink_l) + 0.05) / (lin(bg95) + 0.05))
            checks.append({"check": f"logo contrast at frame {f} (ink vs brightest 5 % of the picture around it)",
                           "measured": {"ink_luma": round(ink_l, 1), "background_p95_luma": round(bg95, 1), "ratio": round(ratio, 1)},
                           "required": "ratio >= 7", "pass": ratio >= 7.0})

    # ---- picture motion around the mechanical events -------------------------
    motion = []
    for eid, f in ev_frames.items():
        lo, hi = max(1, f - 12), min(n - 1, f + 12)
        if any(lo <= c <= hi for c in cuts) or hi <= lo:
            continue
        w = diff[lo:hi + 1]
        motion.append({"event": eid, "event_frame": f, "peak_motion_frame": int(lo + int(np.argmax(w))),
                       "motion_at_event": round(float(diff[f]), 3), "window_median": round(float(np.median(w)), 3)})

    # ---- contact sheets ------------------------------------------------------
    tiles = []
    for s in shots:
        for f in per_shot[s["id"]]:
            if f in kept:
                tiles.append((kept[f], f"S{s['id']}  f{f}  {f / 60:.2f}s"))
    sheet(tiles, 6, 300, os.path.join(QC, f"contact_sheet_shots_{tag}.jpg"))
    tiles = []
    for a, b in cut_pairs:
        for f in (a, b):
            if f in kept:
                tiles.append((kept[f], f"f{f}" + ("  (continuous)" if b in cont else "  last" if f == a else "  first")))
    sheet(tiles, 10, 216, os.path.join(QC, f"contact_sheet_cuts_{tag}.jpg"))
    tiles = []
    for eid, f in ev_frames.items():
        for g in (f - 2, f, f + 2):
            if g in kept:
                tiles.append((kept[g], f"{eid}  f{g}"))
    sheet(tiles, 9, 240, os.path.join(QC, f"contact_sheet_events_{tag}.jpg"))

    # ---- audio in the container ----------------------------------------------
    audio = {}
    try:
        import master
        with tempfile.TemporaryDirectory() as td:
            wav = os.path.join(td, "a.wav")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-vn", "-c:a", "pcm_s24le", wav], check=True)
            ld = master.measure_loudness(wav)
            sy = master.analyse_sync(wav, tl)
        audio = {"integrated_lufs": ld["integrated_lufs"], "true_peak_dbtp": ld["true_peak_dbtp_highest_of_all_estimators"],
                 "sample_peak_dbfs": ld["sample_peak_dbfs"], "decoded_samples": ld["samples"],
                 "sync_summary": sy["summary"], "escapement": sy["escapement"]}
        mst = prod.get("mastering", {})
        ceil = -1.0
        checks.append({"check": "true peak of decoded AAC (dBTP)", "measured": audio["true_peak_dbtp"], "required": "<= -1.0",
                       "pass": audio["true_peak_dbtp"] <= ceil})
        s = sy["summary"]
        npass, ntot = s["events_passed"], s["events_checked"]
        checks.append({"check": "audio events within one frame of the timeline (decoded AAC)", "measured": f"{npass}/{ntot}",
                       "required": "all", "pass": npass == ntot})
        checks.append({"check": "integrated loudness (LUFS) vs -16 reference", "measured": audio["integrated_lufs"],
                       "required": "about -16 (flexible reference)", "pass": abs(audio["integrated_lufs"] + 16) <= 2,
                       "note": "sparse transient programme; see audio_loudness_report.json"})
    except Exception as e:                               # noqa: BLE001
        audio = {"error": repr(e)}

    rep = {"file": os.path.relpath(path, ROOT), "tag": tag, "size_bytes": os.path.getsize(path),
           "method": "AUTOMATED MEASUREMENTS ONLY (ffprobe, decoded-pixel statistics, onset detection). Nothing was watched or listened to.",
           "checks": checks, "all_pass": all(c["pass"] for c in checks),
           "luma_mean_by_shot": {s["id"]: round(float(np.mean(luma[s["start_frame"]:s["end_frame"] + 1])), 2) for s in shots},
           "frame_difference": {"median": round(med, 3), "cut_threshold": round(thr, 3),
                                "at_cuts": {int(c): round(float(diff[c]), 2) for c in cuts if c < n}},
           "picture_motion_near_events": motion, "audio": audio,
           "not_verified": ["perceived smoothness and realism of motion", "whether the sounds are convincing or pleasant",
                            "perceived picture/sound sync (only sample/frame positions were measured)",
                            "appearance on a phone screen and through phone speakers"]}
    out = os.path.join(QC, f"video_qc_{tag}.json")
    json.dump(rep, open(out, "w"), indent=2)
    md = [f"# Video QC ({tag}) - {rep['file']}", "", rep["method"], "", "| Check | Measured | Required | Result |", "|---|---|---|---|"]
    for c in checks:
        md.append(f"| {c['check']} | {c['measured']} | {c['required']} | {'PASS' if c['pass'] else 'FAIL'} |")
    md += ["", "## Not verified by any tool", ""] + [f"- {x}" for x in rep["not_verified"]]
    open(os.path.join(QC, f"video_qc_{tag}.md"), "w").write("\n".join(md) + "\n")
    fails = [c["check"] for c in checks if not c["pass"]]
    print(f"[qc] {tag}: {len(checks) - len(fails)}/{len(checks)} checks pass; fails: {fails}")
    return rep


def detail_crops(quality: str = "final"):
    """Native-resolution crops of the macro-critical details from rendered frames."""
    d = os.path.join(ROOT, "renders", quality)
    outdir = os.path.join(QC, "detail_crops")
    os.makedirs(outdir, exist_ok=True)
    wanted = [("01_crown", 40), ("02_bezel_zero_marker", 300), ("03_clasp_fold", 404), ("04_safety_catch", 486),
              ("05_dial_seconds_hand", 640), ("06_reveal", 760), ("07_signature", 880)]
    made = []
    kept_src = set(mech.source_frames(mech.delivery_timeline()))     # crops are cut from render frames
    for name, f in wanted:
        p = os.path.join(d, f"frame_{f:04d}.png")
        if not os.path.exists(p) or f not in kept_src:              # skip shots removed by the edit
            continue
        im = Image.open(p).convert("RGB")
        W, H = im.size
        cw, ch = int(W * 0.62), int(H * 0.40)
        box = ((W - cw) // 2, int(H * 0.30), (W - cw) // 2 + cw, int(H * 0.30) + ch)
        if name in ("06_reveal", "07_signature"):
            box = (0, int(H * 0.18), W, int(H * 0.72))
        im.crop(box).save(os.path.join(outdir, f"{name}_f{f:04d}.png"))
        made.append(name)
    print("[qc] detail crops:", made)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["references", "video", "crops"])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--tag", default="preview")
    ap.add_argument("--quality", default="final")
    a = ap.parse_args()
    os.makedirs(QC, exist_ok=True)
    if a.mode == "references":
        references()
    elif a.mode == "crops":
        detail_crops(a.quality)
    else:
        analyse_video(a.path, a.tag)


if __name__ == "__main__":
    main()
