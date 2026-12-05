#!/usr/bin/env python3
"""Gentle mastering and automated measurement for THE SOUND OF TIME 001.

    python3 src/master.py [--in assets/audio/final/mix_premaster.wav]
                          [--out output/365_The_Sound_of_Time_001_mix.wav]
    python3 src/master.py --selftest

Chain (all causal, stereo-linked, nothing else):
    1. 2nd-order Butterworth high-pass at 80 Hz (DC / sub removal)
    2. optional mild high shelf above 10 kHz, only if a measured criterion asks for it
    3. static gain up to the true-peak target (-1.2 dBTP)
    4. look-ahead true-peak limiter as a safety net (idle when step 3 is exact)
No compression, no reverb, no dither (digital silence between events is kept).

Importable for QC:
    measure_loudness(path) -> dict
    measure_true_peak(path) -> float            (dBTP, 4x oversampling)
    analyse_sync(mix_path, timeline) -> dict

Every number produced here is an AUTOMATED MEASUREMENT.  Nothing was listened to.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from scipy import signal
from scipy.ndimage import minimum_filter1d

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mechanisms as mech  # noqa: E402

ROOT = mech.ROOT
DEFAULT_IN = ROOT / "assets" / "audio" / "final" / "mix_premaster.wav"
QC_DIR = ROOT / "quality_control"

TARGET_TRUE_PEAK_DBTP = -1.2        # where the gain stage aims; the binding ceiling comes from production.json
HIGH_PASS_HZ = 80.0
SHELF_HZ = 10000.0
SHELF_DB = -1.5
SHELF_TRIGGER_FRACTION = 0.20       # shelf only if more than 20 % of the energy lies above 10 kHz
SYNC_HALF_WINDOW = 1200             # samples searched either side of the intended sample
SYNC_TOLERANCE = 800                # one video frame
COARSE_DB = -12.0                   # onset = first sample this far below the local peak ...
FLOOR_DB = -36.0                    # ... back-tracked to the first sample above this floor
BACKTRACK = 64


def _db(x: float) -> float:
    return float(20.0 * np.log10(max(float(x), 1e-12)))


def _lin(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def _r(x, nd=3):
    return None if x is None or not np.isfinite(x) else round(float(x), nd)


# --------------------------------------------------------------------------- #
# file access
# --------------------------------------------------------------------------- #
def read_audio(path: str | Path) -> tuple[np.ndarray, int]:
    """(samples[n, channels] float64, sample_rate).  WAV/FLAC via soundfile; any
    other container (e.g. the final .mp4) is decoded with ffmpeg."""
    path = Path(path)
    try:
        x, sr = sf.read(str(path), dtype="float64", always_2d=True)
        return x, int(sr)
    except Exception:
        probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                                "stream=sample_rate,channels", "-of", "json", str(path)],
                               capture_output=True, text=True, check=True)
        st = json.loads(probe.stdout)["streams"][0]
        sr, ch = int(st["sample_rate"]), int(st["channels"])
        raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-vn", "-f", "f32le", "-"],
                             capture_output=True, check=True).stdout
        return np.frombuffer(raw, dtype="<f4").astype(np.float64).reshape(-1, ch), sr


def write_pcm24(path: str | Path, y: np.ndarray, sr: int) -> None:
    """24-bit WAV with round-to-nearest quantisation and no dither.  (libsndfile's
    own float -> 24-bit conversion truncates downwards, which leaves a -1 LSB
    residue under every decaying negative tail; rounding lets tails reach true zero.)"""
    q = np.clip(np.round(np.asarray(y, dtype=np.float64) * 8388608.0), -8388608, 8388607).astype(np.int32) * 256
    sf.write(str(path), q, sr, subtype="PCM_24")


# --------------------------------------------------------------------------- #
# peak measurement
# --------------------------------------------------------------------------- #
_INTERP_FIR: dict[int, np.ndarray] = {}


def _interp_fir(factor: int) -> np.ndarray:
    """Interpolation low-pass for true-peak measurement: 64 taps per phase,
    Kaiser beta 10 (stop band about -100 dB, pass band flat to ~21.6 kHz at
    48 kHz).  On test tones it agrees with exact FFT interpolation to 0.001 dB;
    scipy's default resample_poly filter is off by up to ~0.04 dB."""
    if factor not in _INTERP_FIR:
        _INTERP_FIR[factor] = signal.firwin(64 * factor + 1, 1.0 / factor, window=("kaiser", 10.0))
    return _INTERP_FIR[factor]


def _oversampled_abs(x: np.ndarray, factor: int = 4) -> np.ndarray:
    """|x| at `factor` x the sample rate (polyphase FIR), max over channels."""
    up = signal.resample_poly(x, factor, 1, axis=0, window=_interp_fir(factor))
    return np.max(np.abs(up), axis=1)


def true_peak_linear(x: np.ndarray, factor: int = 4) -> float:
    if x.size == 0:
        return 0.0
    return float(max(_oversampled_abs(x, factor).max(), np.max(np.abs(x))))


def true_peak_fft_linear(x: np.ndarray, factor: int = 8) -> float:
    """Second estimator: exact band-limited (FFT) interpolation at 8x."""
    if x.size == 0:
        return 0.0
    up = signal.resample(x, x.shape[0] * factor, axis=0)
    return float(max(np.max(np.abs(up)), np.max(np.abs(x))))


def measure_true_peak(path: str | Path) -> float:
    """True peak of a file in dBTP: 4x oversampling (ITU-R BS.1770 Annex 2
    method), maximum over channels."""
    x, _ = read_audio(path)
    return _db(true_peak_linear(x, 4))


# --------------------------------------------------------------------------- #
# loudness (ITU-R BS.1770-4 / EBU R 128)
# --------------------------------------------------------------------------- #
def _k_weight(x: np.ndarray, sr: int) -> np.ndarray:
    """K-weighting (shelf + RLB high-pass); reproduces the BS.1770 coefficients at 48 kHz."""
    f0, g, q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    k = np.tan(np.pi * f0 / sr)
    vh = 10.0 ** (g / 20.0)
    vb = vh ** 0.4996667741545416
    a0 = 1.0 + k / q + k * k
    b1 = [(vh + vb * k / q + k * k) / a0, 2.0 * (k * k - vh) / a0, (vh - vb * k / q + k * k) / a0]
    a1 = [1.0, 2.0 * (k * k - 1.0) / a0, (1.0 - k / q + k * k) / a0]
    f0, q = 38.13547087602444, 0.5003270373238773
    k = np.tan(np.pi * f0 / sr)
    a0 = 1.0 + k / q + k * k
    b2 = [1.0, -2.0, 1.0]
    a2 = [1.0, 2.0 * (k * k - 1.0) / a0, (1.0 - k / q + k * k) / a0]
    return signal.lfilter(b2, a2, signal.lfilter(b1, a1, x, axis=0), axis=0)


