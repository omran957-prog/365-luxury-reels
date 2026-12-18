# Episode 3 · Cosmograph Daytona 126500LN ("Panda"): three circles

Status: **drawing and animation built, silent, estimated timing. No voice yet.** Script: "if your friend (ربيعك) says five minutes, what do you do?", seconds/minutes/hours lit as named, joke, then the comment word «ديتونا». 231 characters of voice text (about 231 ElevenLabs credits, waiting for approval).

- Script and scenes: `config/film.json` (8 scenes, comment word «باندا» at the end, "available on order").
- Drawing: `src/watch_svg.py`. Sub-dial positions, markers and lettering were measured on Rolex's catalogue image of
  m126500ln-0001 (dial radius 449.5 px = 15 units; sub-dials at (±7.16, −0.9) and (0, 7.2), outer radius 4.74, inner 3.46).
  The image itself is not committed and not used in the film. It is a drawing, not a photograph.
- Tachymetre numerals follow angle = 21600 / n degrees from 12 o'clock (400 at 54°, 240 at 90°, 60 at 360°); only the numerals
  visible on Rolex's image are drawn.
- Sped-up parts are labelled on screen (centre hand in scene 4, counters shown as one full turn in scene 5). The small seconds
  run at real speed.
- Build: `python3 src/build_page.py`, `node src/render.js`, `python3 tools/voice.py align ...`, `python3 tools/mix.py` (same as episode 4 of the series folder `365-oyster-perpetual-41-count`).
- Voice text: 231 characters. Not generated: waits for approval.
- Not checked: Arabic wording by a native speaker; "12 ساعة" is spoken as "اثني عشر".
