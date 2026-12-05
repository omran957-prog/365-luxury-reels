"""Assembles rendered frames, the title, the supplied logo and the mastered
mix into the delivery MP4 with FFmpeg.

    python3 src/composite.py --quality animatic      # -> output/..._Preview.mp4 (animatic)
    python3 src/composite.py --quality final         # -> output/..._Final.mp4 and a 540x960 Preview

Frames are composited in Python (exact per-frame control of the two overlays)
and piped to FFmpeg as raw RGB.  Nothing but rendered frames, the title text
and the supplied logo file ever enters the picture.

Logo policy: the supplied white SVG is rasterised at 4x and scaled uniformly.
Failing that, the supplied white PNG.  Failing that, the supplied green PNG
recoloured to white with its alpha channel untouched (src/logo_prepare.py);
the report then says DERIVED.  If no supplied file exists at all, NOTHING is
drawn and the report says so.  The logo is never redrawn or re-typeset.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import mechanisms as mech

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def title_layer(prod: dict, size: tuple[int, int]) -> Image.Image:
    """Transparent full-frame layer with the title: small, tracked, off-white."""
    W, H = size
    k = W / prod["output"]["width"]
    t = prod["title"]
    ss = 4                                              # supersample for clean small type
    font = ImageFont.truetype(prod["fonts"]["title"], int(round(t["font_size_px"] * k * ss)))
    track = t["tracking_em"] * t["font_size_px"] * k * ss
    text = t["text"]
    adv = [font.getlength(ch) for ch in text]
    total = sum(adv) + track * (len(text) - 1)
    layer = Image.new("L", (W * ss, H * ss), 0)
    d = ImageDraw.Draw(layer)
    x = t["centre_x_px"] * k * ss - total / 2
    y = t["baseline_y_px"] * k * ss
    for ch, a in zip(text, adv):
        d.text((x, y), ch, font=font, fill=255, anchor="ls")
        x += a + track
    alpha = layer.resize((W, H), Image.LANCZOS)
    rgba = Image.new("RGBA", (W, H), tuple(t["colour"]) + (0,))
    rgba.putalpha(alpha)
    return rgba


def logo_layer(prod: dict, size: tuple[int, int]):
    """Supplied logo, unmodified, uniformly scaled into its box.  -> (layer | None, info)"""
    W, H = size
    k = W / prod["output"]["width"]
    lg = prod["logo"]
    svg, png = os.path.join(ROOT, lg["svg"]), os.path.join(ROOT, lg["png_fallback"])
    info = {"svg": lg["svg"], "png_fallback": lg["png_fallback"], "used": None, "status": "MISSING"}
    img = None
    if os.path.exists(svg):
        try:
            import cairosvg
            raw = cairosvg.svg2png(url=svg, scale=float(lg["rasterise_scale"]))
            img = Image.open(io.BytesIO(raw)).convert("RGBA")
            info.update(used=lg["svg"], status="supplied SVG rasterised", rasterised_px=list(img.size))
        except Exception as e:                           # noqa: BLE001
            info["svg_error"] = str(e)
    if img is None and os.path.exists(png):
        img = Image.open(png).convert("RGBA")
        info.update(used=lg["png_fallback"], status="supplied PNG", source_px=list(img.size))
    derived = os.path.join(ROOT, lg.get("derived_white_png", ""))
    if img is None and lg.get("derived_white_png") and os.path.exists(derived):
        # Official white files absent: the supplied green PNG with its colour set to
        # white and its alpha channel untouched (src/logo_prepare.py).
        img = Image.open(derived).convert("RGBA")
        info.update(used=lg["derived_white_png"], source_px=list(img.size),
                    status="DERIVED white: supplied green PNG, colour changed to white, alpha unchanged",
                    derived_from=lg.get("supplied_png"))
    if img is None:
        return None, info
    bw, bh = lg["max_width_px"] * k, lg["max_height_px"] * k
    s = min(bw / img.width, bh / img.height)             # uniform scale: no distortion
    new = (max(1, round(img.width * s)), max(1, round(img.height * s)))
    img = img.resize(new, Image.LANCZOS)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pos = (round(lg["centre_x_px"] * k - new[0] / 2), round(lg["centre_y_px"] * k - new[1] / 2))
    layer.paste(img, pos)
    info.update(placed_px=list(new), top_left_px=list(pos), uniform_scale=s)
    return layer, info


def overlay_alpha(ov: dict, frame: int) -> float:
    """Opacity of an overlay on one frame.  fade_in_power > 1 holds the fade-in back at its start."""
    if frame < ov["start_frame"] or frame > ov["end_frame"]:
        return 0.0
    a_in = a_out = 1.0
    if ov.get("fade_in_frames"):
        a_in = mech.smoothstep(min(1.0, (frame - ov["start_frame"] + 1) / ov["fade_in_frames"])) ** ov.get("fade_in_power", 1.0)
    if ov.get("fade_out_frames"):
        a_out = mech.smoothstep(min(1.0, (ov["end_frame"] - frame + 1) / ov["fade_out_frames"]))
    return max(0.0, min(1.0, a_in, a_out))


def blend(base: np.ndarray, layer: np.ndarray, alpha: float) -> np.ndarray:
    a = layer[..., 3:4].astype(np.float32) / 255.0 * alpha
    out = base.astype(np.float32) * (1 - a) + layer[..., :3].astype(np.float32) * a
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def encode(quality: str, out_path: str, size: tuple[int, int] | None = None, crf: int | None = None, log=print) -> dict:
    tl, prod = mech.delivery_timeline(), mech.load_production()      # output frames; the edit is applied here
    o = prod["output"]
    total = tl["total_frames"]
    src_of = mech.source_frames(tl)                                  # render frame behind every output frame
    frames_dir = os.path.join(ROOT, "renders", quality)
    have = sorted(int(f[6:10]) for f in os.listdir(frames_dir) if f.startswith("frame_") and f.endswith(".png"))
    if not have:
        raise SystemExit(f"no frames in {frames_dir}")
    first = Image.open(os.path.join(frames_dir, f"frame_{have[0]:04d}.png"))
    W, H = size or first.size
    title = np.asarray(title_layer(prod, (W, H)))
    logo_img, logo_info = logo_layer(prod, (W, H))
    logo = np.asarray(logo_img) if logo_img is not None else None
    ov = {x["id"]: x for x in tl["overlays"]}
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
    import bisect
    for f in range(total):
        want = src_of[f]
        i = bisect.bisect_right(have, want) - 1
        src = have[max(i, 0)]
        if src != want:
            held += 1
            if not (quality == "animatic" and want - src < 2):
                missing.append(f)
        if src != cur_idx:
            im = Image.open(os.path.join(frames_dir, f"frame_{src:04d}.png")).convert("RGB")
            if im.size != (W, H):
                im = im.resize((W, H), Image.LANCZOS)
            cur, cur_idx = np.asarray(im), src
        frame = cur
        a = overlay_alpha(ov["title"], f)
        if a > 0:
            frame = blend(frame, title, a)
        a = overlay_alpha(ov["logo"], f)
        if a > 0 and logo is not None:
            frame = blend(frame, logo, a)
        p.stdin.write(frame.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit("ffmpeg failed")
    rep = {"output": os.path.relpath(out_path, ROOT), "quality": quality, "size": [W, H], "frames_written": total,
           "edit": tl["edit_applied"],
           "shots": [{"id": s["id"], "output_frames": [s["start_frame"], s["end_frame"]],
                      "render_frames": [s["source_start_frame"], s["source_end_frame"]]} for s in tl["shots"]],
           "rendered_frames_available": len(have), "frames_held_from_previous": held,
           "frames_missing_unexpectedly": missing[:50], "logo": logo_info, "audio": os.path.relpath(wav, ROOT),
           "title": {"text": prod["title"]["text"], "frames": [ov["title"]["start_frame"], ov["title"]["end_frame"]]}}
    log(f"[composite] {rep['output']}  {W}x{H}  held={held}  logo={logo_info['status']}")
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quality", default="animatic")
    a = ap.parse_args()
    prod = mech.load_production()
    o = prod["output"]
    out_dir = os.path.join(ROOT, "output")
    os.makedirs(out_dir, exist_ok=True)
    reports = []
    if a.quality == "final":
        reports.append(encode("final", os.path.join(out_dir, o["final_name"])))
        reports.append(encode("final", os.path.join(out_dir, o["preview_name"]), size=(o["width"] // 2, o["height"] // 2), crf=18))
    else:
        reports.append(encode(a.quality, os.path.join(out_dir, o["preview_name"]), crf=18))
    path = os.path.join(ROOT, "quality_control", f"composite_report_{a.quality}.json")
    json.dump(reports, open(path, "w"), indent=2)
    print("[composite] report ->", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    main()
