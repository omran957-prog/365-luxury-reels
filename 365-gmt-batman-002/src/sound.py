"""Sound for episode 002: the escapement tick through all 128 beats and three
bezel clicks.  Everything is synthesised here (damped partials plus short
noise bursts).  These are not recordings of a Rolex and are not described as
such anywhere.

    python3 src/sound.py

The synthesis functions are the ones written for episode 001, unchanged, so
the tick and the "dry" bezel click chosen there sound the same in this film.

Sync is by construction: tick n starts at sample n * 6000 (the instant the
seconds hand steps), and each bezel click starts on the sample of the frame
in which the bezel reaches its detent.  The film loops, and the last tick
has finished before the last sample.
"""
from __future__ import annotations

import json
import sys
import zlib
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mechanisms as mech  # noqa: E402

ROOT = mech.ROOT
SR = 48000
BEZEL_DB = 0.0                 # the bezel click is the loudest event: everything else is relative to it
TICK_DB = -5.0                 # a tick at timeline gain 0 dB (same relation to the bezel click as in episode 001)
TOCK_OFFSET_DB = -0.6
PAN_TICK, PAN_TOCK = -0.03, +0.03
PAN_BEZEL = (-0.05, +0.05, -0.05)


# --------------------------------------------------------------------------- #
# helpers and synthesis (from episode 001)
# --------------------------------------------------------------------------- #
def rng_for(seed: int, *tags) -> np.random.Generator:
    """Independent, reproducible random stream for (seed, tags...)."""
    keys = [int(seed) & 0xFFFFFFFF] + [zlib.crc32(str(t).encode()) for t in tags]
    return np.random.default_rng(np.random.SeedSequence(keys))


def lin(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def to_db(x: float) -> float:
    return float(20.0 * np.log10(max(float(x), 1e-12)))


def pan_gains(p: float) -> tuple[float, float]:
    th = (float(np.clip(p, -1.0, 1.0)) + 1.0) * np.pi / 4.0
    return float(np.cos(th)), float(np.sin(th))


_TP_FIR = signal.firwin(64 * 4 + 1, 1.0 / 4, window=("kaiser", 10.0))   # same interpolator as master.py


def true_peak(x: np.ndarray) -> float:
    """Linear true peak (4x polyphase oversampling), never below the sample peak."""
    x = np.asarray(x, dtype=np.float64)
    if x.size == 0:
        return 0.0
    up = signal.resample_poly(x, 4, 1, axis=0, window=_TP_FIR)
    return float(max(np.max(np.abs(up)), np.max(np.abs(x))))


# All filters are CAUSAL (sosfilt, never filtfilt): a causal filter cannot put
# energy in front of a transient, so an asset whose transient starts at sample
# 0 still starts at sample 0 after filtering.
def _hp(x, fc, order=2):
    return signal.sosfilt(signal.butter(order, fc, "highpass", fs=SR, output="sos"), x)


def _lp(x, fc, order=2):
    return signal.sosfilt(signal.butter(order, fc, "lowpass", fs=SR, output="sos"), x)


def _bp(x, lo, hi, order=2):
    return signal.sosfilt(signal.butter(order, [lo, hi], "bandpass", fs=SR, output="sos"), x)


def _fade_out(y: np.ndarray, ms: float) -> np.ndarray:
    n = min(len(y), max(2, int(round(SR * ms * 1e-3))))
    y[-n:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, n)))
    return y


def _unit(y: np.ndarray) -> np.ndarray:
    return y / (np.max(np.abs(y)) + 1e-20)


def modal_ring(n: int, modes) -> np.ndarray:
    """Sum of exponentially damped partials.  modes = [(freq_hz, amplitude, tau_ms), ...].
    Sine phase: every partial starts from zero displacement, as a struck mode does."""
    t = np.arange(n) / SR
    y = np.zeros(n)
    for f, a, tau_ms in modes:
        y += a * np.exp(-t / (tau_ms * 1e-3)) * np.sin(2.0 * np.pi * f * t)
    return y


