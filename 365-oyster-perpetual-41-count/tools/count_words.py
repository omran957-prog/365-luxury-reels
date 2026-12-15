"""Counts how many times ROLEX is written in the motif of the dial, and writes assets/dial_words.json.

    python3 tools/count_words.py

Two counts are made and must agree:
    1. from the rule the grid follows (letter = ROLEX[(column + row) mod 5])
    2. from the letters fitted to the pixels of Rolex's image, square by square ("fit" in dial_tiles.json)

What counts as a word
    five squares in a row reading R, O, L, E, X from left to right ("across") or from top to bottom ("down"),
    every one of them whole to the eye: at least WHOLE of its square lies on the dial.
    A word that loses a letter, or part of one, at the edge of the dial is not counted; it is listed as "cut".
    Hour markers, the crown and the lettering sit on top of the motif and do not remove a word.
"""
from __future__ import annotations

import json
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WHOLE = 0.95
LETTERS = "ROLEX"


def on_dial(r: int, c: int, radius: float, n: int = 400) -> float:
    """Share of the square (row r, column c) that lies inside the dial."""
    v = (np.arange(n) + 0.5) / n
    x, y = np.meshgrid(c + v, r + v)
    return float((np.hypot(x, y) <= radius).mean())


def words(letter_of, radius: float) -> list[dict]:
    out = []
    for way in ("across", "down"):
        for line in range(-6, 6):
            for start in range(-6, 2):
                cells = [(line, start + k) if way == "across" else (start + k, line) for k in range(5)]
                if any(letter_of(r, c) != LETTERS[k] for k, (r, c) in enumerate(cells)):
                    continue
                share = [on_dial(r, c, radius) for r, c in cells]
                out.append({"way": way, "line": line, "start": start, "least_whole_letter": round(min(share), 3),
                            "letters_on_dial": [round(s, 3) for s in share]})
    return out


def main() -> None:
    d = json.load(open(os.path.join(ROOT, "assets", "dial_tiles.json")))
    radius = d["radius_in_squares"]
    fit = {(t["r"], t["c"]): t["fit"] for t in d["tiles"]}
    by_rule = words(lambda r, c: LETTERS[(c + r) % 5], radius)
    by_fit = words(lambda r, c: fit.get((r, c)), radius)

    counted = [w for w in by_rule if w["least_whole_letter"] >= WHOLE]
    cut = [w for w in by_rule if 0.3 <= w["least_whole_letter"] < WHOLE]
    counted_fit = [w for w in by_fit if w["least_whole_letter"] >= WHOLE]
    key = lambda w: (w["way"], w["line"], w["start"])
    assert sorted(map(key, counted)) == sorted(map(key, counted_fit)), "the two counts disagree"

    for way in ("across", "down"):
        print(f"{way}:")
        for w in by_rule:
            if w["way"] == way and w["least_whole_letter"] >= 0.3:
                mark = "counted" if w["least_whole_letter"] >= WHOLE else "cut    "
                what = "row" if way == "across" else "column"
                print(f"   {mark}  {what} {w['line']:+d}, from {w['start']:+d}   least whole letter {w['least_whole_letter'] * 100:5.1f} %")
    n_across = sum(w["way"] == "across" for w in counted)
    n_down = sum(w["way"] == "down" for w in counted)
    print(f"across {n_across}   down {n_down}   printed under the crown 1   total {n_across + n_down + 1}")
    print(f"second count, from the letters fitted to the image: across {sum(w['way'] == 'across' for w in counted_fit)}, down {sum(w['way'] == 'down' for w in counted_fit)}")
    for lim in (0.999, 0.9, 0.8, 0.7):
        k = sum(w["least_whole_letter"] >= lim for w in by_rule)
        print(f"   if a letter had to be {lim * 100:.0f} % on the dial: {k} in the motif, {k + 1} with the printed name")
    json.dump({"whole_means": WHOLE, "across": n_across, "down": n_down, "printed_name": 1, "total": n_across + n_down + 1,
               "counted": counted, "cut_at_the_edge": cut}, open(os.path.join(ROOT, "assets", "dial_words.json"), "w"), indent=1)
    print("wrote assets/dial_words.json")


if __name__ == "__main__":
    main()