def _block_loudness(z: np.ndarray, sr: int, win_s: float, hop_s: float) -> np.ndarray:
    """Loudness (LUFS) of sliding blocks of the K-weighted signal z."""
    w, h = int(round(win_s * sr)), max(1, int(round(hop_s * sr)))
    if len(z) < w:
        return np.array([])
    cs = np.concatenate([[0.0], np.cumsum(np.sum(z * z, axis=1))])
    starts = np.arange(0, len(z) - w + 1, h)
    e = (cs[starts + w] - cs[starts]) / w
    return -0.691 + 10.0 * np.log10(np.maximum(e, 1e-30))


def _gated(block_lufs: np.ndarray, rel_gate_lu: float) -> np.ndarray:
    """Blocks that survive the -70 LUFS absolute gate and the relative gate."""
    b = block_lufs[block_lufs > -70.0]
    if len(b) == 0:
        return b
    mean = -0.691 + 10.0 * np.log10(np.mean(10.0 ** ((b + 0.691) / 10.0)))
    return b[b > mean + rel_gate_lu]


def _ffmpeg_ebur128(path: Path) -> dict:
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-nostdin", "-i", str(path), "-filter_complex",
           "ebur128=peak=sample+true", "-f", "null", "-"]
    err = subprocess.run(cmd, capture_output=True, text=True).stderr
    out: dict = {"available": "Summary:" in err}
    if not out["available"]:
        out["error"] = err[-400:]
        return out
    ms = re.findall(r"\bM:\s*(-?\d+(?:\.\d+)?)\s+S:\s*(-?\d+(?:\.\d+)?)", err)
    if ms:
        out["momentary_max_lufs"] = max(float(m) for m, _ in ms)
        out["short_term_max_lufs"] = max(float(s) for _, s in ms)
    summ = err[err.rfind("Summary:"):]

    def grab(pattern):
        m = re.search(pattern, summ, re.S)
        if not m:
            return None
        try:
            return float(m.group(1))
        except ValueError:
            return float("-inf")

    out["integrated_lufs"] = grab(r"I:\s*(-?[\d.]+|-?inf)\s*LUFS")
    out["lra_lu"] = grab(r"LRA:\s*(-?[\d.]+|-?inf)\s*LU")
    out["lra_low_lufs"] = grab(r"LRA low:\s*(-?[\d.]+|-?inf)\s*LUFS")
    out["lra_high_lufs"] = grab(r"LRA high:\s*(-?[\d.]+|-?inf)\s*LUFS")
    out["sample_peak_dbfs"] = grab(r"Sample peak:\s*Peak:\s*(-?[\d.]+|-?inf)\s*dBFS")
    out["true_peak_dbtp"] = grab(r"True peak:\s*Peak:\s*(-?[\d.]+|-?inf)\s*dBFS")
    return out


def _ffmpeg_loudnorm(path: Path) -> dict:
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-nostdin", "-i", str(path), "-af", "loudnorm=print_format=json",
           "-f", "null", "-"]
    err = subprocess.run(cmd, capture_output=True, text=True).stderr
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", err, re.S)
    if not m:
        return {"available": False}
    j = json.loads(m.group(0))

    def num(k):
        try:
            return float(j[k])
        except (KeyError, ValueError):
            return None

    return {"available": True, "integrated_lufs": num("input_i"), "true_peak_dbtp": num("input_tp"),
            "lra_lu": num("input_lra"), "gate_threshold_lufs": num("input_thresh")}


def measure_loudness(path: str | Path) -> dict:
    """Loudness and peak measurements of an audio file, by two independent
    implementations: pyloudnorm / own BS.1770-4 code, and ffmpeg (ebur128, loudnorm).

    Top-level keys (dB values, None where not measurable):
        integrated_lufs, momentary_max_lufs, short_term_max_lufs, lra_lu,
        sample_peak_dbfs, true_peak_dbtp
    plus per-implementation detail and the disagreements between them.
    """
    path = Path(path)
    x, sr = read_audio(path)
    n, ch = x.shape
    out: dict = {"path": str(path), "sample_rate": sr, "channels": ch, "samples": int(n),
                 "duration_s": round(n / sr, 6), "method": "automated measurement (no listening)"}

    meter = pyln.Meter(sr)                               # BS.1770-4, 400 ms blocks, 75 % overlap
    try:
        i_pyln = float(meter.integrated_loudness(x))
    except Exception:
        i_pyln = float("-inf")
    try:
        lra_pyln = float(meter.loudness_range(x))
    except Exception:
        lra_pyln = None

    z = _k_weight(x, sr)
    mom = _block_loudness(z, sr, 0.4, 0.1)               # momentary, 10 Hz update (EBU Mode)
    mom_dense = _block_loudness(z, sr, 0.4, 0.001)       # same window, 1 ms hop: grid-independent maximum
    st = _block_loudness(z, sr, 3.0, 0.1)                # short-term
    st_dense = _block_loudness(z, sr, 3.0, 0.001)
    g = _gated(mom, -10.0)
    i_own = float(-0.691 + 10.0 * np.log10(np.mean(10.0 ** ((g + 0.691) / 10.0)))) if len(g) else float("-inf")
    gs = _gated(st, -20.0)
    lra_own = float(np.percentile(gs, 95) - np.percentile(gs, 10)) if len(gs) else 0.0

    sample_peak = _db(np.max(np.abs(x))) if n else float("-inf")
    tp4 = _db(true_peak_linear(x, 4))
    tp8 = _db(true_peak_fft_linear(x, 8))
    ff = _ffmpeg_ebur128(path)
    ln = _ffmpeg_loudnorm(path)

    out.update({
        "integrated_lufs": _r(i_pyln, 2),
        "momentary_max_lufs": _r(mom.max() if len(mom) else None, 2),
        "short_term_max_lufs": _r(st.max() if len(st) else None, 2),
        "lra_lu": _r(lra_own, 2),
        "sample_peak_dbfs": _r(sample_peak, 3),
        "true_peak_dbtp": _r(tp4, 3),
        "peak_to_loudness_ratio_lu": _r(tp4 - i_pyln, 2) if np.isfinite(i_pyln) else None,
        "pyloudnorm": {"integrated_lufs": _r(i_pyln, 2), "lra_lu": _r(lra_pyln, 2)},
        "own_bs1770": {
            "integrated_lufs": _r(i_own, 2),
            "momentary_max_lufs_100ms_hop": _r(mom.max() if len(mom) else None, 2),
            "momentary_max_lufs_1ms_hop": _r(mom_dense.max() if len(mom_dense) else None, 2),
            "short_term_max_lufs_100ms_hop": _r(st.max() if len(st) else None, 2),
            "short_term_max_lufs_1ms_hop": _r(st_dense.max() if len(st_dense) else None, 2),
            "lra_lu": _r(lra_own, 2),
            "gated_blocks_used": int(len(g)), "blocks_total": int(len(mom)),
            "true_peak_dbtp_4x_polyphase": _r(tp4, 3), "true_peak_dbtp_8x_fft": _r(tp8, 3),
        },
        "ffmpeg_ebur128": ff,
        "ffmpeg_loudnorm": ln,
    })
    dis = {}
    if ff.get("integrated_lufs") is not None and np.isfinite(i_pyln):
        dis["integrated_lu_pyloudnorm_minus_ffmpeg_ebur128"] = _r(i_pyln - ff["integrated_lufs"], 2)
    if ln.get("integrated_lufs") is not None and np.isfinite(i_pyln):
        dis["integrated_lu_pyloudnorm_minus_ffmpeg_loudnorm"] = _r(i_pyln - ln["integrated_lufs"], 2)
    if np.isfinite(i_pyln) and np.isfinite(i_own):
        dis["integrated_lu_pyloudnorm_minus_own"] = _r(i_pyln - i_own, 2)
    if ff.get("true_peak_dbtp") is not None:
        dis["true_peak_db_own4x_minus_ffmpeg_ebur128"] = _r(tp4 - ff["true_peak_dbtp"], 3)
    if ln.get("true_peak_dbtp") is not None:
        dis["true_peak_db_own4x_minus_ffmpeg_loudnorm"] = _r(tp4 - ln["true_peak_dbtp"], 3)
    if ff.get("lra_lu") is not None:
        dis["lra_lu_own_minus_ffmpeg_ebur128"] = _r(lra_own - ff["lra_lu"], 2)
    if lra_pyln is not None:
        dis["lra_lu_own_minus_pyloudnorm"] = _r(lra_own - lra_pyln, 2)
    if ff.get("momentary_max_lufs") is not None and len(mom):
        dis["momentary_max_lu_own_minus_ffmpeg"] = _r(float(mom.max()) - ff["momentary_max_lufs"], 2)
    if ff.get("short_term_max_lufs") is not None and len(st):
        dis["short_term_max_lu_own_minus_ffmpeg"] = _r(float(st.max()) - ff["short_term_max_lufs"], 2)
    out["disagreements"] = dis
    tps = [tp4, tp8] + [d["true_peak_dbtp"] for d in (ff, ln) if d.get("true_peak_dbtp") is not None]
    out["true_peak_dbtp_highest_of_all_estimators"] = _r(max(tps), 3)
    out["notes"] = [
        "ffmpeg ebur128 prints one decimal; loudnorm prints two.",
        "ffmpeg loudnorm is a normaliser whose input statistics are a by-product; on short sparse material its "
        "integrated value can sit apart from the three BS.1770 meters (pyloudnorm, own code, ffmpeg ebur128). Where "
        "they differ, the three meters are the reference; the cause of loudnorm's offset was not established.",
        "Momentary/short-term maxima depend on where the 100 ms measurement grid falls; the 1 ms-hop values are the "
        "grid-independent maxima of the same windows.",
        "LRA: EBU Tech 3342 on 3 s blocks at a 100 ms hop (own code, same schedule as ffmpeg ebur128). pyloudnorm "
        "uses a 1 s hop, i.e. about a dozen blocks for 15 s, so its LRA can differ by several LU on this programme; "
        "LRA is poorly conditioned for a 15 s sparse file whichever schedule is used.",
    ]
    return out


