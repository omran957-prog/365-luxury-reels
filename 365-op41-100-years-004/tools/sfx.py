"""Sound effects for the film, made entirely in code.

    python3 tools/sfx.py        build/timeline.json  ->  assets/audio/sfx.wav (48 kHz, two channels)

Every sound here is arithmetic: filtered noise, sine tones and envelopes, placed on the film's cue times.
Nothing is a recording.  None of it is the sound of a real Rolex, of real water or of a real stamp, and it
must not be described as such.  The levels are low on purpose: the effects sit under the voice.

    paper     short noise ticks while the paper flaps fall over the words at 6, and again while they lift
    glass     one small tick when the loupe lands
    reveal    a soft two-note bell when 100 YEARS is uncovered
    crown     a few ratchet clicks while the crown turns, a low knock when it seats
    water     a swell as the water rises, a muffled bed with a few bubbles while the watch is under,
              a thinning hiss as it drains
    years     small ticks while 1926 rolls to 2026
    stamp     a dull knock when the tag is stamped
    keys      three key ticks as 100 is typed, a rising blip on send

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
        self.rng = np.random.default_rng(134303)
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

    # the same times the picture uses (src/film.js, ctx.T)
    loupe_land = S["s3"]["t0"] - 0.30
    flip1_0, flip1_land = C["swiss"] - 0.39, C["swiss"] + 0.04
    flip2_land = C["hundred"] + 0.10
    flip2_0 = max(S["s4"]["t0"] + 0.1, flip2_land - 0.67)
    screw0 = C["seal"] + 0.08
    seat = C["seal"] + 0.52 * (C["water"] - C["seal"])
    water0 = C["water"] - 0.25
    drain0 = S["s6"]["t0"] - 0.2
    stamp = S["s6"]["t0"] + 1.0
    fly_land = C["word"] + 0.14
    send = C["send"] + 0.25

    b.put(loupe_land, b.tick(0.03, 2500, 9000), -27, 0.15, "glass tick (loupe lands)")

    for i in range(10):                                  # flaps fall, left to right
        b.put(flip1_0 + (flip1_land - flip1_0) * i / 9, b.tick(), -27, -0.35 + 0.07 * i, "paper tick (flap falls)" if i == 0 else "")
    for i in range(10):                                  # flaps lift
        b.put(flip2_0 + (flip2_land - flip2_0) * i / 9, b.tick(0.014, 2500, 8000), -30, -0.35 + 0.07 * i, "paper tick (flap lifts)" if i == 0 else "")
    b.put(flip2_land, b.bell(), -22, 0.0, "bell (100 YEARS uncovered)")
    b.put(flip2_land + 0.09, b.bell(1975.5, 0.9), -27, 0.0)

    k = 6
    for i in range(k):                                   # crown ratchet, slowing
        b.put(screw0 + (seat - screw0) * (i / k) ** 0.8, b.tick(0.010, 900, 4000), -28, 0.4, "crown click" if i == 0 else "")
    b.put(seat, b.knock(120, 0.16), -22, 0.4, "crown seats")

    # water: swell, muffled bed, drain
    rise = 1.25
    n = int(rise * SR)
    u = np.linspace(0, 1, n)
    swell = onepole_lp(b.noise(rise), 300 + 3200 * np.sin(np.pi * u) ** 2) * np.sin(np.pi * u ** 0.7) ** 1.3
    b.put(water0, swell / np.abs(swell).max(), -20, 0.0, "water swell")
    bed_d = max(0.2, drain0 - (water0 + 0.5))
    n = int(bed_d * SR)
    brown = onepole_lp(onepole_lp(b.noise(bed_d), 260), 260)
    env = np.minimum(1, np.minimum(np.arange(n) / (0.5 * SR), (n - np.arange(n)) / (0.25 * SR)))
    wob = 1 + 0.25 * np.sin(2 * np.pi * 0.7 * np.arange(n) / SR)
    b.put(water0 + 0.5, brown / np.abs(brown).max() * env * wob, -24, 0.0, "underwater bed")
    for i in range(9):                                   # a few bubbles
        tb = water0 + 0.7 + (bed_d - 0.3) * b.rng.random()
        f = 380 + 500 * b.rng.random()
        b.put(tb, b.blip(f, f * 1.9, 0.05 + 0.04 * b.rng.random()), -31, b.rng.uniform(-0.5, 0.5), "bubble" if i == 0 else "")
    n = int(0.9 * SR)
    u = np.linspace(0, 1, n)
    x = b.noise(0.9)
    drain = (onepole_lp(x, 5000) - onepole_lp(x, 300 + 2500 * u)) * (1 - u) ** 1.6 * np.minimum(1, u * 12)
    b.put(drain0, drain / np.abs(drain).max(), -25, 0.0, "water drains")

    for i in range(5):                                   # the year rolls
        b.put(C["yrs"] - 0.25 + 0.07 * i, b.tick(0.012, 1200, 4500), -31, 0.0, "year tick" if i == 0 else "")
    b.put(C["yrs"] + 0.12, b.tick(0.02, 800, 3000), -26, 0.0, "year locks")

    b.put(stamp, b.knock(85, 0.25), -21, 0.3, "stamp")
    for i in range(3):                                   # 1, 0, 0
        b.put(fly_land - 0.30 + 0.13 * i, b.tick(0.012, 1500, 6000), -27, -0.1, "key tick" if i == 0 else "")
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