def contact_burst(n: int, rng: np.random.Generator, tau_ms: float, band, pulse: float = 1.0,
                  noise: float = 1.0) -> np.ndarray:
    """Excitation of a small metal impact: a 3-sample strike pulse (so the very
    first sample is already substantial) plus a fast-decaying band-limited
    noise burst (contact roughness)."""
    t = np.arange(n) / SR
    w = rng.standard_normal(n) * np.exp(-t / (tau_ms * 1e-3))
    w = _unit(_bp(w, band[0], band[1]))
    p = np.zeros(n)
    k = min(n, 3)
    p[:k] = (1.0, 0.55, 0.15)[:k]
    return pulse * p + noise * w


BEZEL_MODES = [(1840, 0.55, 5.5), (2630, 1.00, 5.0), (3420, 0.80, 4.2), (4380, 0.65, 3.4),
               (5300, 0.50, 2.6), (6750, 0.40, 1.9), (9200, 0.22, 0.6)]
ESC_UNLOCK = [(5200, 1.00, 0.50), (7400, 0.60, 0.35)]
ESC_IMPULSE = [(4300, 1.00, 0.70), (6300, 0.70, 0.50), (3300, 0.40, 0.80)]
ESC_DROP = [(3650, 1.00, 1.40), (4900, 0.80, 1.10), (6600, 0.55, 0.80), (7900, 0.30, 0.50),
            (3100, 0.25, 3.00), (4150, 0.15, 2.40)]
ESC_TIMING_MS = {"tick": (0.0, 2.35, 5.60), "tock": (0.0, 2.65, 6.10)}
ESC_AMPS = {"tick": (0.45, 0.62, 1.00), "tock": (0.42, 0.66, 0.92)}
ESC_TOCK_FREQ_SCALE = 1.06

# Bezel click characters.  "original" is the first version; the others are alternatives to audition.
BEZEL_STYLES = {
    "original": "dry, bright click: 7 damped inharmonic partials 1.8-9.2 kHz + 0.45 ms noise burst",
    "solid": "low, heavy click: body partials 0.56-4.6 kHz with short decay, little energy above 5 kHz",
    "dry": "tight ratchet tick: mostly a 1.2 ms band-limited contact burst, almost no ring",
    "two_stage": "spring detent: a faint pre-click as the pawl rides over the tooth, then the seat click 8-10 ms later",
}
BEZEL_SOLID_MODES = [(560, 0.55, 7.0), (840, 0.90, 6.5), (1270, 1.00, 5.5), (1730, 0.75, 4.5),
                     (2380, 0.55, 3.4), (3150, 0.35, 2.4), (4600, 0.15, 1.2)]
BEZEL_DRY_MODES = [(900, 0.35, 2.2), (2100, 0.30, 1.2), (3300, 0.20, 0.8)]
BEZEL_SEAT_MODES = [(1150, 0.70, 4.2), (1680, 1.00, 4.0), (2350, 0.80, 3.4), (3050, 0.55, 2.6),
                    (4100, 0.35, 1.8), (5600, 0.18, 1.0)]
BEZEL_PRECLICK_MODES = [(2900, 1.00, 0.9), (4300, 0.60, 0.7)]
BEZEL_PRECLICK_DB = -20.0


