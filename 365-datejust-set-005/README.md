# Episode 5 · The set: Datejust 41 (126334) + Datejust 31 (278274), white Roman dials

Status: **voiced, with sound effects, quality control passed, not posted.** The owner confirmed on 24 Dec 2026 that both watches are in stock.

- Reel: `publish/365_Datejust_Set_005_reel.mp4` (24.5 s, 1080x1920, 30 fps), cover `publish/cover.jpg`, caption `publish/caption.txt`.
- Voice: ElevenLabs `eleven_v4`, library voice "Sultan", one take (117.5 credits). Five silences lengthened afterwards with room
  tone from the same take (+0.35, +0.28, +0.22, +0.32, +0.22 s). The narrator also speaks the wife's line.
- Sound effects: `tools/sfx.py`, synthesised in code, no recordings, not the sound of a real watch; 20 dB under the voice.
- Nobody has listened to the voice or the effects, and the film has been checked in stills only, not watched in motion.
- `src/quality_control.py`: the first-frame check counts pixels darker than the sheet (the watches are white); the safe-area
  check of text boxes was not run (this renderer writes no layout file).

- Idea: he bought a watch, went home, and the first question is «وأنا؟ وين ساعتي؟». Her watch enters as an empty ink outline, knocks his,
  and turns into metal at «نحن نوفر لك طقم بمقاسين». Comment word: «طقم».
- Look (after the owner's reference, 24 Dec 2026): case, bracelet and crown are an ink drawing with light pencil shading; only bezel and
  dial are metal. The drawing is made from the same 3D model (edges of its surface), so the two always fit.
- New look: the watches are 3D models with computed light (`src/watch3d.py`, Blender's Cycles through the `bpy` module), rendered to layers
  and moved in the page (`src/film.js`). No photograph is used in the film or as a texture; measures were read off Rolex's catalogue
  pictures of m126334-0036 and m278274-0010, which are not in this repository. The flutes were counted on them: 74 and 68.
- The two dials are not identical: the 41 has a printed minute track and plain numerals, the 31 has no track and serif numerals. So the script
  says «نفس اللون، ونفس الطوق», not «نفس المينا».
- The coronet and the lettering on the dial are drawn with ordinary shapes and fonts, not traced.
- Build: `pip install bpy shapely`, `sh src/render_layers.sh` (about 8 minutes on 4 cores), `python3 src/build_page.py`, `node src/render.js`.
- Then `python3 tools/voice.py align TAKE --asr WORDS.json`, `python3 tools/sfx.py`, `python3 tools/mix.py`, `python3 src/quality_control.py`.
