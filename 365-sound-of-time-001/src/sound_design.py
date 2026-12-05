#!/usr/bin/env python3
"""Sound design for THE SOUND OF TIME 001: procedural TEMPORARY assets,
sample-accurate assembly of the 15 s mix, and the Higgsfield conform path.

Everything synthesised here is a PROCEDURAL STAND-IN (modal synthesis: damped
partials + short noise bursts).  Nothing in this file has been listened to;
all statements about the audio are statements about what was synthesised and
what was measured.

Event timing comes exclusively from `mechanisms.py` / `config/timeline.json`.

    python3 src/sound_design.py [--source temporary|higgsfield|auto] [--seed N]
    python3 src/sound_design.py --selftest          # unit tests, writes only to a temp dir

Outputs
    assets/audio/temporary/*.wav + manifest.json    six temporary assets (always procedural)
    assets/audio/final/mix_premaster.wav            32-bit float, 48 kHz, stereo, 720000 samples
    assets/audio/final/event_placement.json         every placed event / click / tick
    assets/audio/final/conformed_higgsfield/        only when generated files were used
"""
from __future__ import annotations

import os
import argparse
import json
import math
import struct
import subprocess
import sys
import tempfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal
from scipy.ndimage import maximum_filter1d, median_filter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mechanisms as mech  # noqa: E402

ROOT = mech.ROOT
AUDIO_DIR = ROOT / "assets" / "audio"
TEMP_DIR = AUDIO_DIR / "temporary"
HIGGS_DIR = AUDIO_DIR / "higgsfield"
FINAL_DIR = AUDIO_DIR / "final"

SR = 48000
PROCEDURAL = "procedural"
HIGGSFIELD = "higgsfield"

# Pre-master reference: true peak (per channel) of the safety catch.
REF_PEAK_DBTP = -6.0

# Peak level of every element relative to the safety catch (dB, true peak of
# the louder channel after panning).
LEVEL_DB = {
    "safety_catch": 0.0,
    "clasp_fold": -4.0,
    "bezel_detent": -6.0,          # +/- 1 dB per variant
    "crown_click": -12.0,          # click at mean stroke speed; scaled gently by speed
    "crown_friction": -30.0,
    "bracelet_articulation": -16.0,
    "escapement": -11.0,           # "tick" in shot 4; timeline gain_db per shot is added
}
TOCK_OFFSET_DB = -0.6

# Constant-power pan positions, -1 (left) .. +1 (right).
PAN = {
    "crown": +0.18,
    "bezel": (-0.05, +0.05, -0.05, +0.05),
    "bracelet": -0.15,
    "clasp": -0.08,
    "safety": 0.0,
    "tick": -0.03,
    "tock": +0.03,
}

ESCAPEMENT_RAMP_SAMPLES = 480      # 10 ms equal-power ramp ending on each shot boundary

HIGGSFIELD_STEMS = {
    "A": "A_crown_winding",
    "B": "B_bezel_detent",
    "C": "C_bracelet_articulation",
    "D": "D_clasp_fold",
    "E": "E_safety_catch",
    "F": "F_escapement",
}
AUDIO_EXTS = (".wav", ".mp3", ".flac", ".m4a", ".ogg", ".aac")


# --------------------------------------------------------------------------- #
# small helpers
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


@dataclass
class OneShot:
    name: str
    audio: np.ndarray                 # mono, float64, unit sample peak
    onset_sample: int = 0             # index of the sync transient inside `audio`
    source: str = PROCEDURAL
    description: str = ""
    meta: dict = field(default_factory=dict)


# --------------------------------------------------------------------------- #
# A. procedural synthesis
# --------------------------------------------------------------------------- #
# (frequency Hz, relative amplitude, decay time-constant ms)
RATCHET_MODES = [(3350, 0.75, 0.90), (4700, 1.00, 0.80), (6200, 0.80, 0.60), (7700, 0.45, 0.45),
                 (8900, 0.18, 0.30)]

BEZEL_MODES = [(1840, 0.55, 5.5), (2630, 1.00, 5.0), (3420, 0.80, 4.2), (4380, 0.65, 3.4),
               (5300, 0.50, 2.6), (6750, 0.40, 1.9), (9200, 0.22, 0.6)]

LINK_MODES = [(2350, 1.00, 3.8), (3180, 0.80, 3.2), (4120, 0.70, 2.6), (5400, 0.45, 2.0),
              (6900, 0.25, 1.4)]

CLASP_MODES = [(1230, 0.70, 10.0), (1720, 1.00, 11.0), (2260, 0.85, 9.0), (2840, 0.70, 7.5),
               (3350, 0.55, 6.0), (3980, 0.50, 5.0), (4650, 0.35, 4.0), (5300, 0.20, 3.0),
               (7000, 0.20, 0.9), (9500, 0.12, 0.5)]
CLASP_PRETICK_MODES = [(3150, 1.00, 1.1), (4700, 0.70, 0.8), (6400, 0.40, 0.5)]
CLASP_PRETICK_LEAD_MS = 21.0
CLASP_PRETICK_DB = -19.0

SAFETY_MODES = [(930, 0.45, 18.0), (1410, 0.75, 20.5), (1985, 1.00, 18.5), (2022, 0.45, 17.0),
                (2470, 0.70, 15.0), (3120, 0.85, 12.5), (3168, 0.35, 11.5), (3650, 0.45, 10.0),
                (4380, 0.60, 8.5), (5150, 0.40, 6.5), (5900, 0.30, 5.5),
                (7600, 0.30, 1.4), (9800, 0.20, 0.8), (12400, 0.12, 0.45)]
SAFETY_BOUNCES = ((0.85, 0.34), (1.90, 0.14))      # (delay ms, relative strength) inside 2 ms

ESC_UNLOCK = [(5200, 1.00, 0.50), (7400, 0.60, 0.35)]
ESC_IMPULSE = [(4300, 1.00, 0.70), (6300, 0.70, 0.50), (3300, 0.40, 0.80)]
ESC_DROP = [(3650, 1.00, 1.40), (4900, 0.80, 1.10), (6600, 0.55, 0.80), (7900, 0.30, 0.50),
            (3100, 0.25, 3.00), (4150, 0.15, 2.40)]
ESC_TIMING_MS = {"tick": (0.0, 2.35, 5.60), "tock": (0.0, 2.65, 6.10)}
ESC_AMPS = {"tick": (0.45, 0.62, 1.00), "tock": (0.42, 0.66, 0.92)}
ESC_TOCK_FREQ_SCALE = 1.06


def synth_ratchet_click(rng: np.random.Generator, speed: float = 1.0, vary: bool = True) -> np.ndarray:
    """One fine ratchet click (6 ms).  `speed` (1 = mean stroke speed) tilts the
    partials gently towards the top for a faster stroke."""
    n = int(round(0.006 * SR))
    s = float(np.clip(speed, 0.4, 2.4))
    fj = 1.0 + (rng.uniform(-0.015, 0.015) if vary else 0.0)
    modes = []
    for f, a, tau in RATCHET_MODES:
        tilt = s ** (0.35 * np.log2(f / 4700.0))
        aj = 1.0 + (rng.uniform(-0.08, 0.08) if vary else 0.0)
        fm = 1.0 + (rng.uniform(-0.006, 0.006) if vary else 0.0)
        modes.append((f * fj * fm, a * tilt * aj, tau))
    y = _unit(modal_ring(n, modes)) + 0.70 * contact_burst(n, rng, tau_ms=0.22, band=(3000.0, 9000.0))
    y = _lp(_hp(y, 2000.0, 4), 12000.0, 2)
    return _unit(_fade_out(y, 1.5))


def click_level_db(speed: float) -> float:
    """Gentle level law for a ratchet click: +/-1.25 dB around the mean-speed click."""
    return float(np.clip(1.0 * np.log2(max(speed, 1e-6)), -1.25, 1.25))


def stroke_speed_curve(tl: dict, event: dict, n: int) -> np.ndarray:
    """Crown angular speed (deg/s) over a winding stroke at sample resolution,
    differentiated from mechanisms.crown_angle (the picture's own curve)."""
    spf = tl["audio"]["samples_per_frame"]
    step = 48
    idx = np.arange(0, n + step, step)
    ang = np.array([mech.crown_angle(tl, float(event["frame"] + i / spf)) for i in idx])
    spd = np.gradient(ang, idx / SR)
    return np.maximum(np.interp(np.arange(n), idx, spd), 0.0)


