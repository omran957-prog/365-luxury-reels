# 365 Luxury — Episode 002 — The Pilots' Watch

A 16-second vertical film (1080 × 1920, 60 fps, 960 frames, looping) about
the Rolex GMT-Master II ref. 126710BLNR, rendered entirely in code
(Blender Python, Cycles). The script, its sources and the reasoning for
each choice are in [SCRIPT.md](SCRIPT.md).

365 Luxury is an independent retailer and is not affiliated with Rolex.

## Status

| Step | State |
|------|-------|
| 1. Script (v4) | Written; waiting for the owner's confirmation |
| 2. Watch model, six shots, lighting, on-screen text | Built; preview stills in `previews/` |
| 3. Motion preview (low resolution, with text) | Rendering |
| 4. Sound (tick, three bezel clicks), mix | Not adapted from episode 001 yet |
| 5. Full render, composite, quality control | Not started |

## How the watch was modelled

Dimensions were measured from Rolex's own catalogue images, used as
modelling references only. They are copyright Rolex and are never
committed; `python3 src/download_references.py` fetches them again and
`references/rolex_126710blnr/sources.json` lists where each came from.
The measuring scripts are in `tools/`. The dial typefaces are open-licence
stand-ins; Rolex's own typefaces are not used. No serial numbers or
engravings are invented.

## Rebuild

    python3 src/download_references.py                  # modelling references (not needed to render)
    python3 src/render.py still --frames 0,240 --quality final --out /tmp/stills
    python3 tools/preview_stills.py --src /tmp/stills --out previews

The on-screen lines are in `config/timeline.json` (`text_cards`), their
layout in `config/production.json`. Fonts (Noto Kufi Arabic, Inter; both
SIL Open Font Licence) are in `assets/fonts`.
