"""Builds the complete film scene from code and renders it.

    python3 src/render.py still  --frames 20,200 --quality animatic
    python3 src/render.py frames --quality final [--shots 1,2] [--start 0 --end 899] [--budget-min 110]
    python3 src/render.py blend                      # write output/<blend_name>

Frames go to renders/<quality>/frame_####.png.  Rendering is resumable:
existing frames are skipped, so the job can be stopped and restarted (or
split into time-boxed chunks with --budget-min).
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

import animation as A
import bezel
import bracelet as B
import cameras
import case
import crown
import dial
import lighting
import materials as M
import mechanisms as mech
from watch_geometry import DIM, MM

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _coll(scene, name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


def build_scene(quality: str = "final", verbose: bool = True):
    t0 = time.time()
    tl, prod = mech.load_timeline(), mech.load_production()
    q = prod["quality"][quality]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    M.reset()
    scene = bpy.context.scene
    scene.name = "THE_SOUND_OF_TIME_001"
    out = prod["output"]
    scene.render.fps = out["fps"]
    scene.frame_start, scene.frame_end = 0, out["total_frames"] - 1
    scene.render.resolution_x, scene.render.resolution_y = out["width"], out["height"]
    scene.render.resolution_percentage = int(round(100 * q["resolution_scale"]))

    detail = q.get("mesh_detail", 1.0)
    cw, ct, cl, cc = (_coll(scene, n) for n in ("watch", "table_set", "lights", "cameras"))

    # ---- the watch (shots 1, 2, 4, 5, 6) -------------------------------------
    watch = bpy.data.objects.new("watch", None)
    cw.objects.link(watch)
    case.build_case(parent=watch, collection=cw, detail=detail)
    case.build_caseback(parent=watch, collection=cw, detail=detail)
    bz = bezel.build_bezel(parent=watch, collection=cw, detail=detail)
    dial.build_dial(prod["fonts"], tl["watch_state"]["date"], parent=watch, collection=cw, detail=detail)
    hour, minute, second = dial.build_hands(parent=watch, collection=cw)
    dial.build_crystal(parent=watch, collection=cw)
    cr = crown.build_crown(parent=watch, collection=cw, detail=detail)
    crown.build_crown_tube(parent=watch, collection=cw)
    loop = B.build_loop(watch, cw)

    # ---- shot-3 set ----------------------------------------------------------
    tab = B.build_table(ct, tl, location=[c * MM for c in cameras.TABLE_ORIGIN])

    # ---- animation -----------------------------------------------------------
    A.bake_hands(tl, hour, minute, second)
    A.bake_bezel(tl, bz)
    A.bake_crown(tl, cr, crown.crown_base_x())
    A.bake_table(tl, tab)
    A.bake_brushing()
    watch_ranges = [(0, 329), (510, 899)]
    for o in cw.objects:
        if o.type == "MESH":
            A.key_visibility(o, watch_ranges)
    for o in ct.objects:
        if o.type == "MESH":
            A.key_visibility(o, [(330, 509)])
    lighting.world(scene)
    lights = lighting.build(scene, cl, A.key, A.key_visibility)
    cams = cameras.build(scene, cc, tl, A.key)

    # ---- render settings -----------------------------------------------------
    r = prod["render"]
    scene.render.engine = "CYCLES"
    c = scene.cycles
    c.device = "CPU"
    c.samples = q["samples"]
    c.use_adaptive_sampling = True
    c.adaptive_threshold = q["adaptive_threshold"]
    c.adaptive_min_samples = max(4, q["samples"] // 4)
    c.use_denoising = q["denoise"]
    if q["denoise"]:
        c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = q["max_bounces"]
    c.glossy_bounces = q["glossy_bounces"]
    c.transmission_bounces = q["transmission_bounces"]
    c.diffuse_bounces = q["diffuse_bounces"]
    c.transparent_max_bounces = 8
    c.caustics_reflective = False
    c.caustics_refractive = True        # light reaching the dial through the sapphire is a refractive caustic path
    c.sample_clamp_indirect = r["clamp_indirect"]
    c.seed = prod["seed"]
    c.use_animated_seed = False          # a fixed pattern keeps the denoised result stable from frame to frame
    c.filter_width = r["film_filter_width"]
    scene.render.use_motion_blur = bool(q["motion_blur"])
    scene.render.motion_blur_shutter = r["shutter"]
    scene.render.motion_blur_position = "START"
    scene.render.use_persistent_data = False
    scene.render.threads_mode = "AUTO"
    scene.view_settings.view_transform = r["view_transform"]
    try:
        scene.view_settings.look = r["look"]
    except Exception:
        pass
    scene.view_settings.exposure = r["exposure"]
    scene.display_settings.display_device = "sRGB"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 30
    scene.render.film_transparent = False
    scene.frame_set(0)
    if verbose:
        polys = sum(len(o.data.polygons) for o in scene.objects if o.type == "MESH")
        print(f"[build] {len(scene.objects)} objects, {polys} polygons, ellipse b = {loop['ellipse_b']:.2f} mm, "
              f"{time.time() - t0:.1f} s", flush=True)
    return scene, dict(tl=tl, prod=prod, q=q, cams=cams, lights=lights, loop=loop, table=tab)


def frame_path(quality: str, frame: int) -> str:
    return os.path.join(ROOT, "renders", quality, f"frame_{frame:04d}.png")


def render_frames(scene, quality: str, frames, budget_min: float | None = None, overwrite: bool = False):
    t_start = time.time()
    done = 0
    times = []
    for f in frames:
        path = frame_path(quality, f)
        if os.path.exists(path) and not overwrite:
            continue
        if budget_min is not None and (time.time() - t_start) / 60.0 > budget_min:
            print(f"[render] time budget reached before frame {f}", flush=True)
            return False
        os.makedirs(os.path.dirname(path), exist_ok=True)
        t = time.time()
        scene.frame_set(f)
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        times.append(time.time() - t)
        done += 1
        if done % 10 == 0 or done == 1:
            print(f"[render] frame {f} {times[-1]:.1f} s (mean {sum(times) / len(times):.1f} s, {done} done)", flush=True)
    print(f"[render] finished: {done} frames in {(time.time() - t_start) / 60:.1f} min", flush=True)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["still", "frames", "blend"])
    ap.add_argument("--quality", default="animatic")
    ap.add_argument("--frames", default="")
    ap.add_argument("--shots", default="")
    ap.add_argument("--start", type=int, default=None)
    ap.add_argument("--end", type=int, default=None)
    ap.add_argument("--step", type=int, default=None)
    ap.add_argument("--budget-min", type=float, default=None)
    ap.add_argument("--out", default="")
    ap.add_argument("--samples", type=int, default=None)
    ap.add_argument("--scale", type=float, default=None)
    a = ap.parse_args()
    scene, ctx = build_scene(a.quality)
    if a.samples:
        scene.cycles.samples = a.samples
    if a.scale:
        scene.render.resolution_percentage = int(round(100 * a.scale))
    tl = ctx["tl"]
    if a.mode == "blend":
        path = os.path.join(ROOT, "output", ctx["prod"]["output"]["blend_name"])
        os.makedirs(os.path.dirname(path), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
        print("[blend] saved", path, os.path.getsize(path) // 1024, "kB")
        return
    if a.mode == "still":
        outdir = a.out or os.path.join(ROOT, "previews", "stills")
        os.makedirs(outdir, exist_ok=True)
        for f in [int(x) for x in a.frames.split(",") if x]:
            t = time.time()
            scene.frame_set(f)
            scene.render.filepath = os.path.join(outdir, f"still_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
            print(f"[still] frame {f}: {time.time() - t:.1f} s", flush=True)
        return
    step = a.step or ctx["q"]["frame_step"]
    if a.shots:
        frames = []
        for sid in [int(s) for s in a.shots.split(",")]:
            sh = mech.shot_by_id(tl, sid)
            frames += list(range(sh["start_frame"], sh["end_frame"] + 1, step))
    else:
        frames = list(range(a.start or 0, (a.end if a.end is not None else 899) + 1, step))
    render_frames(scene, a.quality, frames, a.budget_min)


if __name__ == "__main__":
    main()
