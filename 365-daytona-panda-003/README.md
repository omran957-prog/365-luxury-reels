# Episode 3 · Cosmograph Daytona 126500LN ("Panda"): five minutes

Status: **voiced and rendered, not posted.** Reel: `publish/365_Daytona_Panda_003_reel.mp4` (26.6 s, 1080×1920, 30 fps),
cover `publish/cover.jpg`, caption `publish/caption.txt`, script and DM reply in `SCRIPT.md`.

- Six scenes: question hook, it counts seconds/minutes/hours (each ring lit as it is named), press, left counter one step = one hour,
  joke, comment word «ديتونا». The watch is on order: the end tag says "AVAILABLE ON ORDER".
- Voice: ElevenLabs `eleven_v4`, library voice "Sultan", one take (137.5 credits), «ربيعك» written «رْبيعك» for the
  voice so the ra is not voiced with a fatha. Two silences lengthened afterwards: +0.32 s after «شو تسوي؟», +0.25 s before «غيّره أحسن». An earlier take in the owner's cloned voice
  and a first Sultan take (136.5 credits each) were dropped: robotic, and «ربيعك» mispronounced. Captions aligned to ElevenLabs word times,
  corrected against the sound (`config/word_times.json`).
- Drawing: `src/watch_svg.py`. Sub-dial positions, markers and lettering were measured on Rolex's catalogue image of
  m126500ln-0001 (dial radius 449.5 px = 15 units; sub-dials at (±7.16, −0.9) and (0, 7.2), outer radius 4.74, inner 3.46).
  The image itself is not committed and not used in the film. It is a drawing, not a photograph. Case, pushers and bracelet were not measured.
- Tachymetre numerals follow angle = 21600 / n degrees from 12 o'clock (400 at 54°, 240 at 90°, 60 at 360°).
- The centre hand in scene 3 is sped up and labelled SPED UP; the small seconds run at real speed.
- Build: `python3 src/build_page.py`, `node src/render.js`, `python3 tools/voice.py align TAKE --asr WORDS.json`,
  `python3 tools/mix.py` (−15.5 LUFS), `python3 src/quality_control.py`.
- Not checked: nobody has listened to the voice yet (pronunciation of «ربيعك», «بوصل», «ديتونا», tone of the joke).
