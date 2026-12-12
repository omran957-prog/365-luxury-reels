# The Pilots' Watch · illustrated version · script v5

GMT-Master II ref. 126710BLNR ("Batman"). Told in the design of the supplied
reference reel (`365_Luxury_Submariner_bezel`): ink drawing on paper, one
English label per scene, Gulf-Arabic words that arrive one at a time.

**Status: spoken and timed, wording still unread.** The Arabic was written
by a machine in Gulf dialect and has not been read by a native speaker.
Every word is in `config/film.json`. A changed word needs a new take of the
voice, then `tools/voice.py align` and a rebuild.

Length 25.4 s (23.4 s of story + 2 s closing card), 43 words on screen. The
times below are measured on the voice (ElevenLabs "Sultan", artificial, one
take): each word appears when it is spoken. The year is shown as 1959 and
spoken as "ألف وتسعمية وتسعة وخمسين".

## Scenes

| # | Time | Label | Words on screen | What the drawing does |
|---|------|-------|-----------------|-----------------------|
| 1 | 0.1–2.5 | THE FOURTH HAND | **ليش هالساعة / فيها عقرب رابع؟** | Numbered stickers land on the hands as they are counted: 1, 2, 3, and a blue 4 on the 24-hour hand. The three ordinary hands fade back. Boxes: MOST WATCHES · 3 HANDS / THIS ONE · 4 HANDS. |
| 2 | 2.5–8.3 | NEW YORK → MOSCOW | **سنة 1959،** · **رحلة من نيويورك / لموسكو،** · **بدون توقف** | The watch shrinks to the bottom. A jet flies a dashed arc from New York to Moscow; seven time-zone lines light up as it crosses them. Counters: FLIGHT TIME up to ≈ 8 H 45, TIME ZONES up to +7 H. Stamp: JULY 1959 · NON-STOP. |
| 3 | 8.3–12.1 | TWO TIME ZONES | **الطيار عايش / في وقتين:** · **وقت موسكو،** · **ووقت بيته** | The watch comes back. Two empty boxes appear, then fill in: LOCAL · MOSCOW 22:10 (line to the ordinary hands) and HOME · NEW YORK 15:10 (blue line to the 24-hour hand). |
| 4 | 12.1–16.7 | ONE TURN A DAY | **فالعقرب الرابع** · **يلف لفة وحدة / في اليوم،** · **ويأشر على / وقت البيت** | A whole day runs in under two seconds: the hour hand goes round twice, the 24-hour hand once, leaving a blue trace on the ring around the dial; the date turns from 23 to 24. Counters: ELAPSED 00→24 H, 24-HOUR HAND 0→1 TURN. Then the HOME box returns. |
| 5 | 16.7–20.0 | DAY / NIGHT | **والبيزل؟** · **أزرق للنهار،** · **وأسود لليل** | First the black half of the bezel fades and the blue half is outlined (DAY 06–18, sun), then the other way round (NIGHT 18–06, moon). |
| 6 | 20.0–23.4 | GMT-MASTER II | **لكل واحد قلبه / في توقيت ثاني** | The watch tilts; a swing tag drops in: GMT-MASTER II · REF. 126710BLNR; a line names the 24-HOUR HAND. |
| – | 23.4–25.4 | (closing card) | – | 365 Luxury logo, rule, @365_LUXURY_AE. |

Colour code of the words, as in the reference: the newest word is green,
earlier words are black. One addition: words that refer to home time and to
the hand that shows it stay blue, the colour of that hand and of the day
half of the bezel.

## English sense of the lines

1. Why does this watch have a fourth hand?
2. 1959. A flight from New York to Moscow, non-stop.
3. The pilot lives in two times: Moscow time, and the time at home.
4. So the fourth hand goes round once a day, and points to the time at home.
5. And the bezel? Blue for day, black for night.
6. For everyone whose heart is in another time zone.

## What is fact, and where it comes from

| Scene | Claim | Standing | Source |
|-------|-------|----------|--------|
| 2 | July 1959: a non-stop Boeing 707 flight from New York to Moscow, about 8 h 45 min | Confirmed outside Rolex by a 1959 TIME report. The film says "non-stop", never "first". | [TIME, 1959](https://content.time.com/time/subscriber/printout/0,8816,825793,00.html) |
| 2 (small print) | The captain used his GMT-Master to navigate | **Rolex's account only**; not found in an independent source. Shown only as a small attributed line ("AS ROLEX TELLS IT…"), never in the Arabic. | [Rolex: New York–Moscow flight](https://www.rolex.com/oyster-story/living-laboratory/new-york-moscow-flight) |
| 2 | Seven hours between New York and Moscow in July 1959 | New York on daylight time (UTC−4), Moscow UTC+3. | arithmetic |
| 3, 4 | The 24-hour hand turns once in 24 hours and shows a second (home) time against the bezel | Rolex's own description of the watch. | [Rolex: GMT-Master II features](https://www.rolex.com/en-us/watches/gmt-master-ii/features) |
| 5 | The two colours of the insert separate daytime from night-time hours | Rolex's own description. | [Rolex newsroom: GMT-Master II](https://newsroom.rolex.com/watches/oyster-collection/gmt-master-ii) |

Simplifications a watch person may notice, kept on purpose: the watch in
scene 2 does not run while eight hours of flight pass; the times 15:10 and
22:10 are an example, not the arrival time of the 1959 flight.

## What this version does not have

- **A human ear.** Nobody has listened to the take. Whether "Sultan" says
  هالساعة, عقرب, يأشر and البيزل the way a Gulf speaker would is unknown.
- Music or effects.
- A native speaker's eye on the wording.
- A licence to publish the voice: the take was made on ElevenLabs' free
  plan (see `README.md`).