# --------------------------------------------------------------------------- #
# mastering
# --------------------------------------------------------------------------- #
def _high_shelf_sos(sr: int, f0: float, gain_db: float, slope: float = 0.7) -> np.ndarray:
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * f0 / sr
    cw, sw = np.cos(w0), np.sin(w0)
    alpha = sw / 2.0 * np.sqrt((a + 1.0 / a) * (1.0 / slope - 1.0) + 2.0)
    k = 2.0 * np.sqrt(a) * alpha
    b = [a * ((a + 1) + (a - 1) * cw + k), -2 * a * ((a - 1) + (a + 1) * cw), a * ((a + 1) + (a - 1) * cw - k)]
    den = [(a + 1) - (a - 1) * cw + k, 2 * ((a - 1) - (a + 1) * cw), (a + 1) - (a - 1) * cw - k]
    return np.array([[b[0] / den[0], b[1] / den[0], b[2] / den[0], 1.0, den[1] / den[0], den[2] / den[0]]])


def energy_fraction_above(x: np.ndarray, sr: int, hz: float) -> float:
    f, p = signal.welch(x.mean(axis=1), sr, nperseg=4096)
    return float(p[f >= hz].sum() / (p.sum() + 1e-30))


def lookahead_limiter(x: np.ndarray, sr: int, ceiling_db: float, lookahead_ms: float = 1.5,
                      release_ms: float = 60.0, max_passes: int = 4) -> tuple[np.ndarray, dict]:
    """Stereo-linked look-ahead true-peak limiter.

    The gain needed at every sample is derived from the oversampled peak (the
    higher of the 4x polyphase and 8x FFT estimates), held from `lookahead`
    before to `lookahead` after each over, released
    exponentially and smoothed with a Hann window that fits inside the hold, so
    the gain is already down when the peak arrives and never moves abruptly.
    If nothing exceeds the ceiling the signal is returned untouched.
    """
    ceiling = _lin(ceiling_db)
    look = max(2, int(round(lookahead_ms * 1e-3 * sr)))
    total_gain = np.ones(x.shape[0])
    y = x
    internal = ceiling
    passes = 0
    for _ in range(max_passes):
        ov = _oversampled_abs(y, 4).reshape(-1, 4).max(axis=1)
        ov8 = np.max(np.abs(signal.resample(y, y.shape[0] * 8, axis=0)), axis=1).reshape(-1, 8).max(axis=1)
        pk = np.maximum(np.maximum(ov, ov8), np.max(np.abs(y), axis=1))
        pk = np.maximum(pk, np.concatenate([[0.0], pk[:-1]]))     # an inter-sample peak belongs to both neighbours
        if pk.max() <= ceiling * (1.0 + 1e-9):
            break
        passes += 1
        need = np.minimum(1.0, internal / np.maximum(pk, 1e-20))
        held = minimum_filter1d(need, size=2 * look + 1, mode="nearest")
        rel = np.exp(-1.0 / (release_ms * 1e-3 * sr))
        g = held.copy()
        for i in range(1, len(g)):                                # exponential release (rising gain only)
            r = rel * g[i - 1] + (1.0 - rel)
            if r < g[i]:
                g[i] = r
        win = signal.windows.hann(look + 1)
        g = np.minimum(np.convolve(g, win / win.sum(), mode="same"), 1.0)
        g[g > 1.0 - 1e-6] = 1.0                                   # fully released = exactly unity
        y = y * g[:, None]
        total_gain *= g
        internal *= _lin(-0.05)                                   # tighten if a pass left a residual over
    info = {"ceiling_dbtp": ceiling_db, "engaged": bool(passes > 0), "passes": passes,
            "max_gain_reduction_db": round(-_db(total_gain.min()), 3),
            "samples_with_gain_reduction": int(np.count_nonzero(total_gain < 1.0 - 1e-9)),
            "lookahead_ms": lookahead_ms, "release_ms": release_ms}
    return y, info