def synth_bezel_detent(seed: int, variant: int, style: str) -> tuple[np.ndarray, dict]:
    if style not in BEZEL_STYLES:
        raise ValueError(f"unknown bezel style {style!r}; choose from {sorted(BEZEL_STYLES)}")
    rng = rng_for(seed, "B_bezel_detent", variant)
    n = int(round(0.045 * SR))
    decay_scale = float(rng.uniform(0.85, 1.15))
    level_db = float(rng.uniform(-1.0, 1.0))

    def jitter(base):
        return [(f * (1.0 + rng.uniform(-0.03, 0.03)), a * (1.0 + rng.uniform(-0.10, 0.10)), tau * decay_scale)
                for f, a, tau in base]

    onset = 0
    if style == "original":
        modes = jitter(BEZEL_MODES)
        y = _unit(modal_ring(n, modes)) + 0.80 * contact_burst(n, rng, tau_ms=0.45, band=(2000.0, 13000.0))
        y = _lp(_hp(y, 1000.0, 4), 16000.0, 2)
    elif style == "solid":
        modes = jitter(BEZEL_SOLID_MODES)
        y = _unit(modal_ring(n, modes)) + 0.55 * contact_burst(n, rng, tau_ms=0.60, band=(900.0, 6000.0))
        y = _lp(_hp(y, 300.0, 2), 9000.0, 2)
    elif style == "dry":
        modes = jitter(BEZEL_DRY_MODES)
        y = 0.45 * _unit(modal_ring(n, modes)) + contact_burst(n, rng, tau_ms=1.2, band=(1200.0, 7000.0))
        y = _lp(_hp(y, 600.0, 2), 11000.0, 2)
    else:                                               # two_stage
        modes = jitter(BEZEL_SEAT_MODES)
        onset = int(round(rng.uniform(8.0, 10.0) * 1e-3 * SR))
        main = _unit(_unit(modal_ring(n, modes)) + 0.70 * contact_burst(n, rng, tau_ms=0.50, band=(1500.0, 9000.0)))
        pre = _unit(_unit(modal_ring(onset, BEZEL_PRECLICK_MODES))
                    + 0.80 * contact_burst(onset, rng, tau_ms=0.30, band=(2500.0, 10000.0)))
        pre = _fade_out(pre, 2.0) * lin(BEZEL_PRECLICK_DB)
        y = np.concatenate([_lp(_hp(pre, 700.0, 2), 13000.0, 2), _lp(_hp(main, 700.0, 2), 13000.0, 2)])
    meta = {"style": style, "level_db": round(level_db, 3), "decay_scale": round(decay_scale, 4),
            "partials_hz": [round(m[0], 1) for m in modes], "onset_sample": onset}
    return _unit(_fade_out(y, 6.0)), meta


def synth_escapement_beat(rng: np.random.Generator, phase: str, vary: bool = True) -> np.ndarray:
    """One beat of a lever escapement: unlock, impulse, drop within ~6 ms (30 ms file).
    The FIRST micro-impact (unlock) is at sample 0 and never moves; only the
    spacing of the later two is jittered."""
    n = int(round(0.030 * SR))
    fscale = (ESC_TOCK_FREQ_SCALE if phase == "tock" else 1.0) * (1.0 + (rng.uniform(-0.012, 0.012) if vary else 0.0))
    y = np.zeros(n)
    for i, (off, amp, modes) in enumerate(zip(ESC_TIMING_MS[phase], ESC_AMPS[phase],
                                              (ESC_UNLOCK, ESC_IMPULSE, ESC_DROP))):
        jit = rng.uniform(-0.08, 0.08) if (vary and i > 0) else 0.0
        d = 0 if i == 0 else int(round((off + jit) * 1e-3 * SR))
        m = n - d
        mm = [(f * fscale * (1.0 + (rng.uniform(-0.005, 0.005) if vary else 0.0)), a, tau) for f, a, tau in modes]
        part = _unit(modal_ring(m, mm)) + 0.55 * contact_burst(m, rng, tau_ms=0.18, band=(3000.0, 10000.0))
        y[d:] += amp * (1.0 + (rng.uniform(-0.06, 0.06) if vary else 0.0)) * part
    y = _lp(_hp(y, 2200.0, 2), 15000.0, 2)
    return _unit(_fade_out(y, 4.0))


# --------------------------------------------------------------------------- #
# mix
# --------------------------------------------------------------------------- #
def _place(bus, y, start, pan, gain):
    gl, gr = pan_gains(pan)
    n = min(len(y), bus.shape[0] - start)
    bus[start:start + n, 0] += y[:n] * gain * gl
    bus[start:start + n, 1] += y[:n] * gain * gr
    return n


