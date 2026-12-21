"""Puts the voice under the picture.

    python3 tools/mix.py

    build/picture.mp4 (silent) + assets/audio/voice.wav  ->  output/365_OP41_100_Years_004.mp4

What is done to the voice, and nothing else:
    high-pass at 70 Hz    rumble below the voice
    gain                  to the loudness of the reference reel (measured: -15.4 LUFS, true peak -1.4 dBFS)
    limiter               at four times the sample rate, so the gain does not push peaks past the ceiling
    two channels          the same voice left and right, each at full level (a loudness meter adds the two,
                          so the gain needed, and with it the limiting, is 3 dB less than for one channel)
    silence               up to the length of the picture

There is no music.  If assets/audio/sfx.wav exists (made by tools/sfx.py: synthesised in code, no recordings)
it is added under the voice as it is, and the sum goes through the same limiter once more.  Loudness and
peaks are measured by FFmpeg (EBU R 128); nobody has listened to the result.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOICE = os.path.join(ROOT, "assets", "audio", "voice.wav")
PICTURE = os.path.join(ROOT, "build", "picture.mp4")
MIX = os.path.join(ROOT, "build", "mix.wav")
SFX = os.path.join(ROOT, "assets", "audio", "sfx.wav")
OUT = os.path.join(ROOT, "output", "365_OP41_100_Years_004.mp4")

TARGET_LUFS = -15.5
CEILING_DB = -2.0        # limiter ceiling; AAC coding moves peaks a little, the delivered file is checked at -1.5
SR = 48000


def loudness(path: str) -> dict:
    """Integrated loudness and true peak of a file's sound, by FFmpeg's EBU R 128 meter."""
    err = subprocess.run(["ffmpeg", "-nostats", "-hide_banner", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    tail = err[err.rindex("Summary:"):]
    return {"lufs": float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1)),
            "lra": float(re.search(r"LRA:\s+(-?[\d.]+) LU", tail).group(1)),
            "true_peak_dbfs": float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1))}


def duration(path: str) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                capture_output=True, text=True, check=True).stdout)


def process(gain_db: float, length: float, limit: bool = True) -> None:
    chain = ["highpass=f=70", f"volume={gain_db:.2f}dB"]
    if limit:
        chain += [f"aresample={4 * SR}", f"alimiter=limit={10 ** (CEILING_DB / 20):.4f}:attack=5:release=60:level=false:asc=true", f"aresample={SR}"]
    chain += ["pan=stereo|c0=c0|c1=c0", f"apad=whole_dur={length:.4f}", f"atrim=0:{length:.4f}"]
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", VOICE, "-af", ",".join(chain), "-ar", str(SR), "-c:a", "pcm_f32le", MIX], check=True)


def samples(path: str) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-af", "pan=mono|c0=c0", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)                 # the left channel as it is, not a sum of the two


def main() -> int:
    for p in (VOICE, PICTURE):
        if not os.path.exists(p):
            raise SystemExit(f"missing {os.path.relpath(p, ROOT)}")
    length = duration(PICTURE)
    before = loudness(VOICE)
    gain = TARGET_LUFS - before["lufs"]
    for _ in range(5):                                    # the limiter takes a little loudness away: correct for it
        process(gain, length)
        after = loudness(MIX)
        if abs(after["lufs"] - TARGET_LUFS) < 0.1:
            break
        gain += TARGET_LUFS - after["lufs"]

    # how much the limiter did: the same chain without it, lined up and compared in 10 ms steps
    limited = samples(MIX).copy()
    process(gain, length, limit=False)
    free = samples(MIX).copy()
    process(gain, length)
    n = min(len(limited), len(free))
    seg = slice(SR, 4 * SR)
    lags = range(-960, 961)
    lag = max(lags, key=lambda k: float(np.dot(free[seg], limited[seg.start + k:seg.stop + k])))   # the limiter's look-ahead
    limited = np.roll(limited, -lag)
    over = np.abs(free[:n]) > 10 ** (CEILING_DB / 20)
    win = SR // 100
    env = lambda v: np.sqrt((v[:n - n % win].reshape(-1, win) ** 2).mean(axis=1) + 1e-12)
    loud = env(free) > 10 ** (-45 / 20)
    reduction = 20 * np.log10(env(free)[loud] / env(limited)[loud])
    limiter = {"delay_ms": round(1000 * lag / SR, 1),
               "samples_over_ceiling_before_limiting_percent": round(100 * float(over.mean()), 3),
               "highest_peak_before_limiting_dbfs": round(20 * float(np.log10(np.abs(free).max())), 1),
               "time_reduced_by_more_than_1_db_percent": round(100 * float((reduction > 1).mean()), 1),
               "time_reduced_by_more_than_3_db_percent": round(100 * float((reduction > 3).mean()), 1),
               "largest_reduction_db": round(float(reduction.max()), 1)}

    sfx = None
    if os.path.exists(SFX):
        import shutil
        shutil.copyfile(MIX, MIX.replace(".wav", "_voice_only.wav"))   # quality control times the captions against this
        both = MIX.replace(".wav", "_sfx.wav")
        lim = f"aresample={4 * SR},alimiter=limit={10 ** (CEILING_DB / 20):.4f}:attack=5:release=60:level=false:asc=true,aresample={SR}"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", MIX, "-i", SFX, "-filter_complex",
                        f"[0:a][1:a]amix=inputs=2:normalize=0:duration=first,{lim}[a]", "-map", "[a]", "-ar", str(SR), "-c:a", "pcm_f32le", both], check=True)
        sfx = {"file": os.path.relpath(SFX, ROOT), "made_by": "tools/sfx.py, synthesised in code, no recordings",
               "alone": loudness(SFX), "voice_alone_lufs": after["lufs"], "voice_plus_effects": loudness(both)}
        os.replace(both, MIX)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", PICTURE, "-i", MIX, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2", "-movflags", "+faststart", OUT], check=True)
    final = loudness(OUT)
    rep = {"voice_in": before, "gain_db": round(gain, 2), "ceiling_db": CEILING_DB, "target_lufs": TARGET_LUFS,
           "mix": after, "limiter": limiter, "delivered_file": final, "music": None, "sound_effects": sfx,
           "listened_to_by": "nobody"}
    json.dump(rep, open(os.path.join(ROOT, "build", "mix_report.json"), "w"), indent=1)
    print(f"voice in   {before['lufs']:.1f} LUFS, true peak {before['true_peak_dbfs']:.1f} dBFS")
    print(f"gain       {gain:+.1f} dB, limiter ceiling {CEILING_DB:.1f} dB: reduces by more than 1 dB for {limiter['time_reduced_by_more_than_1_db_percent']} % "
          f"of the speech, more than 3 dB for {limiter['time_reduced_by_more_than_3_db_percent']} %, at most {limiter['largest_reduction_db']} dB")
    if sfx:
        print(f"effects    {sfx['alone']['lufs']:.1f} LUFS alone, {sfx['alone']['lufs'] - after['lufs']:+.1f} dB against the voice; voice + effects {sfx['voice_plus_effects']['lufs']:.1f} LUFS")
    print(f"delivered  {final['lufs']:.1f} LUFS, true peak {final['true_peak_dbfs']:.1f} dBFS, {duration(OUT):.2f} s  ->  {os.path.relpath(OUT, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
