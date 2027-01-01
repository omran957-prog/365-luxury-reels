"""Sound effects for the film, made entirely in code.

    python3 tools/sfx.py        build/timeline.json  ->  assets/audio/sfx.wav (48 kHz, two channels)

Every sound here is arithmetic: filtered noise, sine tones and envelopes, placed on the film's cue times.
Nothing is a recording and none of it is the sound of a real watch.  The levels are low on purpose: the effects
sit under the voice.

    shimmer   a soft rising hiss with a bell while a drawing turns into metal (each watch)
    stamps    a low knock when a stamp lands
    cards     a tick when a card, the line or a tag pops; a small rising blip for the verdict
    slide     a short whoosh as the second watch slides in
    keys      a key tick per letter as the guess is typed, a rising blip on send

Nobody has listened to the result.
"""
from __future__ import annotations

import json
import os
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 48000
OUT = os.path.join(ROOT, "assets", "audio", "sfx.wav")


def db(x: float) -> float:
    return 10 ** (x / 20)


def onepole_lp(x: np.ndarray, hz) -> np.ndarray:
    """One-pole low-pass; hz may be a number or an array (a sweep)."""
    a = 1 - np.exp(-2 * np.pi * np.broadcast_to(np.asarray(hz, float), x.shape) / SR)
    y = np.empty_like(x)
    s = 0.0
    for i in range(len(x)):
        s += a[i] * (x[i] - s)
        y[i] = s
    return y


def band(x: np.ndarray, lo: float, hi) -> np.ndarray:
    return onepole_lp(x, hi) - onepole_lp(x, lo)


class Bed:
    def __init__(self, length: float):
        self.n = int(length * SR)
        self.l = np.zeros(self.n)
        self.r = np.zeros(self.n)
        self.rng = np.random.default_rng(126334)
        self.log: list[tuple[float, str]] = []

    def put(self, t: float, s: np.ndarray, gain_db: float, pan: float = 0.0, name: str = "") -> None:
        i = int(t * SR)
        if i < 0 or i >= self.n:
            return
        s = s[: self.n - i] * db(gain_db)
        self.l[i:i + len(s)] += s * np.sqrt(0.5 * (1 - pan))* np.sqrt(2)
        self.r[i:i + len(s)] += s * np.sqrt(0.5 * (1 + pan))* np.sqrt(2)
        if name:
            self.log.append((round(t, 2), name))

    def noise(self, d: float) -> np.ndarray:
        return self.rng.standard_normal(int(d * SR))

    # ---- the sounds ----
    def tick(self, d=0.018, lo=1800.0, hi=6500.0) -> np.ndarray:
        x = band(self.noise(d), lo, hi)
        return x * np.exp(-np.linspace(0, 7, len(x))) / (np.abs(x).max() + 1e-9)

    def knock(self, f=95.0, d=0.22) -> np.ndarray:
        t = np.arange(int(d * SR)) / SR
        body = np.sin(2 * np.pi * (f + 60 * np.exp(-t * 40)) * t) * np.exp(-t * 22)
        click = np.zeros_like(t)
        c = self.tick(0.012, 600, 3000)
        click[: len(c)] = c * 0.5
        return body + click

    def bell(self, f=1318.5, d=1.1) -> np.ndarray:
        t = np.arange(int(d * SR)) / SR
        x = (np.sin(2 * np.pi * f * t) * np.exp(-t * 4.2) + 0.55 * np.sin(2 * np.pi * f * 1.5 * t) * np.exp(-t * 5.5)
             + 0.18 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 9))
        x[: int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
        return x / np.abs(x).max()

    def blip(self, f0: float, f1: float, d: float) -> np.ndarray:
        t = np.arange(int(d * SR)) / SR
        f = f0 + (f1 - f0) * (t / d) ** 0.7
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / d) ** 1.5
        return x


