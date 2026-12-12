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
| Film | v2, complete with voice, 1080 × 1920, 30 fps, 25.4 s: `output/365_The_Pilots_Watch_002_Explainer.mp4` |
| Words | Machine-written Gulf dialect, not yet read by a native speaker (`SCRIPT.md`) |
| Voice | **Artificial.** ElevenLabs, model `eleven_v4`, library voice "Sultan" (Emirati accent), one take, generated 2026-12-12. Not a recording of a person |
| Captions | Timed to that take: every word appears when it is spoken (`config/word_times.json`) |
| Music, effects | None in the file |
| Checks | `quality_control/qc_report.json`: measurements only. **Nobody has listened to the voice or watched the film in motion.** Pronunciation, dialect and tone are unverified |

## Build

    python3 tools/export_shapes.py     # only if the watch model changed; needs Blender's bpy
    python3 tools/voice.py align TAKE.mp3 --asr WORDS.json --voice "who or what speaks"
                                       # only for a new take -> assets/audio/voice.wav, config/word_times.json
    python3 src/build_page.py          # config + assets -> build/film.html
    node src/render.js                 # frames -> build/picture.mp4, silent   (about 2.5 minutes)
    python3 tools/mix.py               # picture + voice -> output/365_The_Pilots_Watch_002_Explainer.mp4
    node src/render.js --layout        # text positions -> build/layout.json
    python3 src/quality_control.py     # -> quality_control/qc_report.json
    node src/render.js --sheet         # optional: one still per scene -> previews/

Needs Python 3 (numpy, Pillow, soundfile), Node with Playwright and Chromium, FFmpeg.

## How it is made

| File | What it does |
|---|---|
| `config/film.json` | The script: scenes, labels, words, which words stay blue, which words trigger an action |
| `config/word_times.json` | Start and end of every caption word in the voice; replaces the estimate of speaking pace. Written by `tools/voice.py` |
| `assets/audio/voice.wav` | The take as it sits under the picture: 48 kHz mono, first sound at 0.1 s, otherwise untouched |
| `tools/voice.py` | Prints the text to be spoken; aligns a take to the script |
| `tools/mix.py` | Loudness, limiter, two channels, mux |
| `tools/export_shapes.py` | Flattens the measured 3D model into outlines (`assets/gmt_shapes.json`, millimetres) |
| `src/watch_svg.py` | Inks the watch: fills, wobbling outline, hatching, shadow |
| `src/build_page.py` | Paper, timing, boxes, route map; writes one self-contained page |
| `src/film.js` | `seek(t)`: where everything is at time t. Stateless, so any frame can be drawn alone |
| `src/render.js` | Steps a headless browser through the frames and pipes them to FFmpeg |
| `src/quality_control.py` | File format, stillness per scene, first frame, reading pace, safe area, sound format, loudness, caption-to-sound timing |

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

## Voice

One take, generated on 2026-12-12 after the owner approved it ("one take
with Sultan"). The owner had used the same voice before.

| | |
|---|---|
| Service, model | ElevenLabs, `eleven_v4` |
| Voice | "Sultan", a library voice with an Emirati accent (`voice_id rUaPbzcZIu8df8iNL9WZ`) |
| Text | `python3 tools/voice.py text`: the script with the year written out in words, 258 characters |
| Cost | **258 credits** (account usage went from 2,012 to 2,270 of 10,000; free plan) |
| Result | 22.2 s, generation `AIYG3x0mgDM7pAGr47JC` in the account's history |
| Samples of other voices | The owner asked for cheap samples. The opening line only (27 characters) by "Khalifa Emirati", "Mohammed - Emirati" and "Hamad - Natural Gulf": **27 credits each, 81 in all.** Their ready-made library previews cost nothing. Not in the repository |
| Not spent | Higgsfield: 0 credits in the account, nothing run. No second full take, no transcription |

**Licence.** The account is on ElevenLabs' free plan. Its help centre says
the free plan carries no commercial licence and that published free-plan
audio must be credited. A shop's reel is commercial use. Before this film is
published, either the plan is upgraded and the take regenerated under it, or
the voice is replaced by a recording.
([ElevenLabs help centre](https://help.elevenlabs.io/hc/en-us/articles/13313564601361))

**Timing.** The service returns a start and end for every word. Checked
against the sound, its word starts came up to 0.15 s (median 0.06 s) after
the first sound of the word wherever a pause made that measurable, and its
word ends ran up to the first sound of the next word. So the 15 words that
follow a pause are set to the measured start of sound, and the other 28 to
the service's end of the word before. In the delivered file, the 13 of those
captions that follow a pause of 0.11 s or more start within 0.01 s of the
sound. The 28 others rest on the service's boundaries and were not measured.

**Mix.** High-pass at 70 Hz, +5.5 dB, limiter at −2 dB (it lowers the level
by more than 1 dB for 1 % of the speech, 5.1 dB at most), same signal on two
channels. Delivered: −15.5 LUFS, true peak −1.9 dBFS, AAC 48 kHz. The
reference reel measures −15.4 LUFS, true peak −1.4 dBFS.

**Not in the file:** music and sound effects. Music is easier to add in the
Instagram app, where the licensed catalogue is.

To use another take or a recording of a person: run `tools/voice.py align`
on it (with word times from a recogniser, or without, by its pauses), then
the build. The captions and every scene action follow the new timing.

## Not matched, or not known

- The reference's own drawing has a heavier, more irregular hand; this one
  is cleaner.
- The reference's sound was measured, not heard. Whether there is music
  under its voice is unknown. Its gaps between words sit about 22 dB under
  its loud parts; in this film's voice they sit about 32 dB under. That
  difference could be music, room sound or reverb in the reference.
- Stillness is judged against the reference measured the same way: its
  quiet half seconds run from 0.014 to 0.054 (mean change per frame at
  quarter size) and its closing card is completely still. The limit here is
  the top of that range.
- The safe-area limits in the check (top 130, bottom 1560, right 1000 below
  y 1150) are a working assumption about Instagram's interface, not a
  measurement.
