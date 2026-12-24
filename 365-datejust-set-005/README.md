# Episode 5 · The set: Datejust 41 (126334) + Datejust 31 (278274), white Roman dials

Status: **silent draft with estimated timing. No voice, no sound, not posted.** The owner confirmed on 24 Dec 2026 that both
watches are in stock (the film says «موجودين عندنا الحين»).

- Idea: he bought a watch, went home, and the first question is «وأنا؟ وين ساعتي؟». Her watch enters as an empty ink outline, knocks his,
  and turns into metal when the film says the Datejust comes in two sizes. Comment word: «طقم».
- New look: the watches are 3D models with computed light (`src/watch3d.py`, Blender's Cycles through the `bpy` module), rendered to layers
  and moved in the page (`src/film.js`). No photograph is used in the film or as a texture; measures were read off Rolex's catalogue
  pictures of m126334-0036 and m278274-0010, which are not in this repository. The flutes were counted on them: 74 and 68.
- The two dials are not identical: the 41 has a printed minute track and plain numerals, the 31 has no track and serif numerals. So the script
  says «نفس اللون، ونفس الطوق», not «نفس المينا».
- The coronet and the lettering on the dial are drawn with ordinary shapes and fonts, not traced.
- Build: `pip install bpy shapely`, `sh src/render_layers.sh` (about 8 minutes on 4 cores), `python3 src/build_page.py`, `node src/render.js`.
- `tools/voice.py`, `tools/mix.py` and `src/quality_control.py` come from episode 4 and have not been run here yet.