def master_audio(x: np.ndarray, sr: int, target_tp_db: float = TARGET_TRUE_PEAK_DBTP,
                 shelf: str = "auto") -> tuple[np.ndarray, dict]:
    """Apply the mastering chain to x[n, 2].  Returns (y, processing record)."""
    info: dict = {"chain": []}
    sos = signal.butter(2, HIGH_PASS_HZ, "highpass", fs=sr, output="sos")
    y = signal.sosfilt(sos, x, axis=0)
    info["chain"].append({"stage": "high_pass", "type": "Butterworth 2nd order, causal (no pre-ringing)",
                          "cutoff_hz": HIGH_PASS_HZ})
    frac = energy_fraction_above(y, sr, SHELF_HZ)
    use_shelf = (shelf == "on") or (shelf == "auto" and frac > SHELF_TRIGGER_FRACTION)
    if use_shelf:
        y = signal.sosfilt(_high_shelf_sos(sr, SHELF_HZ, SHELF_DB), y, axis=0)
    info["chain"].append({
        "stage": "high_shelf", "applied": bool(use_shelf), "frequency_hz": SHELF_HZ,
        "gain_db": SHELF_DB if use_shelf else 0.0,
        "energy_fraction_above_10khz": round(frac, 4), "trigger_fraction": SHELF_TRIGGER_FRACTION,
        "decision": ("applied" if use_shelf else "not applied") + f": {frac * 100:.1f} % of the energy lies above "
                    f"10 kHz (rule: shelf only above {SHELF_TRIGGER_FRACTION * 100:.0f} %). "
                    "A measured proxy, not a listening judgement."})
    tp = max(true_peak_linear(y, 4), true_peak_fft_linear(y, 8))     # the more conservative estimator
    gain = _lin(target_tp_db) / tp
    y = y * gain
    info["chain"].append({"stage": "static_gain", "gain_db": round(_db(gain), 3),
                          "true_peak_before_dbtp": round(_db(tp), 3), "target_true_peak_dbtp": target_tp_db})
    y, lim = lookahead_limiter(y, sr, target_tp_db)
    info["chain"].append({"stage": "true_peak_limiter", **lim})
    info["dither"] = "none (digital silence between events is preserved); 24-bit round-to-nearest"
    return y, info


# --------------------------------------------------------------------------- #
# sync analysis
# --------------------------------------------------------------------------- #
def detect_onset(env: np.ndarray, intended: int, half_window: int = SYNC_HALF_WINDOW) -> dict | None:
    """Onset of the transient nearest to `intended` in the peak envelope `env`.

    coarse  = first sample in [intended - hw, intended + hw] whose instantaneous
              energy is within COARSE_DB of the local peak;
    refined = coarse walked back (<= BACKTRACK samples) to the first sample
              above max(FLOOR_DB re local peak, 2 x the level just before).
    The coarse value is robust (it ignores a faint pre-contact or a bed under
    the transient); the refined value is the first sample of the transient.
    """
    lo = max(0, intended - half_window)
    hi = min(len(env), intended + half_window + 1)
    if hi <= lo:
        return None
    seg = env[lo:hi]
    peak = float(seg.max())
    if peak <= 0.0:
        return None
    thr = peak * _lin(COARSE_DB)
    coarse = lo + int(np.argmax(seg >= thr))
    b0 = max(0, coarse - BACKTRACK)
    p0 = max(0, b0 - 192)
    background = float(env[p0:b0].max()) if b0 > p0 else 0.0
    floor = max(peak * _lin(FLOOR_DB), 2.0 * background)
    refined = coarse
    if floor < thr:
        idx = np.nonzero(env[b0:coarse + 1] >= floor)[0]
        if len(idx):
            refined = b0 + int(idx[0])
    return {"coarse": coarse, "refined": refined, "local_peak": peak,
            "local_peak_sample": lo + int(np.argmax(seg))}


def sync_targets(tl: dict) -> list[dict]:
    """Every transient-synced event of the timeline with its intended sample."""
    t: list[dict] = []
    clicks = mech.crown_click_times(tl)
    for ev in mech.events(tl, "crown_wind"):
        t.append({"id": f"{ev['id']}_onset", "kind": "winding_onset", "sample": mech.frame_to_sample(tl, ev["frame"]),
                  "frame": ev["frame"]})
        own = [c for c in clicks if c["event"] == ev["id"]]
        for label, c in (("first", own[0]), ("last", own[-1])):
            t.append({"id": f"{ev['id']}_{label}_click", "kind": "ratchet_click", "sample": c["sample"],
                      "frame": c["frame"]})
    for kind in ("bezel_detent", "bracelet_articulation", "clasp_fold", "safety_catch"):
        for ev in mech.events(tl, kind):
            t.append({"id": ev["id"], "kind": kind, "sample": mech.frame_to_sample(tl, ev["frame"]),
                      "frame": ev["frame"]})
    for b in mech.escapement_beats(tl):
        t.append({"id": f"tick_{b['index']:03d}", "kind": "escapement_tick", "sample": b["sample"],
                  "frame": b["frame"], "beat_index": b["index"], "shot": b["shot"]})
    t.sort(key=lambda d: d["sample"])
    return t


def _event_regions(tl: dict) -> list[dict]:
    """Coarse time regions used to say which event owns a peak."""
    spf = tl["audio"]["samples_per_frame"]
    reg = []
    for ev in mech.events(tl, "crown_wind"):
        s = mech.frame_to_sample(tl, ev["frame"])
        reg.append({"id": ev["id"], "start": s, "end": s + ev["duration_frames"] * spf + 960})
    for ev in mech.events(tl, "bezel_detent"):
        s = mech.frame_to_sample(tl, ev["frame"])
        reg.append({"id": ev["id"], "start": s - 240, "end": s + 9600})
    for ev in mech.events(tl, "bracelet_articulation"):
        s = mech.frame_to_sample(tl, ev["frame"])
        reg.append({"id": ev["id"], "start": s - 240, "end": s + ev["duration_frames"] * spf + 4800})
    for ev in mech.events(tl, "clasp_fold"):
        s = mech.frame_to_sample(tl, ev["frame"])
        reg.append({"id": ev["id"], "start": s - 2400, "end": s + 14400})
    for ev in mech.events(tl, "safety_catch"):
        s = mech.frame_to_sample(tl, ev["frame"])
        reg.append({"id": ev["id"], "start": s - 240, "end": s + 19200})
    beats = mech.escapement_beats(tl)
    step = tl["watch_state"]["seconds_hand"]["beat_interval_samples"]
    for shot in sorted({b["shot"] for b in beats}):
        own = [b for b in beats if b["shot"] == shot]
        reg.append({"id": f"escapement_shot_{shot}", "start": own[0]["sample"], "end": own[-1]["sample"] + step})
    return reg