def synth_friction_bed(tl: dict, event: dict, rng: np.random.Generator) -> np.ndarray:
    """Fine friction bed spanning one stroke (event frame .. frame + duration).
    Band-limited noise with a slow grain, envelope following crown speed.
    Starts abruptly at sample 0 (motion onset) and reaches zero on the last sample."""
    s0 = mech.frame_to_sample(tl, event["frame"])
    s1 = mech.frame_to_sample(tl, event["frame"] + event["duration_frames"])
    n = s1 - s0
    spd = stroke_speed_curve(tl, event, n)
    spd = spd / (spd.max() + 1e-20)
    env = 0.30 + 0.70 * spd ** 0.6
    rel = min(n, int(round(0.020 * SR)))
    env[-rel:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, rel)))
    run_in = 2048                                       # settle the filters before sample 0
    w = _bp(rng.standard_normal(n + run_in), 2800.0, 9000.0)[run_in:]
    grain = _lp(rng.standard_normal(n + run_in), 450.0)[run_in:]
    grain = grain / (grain.std() + 1e-20)
    w = w * np.clip(1.0 + 0.45 * grain, 0.2, 2.2)
    return _unit(w * env)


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


def bezel_style() -> str:
    """Which bezel click to synthesise: SOT_BEZEL_STYLE (for auditions), else production.json, else the original."""
    style = os.environ.get("SOT_BEZEL_STYLE") or mech.load_production().get("sound_design", {}).get("bezel_style", "original")
    if style not in BEZEL_STYLES:
        raise ValueError(f"unknown bezel style {style!r}; choose from {sorted(BEZEL_STYLES)}")
    return style


def synth_bezel_detent(seed: int, variant: int, style: str | None = None) -> tuple[np.ndarray, dict]:
    style = style or bezel_style()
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


def synth_bracelet_articulation(seed: int) -> tuple[np.ndarray, dict]:
    rng = rng_for(seed, "C_bracelet_articulation")
    n = int(round(0.230 * SR))
    count = 7
    gaps = rng.uniform(16.0, 44.0, size=count - 1)
    gaps[0] = max(gaps[0], 30.0)                        # keep the first contact isolated
    if gaps.sum() > 196.0:
        gaps[1:] *= (196.0 - gaps[0]) / gaps[1:].sum()
    times_ms = np.concatenate([[0.0], np.cumsum(gaps)])
    levels = rng.uniform(-9.0, -1.0, size=count)
    levels[0] = -2.0
    levels[int(rng.integers(2, count - 1))] = 0.0
    y = np.zeros(n)
    for tm, lv in zip(times_ms, levels):
        d = int(round(tm * 1e-3 * SR))
        m = n - d
        fj = 1.0 + rng.uniform(-0.07, 0.07)             # a different link each time
        modes = [(f * fj, a * rng.uniform(0.5, 1.2), tau) for f, a, tau in LINK_MODES]
        exc = _lp(contact_burst(m, rng, tau_ms=0.50, band=(1800.0, 8000.0)), 7000.0)   # soft contact
        y[d:] += lin(lv) * (_unit(modal_ring(m, modes)) + 0.45 * exc)
    y = _lp(_hp(y, 1400.0, 2), 12000.0, 2)
    meta = {"contacts": count, "contact_times_ms": [round(float(v), 2) for v in times_ms],
            "contact_levels_db": [round(float(v), 2) for v in levels]}
    return _unit(_fade_out(y, 10.0)), meta


def synth_clasp_fold(seed: int) -> tuple[np.ndarray, int, dict]:
    """Two-stage engagement.  Returns (audio, onset_sample_of_MAIN_click, meta)."""
    rng = rng_for(seed, "D_clasp_fold")
    lead = int(round(CLASP_PRETICK_LEAD_MS * 1e-3 * SR))
    n_main = int(round(0.095 * SR))
    main = _unit(modal_ring(n_main, CLASP_MODES)) + 0.85 * contact_burst(n_main, rng, tau_ms=0.45,
                                                                         band=(1500.0, 12000.0))
    main = _unit(_fade_out(_lp(_hp(main, 600.0, 4), 16000.0, 2), 10.0))
    n_pre = int(round(0.005 * SR))
    pre = _unit(modal_ring(n_pre, CLASP_PRETICK_MODES)) + 0.6 * contact_burst(n_pre, rng, tau_ms=0.20,
                                                                              band=(2500.0, 10000.0))
    pre = _unit(_fade_out(_lp(_hp(pre, 1800.0, 2), 14000.0, 2), 1.5))
    y = np.zeros(lead + n_main)
    y[:n_pre] += lin(CLASP_PRETICK_DB) * pre
    y[lead:] += main
    meta = {"pre_tick_lead_ms": CLASP_PRETICK_LEAD_MS, "pre_tick_level_db_re_main": CLASP_PRETICK_DB}
    return _unit(y), lead, meta


def synth_safety_catch(seed: int) -> tuple[np.ndarray, dict]:
    rng = rng_for(seed, "E_safety_catch")
    n = int(round(0.165 * SR))
    h = modal_ring(n, SAFETY_MODES)
    ring = h.copy()
    bursts = contact_burst(n, rng, tau_ms=0.40, band=(1500.0, 14000.0))
    for d_ms, a in SAFETY_BOUNCES:                      # spring micro-bounces: density, not a flam
        d = int(round(d_ms * 1e-3 * SR))
        ring[d:] += a * h[:n - d]
        bursts[d:] += a * contact_burst(n - d, rng, tau_ms=0.30, band=(1500.0, 14000.0))
    y = _unit(ring) + 0.95 * bursts
    y = _lp(_hp(y, 500.0, 4), 16000.0, 2)
    meta = {"micro_bounces_ms": [b[0] for b in SAFETY_BOUNCES], "lowest_partial_hz": SAFETY_MODES[0][0]}
    return _unit(_fade_out(y, 12.0)), meta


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
# measurements used for the manifest (numbers, not listening)
# --------------------------------------------------------------------------- #
def describe_audio(y: np.ndarray, onset: int = 0) -> dict:
    seg = np.asarray(y[onset:], dtype=np.float64)
    pk = float(np.max(np.abs(seg)))
    nfft = 1 << int(np.ceil(np.log2(max(len(seg), 8192))))
    spec = np.abs(np.fft.rfft(seg, n=nfft)) ** 2
    freqs = np.fft.rfftfreq(nfft, 1.0 / SR)
    tot = float(spec.sum()) + 1e-30

    def frac(lo, hi):
        return float(spec[(freqs >= lo) & (freqs < hi)].sum() / tot)

    env = maximum_filter1d(np.abs(seg), size=48, mode="constant")

    def decay_ms(down_db):
        idx = np.nonzero(env >= pk * lin(-down_db))[0]
        return round(float(idx[-1]) / SR * 1000.0, 2) if len(idx) else 0.0

    first = int(np.argmax(np.abs(seg) >= 0.25 * pk))
    return {
        "spectral_centroid_hz": round(float((freqs * spec).sum() / tot), 0),
        "energy_fraction_below_500hz": round(frac(0, 500), 6),
        "energy_fraction_500_2000hz": round(frac(500, 2000), 4),
        "energy_fraction_2000_9000hz": round(frac(2000, 9000), 4),
        "energy_fraction_above_9000hz": round(frac(9000, SR), 4),
        "time_to_minus40db_ms": decay_ms(40.0),
        "time_to_minus60db_ms": decay_ms(60.0),
        "samples_from_onset_to_25pct_of_peak": first,
    }


# --------------------------------------------------------------------------- #
# C. Higgsfield conform: decode, onset detection, one-shot isolation
# --------------------------------------------------------------------------- #
def find_higgsfield_file(directory: Path, stem: str) -> Path | None:
    for ext in AUDIO_EXTS:
        for cand in (directory / (stem + ext), directory / (stem + ext.upper())):
            if cand.is_file():
                return cand
    return None