def main() -> int:
    tl = json.load(open(os.path.join(ROOT, "build", "timeline.json"), encoding="utf-8"))
    C = tl["cues"]
    S = {s["id"]: s for s in tl["scenes"]}
    b = Bed(tl["duration"])

    # the same times the picture uses (src/film.js, T)
    ink_end = -1.25 + 2.6
    three, fill, fill_d = S["s2"]["t0"] - 0.35, C["first"] - 0.1, 1.1
    wide = S["s6"]["t0"] - 0.3
    typ = C["write"] + 0.55
    send = typ + len(tl["keyword"]) * 0.11 + 0.35

    def shimmer(d: float) -> np.ndarray:
        n = int(d * SR)
        u = np.linspace(0, 1, n)
        x = band(b.noise(d), 2500, 4000 + 6000 * u) * np.sin(np.pi * u) ** 1.5
        return x / np.abs(x).max()

    def whoosh(at: float, pan: float, name: str) -> None:
        n = int(0.75 * SR)
        u = np.linspace(0, 1, n)
        wh = onepole_lp(b.noise(0.75), 500 + 3500 * u ** 2) * np.sin(np.pi * u) ** 1.2
        b.put(at, wh / np.abs(wh).max(), -26, pan, name)

    b.put(0.05, shimmer(ink_end - 0.05), -30, 0.0, "shimmer (the first watch turns to metal)")
    b.put(ink_end - 0.1, b.bell(1568.0, 0.9), -27, 0.0, "bell (it is real)")
    for i in range(2):
        b.put(C["q"] + 0.3 + i * 0.4, b.tick(0.02, 1300, 5000), -25, -0.2 + 0.4 * i, "tick (a wish crossed out)" if i == 0 else "")
    for i in range(3):
        b.put(C["q"] + 1.1 + i * 0.42, b.tick(0.015, 1800, 7000), -27, 0.0, "tick (the count of years)" if i == 0 else "")
    b.put(C["now"] + 0.45, b.blip(660, 990, 0.14), -25, 0.0, "blip (the wish is ticked)")
    whoosh(three, 0.0, "whoosh (out to three watches)")
    b.put(fill, shimmer(fill_d + 0.35), -30, 0.0, "shimmer (the other two turn to metal)")
    for i, (scene, pan) in enumerate((("s3", -0.4), ("s4", 0.0), ("s5", 0.4))):
        whoosh(S[scene]["t0"] - 0.3, pan, "whoosh (to the next watch)" if i == 0 else "")
    for i, (cue, pan) in enumerate((("op", -0.3), ("dj", 0.0), ("sub", 0.3))):
        b.put(C[cue] + 0.45, b.tick(0.02, 1500, 6000), -26, pan, "tick (the name)" if i == 0 else "")
    whoosh(wide, 0.0, "whoosh (back to all three)")
    for i in range(len(tl["keyword"])):
        b.put(typ + 0.11 * i, b.tick(0.012, 1500, 6000), -27, -0.1, "key tick" if i == 0 else "")
    b.put(send, b.blip(700, 1400, 0.11), -25, 0.2, "send blip")
    b.put(C["deliver"] + 0.55, b.knock(150, 0.2), -20, 0.0, "knock (the stamp: within three days)")

    st = np.stack([b.l, b.r], axis=1)
    peak = float(np.abs(st).max())
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with wave.open(OUT, "w") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(st, -1, 1) * 32767).astype(np.int16).tobytes())
    json.dump({"made_by": "tools/sfx.py (synthesised in code; no recordings)", "peak_dbfs": round(20 * np.log10(peak), 1),
               "events": b.log}, open(os.path.join(ROOT, "build", "sfx_report.json"), "w"), indent=1)
    print(f"wrote {os.path.relpath(OUT, ROOT)}  {len(st) / SR:.2f} s  peak {20 * np.log10(peak):.1f} dBFS  {len(b.log)} kinds of event")
    for t, name in b.log:
        print(f"  {t:6.2f}  {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