def analyse_sync(mix_path: str | Path, timeline: dict | str | Path | None = None) -> dict:
    """Measure where every transient-synced event actually starts in `mix_path`
    and compare with the timeline.  Automated measurement, not a listening test.

    Returns a dict with: events[] (intended / detected sample, error in samples,
    ms and frames, pass), summary, escapement interval statistics, peak
    ownership (which event holds the file's maximum) and file-level checks.
    """
    tl = timeline if isinstance(timeline, dict) else (mech.delivery_timeline() if timeline is None else mech.load_timeline(timeline))
    x, sr = read_audio(mix_path)
    n = x.shape[0]
    au = tl["audio"]
    spf = au["samples_per_frame"]
    env = np.max(np.abs(x), axis=1)

    rows = []
    for t in sync_targets(tl):
        d = detect_onset(env, t["sample"])
        row = {"id": t["id"], "kind": t["kind"], "intended_sample": int(t["sample"]),
               "intended_frame": round(float(t["frame"]), 4), "intended_time_s": round(t["sample"] / sr, 6)}
        if d is None:
            row.update({"detected_sample": None, "threshold_crossing_sample": None, "error_samples": None,
                        "error_ms": None, "error_frames": None, "pass": False})
        else:
            err = d["refined"] - t["sample"]
            row.update({"detected_sample": int(d["refined"]), "threshold_crossing_sample": int(d["coarse"]),
                        "error_samples": int(err), "error_ms": round(err / sr * 1000.0, 4),
                        "error_frames": round(err / spf, 5),
                        "threshold_crossing_error_samples": int(d["coarse"] - t["sample"]),
                        "local_peak_dbfs": round(_db(d["local_peak"]), 2),
                        "pass": bool(abs(err) <= SYNC_TOLERANCE)})
        rows.append(row)

    found = [r for r in rows if r["detected_sample"] is not None]
    errs = np.array([r["error_samples"] for r in found]) if found else np.array([0])
    worst = max(found, key=lambda r: abs(r["error_samples"])) if found else None
    summary = {
        "events_checked": len(rows), "events_detected": len(found),
        "events_passed": int(sum(r["pass"] for r in rows)), "all_pass": bool(all(r["pass"] for r in rows)),
        "tolerance_samples": SYNC_TOLERANCE,
        "worst_abs_error_samples": int(np.max(np.abs(errs))),
        "worst_event": worst["id"] if worst else None,
        "worst_abs_error_ms": round(float(np.max(np.abs(errs))) / sr * 1000.0, 4),
        "worst_abs_error_frames": round(float(np.max(np.abs(errs))) / spf, 5),
        "mean_abs_error_samples": round(float(np.mean(np.abs(errs))), 3),
        "worst_abs_threshold_crossing_error_samples":
            int(max((abs(r["threshold_crossing_error_samples"]) for r in found), default=0)),
        "events_with_zero_error": int(np.count_nonzero(errs == 0)) if found else 0,
    }

    # -- escapement intervals -------------------------------------------------- #
    ticks = [r for r in rows if r["kind"] == "escapement_tick" and r["detected_sample"] is not None]
    det = np.array([r["detected_sample"] for r in ticks])
    step = tl["watch_state"]["seconds_hand"]["beat_interval_samples"]
    if len(det) > 1:
        iv = np.diff(det)
        esc = {"ticks_expected": len([r for r in rows if r["kind"] == "escapement_tick"]),
               "ticks_detected": int(len(det)), "expected_interval_samples": step,
               "interval_min_samples": int(iv.min()), "interval_max_samples": int(iv.max()),
               "interval_mean_samples": round(float(iv.mean()), 4), "interval_std_samples": round(float(iv.std()), 4),
               "all_intervals_exact": bool(np.all(iv == step)),
               "first_tick_detected_sample": int(det[0]), "last_tick_detected_sample": int(det[-1]),
               "all_ticks_on_n_times_interval": bool(np.all(det % step == 0))}
    else:
        esc = {"ticks_detected": int(len(det)), "all_intervals_exact": False}

    # -- who owns the maximum --------------------------------------------------- #
    ov = _oversampled_abs(x, 4)
    regions = _event_regions(tl)
    peaks = []
    for rg in regions:
        a, b = max(0, rg["start"]), min(n, rg["end"])
        if b <= a:
            continue
        peaks.append({"id": rg["id"], "sample_peak_dbfs": round(_db(env[a:b].max()), 3),
                      "true_peak_dbtp": round(_db(max(ov[4 * a:4 * b].max(), env[a:b].max())), 3)})
    gmax = int(np.argmax(env))
    owner = next((rg["id"] for rg in regions if rg["start"] <= gmax < rg["end"]), None)
    tmax = int(np.argmax(ov)) // 4
    owner_tp = next((rg["id"] for rg in regions if rg["start"] <= tmax < rg["end"]), None)
    safety = next((p for p in peaks if p["id"] == "safety_catch"), None)
    others = [p for p in peaks if p["id"] != "safety_catch"]
    runner = max(others, key=lambda p: p["true_peak_dbtp"]) if others else None
    peak_info = {
        "global_sample_peak_dbfs": round(_db(env.max()), 3), "global_sample_peak_at_sample": gmax,
        "global_sample_peak_event": owner,
        "global_true_peak_dbtp": round(_db(max(ov.max(), env.max())), 3), "global_true_peak_at_sample": tmax,
        "global_true_peak_event": owner_tp,
        "safety_catch_in_this_cut": bool(safety),
        "safety_catch_holds_maximum": bool(owner == "safety_catch" and owner_tp == "safety_catch") if safety else None,
        "next_strongest_event": runner["id"] if runner else None,
        "safety_catch_margin_db_true_peak": round(safety["true_peak_dbtp"] - runner["true_peak_dbtp"], 3)
        if safety and runner else None,
        "safety_catch_margin_db_sample_peak": round(
            safety["sample_peak_dbfs"] - max(p["sample_peak_dbfs"] for p in others), 3) if safety and others else None,
        "per_event_peaks": peaks,
    }
    if peak_info["safety_catch_margin_db_true_peak"] is not None:
        peak_info["margin_at_least_3db"] = bool(min(peak_info["safety_catch_margin_db_true_peak"],
                                                    peak_info["safety_catch_margin_db_sample_peak"]) >= 3.0)

    # -- file-level checks ------------------------------------------------------ #
    nz = np.nonzero(env > 0.0)[0]
    first_nz = int(nz[0]) if len(nz) else None
    last_nz = int(nz[-1]) if len(nz) else None
    first_stroke = mech.events(tl, "crown_wind")[0]
    start_allowed = mech.frame_to_sample(tl, first_stroke["frame"])
    first_click = next((r for r in rows if r["kind"] == "ratchet_click"), None)
    last_tick = mech.escapement_beats(tl)[-1]["sample"]
    tail = env[last_tick:]
    blocks = [float(tail[i:i + 96].max()) for i in range(480, len(tail), 96)]   # 2 ms blocks after the beat's cluster
    rising = [i for i in range(1, len(blocks)) if blocks[i] > blocks[i - 1] * 1.05 and blocks[i] > env.max() * 1e-4]
    in_region = np.zeros(n, dtype=bool)
    for rg in regions:
        in_region[max(0, rg["start"]):min(n, rg["end"])] = True
    outside = env[~in_region]
    checks = {
        "sample_rate": sr, "channels": int(x.shape[1]), "samples": int(n),
        "length_is_exact": bool(n == au["total_samples"] and sr == au["sample_rate"]),
        "max_abs_sample": round(float(env.max()), 7), "no_sample_at_or_above_full_scale": bool(env.max() < 1.0),
        "first_nonzero_sample": first_nz,
        "first_nonzero_frame": round(first_nz / spf, 4) if first_nz is not None else None,
        "first_sample_above_minus60dbfs": int(np.argmax(env > 1e-3)) if env.max() > 1e-3 else None,
        "first_sound_not_before_first_stroke": bool(first_nz is not None and first_nz >= start_allowed),
        "first_click_time_s": round(first_click["detected_sample"] / sr, 6)
        if first_click and first_click["detected_sample"] is not None else None,
        "first_click_before_0_250_s": bool(first_click and first_click["detected_sample"] is not None
                                           and first_click["detected_sample"] / sr < 0.250),
        "last_nonzero_sample": last_nz,
        "last_nonzero_time_s": round(last_nz / sr, 6) if last_nz is not None else None,
        "final_tick_sample": int(last_tick),
        "sound_after_final_tick_ms": round((last_nz - last_tick) / sr * 1000.0, 3) if last_nz is not None else None,
        "only_decay_after_final_tick": bool(len(rising) == 0),
        "last_100ms_peak_dbfs": round(_db(env[-int(0.1 * sr):].max()), 2) if env[-int(0.1 * sr):].max() > 0 else None,
        "last_100ms_digitally_silent": bool(env[-int(0.1 * sr):].max() == 0.0),
        "peak_outside_event_regions_dbfs": round(_db(outside.max()), 2) if len(outside) and outside.max() > 0 else None,
        "digital_silence_between_events": bool(len(outside) == 0 or outside.max() == 0.0),
        "exactly_zero_fraction_of_file": round(float(np.count_nonzero(env == 0.0)) / max(n, 1), 5),
        "interchannel_correlation": round(float(np.corrcoef(x[:, 0], x[:, 1])[0, 1]), 5) if x.shape[1] > 1 else 1.0,
        "mono_sum_peak_dbfs": round(_db(np.max(np.abs(x.mean(axis=1)))), 3),
    }
    return {
        "file": str(mix_path),
        "method": ("AUTOMATED MEASUREMENT, not a listening test. Envelope = max(|L|, |R|) per sample. "
                   f"Onset: first sample within +/-{SYNC_HALF_WINDOW} samples of the intended position that is "
                   f"within {abs(COARSE_DB):.0f} dB of the local peak (threshold_crossing_sample), walked back up to "
                   f"{BACKTRACK} samples to the first sample above max({FLOOR_DB:.0f} dB re local peak, 2x the "
                   "preceding level) (detected_sample). Pass: |detected - intended| <= "
                   f"{SYNC_TOLERANCE} samples (one video frame at {tl['fps']} fps)."),
        "summary": summary, "escapement": esc, "peak": peak_info, "file_checks": checks, "events": rows,
    }