def build_mix(tl: dict, prod: dict):
    seed = prod["seed"]
    total = tl["audio"]["total_samples"]
    spf = tl["audio"]["samples_per_frame"]
    bus = np.zeros((total, 2))
    placed = []
    esc = next(e for e in tl["mechanical_events"] if e["kind"] == "escapement")
    spacing = SR // tl["watch_state"]["seconds_hand"]["beats_per_second"]
    for n in range(esc["first_beat_index"], esc["last_beat_index"] + 1):
        start = n * spacing
        phase = "tick" if n % 2 == 0 else "tock"
        rng = rng_for(seed, "F_escapement", n)
        y = synth_escapement_beat(rng, phase)
        shot = next(s for s in tl["shots"] if s["start_frame"] * spf <= start <= s["end_frame"] * spf + spf - 1)
        gain_db = esc["gain_db_by_shot"][str(shot["id"])]
        level = TICK_DB + (TOCK_OFFSET_DB if phase == "tock" else 0.0) + gain_db + float(rng.uniform(-0.4, 0.4))
        n_written = _place(bus, y, start, PAN_TICK if phase == "tick" else PAN_TOCK, lin(level))
        if n_written < len(y):
            raise AssertionError(f"tick {n} runs past the end of the film: the loop would cut it")
        placed.append({"id": f"tick_{n:03d}", "kind": "escapement", "phase": phase, "shot": shot["id"],
                       "start_sample": start, "frame": start / spf, "level_db": round(level, 2)})
    style = prod["sound_design"]["bezel_style"]
    for e in [e for e in tl["mechanical_events"] if e["kind"] == "bezel_detent"]:
        y, meta = synth_bezel_detent(seed, e["variant"], style)
        start = mech.frame_to_sample(tl, e["frame"]) - meta["onset_sample"]
        level = BEZEL_DB + meta["level_db"]
        _place(bus, y, start, PAN_BEZEL[e["variant"] % len(PAN_BEZEL)], lin(level))
        placed.append({"id": e["id"], "kind": "bezel_detent", "style": style, "frame": e["frame"],
                       "start_sample": start, "transient_sample": start + meta["onset_sample"], "level_db": round(level, 2)})
    return bus, placed


def master(bus: np.ndarray, ceiling_dbtp: float):
    """One gain for the whole mix so the true peak sits on the ceiling.  No
    compression or limiting: the transients keep their shape."""
    tp = max(true_peak(bus[:, 0]), true_peak(bus[:, 1]))
    g = lin(ceiling_dbtp) / tp
    return bus * g, to_db(g)


def main():
    tl, prod = mech.load_timeline(), mech.load_production()
    bus, placed = build_mix(tl, prod)
    out, gain_db = master(bus, prod["mastering"]["true_peak_dbtp_max"])
    path = ROOT / "output" / prod["output"]["wav_name"]
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), out, SR, subtype="PCM_24")
    back, sr = sf.read(str(path))
    tp = max(true_peak(back[:, 0]), true_peak(back[:, 1]))
    rep = {"file": str(path.relative_to(ROOT)), "sample_rate": sr, "samples": int(back.shape[0]),
           "duration_s": back.shape[0] / sr, "true_peak_dbtp": round(to_db(tp), 3), "master_gain_db": round(gain_db, 3),
           "ticks": sum(1 for p in placed if p["kind"] == "escapement"),
           "bezel_clicks": [p for p in placed if p["kind"] == "bezel_detent"],
           "source": "procedural synthesis in src/sound.py; not recordings, not generated by an AI service, "
                     "and not listened to by the program that made them",
           "events": placed}
    assert back.shape[0] == tl["audio"]["total_samples"], "mix length differs from the film"
    assert rep["true_peak_dbtp"] <= prod["mastering"]["true_peak_dbtp_max"] + 0.05, "true peak over the ceiling"
    q = ROOT / "quality_control"
    q.mkdir(exist_ok=True)
    (q / "sound_report.json").write_text(json.dumps(rep, indent=1) + "\n")
    print(f"[sound] {rep['file']}  {rep['duration_s']:.3f} s  true peak {rep['true_peak_dbtp']} dBTP  "
          f"{rep['ticks']} ticks, {len(rep['bezel_clicks'])} bezel clicks ({prod['sound_design']['bezel_style']})")


if __name__ == "__main__":
    main()
