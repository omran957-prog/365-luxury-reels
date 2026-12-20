# Episode 4 · Oyster Perpetual 41, ref. 134303: "100 YEARS" at 6

Status: **drawing and animation built, silent draft, estimated timing (about 25 s). No voice yet.** The watch is in stock.

- Idea: the dial carries "100 YEARS" at 6 o'clock where an Oyster Perpetual usually carries "SWISS MADE" (Rolex's page for
  m134303-0001; 2026 marks 100 years of the Oyster case). Comment word: «100».
- Six scenes (`config/film.json`): hook, a loupe looks over the dial and stops at 6, the usual words (SWISS MADE, shown on
  this drawing only to compare), flip to 100 YEARS, the crown screws down and the watch goes under water while 1926 turns
  over to 2026, the watch comes out wet with the "IN STOCK NOW" tag.
- "أول ساعة يد ضد الماي" is Rolex's own claim (rolex.com: "the world's first waterproof wristwatch case", 1926). Other
  sources say earlier waterproof watches existed as experiments. The owner chose to keep Rolex's wording.
- Drawing: `src/watch_svg.py`. Case, bracelet, crown and markers reuse the proportions measured for the OP41 extra episode
  (same 41 mm Oyster case). The dial was measured on Rolex's catalogue image of m134303-0001: slate sunray (bright at 3 and 9,
  dark at 12 and 6), green squares at r = 0.942 R at every hour except 6, ROLEX in green, "100 YEARS" in a gap of the minute
  track. The image is not committed and not used in the film. It is a drawing, not a photograph.
- Water, bubbles, light and drops are drawn in code (`src/film.js`, `src/build_page.py`): SVG paths and filters, no footage.
  The water is an illustration of the claim, not a test of this watch.
- Build: `python3 src/build_page.py`, `node src/render.js`, `python3 tools/voice.py align TAKE --asr WORDS.json`,
  `python3 tools/mix.py`, `python3 src/quality_control.py`.
- Not done: voice (waits for approval), QC, publish folder.
