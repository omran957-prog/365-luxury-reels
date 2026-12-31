"""Sound effects for the film, made entirely in code.

    python3 tools/sfx.py        build/timeline.json  ->  assets/audio/sfx.wav (48 kHz, two channels)

Every sound here is arithmetic: filtered noise, sine tones and envelopes, placed on the film's cue times.
Nothing is a recording and none of it is the sound of a real watch.  The levels are low on purpose: the effects
sit under the voice.

    shimmer   a soft rising hiss with a bell while a drawing turns into metal (his watch, then hers)
    slide     a short whoosh as her outline slides in, a low knock when it bumps his watch
    sizes     a tick when each size label pops; a small rising blip for the heart
    bezels    three small bells while the two bezels sparkle
    keys      a key tick per letter as the word is typed, a rising blip on send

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
    enter, bump = C["me"] - 0.22, C["me"] + 0.20
    fill, fill_d = C["dj"] - 0.05, max(0.9, C["two"] + 0.35 - C["dj"])
    glint, typ, send = C["same"], C["word"] - 0.05, C["send"] + 0.3

    def shimmer(d: float) -> np.ndarray:
        n = int(d * SR)
        u = np.linspace(0, 1, n)
        x = band(b.noise(d), 2500, 4000 + 6000 * u) * np.sin(np.pi * u) ** 1.5
        return x / np.abs(x).max()

    b.put(0.05, shimmer(ink_end - 0.05), -30, 0.2, "shimmer (his watch turns to metal)")
    b.put(ink_end - 0.1, b.bell(1568.0, 0.9), -27, 0.2, "bell (his watch is real)")

    n = int((bump - enter) * SR)
    u = np.linspace(0, 1, n)
    wh = onepole_lp(b.noise(bump - enter), 500 + 3500 * u ** 2) * u ** 1.6
    b.put(enter, wh / np.abs(wh).max(), -24, -0.5, "whoosh (her outline slides in)")
    b.put(bump, b.knock(140, 0.2), -20, -0.15, "knock (it bumps his watch)")

    b.put(fill, shimmer(fill_d), -29, -0.3, "shimmer (her watch turns to metal)")
    b.put(fill + fill_d - 0.1, b.bell(2093.0, 0.9), -27, -0.3, "bell (her watch is real)")

    b.put(C["big"] + 0.22, b.tick(0.02, 1500, 6000), -26, 0.3, "tick (41 mm label)")
    b.put(C["small"] + 0.22, b.tick(0.02, 1800, 7000), -26, -0.3, "tick (31 mm label)")
    b.put(C["small"] + 0.32, b.blip(660, 990, 0.14), -28, -0.2, "blip (heart)")

    for i, (dt, f, pan) in enumerate(((0.05, 2637.0, 0.3), (0.17, 3136.0, -0.3), (0.55, 3520.0, 0.3))):
        b.put(glint + dt, b.bell(f, 0.7), -29, pan, "bells (bezels sparkle)" if i == 0 else "")

    for i in range(len(tl["keyword"])):
        b.put(typ + 0.11 * i, b.tick(0.012, 1500, 6000), -27, -0.1, "key tick" if i == 0 else "")
    b.put(send, b.blip(700, 1400, 0.11), -25, 0.2, "send blip")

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
