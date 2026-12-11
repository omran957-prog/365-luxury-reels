# 365 Luxury · Episode 002 · The Pilots' Watch (illustrated)

The story of the Rolex GMT-Master II 126710BLNR told as an illustrated
explainer: an ink drawing on paper, English labels, Gulf-Arabic words that
arrive one at a time. The design follows a reference reel supplied by
365 Luxury (not in this repository). The photoreal 3D version of the same
story is parked in `../365-gmt-batman-002`.

Everything on screen is drawn by code. There is no stock footage, no
generated image and no photograph in the film. The watch is drawn from the
measured model of `../365-gmt-batman-002` (dimensions taken from Rolex's
catalogue images, which are not in the repository). Nothing is written on
the dial: it is a diagram of the watch, and 365 Luxury presents it as an
independent retailer, not as the maker.

## Status

| | |
|---|---|
| Picture | Draft v1, complete, 1080 × 1920, 30 fps, 24.7 s: `output/365_The_Pilots_Watch_002_Explainer_silent.mp4` |
| Words | Draft, machine-written Gulf dialect, waiting for correction (`SCRIPT.md`) |
| Voice | **None.** The file is silent. Word timings are an estimate of speaking pace until a recording exists |
| Music, effects | None |
| Checks | `quality_control/qc_report.json` (measurements only; nobody has watched it but the build) |

## Build

    python3 tools/export_shapes.py     # only if the watch model changed; needs Blender's bpy
    python3 src/build_page.py          # config + assets -> build/film.html
    node src/render.js                 # frames -> output/…_silent.mp4   (about 2.5 minutes)
    node src/render.js --sheet         # one still per scene -> previews/
    node src/render.js --layout        # text positions -> build/layout.json
    python3 src/quality_control.py     # -> quality_control/qc_report.json

Needs Python 3 (numpy, Pillow), Node with Playwright and Chromium, FFmpeg.

## How it is made

| File | What it does |
|---|---|
| `config/film.json` | The script: scenes, labels, words, which words stay blue, which words trigger an action |
| `config/word_times.json` | Optional. Measured start and end of every word in a recorded voice; replaces the estimate |
| `tools/export_shapes.py` | Flattens the measured 3D model into outlines (`assets/gmt_shapes.json`, millimetres) |
| `src/watch_svg.py` | Inks the watch: fills, wobbling outline, hatching, shadow |
| `src/build_page.py` | Paper, timing, boxes, route map; writes one self-contained page |
| `src/film.js` | `seek(t)`: where everything is at time t. Stateless, so any frame can be drawn alone |
| `src/render.js` | Steps a headless browser through the frames and pipes them to FFmpeg |
| `src/quality_control.py` | File format, stillness per scene, first frame, reading pace, safe area |

Changing a word, a label or a colour is an edit to `config/film.json` and a
rebuild. Scene actions are tied to named words (`word@name`), so they follow
the words when the timing changes.

## Design values taken from the reference

Measured on frames of the reference reel: paper `#EBE6DC` darkening to
`#DFD6C7` at the corners, 46 px grid, ink `#151914`, green `#325046`, label
in capitals at y ≈ 302 with wide tracking, captions on two lines from
y ≈ 350, handle at the right under the caption, logo top right about 120 px
tall, watch left of centre with the bezel about 465 px across, boxes on
either side of the bracelet, closing card with the logo about 530 px tall.

Typefaces: Rubik Bold for Arabic and JetBrains Mono for labels, both under
the SIL Open Font License (`assets/fonts/LICENSE_*.txt`). They were chosen
by comparing renderings with the reference by eye; the reference's actual
typefaces are not known.

The logo is the supplied file, cropped to its ink and resized. It is not
redrawn, recoloured or added to.

## Voice: what was checked, nothing was spent

Checked on 2026-12-11 with the connected accounts. No audio was generated
and no credits were used.

| Route | State | Cost |
|---|---|---|
| A recording of the owner's own voice | Not supplied yet | None. The captions are then timed to the recording |
| ElevenLabs, model `eleven_v4`, a Gulf-accent voice from its library ("Khalifa Emirati", "Mohammed - Emirati", "Sultan") | Account is on the free plan with 7,988 of 10,000 monthly credits left | **238 credits per take** of this script (the service's own estimate; an empty project was created in the account to obtain it) |
| Higgsfield speech models | Account has 0 credits | Not quoted: nothing can run without a top-up |

One limit on the ElevenLabs route: its help centre says the free plan
carries no commercial licence and that published free-plan audio must be
credited. A shop's reel is commercial use, so a take made on the free plan
can serve as a timing reference but should not be published without a paid
plan. ([ElevenLabs help centre](https://help.elevenlabs.io/hc/en-us/articles/13313564601361))

Generated speech would be an artificial voice and is to be described as
one; it is not a recording of a person.

## Not matched, or not known

- The reference's own drawing has a heavier, more irregular hand; this one
  is cleaner.
- The reference's sound was measured, not heard. Whether there is music
  under its voice is unknown.
- Stillness is judged against the reference measured the same way: its
  quiet half seconds run from 0.014 to 0.054 (mean change per frame at
  quarter size) and its closing card is completely still. The limit here is
  the top of that range.
- The safe-area limits in the check (top 130, bottom 1560, right 1000 below
  y 1150) are a working assumption about Instagram's interface, not a
  measurement.
