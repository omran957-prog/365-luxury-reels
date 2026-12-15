# 365 Luxury · Extra episode · How many times? (Oyster Perpetual 41, illustrated)

A counting game for a watch 365 Luxury has in stock: the Rolex Oyster
Perpetual 41, reference 134300, with the multicoloured Jubilee-motif dial.
The reel asks how many times ROLEX is written on the dial, tells the viewer
to pause and count, counts down, and then shows the answer word by word.
Same design as `../365-gmt-batman-002-explainer`: ink on paper, English
labels, Gulf-Arabic words that arrive one at a time.

Everything on screen is drawn by code. There is no stock footage, no
generated image and no photograph in the film. 365 Luxury presents the
watch as an independent retailer, not as its maker.

## Status

| | |
|---|---|
| Film | Complete with voice, 1080 × 1920, 30 fps, 26.3 s: `publish/365_OP41_How_Many_Times_reel.mp4` (the same file as `output/365_How_Many_Times_OP41.mp4`, which `tools/mix.py` writes and the repository does not keep) |
| Words | Machine-written Gulf dialect, not yet read by a native speaker (`SCRIPT.md`) |
| Voice | **Artificial.** ElevenLabs, model `eleven_v4`, library voice "Sultan" (Emirati accent), one take, generated 2026-12-15, 255 credits. Not a recording of a person. The account read as the free plan when the take was made; that plan's terms ask for attribution and do not include a commercial licence |
| Captions | Timed to that take: every word appears when it is spoken (`config/word_times.json`) |
| Music, effects | None in the file |
| Checks | `quality_control/qc_report.json`: measurements only. **Nobody has listened to the voice or watched the film in motion.** Pronunciation, dialect and tone are unverified |
| To post | `publish/`: the reel, a cover (the frame at 2.3 s) and the caption |

## The answer, and how it was counted

**21**: 10 across, 10 down, and the name printed under the crown.

The dial was read off Rolex's own catalogue image of the dial of
m134300-0010 (`tools/measure_dial.py`). What the image shows:

- The motif is a grid of squares, 12 across the dial, with a grid line
  through the centre. Each square holds one letter in two colours.
- The letters follow one rule: letter = ROLEX[(column + row) mod 5]. So the
  name reads from left to right in every row and from top to bottom in
  every column. Along one diagonal the letter stays the same; nothing reads
  backwards or diagonally.
- 120 squares lie on the dial at least in part. The five letter shapes were
  fitted to the pixels of each one; the fit agrees with the rule in all 120.

What counts as a word (`tools/count_words.py`): five squares reading
R, O, L, E, X across or down, every one of them whole to the eye (at least
95 % of the square on the dial). A word that loses a letter or part of one
at the edge of the dial is not counted. Hour markers, the crown and the
lettering sit on top of the motif and do not remove a word. The count was
made twice, from the rule and from the fitted letters; both give 10 and 10.

The number depends on that rule, and the film says so in its labels
("WHOLE WORDS ONLY") and shows every counted word:

| A letter must be on the dial to | Words in the motif | With the printed name |
|---|---|---|
| 100 % | 18 | 19 |
| 95 % (used) | 20 | **21** |
| 80 % | 22 | 23 |
| 70 % | 24 | 25 |

The two words at 96.9 % lose a sliver of their X at 3 o'clock and at
6 o'clock; the four at 80 to 83 % have an R whose stem is visibly cut.
The engraving on the inner bezel ring is not on the dial and is not counted.

## What is drawn from what

| Part | Source |
|---|---|
| Motif of the dial: letter and two colours of every square | Measured from Rolex's catalogue image of the dial (`assets/dial_tiles.json`). Ten colours, taken as the centres of the measured colours |
| Markers, minute track, crown, lettering: where they sit | Measured from the same image, as fractions of the dial's radius |
| Case, bezel, crown, lugs, bracelet | Proportions read off Rolex's catalogue image of the watch. They are proportions of a drawing, not dimensions |
| Lettering on the dial | Set in JetBrains Mono. It is not Rolex's lettering; the crown is a plain five-pointed drawing |
| Hands | Drawn plainly at 10:10; lifted off the dial while the viewer counts (label: HANDS OFF) |

The two Rolex images are references only. They are not in the film and not
in this repository:

    https://media.rolex.com/image/upload/v1/a677b2c664f6/catalogue/2026/raw-dial-constant-size-with-shadow/m134300-0010
    https://media.rolex.com/image/upload/v1/a677b2c664f6/catalogue/2026/upright-c/m134300-0010

The drawn dial was laid next to the catalogue image and compared square by
square by eye; that comparison is not automated.

## Build

    python3 -I tools/measure_dial.py DIAL_IMAGE.png   # only to re-measure -> assets/dial_tiles.json
    python3 tools/count_words.py                      # -> assets/dial_words.json, prints the count
    python3 tools/voice.py text                       # the text to be spoken
    python3 tools/voice.py align TAKE.mp3 --asr WORDS.json --voice "who or what speaks"
                                                      # for a take -> assets/audio/voice.wav, config/word_times.json
    python3 src/build_page.py                         # config + assets -> build/film.html
    node src/render.js                                # frames -> build/picture.mp4, silent (about 6 minutes)
    python3 tools/mix.py                              # picture + voice -> output/365_How_Many_Times_OP41.mp4
    node src/render.js --layout                       # text positions -> build/layout.json
    python3 src/quality_control.py [file]             # -> quality_control/qc_report.json
    node src/render.js --sheet                        # one still per scene -> previews/

Needs Python 3 (numpy, Pillow, soundfile), Node with Playwright and Chromium, FFmpeg.

## Files

| File | What it does |
|---|---|
| `config/film.json` | The script: scenes, labels, words, which words stay blue, which words trigger an action |
| `assets/dial_tiles.json` | Every square of the motif: row, column, letter, colours, how much of it is on the dial |
| `assets/dial_words.json` | The counted words and the ones cut at the edge |
| `tools/measure_dial.py` | Reads grid, letters and colours off the catalogue image |
| `tools/count_words.py` | Counts the words two ways and prints how the number moves with the rule |
| `src/watch_svg.py` | Draws the watch and the dial |
| `src/build_page.py` | Paper, timing, boxes; writes one self-contained page |
| `src/film.js` | `seek(t)`: where everything is at time t. The words light up between the cue that names the direction and the number being said |
| `src/render.js`, `src/quality_control.py`, `tools/voice.py`, `tools/mix.py` | As in episode 2 |

## Not checked

- How it looks to a person in motion, and how the voice sounds: pronunciation (the model name is handed to the voice in English), dialect, the length of the pauses.
- The dial against the watch in the shop: the count rests on Rolex's catalogue image of m134300-0010. 365 Luxury chose to post on that basis (15 Dec 2026).
- The wording of the Arabic.
- Whether a viewer can count the dial on a phone while paused: one square is about 73 px of the 1080 px frame.
- The safe area for Instagram's own interface is an assumption (top 130, bottom 1560, right 1000 below 1150).
