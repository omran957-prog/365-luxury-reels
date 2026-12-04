# Audio assets - THE SOUND OF TIME 001

**Everything in `temporary/` is a procedural stand-in.** It was synthesised by
`src/sound_design.py` (damped sine partials plus short noise bursts), it is not
a recording and not AI-generated, and nobody has listened to it. Descriptions
below say what was synthesised; the numbers in `temporary/manifest.json` are
measurements of the samples.

| Folder | Contents |
|---|---|
| `temporary/` | Procedural stand-ins, 48 kHz / 24-bit mono WAV, peak -3 dBFS, plus `manifest.json` |
| `higgsfield/` | Empty. Drop generated files here (naming below) |
| `final/` | `mix_premaster.wav` (32-bit float stereo, 720000 samples), `event_placement.json`; `conformed_higgsfield/` appears once generated files are used |

Rebuild: `python3 src/sound_design.py` then `python3 src/master.py`.
Same seed (production.json `seed`, or `--seed N`) gives identical files.

## Temporary assets

`onset_sample` in the manifest is the sample of the sync transient inside the
file. It is 0 for every file except `D_clasp_fold.wav`.

| File | What it is | How it was synthesised |
|---|---|---|
| `A_ratchet_click.wav` | One ratchet click at mean winding speed, 6 ms | 5 partials 3.35-8.9 kHz with 0.3-0.9 ms decay constants, 0.22 ms noise burst, 2 kHz high-pass |
| `A_crown_winding.wav` | Rendered example of stroke 1 (12 clicks + friction bed). Not used by the mix | The mix places one click per `crown_click_times()` entry: level +/-1.25 dB and spectral tilt follow `speed`, +/-0.3 dB and +/-1.5 % random variation. Bed: 2.8-9 kHz noise, envelope follows crown speed, 18 dB below the clicks |
| `B_bezel_detent_v0..v3.wav` | Four variations of one dry click, 45 ms | 7 partials 1.8-9.2 kHz (decay constants 0.6-5.5 ms), 0.45 ms noise burst; per variation: partials +/-3 %, decay x0.85-1.15, level +/-1 dB |
| `C_bracelet_articulation.wav` | 7 soft link contacts at irregular spacing, 230 ms | Each contact: 5 partials 2.35-6.9 kHz detuned +/-7 %, low-passed strike, levels 0 to -9 dB |
| `D_clasp_fold.wav` | Faint pre-contact tick, then the main click 21 ms later. `onset_sample` = 1008 = main click | Pre-tick 19 dB below the main click; main: 8 ring partials 1.23-5.3 kHz (longest decay constant 11 ms) + 2 fast edge partials |
| `E_safety_catch.wav` | The snap, 165 ms. Reference level of the mix (0 dB) | Strike pulse + 0.4 ms noise burst, two micro-bounces inside 2 ms, 11 ring partials 0.93-5.9 kHz (longest decay constant 20.5 ms), 3 fast edge partials, 500 Hz high-pass |
| `F_escapement_tick.wav`, `F_escapement_tock.wav` | One escapement beat each, 30 ms. Sample 0 = first micro-impact | Three micro-impacts (unlock, impulse, drop) at 0 / 2.35 / 5.6 ms (tock: 0 / 2.65 / 6.1 ms, partials 6 % higher), partials 3.1-7.9 kHz. The mix resynthesises all 51 beats individually with +/-0.4 dB and +/-1.2 % variation |

## Dropping in generated (Higgsfield) files

Put one file per asset in `assets/audio/higgsfield/`, WAV or MP3 (FLAC, M4A,
OGG also decode), any sample rate, mono or stereo:

```
A_crown_winding.wav          a run of ratchet clicks
B_bezel_detent.wav           several separate clicks (four or more is best)
C_bracelet_articulation.wav  one short articulation
D_clasp_fold.wav             one clasp closure
E_safety_catch.wav           one snap
F_escapement.wav             a few seconds of ticking, any tempo
```

Then run `python3 src/sound_design.py` (default `--source auto`) and
`python3 src/master.py`. Per asset the script finds the transients, cuts
one-shots and places them on the timeline samples:

- A: each click is isolated and re-placed at `crown_click_times()`. The friction bed stays procedural and is labelled so.
- B: up to four distinct clicks become the variants; with fewer, the rest are resampled copies, flagged `derived_variant`.
- C: trimmed to its first onset. D, E: the strongest transient is the sync point (D keeps a fainter contact found up to 40 ms before it).
- F: single beats are isolated and the train is rebuilt at exactly 6000 samples per beat. The tempo of the generated file is never used.

A missing or unusable file falls back to the procedural asset. Which source
each event used is written to `final/event_placement.json` (`asset_sources`,
and `source` on every event). `--source temporary` ignores this folder.

The conform code has only been tested on synthetic input
(`python3 src/sound_design.py --selftest`); no generated file exists yet.
Ask for dry, close, isolated sounds without room tone: any background in a
generated file stays inside each one-shot.