def write_sync_reports(res: dict, json_path: Path, md_path: Path) -> None:
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(res, indent=1) + "\n")
    s, e, p, c = res["summary"], res["escapement"], res["peak"], res["file_checks"]
    yn = lambda v: "yes" if v else "NO"                               # noqa: E731
    L = ["# Sync report - automated measurement", "",
         "**These are automated measurements of the audio file, not listening tests.** Nobody auditioned this mix.",
         "", f"File: `{res['file']}`", "", res["method"], "", "## Summary", "",
         "| Check | Result |", "|---|---|",
         f"| Events checked / detected / passed | {s['events_checked']} / {s['events_detected']} / {s['events_passed']} |",
         f"| All within {s['tolerance_samples']} samples (1 frame) | {yn(s['all_pass'])} |",
         f"| Worst error | {s['worst_abs_error_samples']} samples = {s['worst_abs_error_ms']} ms = "
         f"{s['worst_abs_error_frames']} frames ({s['worst_event']}) |",
         f"| Worst threshold-crossing error | {s['worst_abs_threshold_crossing_error_samples']} samples |",
         f"| Events with zero error | {s['events_with_zero_error']} of {s['events_detected']} |",
         f"| Escapement ticks detected | {e.get('ticks_detected')} of {e.get('ticks_expected')} |",
         f"| Inter-tick interval min / mean / max | {e.get('interval_min_samples')} / {e.get('interval_mean_samples')} / "
         f"{e.get('interval_max_samples')} samples (expected {e.get('expected_interval_samples')}) |",
         f"| All intervals exactly {e.get('expected_interval_samples')} samples | {yn(e.get('all_intervals_exact'))} |",
         f"| Global sample peak | {p['global_sample_peak_dbfs']} dBFS at sample {p['global_sample_peak_at_sample']} "
         f"({p['global_sample_peak_event']}) |",
         f"| Global true peak | {p['global_true_peak_dbtp']} dBTP ({p['global_true_peak_event']}) |",
         *([f"| Safety catch holds the maximum | {yn(p['safety_catch_holds_maximum'])} |",
            f"| Margin over next strongest ({p['next_strongest_event']}) | {p['safety_catch_margin_db_true_peak']} dB "
            f"true peak, {p['safety_catch_margin_db_sample_peak']} dB sample peak |"] if p.get("safety_catch_in_this_cut", True)
           else ["| Safety catch | not in this cut (shot 3 removed); the strongest transient is "
                 f"{p['global_true_peak_event']} |"]),
         f"| Length | {c['samples']} samples at {c['sample_rate']} Hz, {c['channels']} ch (exact: {yn(c['length_is_exact'])}) |",
         f"| Max abs sample | {c['max_abs_sample']} (below full scale: {yn(c['no_sample_at_or_above_full_scale'])}) |",
         f"| First non-zero sample | {c['first_nonzero_sample']} = frame {c['first_nonzero_frame']} "
         f"(not before the first stroke: {yn(c['first_sound_not_before_first_stroke'])}) |",
         f"| First ratchet click | {c['first_click_time_s']} s (before 0.250 s: {yn(c['first_click_before_0_250_s'])}) |",
         f"| Last non-zero sample | {c['last_nonzero_sample']} = {c['last_nonzero_time_s']} s, "
         f"{c['sound_after_final_tick_ms']} ms after the final tick |",
         f"| Only decay after the final tick | {yn(c['only_decay_after_final_tick'])} |",
         f"| Last 100 ms digitally silent | {yn(c['last_100ms_digitally_silent'])} |",
         f"| Digital silence between events | {yn(c['digital_silence_between_events'])} "
         f"({c['exactly_zero_fraction_of_file'] * 100:.1f} % of the file is exactly zero) |",
         f"| Inter-channel correlation | {c['interchannel_correlation']} |", "",
         "## Peak level per event", "", "| Event | Sample peak dBFS | True peak dBTP |", "|---|---:|---:|"]
    for pk in p["per_event_peaks"]:
        L.append(f"| {pk['id']} | {pk['sample_peak_dbfs']} | {pk['true_peak_dbtp']} |")
    L += ["", "## Every synced event", "",
          "| Event | Intended sample | Frame | Detected sample | Error samples | Error ms | Error frames | Pass |",
          "|---|---:|---:|---:|---:|---:|---:|---|"]
    for r in res["events"]:
        L.append(f"| {r['id']} | {r['intended_sample']} | {r['intended_frame']} | {r['detected_sample']} | "
                 f"{r['error_samples']} | {r['error_ms']} | {r['error_frames']} | {'pass' if r['pass'] else 'FAIL'} |")
    md_path.write_text("\n".join(L) + "\n")


