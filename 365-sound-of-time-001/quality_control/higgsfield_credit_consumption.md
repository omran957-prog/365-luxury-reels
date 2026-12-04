# Higgsfield credit consumption

**Credits spent: 0.** No generation was submitted. Account balance when
checked: 0 credits, free plan.

The brief requires approval before any spend, and the account cannot pay for a
generation at present, so every sound in the film is a procedural stand-in
(`assets/audio/temporary/`, labelled as such in `assets/audio/final/event_placement.json`).

## What is available

Higgsfield's catalogue exposes one text-to-sound-effect model through the MCP
connector: **`mirelo_text_to_audio`**. The other audio models are music or
speech. Price quoted by the connector's own cost estimator (no job submitted):
**0.25 credits per second** — 2 s = 0.5, 3 s = 0.75, 5 s = 1.25 credits.

## Proposed assets (awaiting approval)

| # | Asset | File expected by the pipeline | Duration | Quoted cost |
|---|---|---|---|---|
| A | Crown winding (run of ratchet clicks) | `A_crown_winding.wav` | 5 s | 1.25 |
| B | Bezel detent (several separate clicks) | `B_bezel_detent.wav` | 3 s | 0.75 |
| C | Bracelet articulation | `C_bracelet_articulation.wav` | 2 s | 0.50 |
| D | Folding clasp engagement | `D_clasp_fold.wav` | 2 s | 0.50 |
| E | Oysterlock safety catch | `E_safety_catch.wav` | 2 s | 0.50 |
| F | Escapement ticking | `F_escapement.wav` | 5 s | 1.25 |
| | **Total, one take each** | | 19 s | **4.75 credits** |

Text-to-audio output varies from take to take, and a take cannot be judged
without listening. Allow for two or three takes per asset: roughly 10–14
credits. That range is an estimate of how many takes will be needed, not a
quoted price.

Generated files would be conformed to the timeline by
`src/sound_design.py --source auto` (see `assets/audio/README.md`). They would
be AI-generated sound effects, not recordings of a Rolex, and must be described
that way.
