# Higgsfield credit consumption

**Credits spent: 0.** No generation was submitted. Account balance when
checked: 0 credits, free plan.

**Decision, 5 December 2026:** the owner played the film, reported that the
procedural clicks sound fine, and did not approve any spend. Every sound in
the film is procedural synthesis (`assets/audio/temporary/`, labelled as such
in `assets/audio/final/event_placement.json`). The owner later picked a different procedural bezel click ("dry") from four
options; that is still synthesis, not Higgsfield. Nothing below was generated.

## What is available

Higgsfield's catalogue exposes one text-to-sound-effect model through the MCP
connector: **`mirelo_text_to_audio`**. The other audio models are music or
speech. Price quoted by the connector's own cost estimator (no job submitted):
**0.25 credits per second** — 2 s = 0.5, 3 s = 0.75, 5 s = 1.25 credits.

## Assets that were proposed (not generated)

| # | Asset | File expected by the pipeline | Duration | Quoted cost |
|---|---|---|---|---|
| A | Crown winding (run of ratchet clicks) | `A_crown_winding.wav` | 5 s | 1.25 |
| B | Bezel detent (several separate clicks) | `B_bezel_detent.wav` | 3 s | 0.75 |
| C | Bracelet articulation | `C_bracelet_articulation.wav` | 2 s | 0.50 |
| D | Folding clasp engagement | `D_clasp_fold.wav` | 2 s | 0.50 |
| E | Oysterlock safety catch | `E_safety_catch.wav` | 2 s | 0.50 |
| F | Escapement ticking | `F_escapement.wav` | 5 s | 1.25 |
| | **Total, one take each** | | 19 s | **4.75 credits** |

Assets C, D and E belong to shot 3, which is no longer in the delivered film.

Text-to-audio output varies from take to take, and a take cannot be judged
without listening. Allow for two or three takes per asset: roughly 10–14
credits. That range is an estimate of how many takes will be needed, not a
quoted price.

Generated files would be conformed to the timeline by
`src/sound_design.py --source auto` (see `assets/audio/README.md`). They would
be AI-generated sound effects, not recordings of a Rolex, and must be described
that way.
