# Script · How many times? (Oyster Perpetual 41, ref. 134300)

Idea agreed with 365 Luxury on 15 Dec 2026: a counting game. The viewer
pauses to count, writes a number in the comments, and the answer comes at
the end. The answer has two turns the viewer is unlikely to expect: the
name also reads downwards, and it is printed once under the crown.

| # | Label on screen | Caption (as spoken) | What happens |
|---|---|---|---|
| 1 | OYSTER PERPETUAL 41 | كم مرة مكتوبة ROLEX في هالميناء؟ | The whole watch, dial in colour from the first frame. The question is complete on frame 0 |
| 2 | HANDS OFF · PAUSE · COUNT | وقّفوا الفيديو وعدّوا، واكتبوا رقمكم في التعليقات | Push in until the dial fills the frame; the hands lift off |
| 3 | THE ANSWER IN | 3 · 2 · 1 | Large numerals; a ring around the dial empties |
| 4 | ACROSS · WHOLE WORDS ONLY | نعدّها بالعرض: عشر مرات | The dial fades; the ten words across light up one by one, numbered; a counter climbs |
| 5 | DOWN · WHOLE WORDS ONLY | وبالطول بعد: عشر | The same for the ten words down |
| 6 | UNDER THE CROWN | ووحدة نسيتوها: تحت التاج | Towards the crown; the printed name is framed; "PRINTED NAME + 1" |
| 7 | 10 + 10 + 1 | المجموع: واحد وعشرين | Every counted word at once; TOTAL 21 |
| 8 | REF. 134300 | أويستر بربتشوال 41، متوفرة عندنا الحين | The whole watch again, hands back, a tag with the name; "IN STOCK NOW" |
| end | | راسلونا بالخاص | Logo, handle, one line |

Text handed to the voice (`python3 tools/voice.py text`), 255 characters. Numbers are written out, the
pauses are written as dots, and the model name is in English so that it is said as English:

> كم مرة مكتوبة رولكس في هالميناء؟ وقّفوا الفيديو وعِدّوا، واكتبوا رقمكم في التعليقات. ثلاثة... اثنين... واحد. نعدّها بالعرض... عشر مرات. وبالطول بعد... عشر. ووحدة نِسيتوها: تحت التاج. المجموع: واحد وعشرين. Oyster Perpetual واحد وأربعين، متوفرة عندنا الحين.

## Facts behind the words

| Claim | Basis |
|---|---|
| The watch: Oyster Perpetual 41, ref. 134300, Oystersteel, "Multicoloured, Jubilee motif" dial | Rolex's page for m134300-0010 |
| 10 across, 10 down, 1 printed: 21 | Counted from Rolex's catalogue image of the dial; see `README.md` for the rule and how the number moves with it |
| "In stock now" | Stated by 365 Luxury on 15 Dec 2026; it must still be true on the day of posting |

Not said, on purpose: the year the dial was launched (sources disagree),
any link to the 2023 "Celebration" dial, anything about the engraving on
the inner bezel ring, a price.

## Open

- The closing line sends people to direct messages, because nobody answers
  comments at present. Somebody has to answer the messages.
- The comment prompt is the point of the reel; the pinned comment should
  repeat the question, not the answer.
