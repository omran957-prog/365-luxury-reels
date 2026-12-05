# THE SOUND OF TIME — EPISODE 001

A 15-second, 1080 × 1920, 60 fps product film of the Rolex Submariner Date
ref. 126610LN, presented by 365 Luxury. **Every pixel is a digital rendering
built from code** (Blender's Python API, Cycles). No footage, no stock, no
generated video, no animated photographs. The sound is mechanical only: no
voice, music or ambience.

365 Luxury is an independent retailer. This project is not affiliated with,
sponsored by or endorsed by Rolex SA. See `PUBLICATION_NOTES.md`.

## Status

The final master is `output/365_The_Sound_of_Time_001_Submariner_Final.mp4`:
900 rendered frames, none held or missing, 28 of 29 automated checks passed
(`quality_control/video_qc_final.md`). The one miss is integrated loudness,
which the concept itself rules out (see `LIMITATIONS.md`, "Sound").

Read `LIMITATIONS.md` before using the film. The three things that matter most:

1. **The closing logo is a white version made from the green PNG.** The brief
   names `365_Luxury_Logo_White.svg`; the file that arrived is the green logo
   on a transparent canvas. Dark green on black is about 2 : 1 contrast, so the
   film uses the supplied artwork with its colour set to white and its alpha
   channel untouched (`assets/brand/README.md`). Drop the official white file
   in `assets/brand/` and run `python3 src/composite.py --quality final` to
   replace it (no re-render needed).
2. **The sound is procedural stand-in audio**, synthesised by
   `src/sound_design.py`. It is not Higgsfield output and not a recording of a
   Rolex. No Higgsfield credits were spent (`quality_control/higgsfield_credit_consumption.md`).
3. **Nobody has watched or listened to it.** QC is ffprobe, pixel statistics,
   onset detection and still frames.

## Timeline

One master timeline, `config/timeline.json`, drives both picture and sound
through `src/mechanisms.py`. 900 frames, zero-based; 800 audio samples per frame.

| Shot | Frames | Content | Sound events (frame) |
|---|---|---|---|
| 1 THE WINDING | 0–149 | Crown macro, 120 mm, crown unscrewed, two winding strokes | 12, 72 |
| 2 THE PRECISION | 150–329 | Bezel macro, 100 mm, four detents anticlockwise | 180, 210, 240, 282 |
| 3 THE CLOSURE | 330–509 | Oysterlock: bracelet take-up, folding clasp, safety catch | 354, 414, 480 |
| 4 THE HEARTBEAT | 510–689 | Dial macro, rack focus marker → seconds hand | tick every 7.5 frames |
| 5 THE REVEAL | 690–809 | Full watch, 8° orbit, title at 720 (fades out 798–809) | ticks, −7 dB |
| 6 THE SIGNATURE | 810–899 | Same take: push-in, front light fades to rim light, logo fades in from 810, opaque from 841 | ticks, −9 dB, last at 885 |

The seconds hand advances 0.75° eight times a second, keyed at n × 7.5 frames
(sub-frame keys, constant interpolation); each escapement tick sits on sample
n × 6000. The watch reads 10:10:27 at frame 0 and runs continuously, so the
seconds hand, hour and minute hands agree in every shot.

## Layout

```
config/            timeline.json (master timeline), production.json (render, title, logo, mastering)
references/        sources.json: official Rolex image URLs, sizes, hashes. The images themselves are git-ignored
assets/audio/      temporary/ (procedural stand-ins), higgsfield/ (empty), final/ (premaster, placement)
assets/brand/      supplied logo, the derived white version, and how to swap in the official white file
src/
  download_references.py   validates and downloads the official reference images
  watch_geometry.py        dimension table (measured / estimated), mesh builder, typography, coronet
  materials.py             PBR materials: brushed and polished Oystersteel, Cerachrom, platinum, white gold,
                           sapphire, lacquer dial, Chromalight, softbox emitters
  case.py bezel.py dial.py crown.py bracelet.py clasp.py     the model
  mechanisms.py            pure-Python kinematics and event timing shared by picture and sound
  lighting.py cameras.py animation.py render.py              scene, bake, resumable rendering
  sound_design.py master.py                                  procedural sound, mix, mastering, audio QC
  composite.py             frames + title + logo + mix → MP4 (FFmpeg)
  quality_control.py       contact sheets, ffprobe, cut / sync / loudness checks
output/            Final and Preview MP4, mix WAV, .blend
quality_control/   reports, contact sheets, detail crops
```

## Rebuild

```
pip install -r requirements.txt          # plus ffmpeg, fonts-inter, fonts-urw-base35
python3 src/download_references.py       # official reference images (needs access to media.rolex.com)
python3 src/sound_design.py && python3 src/master.py
python3 src/render.py frames --quality animatic      # 540 × 960, every 2nd frame, ~25 min on 4 CPU cores
python3 src/composite.py --quality animatic
python3 src/render.py frames --quality final         # 1080 × 1920, 900 frames, resumable, ~7 h on 4 CPU cores
python3 src/composite.py --quality final
python3 src/quality_control.py video output/365_The_Sound_of_Time_001_Submariner_Final.mp4 --tag final
python3 src/render.py blend                          # writes the .blend
```

`render.py frames` skips frames that already exist, so it can be stopped and
restarted, or time-boxed with `--budget-min`.

## How the model was made

The official front and dial images were scaled from the published 41 mm case
size (47.0 px/mm on the 3969 px image) and measured; `watch_geometry.DIM`
records every dimension and whether it was measured or estimated. The model is
true scale (millimetres in code, metres in Blender), so the 100–120 mm lenses
and f-numbers give real macro depth of field.

- Bezel: 60 scallops (counted by Fourier analysis of the official silhouette),
  engraved Cerachrom insert with recessed platinum-coloured graduations.
- Dial: applied markers with white-gold surrounds, Mercedes hands, printed
  text set in open-licence fonts chosen to approximate the originals.
- Cyclops: a real refracting lens (thin-lens estimate 2.5×). Like the real
  one it only shows the date near the viewing axis, which is why the reveal
  orbit runs from 1.5° to 9.5°, 2° below the dial axis, rather than a steeper
  three-quarter angle.
- Bracelet: rigid links at an exact 3.2 mm pin pitch; the closed loop is
  solved so a whole number of links closes on the clasp.
- Clasp: a working planar linkage (cover, fork blade, centre blade, end piece,
  hinged safety flap). Its internal proportions are estimated.

No serial numbers and no engravings beyond those visible in the official
images were added.