def load_audio_48k_mono(path: str | Path) -> np.ndarray:
    """Decode any supported file to mono float64 at 48 kHz (WAV via soundfile,
    everything else, or an unreadable WAV, via ffmpeg)."""
    path = Path(path)
    if path.suffix.lower() == ".wav":
        try:
            x, sr = sf.read(str(path), dtype="float64", always_2d=True)
            x = x.mean(axis=1)
            if sr != SR:
                g = math.gcd(SR, int(sr))
                x = signal.resample_poly(x, SR // g, int(sr) // g)
            return x
        except Exception:
            pass
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-vn", "-ac", "1", "-ar", str(SR),
           "-f", "f32le", "-"]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0 or len(proc.stdout) < 4:
        raise ValueError("ffmpeg could not decode the file")
    return np.frombuffer(proc.stdout[:len(proc.stdout) // 4 * 4], dtype="<f4").astype(np.float64)


def detect_onsets(x: np.ndarray, min_gap_ms: float = 30.0, rel_peak_db: float = -20.0,
                  merge_ms: float = 2.0, delta: float = 0.10) -> list[dict]:
    """Spectral-flux onset detector with sample-accurate refinement.

    1. log-magnitude spectral flux (128-sample Hann frames, 16-sample hop),
       peak-picked above a running median + `delta`;
    2. around each flux peak: first sample above 25 % of the local peak, then
       back-tracked to the start of the contiguous activity (gaps shorter than
       `merge_ms` belong to the same event, so a cluster of micro-impacts is
       one onset), stopping at the noise floor.
    Returns [{"sample", "peak", "strength"}, ...] sorted by time.
    """
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    if n < 1024 or not np.any(x):
        return []
    xa = _hp(x - np.mean(x), 400.0, 2)                 # analysis copy; causal, so no pre-ringing
    a = np.abs(xa)
    gpk = float(a.max())
    fl = 240
    nfr = n // fl
    rms = np.sqrt(np.mean(xa[:nfr * fl].reshape(nfr, fl) ** 2, axis=1))
    noise_peak = 4.0 * float(np.median(np.sort(rms)[:max(1, nfr // 5)]))

    win, hop, lag = 128, 16, 4
    _, _, Z = signal.stft(xa, fs=SR, window="hann", nperseg=win, noverlap=win - hop, boundary=None, padded=False)
    mag = np.abs(Z)
    S = np.log1p(200.0 * mag / (mag.max() + 1e-20))
    flux = np.zeros(S.shape[1])
    flux[lag:] = np.maximum(S[:, lag:] - S[:, :-lag], 0.0).sum(axis=0)
    flux /= flux.max() + 1e-20
    W = max(3, int(0.05 * SR / hop))
    med = median_filter(flux, size=2 * W + 1, mode="nearest")
    pk_idx, _ = signal.find_peaks(flux, height=med + delta, distance=max(1, int(min_gap_ms * 1e-3 * SR / hop)))

    gap = max(1, int(round(merge_ms * 1e-3 * SR)))
    max_back = int(0.015 * SR)
    found = []
    for k in pk_idx:
        lo = max(0, int(k) * hop - win)
        hi = min(n, int(k) * hop + win)
        P = float(a[lo:min(n, hi + 288)].max())
        floor = max(1.5 * noise_peak, P * lin(-30.0))
        if P < 3.0 * noise_peak or P <= 0.0:
            continue
        above = np.nonzero(a[lo:hi] >= max(0.25 * P, floor))[0]
        if len(above) == 0:
            continue
        c = lo + int(above[0])
        b0 = max(0, c - max_back)
        act = b0 + np.nonzero(a[b0:c + 1] >= floor)[0]
        onset = c
        for j in range(len(act) - 1, 0, -1):            # walk back until a quiet gap is found
            if act[j] - act[j - 1] > gap:
                onset = int(act[j])
                break
        else:
            onset = int(act[0]) if len(act) else c
        peak = float(a[onset:min(n, onset + int(0.010 * SR))].max())
        found.append({"sample": onset, "peak": peak, "strength": float(flux[k])})

    found.sort(key=lambda d: d["sample"])
    min_gap = int(min_gap_ms * 1e-3 * SR)
    merged: list[dict] = []
    for d in found:
        if merged and d["sample"] - merged[-1]["sample"] < min_gap:
            merged[-1]["peak"] = max(merged[-1]["peak"], d["peak"])
            merged[-1]["strength"] = max(merged[-1]["strength"], d["strength"])
        else:
            merged.append(dict(d))
    thr = gpk * lin(rel_peak_db)
    return [d for d in merged if d["peak"] >= thr]


def cut_one_shot(x: np.ndarray, start: int, onset: int, max_len_s: float, hard_end: int | None = None,
                 fade_ms: float = 6.0, min_len_s: float = 0.002) -> np.ndarray | None:
    """Isolate x[start:end] with the sync transient at `onset` (>= start).  The
    cut ends when the envelope has fallen 50 dB below the peak (or at `hard_end`
    / `max_len_s`); the tail gets a raised-cosine fade to exactly zero.  A
    pre-roll (start < onset) gets a 1 ms fade-in; the transient itself is never faded."""
    n = len(x)
    end = min(n, onset + int(round(max_len_s * SR)))
    if hard_end is not None:
        end = min(end, hard_end)
    if end - onset < int(min_len_s * SR):
        return None
    seg_abs = np.abs(x[onset:end])
    pk = float(seg_abs.max())
    if pk <= 0.0:
        return None
    env = maximum_filter1d(seg_abs, size=96, mode="nearest")
    quiet = np.nonzero(env < pk * lin(-50.0))[0]
    quiet = quiet[quiet > int(0.002 * SR)]
    if len(quiet):
        end = min(end, onset + int(quiet[0]) + int(round(fade_ms * 1e-3 * SR)))
    y = np.array(x[start:end], dtype=np.float64)
    _fade_out(y, fade_ms)
    pre = onset - start
    if pre > 0:
        k = min(pre, 48)
        y[:k] *= 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, k)))
    return _unit(y)


def _resample_variant(y: np.ndarray, ratio: float) -> np.ndarray:
    """Subtle resynthesis variation of a click: resample by `ratio` (>1 = higher, shorter)."""
    out = signal.resample_poly(y, 1000, int(round(1000 * ratio)))
    return _unit(_fade_out(np.array(out, dtype=np.float64), 2.0))


def conform_single_hit(x: np.ndarray, name: str, max_len_s: float, fade_ms: float,
                       pre_window_ms: float = 0.0) -> OneShot:
    """Strongest transient of the file as a one-shot (E; D with pre_window_ms > 0
    keeps a fainter contact found shortly before the main transient)."""
    ons = detect_onsets(x, min_gap_ms=5.0, rel_peak_db=-34.0, merge_ms=1.5)
    if not ons:
        raise ValueError("no transient found")
    main = max(ons, key=lambda d: d["peak"])
    start = main["sample"]
    if pre_window_ms > 0.0:
        lo = main["sample"] - int(pre_window_ms * 1e-3 * SR)
        pre = [d for d in ons if lo <= d["sample"] <= main["sample"] - int(0.005 * SR)]
        if pre:
            start = pre[0]["sample"]
    y = cut_one_shot(x, start, main["sample"], max_len_s, fade_ms=fade_ms)
    if y is None:
        raise ValueError("transient too close to the end of the file")
    return OneShot(name, y, onset_sample=main["sample"] - start, source=HIGGSFIELD,
                   description="strongest transient isolated from the generated file",
                   meta={"source_onset_sample": int(main["sample"]), "pre_roll_samples": int(main["sample"] - start),
                         "onsets_detected": len(ons)})


def conform_first_event(x: np.ndarray, name: str, max_len_s: float, fade_ms: float) -> OneShot:
    """From the first clear onset, keep up to max_len_s (C: bracelet articulation)."""
    ons = detect_onsets(x, min_gap_ms=8.0, rel_peak_db=-26.0, merge_ms=1.5)
    if not ons:
        raise ValueError("no onset found")
    first = ons[0]
    end = min(len(x), first["sample"] + int(round(max_len_s * SR)))
    y = np.array(x[first["sample"]:end], dtype=np.float64)
    if len(y) < int(0.02 * SR):
        raise ValueError("onset too close to the end of the file")
    return OneShot(name, _unit(_fade_out(y, fade_ms)), 0, HIGGSFIELD,
                   "generated audio from its first onset, trimmed and faded",
                   {"source_onset_sample": int(first["sample"]), "onsets_detected": len(ons)})


def conform_pool(x: np.ndarray, name: str, min_gap_ms: float, rel_peak_db: float, merge_ms: float,
                 max_len_s: float, guard_samples: int, fade_ms: float) -> list[OneShot]:
    """Every isolated hit of a file as its own one-shot (A clicks, B clicks, F beats)."""
    ons = detect_onsets(x, min_gap_ms=min_gap_ms, rel_peak_db=rel_peak_db, merge_ms=merge_ms)
    shots = []
    for i, d in enumerate(ons):
        nxt = ons[i + 1]["sample"] - guard_samples if i + 1 < len(ons) else None
        if nxt is None and len(x) - d["sample"] < int(0.5 * max_len_s * SR):
            continue                                    # last hit is cut off by the end of the file
        y = cut_one_shot(x, d["sample"], d["sample"], max_len_s, hard_end=nxt, fade_ms=fade_ms)
        if y is None:
            continue
        shots.append(OneShot(f"{name}_{len(shots):02d}", y, 0, HIGGSFIELD,
                             "isolated from the generated file",
                             {"source_onset_sample": int(d["sample"]), "source_peak": float(d["peak"])}))
    return shots


def conform_bezel_variants(x: np.ndarray) -> list[OneShot]:
    pool = conform_pool(x, "B_bezel_detent", min_gap_ms=60.0, rel_peak_db=-14.0, merge_ms=2.0,
                        max_len_s=0.080, guard_samples=144, fade_ms=6.0)
    if not pool:
        raise ValueError("no click found")
    if len(pool) > 4:                                   # the four closest to the median level, in file order
        med = float(np.median([p.meta["source_peak"] for p in pool]))
        keep = sorted(sorted(range(len(pool)), key=lambda i: abs(to_db(pool[i].meta["source_peak"]) - to_db(med)))[:4])
        pool = [pool[i] for i in keep]
    out = []
    ratios = (0.975, 1.02, 0.985)
    for v in range(4):
        if v < len(pool):
            p = pool[v]
            out.append(OneShot(f"B_bezel_detent_v{v}", p.audio, 0, HIGGSFIELD, "distinct click isolated from the generated file",
                               {**p.meta, "derived_variant": False, "level_db": 0.0}))
        else:
            src = (v - len(pool)) % len(pool)
            r = ratios[(v - len(pool)) % len(ratios)]
            out.append(OneShot(f"B_bezel_detent_v{v}", _resample_variant(pool[src].audio, r), 0, HIGGSFIELD,
                               "resampled variation of an isolated generated click (too few distinct clicks found)",
                               {"derived_variant": True, "derived_from_click": src, "resample_ratio": r,
                                "level_db": (-0.6, 0.4, -0.3)[(v - len(pool)) % 3]}))
    return out


# --------------------------------------------------------------------------- #
# asset bank: one interface for procedural and conformed assets
# --------------------------------------------------------------------------- #
class AssetBank:
    def __init__(self, seed: int):
        self.seed = int(seed)
        self.sources = {k: PROCEDURAL for k in HIGGSFIELD_STEMS}
        self.notes: dict[str, str] = {}
        self.files: dict[str, str] = {}
        self.bezel: list[OneShot] = []
        for v in range(4):
            y, meta = synth_bezel_detent(seed, v)
            self.bezel.append(OneShot(f"B_bezel_detent_v{v}", y, int(meta["onset_sample"]), PROCEDURAL,
                                      "bezel detent, " + BEZEL_STYLES[meta["style"]], meta))
        y, meta = synth_bracelet_articulation(seed)
        self.bracelet = OneShot("C_bracelet_articulation", y, 0, PROCEDURAL,
                                "7 soft, irregularly spaced link contacts over ~200 ms", meta)
        y, onset, meta = synth_clasp_fold(seed)
        self.clasp = OneShot("D_clasp_fold", y, onset, PROCEDURAL,
                             "faint pre-contact tick, then main click (partials 1.2-5.3 kHz); onset_sample = MAIN click", meta)
        y, meta = synth_safety_catch(seed)
        self.safety = OneShot("E_safety_catch", y, 0, PROCEDURAL,
                              "dense snap: sharp strike + 11 ring partials 0.93-5.9 kHz, 3 fast edge partials", meta)
        self.click_pool: list[OneShot] | None = None
        self.beat_pools: dict[str, list[OneShot]] | None = None
        self._last_pick: dict[str, int] = {}

    # -- per-event generators ------------------------------------------------ #
    def _pick(self, key: str, pool_len: int, rng: np.random.Generator, prefer: int | None = None) -> int:
        if pool_len == 1:
            return 0
        i = int(rng.integers(pool_len)) if prefer is None else int(np.clip(prefer + rng.integers(-1, 2), 0, pool_len - 1))
        if i == self._last_pick.get(key):
            i = (i + 1) % pool_len
        self._last_pick[key] = i
        return i

    def ratchet_click(self, event_id: str, k: int, speed: float) -> OneShot:
        if self.click_pool:
            n = len(self.click_pool)                    # brighter clicks for the faster part of the stroke
            rank = (np.clip(speed, 0.4, 2.4) - 0.4) / 2.0
            i = self._pick("A", n, rng_for(self.seed, "A_pool", event_id, k), prefer=int(round(rank * (n - 1))))
            p = self.click_pool[i]
            return OneShot(p.name, p.audio, 0, HIGGSFIELD, p.description, {**p.meta, "pool_index": i})
        y = synth_ratchet_click(rng_for(self.seed, "A_click", event_id, k), speed)
        return OneShot("A_ratchet_click", y, 0, PROCEDURAL, "per-click procedural synthesis", {})

    def canonical_click(self) -> np.ndarray:
        if self.click_pool:
            return self.click_pool[len(self.click_pool) // 2].audio
        return synth_ratchet_click(rng_for(self.seed, "A_click_canonical"), 1.0, vary=False)

    def beat(self, n: int, phase: str) -> OneShot:
        if self.beat_pools:
            pool = self.beat_pools[phase]
            i = self._pick("F_" + phase, len(pool), rng_for(self.seed, "F_pool", n))
            p = pool[i]
            return OneShot(p.name, p.audio, 0, HIGGSFIELD, p.description, {**p.meta, "pool_index": i})
        y = synth_escapement_beat(rng_for(self.seed, "F_beat", n), phase)
        return OneShot(f"F_escapement_{phase}", y, 0, PROCEDURAL, "per-beat procedural synthesis", {})

    def canonical_beat(self, phase: str) -> np.ndarray:
        if self.beat_pools:
            return self.beat_pools[phase][0].audio
        return synth_escapement_beat(rng_for(self.seed, "F_beat_canonical", phase), phase, vary=False)


def make_bank(seed: int, source: str = "auto", higgsfield_dir: Path | None = None, log=print) -> AssetBank:
    """Build the asset bank.  `source`: temporary (procedural only), higgsfield
    or auto (generated files where present, per-asset procedural fallback)."""
    bank = AssetBank(seed)
    if source == "temporary":
        for k in bank.sources:
            bank.notes[k] = "procedural requested (--source temporary)"
        return bank
    hdir = Path(higgsfield_dir or HIGGS_DIR)
    for key, stem in HIGGSFIELD_STEMS.items():
        path = find_higgsfield_file(hdir, stem)
        if path is None:
            bank.notes[key] = f"no {stem}.(wav|mp3) in {hdir.name}/ - procedural fallback"
            if source == "higgsfield":
                log(f"  WARNING  {stem}: generated file missing, using the procedural stand-in")
            continue
        try:
            x = load_audio_48k_mono(path)
            if key == "A":
                pool = conform_pool(x, "A_ratchet_click", min_gap_ms=5.0, rel_peak_db=-16.0, merge_ms=1.0,
                                    max_len_s=0.012, guard_samples=24, fade_ms=1.5)
                if not pool:
                    raise ValueError("no ratchet click found")
                cent = [describe_audio(p.audio)["spectral_centroid_hz"] for p in pool]
                bank.click_pool = [pool[i] for i in np.argsort(cent)]          # dull -> bright
                bank.notes[key] = f"{len(pool)} ratchet clicks isolated; friction bed stays procedural"
            elif key == "B":
                bank.bezel = conform_bezel_variants(x)
                derived = sum(1 for b in bank.bezel if b.meta.get("derived_variant"))
                bank.notes[key] = f"{4 - derived} distinct clicks used, {derived} resampled variants"
            elif key == "C":
                bank.bracelet = conform_first_event(x, "C_bracelet_articulation", max_len_s=0.300, fade_ms=15.0)
                bank.notes[key] = "trimmed to its first onset"
            elif key == "D":
                bank.clasp = conform_single_hit(x, "D_clasp_fold", max_len_s=0.250, fade_ms=10.0, pre_window_ms=40.0)
                bank.notes[key] = f"main transient isolated, pre-roll {bank.clasp.onset_sample} samples"
            elif key == "E":
                bank.safety = conform_single_hit(x, "E_safety_catch", max_len_s=0.350, fade_ms=12.0)
                bank.notes[key] = "strongest transient isolated"
            elif key == "F":
                pool = conform_pool(x, "F_escapement_beat", min_gap_ms=45.0, rel_peak_db=-14.0, merge_ms=5.0,
                                    max_len_s=0.060, guard_samples=96, fade_ms=5.0)
                if not pool:
                    raise ValueError("no escapement beat found")
                ticks, tocks = pool[0::2], pool[1::2] or pool[0::2]
                bank.beat_pools = {"tick": ticks, "tock": tocks}
                bank.notes[key] = (f"{len(pool)} beats isolated; train rebuilt at exact 6000-sample spacing, "
                                   "the generated cadence is not used")
            bank.sources[key] = HIGGSFIELD
            bank.files[key] = path.name
        except Exception as exc:                        # unusable file: fall back, and say so
            bank.sources[key] = PROCEDURAL
            bank.notes[key] = f"{path.name} could not be conformed ({exc}) - procedural fallback"
            log(f"  WARNING  {path.name}: {exc}; using the procedural stand-in")
    return bank


# --------------------------------------------------------------------------- #
# B. assembly
# --------------------------------------------------------------------------- #
def escapement_gain_curve(tl: dict, total: int, ramp: int = ESCAPEMENT_RAMP_SAMPLES):
    """Per-sample linear gain for the escapement bus: constant inside a shot,
    equal-power ramp over the `ramp` samples that END on each shot boundary (so
    a tick starting on the boundary gets exactly its timeline gain, and the
    tail of a tick that straddled the boundary would be ramped, not stepped)."""
    ev = mech.events(tl, "escapement")[0]
    table = ev["gain_db_by_shot"]
    first = ev["shot_start"]
    cur = lin(table.get(str(first), 0.0))
    g = np.full(total, cur)
    bounds = []
    for s in tl["shots"]:
        if s["id"] <= first:
            continue
        new = lin(table.get(str(s["id"]), 0.0))
        b = mech.frame_to_sample(tl, s["start_frame"])
        if new != cur:
            r0 = max(0, b - ramp)
            th = (np.arange(r0, b) - r0 + 0.5) / (b - r0) * (np.pi / 2.0)
            g[r0:b] = np.sqrt((cur * np.cos(th)) ** 2 + (new * np.sin(th)) ** 2)
            g[b:] = new
            bounds.append({"shot": s["id"], "boundary_sample": b, "ramp_start_sample": r0,
                           "from_db": round(to_db(cur), 3), "to_db": round(to_db(new), 3)})
        cur = new
    return g, bounds


def render_stroke(tl: dict, event: dict, bank: AssetBank, friction_bed: bool = True):
    """One winding stroke relative to its onset sample: (click bus, bed, click records).
    Click bus: every click at unit TRUE peak times its level law.  Bed: unit sample peak."""
    seed = bank.seed
    s0 = mech.frame_to_sample(tl, event["frame"])
    s1 = mech.frame_to_sample(tl, event["frame"] + event["duration_frames"])
    clicks = [c for c in mech.crown_click_times(tl) if c["event"] == event["id"]]
    bus = np.zeros((s1 - s0) + int(0.02 * SR))
    recs = []
    for c in clicks:
        shot = bank.ratchet_click(event["id"], c["click"], c["speed"])
        lvl = click_level_db(c["speed"]) + float(rng_for(seed, "A_level", event["id"], c["click"]).uniform(-0.3, 0.3))
        pos = c["sample"] - s0 - shot.onset_sample
        if pos < 0 or pos + len(shot.audio) > len(bus):
            raise ValueError(f"ratchet click {event['id']}#{c['click']} falls outside its stroke")
        bus[pos:pos + len(shot.audio)] += lin(lvl) * shot.audio / true_peak(shot.audio)
        recs.append({"click": c, "level_db": lvl, "shot": shot, "length": len(shot.audio)})
    bed = synth_friction_bed(tl, event, rng_for(seed, "A_bed", event["id"])) if friction_bed else None
    return bus, bed, recs


class _Mixer:
    def __init__(self, total: int):
        self.total = total
        self.buf = np.zeros((total, 2))

    def place(self, audio: np.ndarray, start: int, gain: float, pan: float) -> dict:
        n = len(audio)
        if start < 0 or start + n > self.total:
            raise ValueError(f"placement [{start}, {start + n}) is outside the {self.total}-sample mix")
        gl, gr = pan_gains(pan)
        self.buf[start:start + n, 0] += audio * (gain * gl)
        self.buf[start:start + n, 1] += audio * (gain * gr)
        pk = float(np.max(np.abs(audio))) * gain
        return {"peak_dbfs_left": round(to_db(pk * gl), 2), "peak_dbfs_right": round(to_db(pk * gr), 2)}


def _gain_for(audio: np.ndarray, pan: float, target_db: float) -> float:
    """Mono gain that puts the true peak of the louder channel at
    REF_PEAK_DBTP + target_db."""
    gl, gr = pan_gains(pan)
    return lin(REF_PEAK_DBTP + target_db) / (true_peak(audio) * max(gl, gr))


def build_mix(tl: dict | None = None, prod: dict | None = None, seed: int | None = None, source: str = "auto",
              higgsfield_dir: Path | None = None, final_dir: Path | None = None, friction_bed: bool = True,
              write: bool = True, log=print) -> dict:
    """Assemble the pre-master mix.  Returns {"mix", "placement", "bank", "paths"}."""
    tl = tl or mech.delivery_timeline()
    prod = prod or mech.load_production()
    seed = int(prod["seed"] if seed is None else seed)
    au = tl["audio"]
    if au["sample_rate"] != SR or au["channels"] != 2:
        raise ValueError("this pipeline is written for 48 kHz stereo")
    total = int(au["total_samples"])
    spf = au["samples_per_frame"]
    bank = make_bank(seed, source, higgsfield_dir, log=log)
    mix = _Mixer(total)
    placed: list[dict] = []

    def record(**kw):
        s = kw["intended_sample"]
        kw.setdefault("frame", round(s / spf, 4))
        kw["time_s"] = round(s / SR, 6)
        placed.append(kw)

    def place_one(ev_id, kind, shot: OneShot, key, sample, target_db, pan, extra=None):
        g = _gain_for(shot.audio, pan, target_db)
        start = sample - shot.onset_sample
        pk = mix.place(shot.audio, start, g, pan)
        record(id=ev_id, kind=kind, asset=shot.name, source=shot.source, asset_letter=key,
               intended_sample=int(sample), asset_onset_sample=int(shot.onset_sample), start_sample=int(start),
               length_samples=int(len(shot.audio)), gain_db=round(to_db(g), 3),
               target_peak_db_re_safety_catch=round(target_db, 3), pan=pan, **pk, **(extra or {}))

    # -- crown winding (A) ---------------------------------------------------- #
    for ev in mech.events(tl, "crown_wind"):
        s0 = mech.frame_to_sample(tl, ev["frame"])
        bus, bed, recs = render_stroke(tl, ev, bank, friction_bed)
        for r in recs:
            c, shot = r["click"], r["shot"]
            g = _gain_for(shot.audio, PAN["crown"], LEVEL_DB["crown_click"] + r["level_db"])
            pk = mix.place(shot.audio, c["sample"] - shot.onset_sample, g, PAN["crown"])
            record(id=f"{ev['id']}_click_{c['click']:02d}", kind="crown_ratchet_click", asset=shot.name,
                   source=shot.source, asset_letter="A", intended_sample=int(c["sample"]),
                   frame=round(c["frame"], 4), asset_onset_sample=int(shot.onset_sample),
                   start_sample=int(c["sample"] - shot.onset_sample), length_samples=r["length"],
                   gain_db=round(to_db(g), 3),
                   target_peak_db_re_safety_catch=round(LEVEL_DB["crown_click"] + r["level_db"], 3),
                   pan=PAN["crown"], speed=round(c["speed"], 4), stroke=ev["id"], **pk,
                   **({"pool_index": shot.meta["pool_index"]} if "pool_index" in shot.meta else {}))
        if bed is not None:
            g = _gain_for(bed, PAN["crown"], LEVEL_DB["crown_friction"])
            pk = mix.place(bed, s0, g, PAN["crown"])
            record(id=f"{ev['id']}_friction_bed", kind="crown_friction_bed", asset="A_friction_bed",
                   source=PROCEDURAL, asset_letter="A", intended_sample=int(s0), frame=ev["frame"],
                   asset_onset_sample=0, start_sample=int(s0), length_samples=int(len(bed)),
                   gain_db=round(to_db(g), 3), target_peak_db_re_safety_catch=LEVEL_DB["crown_friction"],
                   pan=PAN["crown"], stroke=ev["id"], end_sample=int(s0 + len(bed)), **pk,
                   note="stroke onset = first sample of the bed; always procedural")

    # -- bezel (B), bracelet (C), clasp (D), safety catch (E) ----------------- #
    for ev in mech.events(tl, "bezel_detent"):
        v = int(ev.get("variant", 0)) % len(bank.bezel)
        shot = bank.bezel[v]
        place_one(ev["id"], ev["kind"], shot, "B", mech.frame_to_sample(tl, ev["frame"]),
                  LEVEL_DB["bezel_detent"] + float(shot.meta.get("level_db", 0.0)), PAN["bezel"][v % 4],
                  {"variant": v, **({"derived_variant": True} if shot.meta.get("derived_variant") else {})})
    for ev in mech.events(tl, "bracelet_articulation"):
        place_one(ev["id"], ev["kind"], bank.bracelet, "C", mech.frame_to_sample(tl, ev["frame"]),
                  LEVEL_DB["bracelet_articulation"], PAN["bracelet"])
    for ev in mech.events(tl, "clasp_fold"):
        place_one(ev["id"], ev["kind"], bank.clasp, "D", mech.frame_to_sample(tl, ev["frame"]),
                  LEVEL_DB["clasp_fold"], PAN["clasp"], {"note": "intended_sample = MAIN click"})
    for ev in mech.events(tl, "safety_catch"):
        place_one(ev["id"], ev["kind"], bank.safety, "E", mech.frame_to_sample(tl, ev["frame"]),
                  LEVEL_DB["safety_catch"], PAN["safety"])

    # -- escapement (F): individual beats on their own bus, then shot gain ---- #
    beats = mech.escapement_beats(tl)
    bus = _Mixer(total)
    curve, bounds = escapement_gain_curve(tl, total)
    straddling = []
    for b in beats:
        shot = bank.beat(b["source_index"], b["phase"])
        jitter = float(rng_for(seed, "F_level", b["source_index"]).uniform(-0.4, 0.4))
        lvl = (TOCK_OFFSET_DB if b["phase"] == "tock" else 0.0) + jitter
        pan = PAN[b["phase"]]
        g = _gain_for(shot.audio, pan, LEVEL_DB["escapement"] + lvl)
        start = b["sample"] - shot.onset_sample
        bus.place(shot.audio, start, g, pan)
        shot_gain = to_db(curve[b["sample"]])
        if abs(shot_gain - b["gain_db"]) > 1e-6:
            raise AssertionError(f"tick {b['index']}: gain curve {shot_gain} dB != timeline {b['gain_db']} dB")
        end = start + len(shot.audio)
        if any(start < bd["boundary_sample"] < end for bd in bounds):
            straddling.append(b["index"])
        gl, gr = pan_gains(pan)
        pk = float(np.max(np.abs(shot.audio))) * g * lin(b["gain_db"])
        record(id=f"tick_{b['index']:03d}", kind="escapement", asset=shot.name, source=shot.source,
               asset_letter="F", intended_sample=int(b["sample"]), frame=b["frame"], asset_onset_sample=int(shot.onset_sample),
               start_sample=int(start), length_samples=int(len(shot.audio)), beat_index=b["index"], phase=b["phase"],
               shot=b["shot"], shot_gain_db=b["gain_db"], level_jitter_db=round(jitter, 3),
               gain_db=round(to_db(g) + b["gain_db"], 3),
               target_peak_db_re_safety_catch=round(LEVEL_DB["escapement"] + lvl + b["gain_db"], 3), pan=pan,
               peak_dbfs_left=round(to_db(pk * gl), 2), peak_dbfs_right=round(to_db(pk * gr), 2),
               **({"pool_index": shot.meta["pool_index"]} if "pool_index" in shot.meta else {}))
    mix.buf += bus.buf * curve[:, None]

    buf = mix.buf
    if buf.shape != (total, 2):
        raise AssertionError("mix has the wrong shape")
    placed.sort(key=lambda d: (d["intended_sample"], d["id"]))
    nz = np.nonzero(np.any(buf != 0.0, axis=1))[0]
    placement = {
        "title": tl["title"],
        "label": ("Automated placement record. source='procedural' = synthesised temporary stand-in; "
                  "source='higgsfield' = conformed from a generated file in assets/audio/higgsfield/."),
        "seed": seed,
        "source_requested": source,
        "asset_sources": dict(bank.sources),
        "asset_source_notes": dict(bank.notes),
        "higgsfield_files_used": dict(bank.files),
        "sample_rate": SR,
        "total_samples": total,
        "samples_per_frame": spf,
        "reference": {"safety_catch_true_peak_dbtp_per_channel": REF_PEAK_DBTP,
                      "level_plan_db_re_safety_catch": LEVEL_DB, "tock_offset_db": TOCK_OFFSET_DB,
                      "pan_law": "constant power, position -1..+1", "pan_positions": PAN},
        "escapement": {"beats": len(beats), "first_sample": beats[0]["sample"], "last_sample": beats[-1]["sample"],
                       "spacing_samples": tl["watch_state"]["seconds_hand"]["beat_interval_samples"],
                       "gain_ramps": bounds, "ticks_straddling_a_shot_boundary": straddling,
                       "method": "individual beats placed one by one; no loop"},
        "premaster": {"sample_peak_dbfs": round(to_db(np.max(np.abs(buf))), 3),
                      "true_peak_dbtp": round(to_db(true_peak(buf)), 3),
                      "first_nonzero_sample": int(nz[0]), "last_nonzero_sample": int(nz[-1]),
                      "exactly_zero_fraction": round(float(1.0 - len(nz) / total), 5)},
        "event_count": len(placed),
        "events": placed,
    }
    paths = {}
    if write:
        fdir = Path(final_dir or FINAL_DIR)
        fdir.mkdir(parents=True, exist_ok=True)
        paths["premaster"] = fdir / "mix_premaster.wav"
        paths["placement"] = fdir / "event_placement.json"
        write_float_wav(paths["premaster"], buf)
        paths["placement"].write_text(json.dumps(placement, indent=1) + "\n")
        if HIGGSFIELD in bank.sources.values():
            paths["conformed"] = write_conformed_assets(bank, fdir / "conformed_higgsfield")
    return {"mix": buf, "placement": placement, "bank": bank, "paths": paths}


# --------------------------------------------------------------------------- #
# asset files
# --------------------------------------------------------------------------- #
def write_float_wav(path: Path, data: np.ndarray, sr: int = SR) -> None:
    """32-bit IEEE-float WAV written by hand.  libsndfile adds a PEAK chunk with
    a timestamp to float files, which would make two identical runs differ."""
    x = np.ascontiguousarray(np.atleast_2d(data.T).T, dtype="<f4")
    frames, ch = x.shape
    payload = x.tobytes()
    fmt = struct.pack("<HHIIHH", 3, ch, sr, sr * ch * 4, ch * 4, 32)
    fact = struct.pack("<I", frames)
    body = (b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"fact" + struct.pack("<I", len(fact)) + fact
            + b"data" + struct.pack("<I", len(payload)) + payload)
    Path(path).write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)


ASSET_FILE_PEAK_DBFS = -3.0
TEMPORARY_LABEL = ("PROCEDURAL TEMPORARY STAND-INS: synthesised in src/sound_design.py (damped partials + noise "
                   "bursts). Not recordings, not AI-generated, not auditioned by anyone. To be replaced by generated "
                   "assets in assets/audio/higgsfield/.")


def _write_asset(path: Path, y: np.ndarray) -> float:
    out = _unit(np.asarray(y, dtype=np.float64)) * lin(ASSET_FILE_PEAK_DBFS)
    q = np.round(out * 8388608.0).astype(np.int32) * 256          # round to nearest 24-bit step (libsndfile truncates)
    sf.write(str(path), q, SR, subtype="PCM_24")
    return float(np.max(np.abs(out)))


def write_temporary_assets(seed: int, tl: dict | None = None, out_dir: Path | None = None) -> dict:
    """Synthesise and write the six temporary assets (11 files) + manifest.json."""
    tl = tl or mech.load_timeline()
    out_dir = Path(out_dir or TEMP_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    bank = AssetBank(seed)
    entries = []

    def add(name: str, y: np.ndarray, onset: int, description: str, synthesis: dict):
        pk = _write_asset(out_dir / f"{name}.wav", y)
        entries.append({
            "file": f"{name}.wav", "source": PROCEDURAL, "onset_sample": int(onset),
            "duration_samples": int(len(y)), "duration_s": round(len(y) / SR, 6),
            "peak_dbfs": round(to_db(pk), 2),
            "true_peak_dbtp": round(to_db(true_peak(_unit(y)) * lin(ASSET_FILE_PEAK_DBFS)), 2),
            "description": description, "measured": describe_audio(y, onset), "synthesis": synthesis,
        })

    # A: rendered example of stroke 1 (clicks + bed at their mix balance) and the bare click
    ev1 = mech.events(tl, "crown_wind")[0]
    bus, bed, recs = render_stroke(tl, ev1, bank)
    canon = bank.canonical_click()
    k_click = lin(LEVEL_DB["crown_click"])
    k_bed = lin(LEVEL_DB["crown_friction"]) / true_peak(bed)
    stroke = bus * k_click
    stroke[:len(bed)] += bed * k_bed
    s0 = mech.frame_to_sample(tl, ev1["frame"])
    add("A_crown_winding", stroke, 0,
        "RENDERED EXAMPLE of winding stroke 1: 12 ratchet clicks at crown_click_times over a fine friction bed. "
        "onset_sample = stroke (motion) onset; the mix does not use this file, it places each click individually.",
        {"click_offsets_samples": [int(r["click"]["sample"] - s0) for r in recs],
         "click_levels_db": [round(r["level_db"], 2) for r in recs],
         "bed": "band-passed noise 2.8-9 kHz with slow grain, envelope follows crown speed",
         "bed_level_db_re_mean_click": LEVEL_DB["crown_friction"] - LEVEL_DB["crown_click"]})
    add("A_ratchet_click", canon, 0,
        "single ratchet click at mean stroke speed (the generator's reference output): "
        "5 damped partials 3.35-8.9 kHz + 0.22 ms noise burst, 6 ms",
        {"partials_hz_amp_tau_ms": RATCHET_MODES, "high_pass_hz": 2000,
         "per_click_variation": "partials +/-1.5 %, level +/-0.3 dB, tilt and level follow stroke speed"})
    for v, shot in enumerate(bank.bezel):
        add(shot.name, shot.audio, 0, shot.description + f" (variation {v})",
            {**shot.meta, "base_partials_hz_amp_tau_ms": BEZEL_MODES, "high_pass_hz": 1000})
    add(bank.bracelet.name, bank.bracelet.audio, 0, bank.bracelet.description,
        {**bank.bracelet.meta, "link_partials_hz_amp_tau_ms": LINK_MODES, "high_pass_hz": 1400})
    add(bank.clasp.name, bank.clasp.audio, bank.clasp.onset_sample, bank.clasp.description,
        {**bank.clasp.meta, "partials_hz_amp_tau_ms": CLASP_MODES, "high_pass_hz": 600})
    add(bank.safety.name, bank.safety.audio, 0, bank.safety.description,
        {**bank.safety.meta, "partials_hz_amp_tau_ms": SAFETY_MODES, "high_pass_hz": 500})
    for phase in ("tick", "tock"):
        add(f"F_escapement_{phase}", bank.canonical_beat(phase), 0,
            f"single escapement beat ({phase}): unlock, impulse, drop within ~6 ms; sample 0 = unlock. "
            "Reference output; the mix resynthesises each of the 51 beats with micro-variation.",
            {"micro_impact_offsets_ms": ESC_TIMING_MS[phase], "micro_impact_amplitudes": ESC_AMPS[phase],
             "frequency_scale": ESC_TOCK_FREQ_SCALE if phase == "tock" else 1.0, "high_pass_hz": 2200,
             "per_beat_variation": "level +/-0.4 dB, partials +/-1.2 %, inner spacing +/-0.08 ms"})
    manifest = {"label": TEMPORARY_LABEL, "seed": int(seed), "sample_rate": SR, "bit_depth": 24, "channels": 1,
                "file_peak_dbfs": ASSET_FILE_PEAK_DBFS,
                "note": "onset_sample = index of the sync transient in the file. 'measured' values are computed "
                        "from the samples; nothing was auditioned.",
                "assets": entries}
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return manifest


def write_conformed_assets(bank: AssetBank, out_dir: Path) -> Path:
    """Write the one-shots isolated from generated files, for inspection."""
    out_dir.mkdir(parents=True, exist_ok=True)
    items: list[OneShot] = []
    if bank.sources["A"] == HIGGSFIELD:
        items += bank.click_pool or []
    if bank.sources["B"] == HIGGSFIELD:
        items += bank.bezel
    if bank.sources["C"] == HIGGSFIELD:
        items.append(bank.bracelet)
    if bank.sources["D"] == HIGGSFIELD:
        items.append(bank.clasp)
    if bank.sources["E"] == HIGGSFIELD:
        items.append(bank.safety)
    if bank.sources["F"] == HIGGSFIELD and bank.beat_pools:
        for phase in ("tick", "tock"):
            for i, p in enumerate(bank.beat_pools[phase]):
                items.append(OneShot(f"F_escapement_{phase}_{i:02d}", p.audio, 0, HIGGSFIELD, p.description, p.meta))
    entries = []
    seen = set()
    for it in items:
        if it.name in seen:
            continue
        seen.add(it.name)
        _write_asset(out_dir / f"{it.name}.wav", it.audio)
        entries.append({"file": f"{it.name}.wav", "source": HIGGSFIELD, "onset_sample": int(it.onset_sample),
                        "duration_samples": int(len(it.audio)), "description": it.description,
                        "meta": {k: (float(v) if isinstance(v, (np.floating, float)) else v) for k, v in it.meta.items()}})
    (out_dir / "manifest.json").write_text(json.dumps(
        {"label": "One-shots isolated from generated files by src/sound_design.py", "files_used": bank.files,
         "notes": bank.notes, "assets": entries}, indent=1) + "\n")
    return out_dir


# --------------------------------------------------------------------------- #
# unit tests (synthetic input only; nothing is written to the project folders)
# --------------------------------------------------------------------------- #
def selftest() -> int:
    import master  # noqa: PLC0415  (independent sync measurement lives there)

    tl = mech.load_timeline()
    prod = mech.load_production()
    results: list[tuple[str, bool, str]] = []

    def check(name, ok, detail=""):
        results.append((name, bool(ok), detail))

    def lay_out(shots: list[np.ndarray], gaps_s: list[float], lead_s: float, rng, tail_s=0.4, noise_db=-60.0):
        """Fake 'generated' recording: hits at known positions over a noise floor."""
        pos, t = [], int(lead_s * SR)
        for y, g in zip(shots, gaps_s + [0.0]):
            pos.append(t)
            t += int(g * SR)
        n = pos[-1] + len(shots[-1]) + int(tail_s * SR)
        x = np.zeros(n)
        for p, y in zip(pos, shots):
            x[p:p + len(y)] += 0.5 * y
        return x + 0.5 * lin(noise_db) * rng.standard_normal(n), pos

    alt = 9001                                          # a different seed: the fakes are not the mix assets
    rng = rng_for(alt, "selftest")
    with tempfile.TemporaryDirectory(prefix="sot_selftest_") as tmp:
        tmp = Path(tmp)
        hdir = tmp / "higgsfield"
        hdir.mkdir()
        truth = {}

        # E: one snap after 0.41 s of noise floor (stereo WAV)
        x, pos = lay_out([synth_safety_catch(alt)[0]], [], 0.41, rng)
        sf.write(str(hdir / "E_safety_catch.wav"), np.stack([x, x], axis=1), SR, subtype="PCM_24")
        truth["E"] = pos
        # D: pre-tick + main click, encoded as MP3 (exercises the ffmpeg decode path)
        yd, lead, _ = synth_clasp_fold(alt)
        x, pos = lay_out([yd], [], 0.33, rng)
        sf.write(str(tmp / "d.wav"), x, SR, subtype="PCM_24")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp / "d.wav"), "-c:a", "libmp3lame", "-b:a", "192k",
                        str(hdir / "D_clasp_fold.mp3")], check=True)
        # B: six clicks at irregular spacing, written at 44.1 kHz (exercises resampling)
        clicks = [synth_bezel_detent(alt, v)[0] for v in range(6)]
        x, pos = lay_out(clicks, [0.31, 0.42, 0.28, 0.37, 0.33], 0.25, rng)
        sf.write(str(hdir / "B_bezel_detent.wav"), signal.resample_poly(x, 147, 160), 44100, subtype="PCM_24")
        truth["B"] = pos
        # C: bracelet contacts
        x, pos = lay_out([synth_bracelet_articulation(alt)[0]], [], 0.2, rng)
        sf.write(str(hdir / "C_bracelet_articulation.wav"), x, SR, subtype="PCM_24")
        truth["C"] = pos
        # F: 20 beats at a deliberately wrong, uneven cadence (about 6.6 per second)
        beats = [synth_escapement_beat(rng_for(alt, "b", i), "tick" if i % 2 == 0 else "tock") for i in range(20)]
        gaps = [float(0.152 + rng.uniform(-0.009, 0.009)) for _ in range(19)]
        x, pos = lay_out(beats, gaps, 0.3, rng)
        sf.write(str(hdir / "F_escapement.wav"), x, SR, subtype="PCM_24")
        truth["F"] = pos
        # A is deliberately missing in the first pass (fallback must be recorded)

        # ---- 1. onset detector against known positions ---------------------- #
        for key, kw, tol in (("E", dict(min_gap_ms=5.0, rel_peak_db=-34.0, merge_ms=1.5), 3),
                             ("B", dict(min_gap_ms=60.0, rel_peak_db=-14.0, merge_ms=2.0), 6),
                             ("C", dict(min_gap_ms=8.0, rel_peak_db=-26.0, merge_ms=1.5), 3),
                             ("F", dict(min_gap_ms=45.0, rel_peak_db=-14.0, merge_ms=5.0), 3)):
            x = load_audio_48k_mono(find_higgsfield_file(hdir, HIGGSFIELD_STEMS[key]))
            ons = [d["sample"] for d in detect_onsets(x, **kw)]
            if key in ("E",):
                main = max(detect_onsets(x, **kw), key=lambda d: d["peak"])["sample"]
                err = [main - truth[key][0]]
                ok = True
            elif key == "C":
                err = [ons[0] - truth[key][0]] if ons else [9999]
                ok = bool(ons)
            else:
                ok = len(ons) == len(truth[key])
                err = [a - b for a, b in zip(ons, truth[key])] if ok else [9999]
            worst = int(np.max(np.abs(err)))
            check(f"onset detector {key}: positions match the synthetic truth", ok and worst <= tol,
                  f"{len(ons)} onsets, worst error {worst} samples (tolerance {tol})")
        iti = np.diff(truth["F"])
        check("synthetic ticking is NOT at 6000-sample spacing", np.all(np.abs(iti - 6000) > 500),
              f"intervals {int(iti.min())}..{int(iti.max())} samples")

        # ---- 2. conform + mix, A missing ------------------------------------ #
        fdir = tmp / "final_1"
        res = build_mix(tl, prod, seed=prod["seed"], source="higgsfield", higgsfield_dir=hdir, final_dir=fdir,
                        log=lambda *_: None)
        pl = res["placement"]
        check("sources recorded per asset (A falls back, B-F generated)",
              pl["asset_sources"] == {"A": PROCEDURAL, "B": HIGGSFIELD, "C": HIGGSFIELD, "D": HIGGSFIELD,
                                      "E": HIGGSFIELD, "F": HIGGSFIELD}, json.dumps(pl["asset_sources"]))
        by_letter = {}
        for e in pl["events"]:
            by_letter.setdefault(e["asset_letter"], set()).add(e["source"])
        check("every placed event carries its source",
              by_letter == {"A": {PROCEDURAL}, "B": {HIGGSFIELD}, "C": {HIGGSFIELD}, "D": {HIGGSFIELD},
                            "E": {HIGGSFIELD}, "F": {HIGGSFIELD}}, str({k: sorted(v) for k, v in by_letter.items()}))
        check("fallback reason recorded for the missing file", "procedural fallback" in pl["asset_source_notes"]["A"],
              pl["asset_source_notes"]["A"])
        check("mix is exactly 720000 x 2 samples", res["mix"].shape == (tl["audio"]["total_samples"], 2))
        bank = res["bank"]
        d_on = bank.clasp.onset_sample
        check("D: MP3 decoded, main click isolated with its pre-contact tick as pre-roll",
              abs(d_on - lead) <= 8, f"pre-roll {d_on} samples, synthetic lead {lead}")
        check("B: four distinct clicks chosen from six", sum(1 for b in bank.bezel if not b.meta["derived_variant"]) == 4)
        check("F: beats isolated from the generated ticking", len(bank.beat_pools["tick"]) + len(bank.beat_pools["tock"]) >= 18,
              f"{len(bank.beat_pools['tick'])} ticks + {len(bank.beat_pools['tock'])} tocks")
        sync = master.analyse_sync(str(fdir / "mix_premaster.wav"), tl)
        worst = max(abs(e["error_samples"]) for e in sync["events"] if e["detected_sample"] is not None)
        check("conformed mix: every event detected within 8 samples of its timeline sample",
              all(e["detected_sample"] is not None for e in sync["events"]) and worst <= 8,
              f"worst error {worst} samples over {len(sync['events'])} events")
        esc = sync["escapement"]
        check("conformed ticking rebuilt at 6000-sample spacing (not the generated cadence)",
              esc["interval_min_samples"] >= 5996 and esc["interval_max_samples"] <= 6004 and esc["ticks_detected"] == 51,
              f"intervals {esc['interval_min_samples']}..{esc['interval_max_samples']} samples")
        check("conformed one-shots written with a manifest", (fdir / "conformed_higgsfield" / "manifest.json").is_file())

        # ---- 3. A present; B with only two clicks --------------------------- #
        rc = [synth_ratchet_click(rng_for(alt, "c", i), 0.5 + 0.12 * i) for i in range(14)]
        x, pos = lay_out(rc, [float(0.017 + rng.uniform(0, 0.012)) for _ in range(13)], 0.2, rng)
        sf.write(str(hdir / "A_crown_winding.wav"), x, SR, subtype="PCM_24")
        x2, _ = lay_out(clicks[:2], [0.4], 0.25, rng)
        sf.write(str(hdir / "B_bezel_detent.wav"), x2, SR, subtype="PCM_24")
        ons = [d["sample"] for d in detect_onsets(load_audio_48k_mono(hdir / "A_crown_winding.wav"),
                                                  min_gap_ms=5.0, rel_peak_db=-16.0, merge_ms=1.0)]
        okc = len(ons) == len(pos)
        check("onset detector A: 14 ratchet clicks found at their positions",
              okc and int(np.max(np.abs(np.array(ons) - np.array(pos)))) <= 3,
              f"{len(ons)} onsets" + (f", worst error {int(np.max(np.abs(np.array(ons) - np.array(pos))))}" if okc else ""))
        res2 = build_mix(tl, prod, seed=prod["seed"], source="auto", higgsfield_dir=hdir, final_dir=tmp / "final_2",
                         log=lambda *_: None)
        pl2 = res2["placement"]
        check("auto: all six assets generated once A exists", set(pl2["asset_sources"].values()) == {HIGGSFIELD})
        check("friction bed is still labelled procedural",
              all(e["source"] == PROCEDURAL for e in pl2["events"] if e["kind"] == "crown_friction_bed"))
        check("B: two clicks found -> two resampled variants, flagged",
              [b.meta["derived_variant"] for b in res2["bank"].bezel] == [False, False, True, True])
        sync2 = master.analyse_sync(str(tmp / "final_2" / "mix_premaster.wav"), tl)
        worst2 = max(abs(e["error_samples"]) for e in sync2["events"] if e["detected_sample"] is not None)
        check("conformed mix with generated ratchet clicks: worst sync error <= 8 samples",
              all(e["detected_sample"] is not None for e in sync2["events"]) and worst2 <= 8, f"worst {worst2} samples")

        # ---- 4. procedural path --------------------------------------------- #
        a = build_mix(tl, prod, seed=prod["seed"], source="temporary", write=False, log=lambda *_: None)
        b = build_mix(tl, prod, seed=prod["seed"], source="temporary", write=False, log=lambda *_: None)
        c = build_mix(tl, prod, seed=prod["seed"] + 1, source="temporary", write=False, log=lambda *_: None)
        check("procedural mix is deterministic for a seed", np.array_equal(a["mix"], b["mix"]))
        check("a different seed gives different audio", not np.array_equal(a["mix"], c["mix"]))
        check("procedural: nothing recorded as generated", set(a["placement"]["asset_sources"].values()) == {PROCEDURAL})
        ok_exact = True
        for e in a["placement"]["events"]:
            ok_exact &= e["start_sample"] + e["asset_onset_sample"] == e["intended_sample"]
        check("procedural: start + asset onset == intended sample for all events", ok_exact,
              f"{len(a['placement']['events'])} events")
        ticks = [e["intended_sample"] for e in a["placement"]["events"] if e["kind"] == "escapement"]
        check("51 ticks at n * 6000", len(ticks) == 51 and ticks == [n * 6000 for n in range(68, 119)])
        g, _ = escapement_gain_curve(tl, tl["audio"]["total_samples"])
        b5 = mech.frame_to_sample(tl, 690)
        mid = b5 - ESCAPEMENT_RAMP_SAMPLES // 2
        check("escapement gain: equal-power ramp ends on the shot boundary",
              abs(to_db(g[b5]) + 7.0) < 1e-9 and abs(to_db(g[b5 - ESCAPEMENT_RAMP_SAMPLES - 1])) < 1e-9
              and abs(g[mid] ** 2 - 0.5 * (1.0 + lin(-7.0) ** 2)) < 2e-3,
              f"gain at boundary {to_db(g[b5]):.2f} dB, mid-ramp power {g[mid] ** 2:.4f}")
        gl, gr = pan_gains(0.18)
        check("pan law is constant power", abs(gl * gl + gr * gr - 1.0) < 1e-12 and gr > gl)

    width = max(len(r[0]) for r in results)
    for name, ok, detail in results:
        print(f"  {'PASS' if ok else 'FAIL'}  {name.ljust(width)}  {detail}")
    failed = [r for r in results if not r[1]]
    print(f"sound_design selftest: {len(results) - len(failed)}/{len(results)} checks passed")
    return 1 if failed else 0


# --------------------------------------------------------------------------- #
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--source", choices=("temporary", "higgsfield", "auto"), default="auto",
                    help="temporary = procedural stand-ins only; higgsfield/auto = use generated files in "
                         "assets/audio/higgsfield/ where present, procedural fallback per asset (default: auto)")
    ap.add_argument("--seed", type=int, default=None, help="random seed (default: production.json 'seed')")
    ap.add_argument("--selftest", action="store_true", help="run the unit tests on synthetic input and exit")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()

    tl = mech.delivery_timeline()            # the film as delivered (config/timeline.json "edit")
    prod = mech.load_production()
    seed = int(prod["seed"] if args.seed is None else args.seed)
    manifest = write_temporary_assets(seed, tl)
    print(f"temporary assets (procedural, seed {seed}) -> {TEMP_DIR.relative_to(ROOT)}/")
    for a in manifest["assets"]:
        m = a["measured"]
        print(f"  {a['file']:<32} onset {a['onset_sample']:>5}  {a['duration_s'] * 1000:7.1f} ms  "
              f"centroid {m['spectral_centroid_hz']:6.0f} Hz  -60 dB after {m['time_to_minus60db_ms']:6.1f} ms")
    res = build_mix(tl, prod, seed=seed, source=args.source)
    pl = res["placement"]
    print(f"mix: {pl['event_count']} placements, sources {pl['asset_sources']}")
    for k, note in sorted(pl["asset_source_notes"].items()):
        print(f"  {k}: {pl['asset_sources'][k]:<10} {note}")
    pm = pl["premaster"]
    print(f"pre-master: {res['mix'].shape[0]} samples, sample peak {pm['sample_peak_dbfs']} dBFS, "
          f"true peak {pm['true_peak_dbtp']} dBTP, first non-zero sample {pm['first_nonzero_sample']}, "
          f"last {pm['last_nonzero_sample']}")
    for k, p in res["paths"].items():
        print(f"  wrote {Path(p).relative_to(ROOT)}")
    print("NOTE: nothing here was listened to; these are synthesis parameters and measurements only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