# --------------------------------------------------------------------------- #
# command line
# --------------------------------------------------------------------------- #
def run(in_path: Path, out_path: Path, qc_dir: Path = QC_DIR, log=print) -> int:
    tl = mech.delivery_timeline()
    prod = mech.load_production()
    ceiling = float(prod["mastering"]["true_peak_dbtp_max"])
    target_lufs = float(prod["mastering"]["target_lufs"])
    au = tl["audio"]

    x, sr = read_audio(in_path)
    if sr != au["sample_rate"] or x.shape != (au["total_samples"], au["channels"]):
        log(f"ERROR: {in_path} is {x.shape[0]} samples x {x.shape[1]} ch at {sr} Hz; "
            f"expected {au['total_samples']} x {au['channels']} at {au['sample_rate']} Hz")
        return 2
    pre_tp = _db(true_peak_linear(x))
    y, info = master_audio(x, sr)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    trims = []
    for _ in range(4):                                   # write, measure the FILE, trim if any meter is over
        write_pcm24(out_path, y, sr)
        loud = measure_loudness(out_path)
        worst_tp = loud["true_peak_dbtp_highest_of_all_estimators"]
        if worst_tp <= ceiling:
            break
        trim = ceiling - worst_tp - 0.05
        trims.append(round(trim, 3))
        y = y * _lin(trim)
    info["post_write_trims_db"] = trims

    tp_values = {
        "own_4x_polyphase": loud["own_bs1770"]["true_peak_dbtp_4x_polyphase"],
        "own_8x_fft": loud["own_bs1770"]["true_peak_dbtp_8x_fft"],
        "ffmpeg_ebur128": loud["ffmpeg_ebur128"].get("true_peak_dbtp"),
        "ffmpeg_loudnorm": loud["ffmpeg_loudnorm"].get("true_peak_dbtp"),
    }
    measured = [v for v in tp_values.values() if v is not None]
    tp_pass = bool(len(measured) >= 2 and max(measured) <= ceiling)
    integrated = loud["integrated_lufs"]
    gap = None if integrated is None else round(target_lufs - integrated, 2)
    met = bool(integrated is not None and abs(integrated - target_lufs) <= 1.0)
    if integrated is None:
        statement = "Integrated loudness is not measurable (every block is below the absolute gate)."
    elif met:
        statement = f"Integrated loudness {integrated} LUFS is within 1 LU of the {target_lufs} LUFS reference."
    else:
        statement = (
            f"The {target_lufs} LUFS reference is NOT met: integrated loudness is {integrated} LUFS, {gap} LU below it. "
            f"The programme is a handful of millisecond-scale mechanical transients separated by digital silence, so "
            f"its peak-to-loudness ratio is {loud['peak_to_loudness_ratio_lu']} LU. With the true peak already at "
            f"{loud['true_peak_dbtp']} dBTP (ceiling {ceiling} dBTP), reaching {target_lufs} LUFS would take a further "
            f"{gap} dB of gain, i.e. about {gap} dB of peak limiting on every transient, which would flatten exactly "
            "the dynamics the brief asks to preserve. The true-peak ceiling is binding; the loudness figure is "
            "reported, not chased.")
    report = {
        "title": tl["title"],
        "label": "AUTOMATED MEASUREMENTS of the mastered file. Nothing was listened to.",
        "input": str(in_path), "output": str(out_path),
        "format": {"sample_rate": loud["sample_rate"], "bit_depth": 24, "channels": loud["channels"],
                   "samples": loud["samples"], "duration_s": loud["duration_s"],
                   "length_is_exact": bool(loud["samples"] == au["total_samples"])},
        "targets": {"true_peak_dbtp_max": ceiling, "true_peak_aim_dbtp": TARGET_TRUE_PEAK_DBTP,
                    "integrated_lufs_reference": target_lufs, "note": prod["mastering"].get("note", "")},
        "true_peak": {"values_dbtp": tp_values, "highest_dbtp": max(measured) if measured else None,
                      "ceiling_dbtp": ceiling, "margin_db": round(ceiling - max(measured), 3) if measured else None,
                      "pass": tp_pass},
        "loudness_reference": {"target_lufs": target_lufs, "integrated_lufs": integrated, "difference_lu": gap,
                               "met": met, "statement": statement},
        "measurements": {"integrated_lufs": integrated, "short_term_max_lufs": loud["short_term_max_lufs"],
                         "momentary_max_lufs": loud["momentary_max_lufs"], "lra_lu": loud["lra_lu"],
                         "sample_peak_dbfs": loud["sample_peak_dbfs"], "true_peak_dbtp": loud["true_peak_dbtp"],
                         "peak_to_loudness_ratio_lu": loud["peak_to_loudness_ratio_lu"]},
        "premaster": {"true_peak_dbtp": round(pre_tp, 3)},
        "processing": info,
        "detail": loud,
    }
    qc_dir.mkdir(parents=True, exist_ok=True)
    (qc_dir / "audio_loudness_report.json").write_text(json.dumps(report, indent=1) + "\n")

    sync = analyse_sync(out_path, tl)
    write_sync_reports(sync, qc_dir / "sync_report.json", qc_dir / "sync_report.md")

    s, pk, c, e = sync["summary"], sync["peak"], sync["file_checks"], sync["escapement"]
    log(f"mastered -> {out_path}")
    for st in info["chain"]:
        log("  " + ", ".join(f"{k}={v}" for k, v in st.items() if k != "decision"))
    log(f"  true peak dBTP: {tp_values}  ceiling {ceiling}  -> {'PASS' if tp_pass else 'FAIL'}")
    log(f"  integrated {integrated} LUFS (pyloudnorm) / {loud['ffmpeg_ebur128'].get('integrated_lufs')} (ffmpeg ebur128) / "
        f"{loud['ffmpeg_loudnorm'].get('integrated_lufs')} (ffmpeg loudnorm); short-term max {loud['short_term_max_lufs']}, "
        f"momentary max {loud['momentary_max_lufs']}, LRA {loud['lra_lu']} LU, sample peak {loud['sample_peak_dbfs']} dBFS")
    log(f"  {statement}")
    log(f"  sync: {s['events_passed']}/{s['events_checked']} within {s['tolerance_samples']} samples, worst "
        f"{s['worst_abs_error_samples']} samples ({s['worst_event']}); tick intervals "
        f"{e.get('interval_min_samples')}..{e.get('interval_max_samples')}")
    log(f"  maximum held by {pk['global_true_peak_event']}, margin {pk['safety_catch_margin_db_true_peak']} dB over "
        f"{pk['next_strongest_event']}")
    log(f"  length {c['samples']}, first non-zero sample {c['first_nonzero_sample']}, last {c['last_nonzero_sample']}, "
        f"max |x| {c['max_abs_sample']}")
    log(f"  reports -> {qc_dir / 'audio_loudness_report.json'}, {qc_dir / 'sync_report.json'}, {qc_dir / 'sync_report.md'}")
    catch_ok = (not pk.get("safety_catch_in_this_cut", True)
                or (pk["safety_catch_holds_maximum"] and pk.get("margin_at_least_3db", False)))
    ok = (tp_pass and s["all_pass"] and catch_ok and c["length_is_exact"] and c["no_sample_at_or_above_full_scale"])
    return 0 if ok else 1


