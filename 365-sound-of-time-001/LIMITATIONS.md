# Limitations

Read this before publishing. Items are ordered by how much they should change
what you do with the film.

## Not as specified

- **The film is 12 seconds, not 15.** Shot 3 (the Oysterlock clasp closing)
  was removed at the owner's request because it looked fake: a clasp closing
  in mid-air with no hand. No real footage was available to replace it, and
  the brief rules out stock footage. The delivered film is shots 1, 2, 4, 5, 6:
  720 frames. With it went the three clasp sounds, including the safety catch
  that the brief names as the film's strongest transient; the strongest sound
  is now the third bezel detent.
- **The 365 Luxury logo is a derived white version, not the official white
  file.** The brief names `365_Luxury_Logo_White.svg`. What arrived is one
  file: the green logo (RGB 23, 76, 62) on a transparent 2600 × 3900 canvas.
  On the black closing shot that green has about 2 : 1 contrast, which fails
  "clearly legible". The film therefore uses the supplied artwork with every
  pixel's colour set to white and the alpha channel left bit-identical
  (`src/logo_prepare.py`, proof in `assets/brand/derived/*.json`). Nothing was
  redrawn, re-typeset, cropped or stretched. If the official white logo
  differs from the green one in anything but colour, this is wrong: put the
  official file in `assets/brand/` and re-run
  `python3 src/composite.py --quality final`.
- **The logo sits on top of the watch.** The brief wants the watch visible as
  a silhouette and the logo centred, so the retailer's mark is drawn over a
  Rolex. The dial is taken down to near-black first, so the two wordmarks are
  not readable together, but the layout itself is the brief's. See
  `PUBLICATION_NOTES.md` on implying a partnership.

## Not in the film

- **Higgsfield sound.** No credits were available or approved, so none was
  generated. See `quality_control/higgsfield_credit_consumption.md`.

## Sound

- All audio is procedural synthesis (damped sine partials and noise bursts).
  It is not a recording of a Rolex and not AI-generated.
- **The pipeline never heard it.** Timing, levels and spectra were measured.
  The owner played the 15-second version and reported that the clicks sound
  fine, then asked for a different bezel click and chose the "dry" one (a
  tight tick with almost no ring) from four labelled options. The delivered
  12-second mix is the approved audio with shot 3 cut out, that bezel click
  swapped in, and everything about 5.3 dB louder, because the level is set by
  the loudest event and the loudest event left with shot 3. The owner heard
  the new bezel click at that level in the audition clip; nobody has reported
  on the whole 12-second mix.
- Integrated loudness is −30.1 LUFS against the −16 LUFS reference, with true
  peak at −1.2 dBTP. The programme is a few millisecond-long clicks separated
  by digital silence (79 % of the file is exactly zero), so it cannot reach
  −16 LUFS without about 14 dB of limiting on every transient, or a continuous
  bed. The brief forbids both. Peaks by shot: crown −6.2 dBFS, bezel −1.5,
  ticks −6.5 under the dial macro, −13.7 under the reveal and −16.0 under the
  logo.
- In a feed this film will play far quieter than clips mastered to normal
  loudness. On a phone speaker at ordinary volume the ticking under the reveal
  and the logo may be hard to hear.

## Picture

- **The pipeline never watched it.** It can render and measure, and still
  frames were inspected, but it cannot play video. The owner's own viewing is
  the only judgement of motion, pacing and frame-to-frame flicker, and it was
  made on the 15-second version before the edit.
- Rendered on four CPU cores with no GPU: 24 samples per pixel plus
  OpenImageDenoise. Denoised low-sample frames can shimmer in out-of-focus
  areas when played back. `config/production.json` holds the settings; raise
  `samples` on a GPU machine.
- **Shot 5 is flatter than "three-quarter".** The Cyclops is modelled as a
  real lens and, like the real one, only shows the date near its axis. A first
  full-resolution pass with a 4°–14° orbit seen from 7° below pushed the
  numeral half out of the lens by the end of the reveal. The take was
  re-rendered with a 1.5°–9.5° orbit from 2° below, which keeps the date whole
  in every frame. The price is a near-frontal view: less of the case flank and
  crown than a true three-quarter angle would show.
- Frames are rendered through Blender's AgX view transform for an sRGB display
  and encoded with BT.709 tags. The sRGB and BT.709 transfer curves differ
  slightly, so a strictly BT.709 display will show marginally different
  shadow contrast.

## Model accuracy

The only ground truth was the official Rolex catalogue imagery listed in
`references/rolex_126610ln/sources.json`. The official product page, the
brochure PDF and the interactive demonstrations returned HTTP 403 to automated
access and were never seen.

Measured from the official images: case, bezel and insert diameters, lug
geometry, crown size and position, dial layout, marker and hand shapes, date
window, Cyclops footprint, 60 bezel scallops, bracelet proportions.

Estimated, because no dimensioned drawing is published:
- every height along the case axis (case, bezel, crystal, caseback, hands);
- sapphire thickness and Cyclops curvature;
- link pitch and thickness, bracelet taper;
- **the clasp's internals** (in the model and the .blend, not in the delivered
  film) — a simplified working linkage, not a copy of the Oysterlock: no
  Glidelock rack, no engraving, blade shapes invented;
- caseback flute count (90) and crown tooth count (24);
- **the bezel's 120 detents**, which is widely reported but was not confirmed
  from an official source here. Each click in shot 2 is 3°.

Other departures:
- Dial and bezel typography uses open-licence fonts and hand-drawn numerals
  that approximate the originals; letterforms differ on close inspection.
- The coronet is drawn procedurally from the official dial image.
- Chromalight is shown as it looks in white light; its blue glow is not shown.
- No anti-reflective coating, dust, fingerprints, wear or machining marks.
- No serial numbers, rehaut serial or caseback engraving (none were invented).

## Verification

Automated: container and stream properties, frame count, cut positions, black
or held frames, title and logo position, logo contrast, true peak, loudness,
and the sample position of every sound event against the timeline
(`quality_control/`). The film was rendered in two passes (even frames, then
odd frames, across several restarts); the two sets were compared shot by shot
and agree, so there is no pass-to-pass flicker
(`quality_control/render_pass_consistency.md`).

Inspected as stills only: geometry against the official front view, each
shot's framing and lighting, frames either side of every cut and event.

Not verified by any tool: how it looks in motion, how it sounds, how it plays
on a phone. Those rest on the owner's own viewing. Whether showing Rolex's
marks in a retailer's advertising is legally acceptable has not been checked
by anyone.