def selftest() -> int:
    """Checks of the measurement and limiter code on synthetic signals."""
    import tempfile
    sr = 48000
    res = []
    t = np.arange(sr * 4) / sr
    with tempfile.TemporaryDirectory(prefix="sot_master_selftest_") as tmp:
        tmp = Path(tmp)
        # 997 Hz sine at -23 dBFS peak in both channels reads -23.0 LUFS (EBU Tech 3341 style reference)
        s = 10 ** (-23 / 20) * np.sin(2 * np.pi * 997 * t)
        p = tmp / "sine.wav"
        sf.write(str(p), np.stack([s, s], axis=1), sr, subtype="PCM_24")
        m = measure_loudness(p)
        res.append(("-23 dBFS stereo 997 Hz sine reads -23.0 LUFS (pyloudnorm, own, ffmpeg)",
                    abs(m["integrated_lufs"] + 23.0) < 0.1 and abs(m["own_bs1770"]["integrated_lufs"] + 23.0) < 0.1
                    and abs(m["ffmpeg_ebur128"]["integrated_lufs"] + 23.0) < 0.15,
                    f"{m['integrated_lufs']} / {m['own_bs1770']['integrated_lufs']} / {m['ffmpeg_ebur128']['integrated_lufs']}"))
        # fs/4 sine sampled at 45 degrees: sample peak is 3.01 dB below the true peak
        fade = np.ones(len(t))
        fade[:4800] = 0.5 * (1 - np.cos(np.linspace(0, np.pi, 4800)))
        fade[-4800:] = fade[:4800][::-1]
        q = 0.5 * np.sin(2 * np.pi * (sr / 4) * t + np.pi / 4) * fade
        p = tmp / "fs4.wav"
        sf.write(str(p), np.stack([q, q], axis=1), sr, subtype="PCM_24")
        tp = measure_true_peak(p)
        res.append(("inter-sample peak found (fs/4 sine at 45 deg: true peak -6.02, sample peak -9.03)",
                    abs(tp + 6.0206) < 0.01, f"{tp:.3f} dBTP"))
        # limiter: hot clicks must come out at or under the ceiling, quiet passages untouched
        rng = np.random.default_rng(1)
        z = np.zeros((2 * sr, 2))
        for pos in (5000, 20000, 20030, 40000):
            burst = rng.standard_normal(200) * np.exp(-np.arange(200) / 30.0)
            z[pos:pos + 200] += 1.6 * burst[:, None] / np.max(np.abs(burst))
        z[4000:4200] += 0.05 * rng.standard_normal((200, 2))           # 17 ms before the first over
        z[80000:80200] += 0.05 * rng.standard_normal((200, 2))         # 0.8 s after the last one
        y, info = lookahead_limiter(z, sr, -1.2)
        tp_in = _db(max(true_peak_linear(z), true_peak_fft_linear(z)))
        tp_out = _db(max(true_peak_linear(y), true_peak_fft_linear(y)))
        res.append(("limiter holds full-band overs under the ceiling", tp_out <= -1.2 + 1e-6 and info["engaged"],
                    f"in {tp_in:+.3f} dBTP, out {tp_out:.3f} dBTP, max reduction {info['max_gain_reduction_db']} dB"))
        res.append(("limiter leaves material outside its look-ahead / release bit-identical",
                    np.array_equal(y[4000:4200], z[4000:4200]) and np.array_equal(y[80000:80200], z[80000:80200])))
        y2, info2 = lookahead_limiter(0.5 * z / np.max(np.abs(z)), sr, -1.2)
        res.append(("limiter is idle below the ceiling", not info2["engaged"] and np.array_equal(y2, 0.5 * z / np.max(np.abs(z)))))
        # onset detector: click over a bed with a faint pre-contact 1000 samples earlier
        e = np.zeros(20000)
        e[9000:9200] = 0.1 * np.abs(rng.standard_normal(200)) * np.exp(-np.arange(200) / 40.0)
        e[10000:10400] = np.exp(-np.arange(400) / 80.0)
        d = detect_onset(e, 10050)
        res.append(("onset detector ignores a -20 dB pre-contact and finds the main transient", d["refined"] == 10000,
                    f"detected {d['refined']}"))
    w = max(len(r[0]) for r in res)
    for r in res:
        print(f"  {'PASS' if r[1] else 'FAIL'}  {r[0].ljust(w)}  {r[2] if len(r) > 2 else ''}")
    bad = [r for r in res if not r[1]]
    print(f"master selftest: {len(res) - len(bad)}/{len(res)} checks passed")
    return 1 if bad else 0


def main(argv=None) -> int:
    prod = mech.load_production()
    default_out = ROOT / "output" / prod["output"]["wav_name"]
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--in", dest="inp", type=Path, default=DEFAULT_IN, help="pre-master WAV (default: %(default)s)")
    ap.add_argument("--out", type=Path, default=default_out, help="mastered 24-bit WAV (default: %(default)s)")
    ap.add_argument("--selftest", action="store_true", help="check the meters and the limiter on synthetic signals")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    return run(args.inp, args.out)


if __name__ == "__main__":
    raise SystemExit(main())
