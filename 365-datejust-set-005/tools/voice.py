"""Brings a recorded or generated voice into the film.

    python3 tools/voice.py text
        prints the text to be spoken (the script, with numbers written out)

    python3 tools/voice.py align VOICE_FILE [--asr WORDS.json] [--voice "who or what speaks"]
        writes assets/audio/voice.wav (48 kHz mono, first syllable at the film's start time)
        and config/word_times.json (start and end of every caption word, in film seconds)

Two ways of finding the words in the audio:

  --asr given   word times from a speech recogniser (a list of {text, start, end}); the script's words
                are matched to the recognised ones by spelling, so a misheard word does not matter,
                only its position does.
  otherwise     pauses.  The speech is cut at its silences, the script at its punctuation, the two are
                matched, and words inside a stretch are spread by their expected length.  Good to about
                a tenth of a second inside a clause; exact at the pauses.

With --asr the word times are then corrected against the sound itself.  Measured on the ElevenLabs
timestamps of the first voice used here: a word's stated end ran up to the first sound of the next word,
and the stated start of that next word came 0.04 to 0.16 s after its first sound (12 places looked at,
all the same way).  So a caption word starts at the measured start of sound where a pause precedes it,
and otherwise at the stated end of the word before it.  A caption a few hundredths early reads as in
time; one that is late does not.

Neither listens the way a person does: check the result by ear.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
SR = 48000
BREAK = "،:؟.!"


def load_cfg() -> dict:
    return json.load(open(os.path.join(ROOT, "config", "film.json"), encoding="utf-8"))


def tokens(cfg: dict) -> list[dict]:
    """Caption words in order: text as shown, text as spoken, whether a pause is expected after."""
    out = []
    spoken = cfg.get("spoken", {})
    for sc in cfg["scenes"]:
        first = len(out)
        for src in sc["phrases"]:
            for tok in src.replace("/", " ").split():
                tok = tok.split("@")[0].split("|")[0]
                out.append({"text": tok, "spoken": spoken.get(tok, tok), "brk": tok[-1] in BREAK})
        out[-1]["brk"] = True
        out[-1]["scene_end"] = True
        out[first]["scene_start"] = True
    return out


def spoken_text(cfg: dict) -> str:
    parts = []
    for tk in tokens(cfg):
        s = tk["spoken"]
        if tk.get("scene_end") and s[-1] not in "؟.!":
            s += "."
        parts.append(s)
    return " ".join(parts)


AR = re.compile(r"[ء-ي٠-٩A-Za-z0-9]")


def weight(spoken: str) -> float:
    """Expected length of a word when spoken (same model as the estimate in build_page.py)."""
    return sum(0.17 + 0.048 * len(AR.findall(w)) for w in spoken.split())


# --------------------------------------------------------------------------- audio
def decode(path: str) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def level_db(x: np.ndarray) -> np.ndarray:
    """Level in dBFS every 10 ms (25 ms window)."""
    hop, win = int(0.01 * SR), int(0.025 * SR)
    n = max(1, (len(x) - win) // hop + 1)
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    rms = np.sqrt((x[np.minimum(idx, len(x) - 1)] ** 2).mean(axis=1) + 1e-12)
    return 20 * np.log10(rms)


def speech_threshold(db: np.ndarray) -> float:
    """10 dB above the quietest stretches, but never closer than 15 dB to the loud ones."""
    db = db[db > -80.0]                                            # digital silence says nothing about the recording
    floor, top = np.percentile(db, 5), np.percentile(db, 95)
    return float(min(max(top - 36.0, floor + 10.0), top - 15.0))


def speech_chunks(x: np.ndarray, min_pause: float = 0.11) -> list[tuple[float, float]]:
    """Stretches of speech, as (start, end) in seconds."""
    db = level_db(x)
    on = db > speech_threshold(db)
    # close short gaps, drop short islands
    def runs(mask):
        d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
        return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))
    gap = int(round(min_pause / 0.01))
    for a, b in runs(~on):
        if a > 0 and b < len(on) and b - a < gap:
            on[a:b] = True
    for a, b in runs(on):
        if b - a < 5:
            on[a:b] = False
    return [(a * 0.01, b * 0.01 + 0.015) for a, b in runs(on)]


def snap_to_sound(times: list[tuple[float, float]], chunks: list[tuple[float, float]]) -> tuple[list[tuple[float, float]], list[dict]]:
    """Recogniser word times corrected against the sound (see the note at the top of this file)."""
    onsets = [c[0] for c in chunks]
    out, notes = [], []
    for k, (s, e) in enumerate(times):
        if k == 0:
            ns = onsets[0]
            notes.append({"word": k, "stated": round(s, 3), "sound": round(ns, 3)})
        else:
            pe = times[k - 1][1]
            near = [o for o in onsets if min(pe, s) - 0.04 <= o <= s + 0.04]
            if near:
                ns = near[0]
                notes.append({"word": k, "stated": round(s, 3), "sound": round(ns, 3)})
            else:
                ns = pe if 0 <= s - pe <= 0.2 else s
        out.append([ns, e])
    for k in range(len(out) - 1):                                  # a word ends where the next begins, at the latest
        out[k][1] = max(out[k][0] + 0.05, min(out[k][1], out[k + 1][0]))
        out[k + 1][0] = max(out[k + 1][0], out[k][0] + 0.03)
    out[-1][1] = max(out[-1][0] + 0.05, min(out[-1][1], chunks[-1][1]))
    return [tuple(t) for t in out], notes


# --------------------------------------------------------------------------- matching by pauses
def align_by_pauses(tks: list[dict], chunks: list[tuple[float, float]]) -> list[tuple[float, float]]:
    units, cur = [], []
    for i, tk in enumerate(tks):
        cur.append(i)
        if tk["brk"]:
            units.append(cur)
            cur = []
    m = [sum(weight(tks[i]["spoken"]) for i in u) for u in units]
    c = [e - s for s, e in chunks]
    rate = sum(c) / sum(m)
    N, M = len(units), len(c)
    INF = 1e9
    dp = np.full((N + 1, M + 1), INF)
    back = {}
    dp[0, 0] = 0.0
    for i in range(1, N + 1):
        for j in range(1, M + 1):
            for a in range(1, min(5, i) + 1):                     # a clauses spoken without a pause between them
                cost = dp[i - a, j - 1] + abs(math.log(sum(m[i - a:i]) * rate / c[j - 1])) + 0.35 * (a - 1)
                if cost < dp[i, j]:
                    dp[i, j], back[i, j] = cost, (i - a, j - 1)
            for b in range(2, min(5, j) + 1):                     # one clause with pauses inside it
                cost = dp[i - 1, j - b] + abs(math.log(m[i - 1] * rate / sum(c[j - b:j]))) + 0.5 * (b - 1)
                if cost < dp[i, j]:
                    dp[i, j], back[i, j] = cost, (i - 1, j - b)
    if dp[N, M] >= INF:
        raise SystemExit("the pauses in the audio cannot be matched to the script")
    groups = []
    i, j = N, M
    while (i, j) != (0, 0):
        pi, pj = back[i, j]
        groups.append((list(range(pi, i)), list(range(pj, j))))
        i, j = pi, pj
    groups.reverse()
    times: list[tuple[float, float]] = [None] * len(tks)
    for us, cs in groups:
        words = [w for u in us for w in units[u]]
        wts = np.array([weight(tks[w]["spoken"]) for w in words])
        cum = np.concatenate([[0], np.cumsum(wts)]) / wts.sum()
        spans = [chunks[k] for k in cs]
        total = sum(e - s for s, e in spans)

        def at(frac: float) -> float:                             # a position in the speech of this group
            left = frac * total
            for s, e in spans:
                if left <= e - s + 1e-9:
                    return s + left
                left -= e - s
            return spans[-1][1]
        for k, w in enumerate(words):
            times[w] = (at(cum[k]), at(cum[k + 1]))
    return times


# --------------------------------------------------------------------------- matching to recognised words
def norm(s: str) -> str:
    s = re.sub(r"[ً-ْـ]", "", s)
    s = re.sub(r"[^ء-ي0-9A-Za-z]", "", s)
    return s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")


def lev(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def align_by_asr(tks: list[dict], asr: list[dict]) -> tuple[list[tuple[float, float]], int]:
    said = []                                                     # (caption word index, spoken word)
    for i, tk in enumerate(tks):
        for w in tk["spoken"].split():
            said.append((i, norm(w)))
    heard = [norm(a["text"]) for a in asr]
    keep = [k for k, h in enumerate(heard) if h]
    heard = [heard[k] for k in keep]
    N, M = len(said), len(heard)
    sim = lambda a, b: 1.0 - lev(a, b) / max(len(a), len(b), 1)
    S = np.zeros((N + 1, M + 1))
    T = np.zeros((N + 1, M + 1), np.int8)
    for i in range(1, N + 1):
        S[i, 0], T[i, 0] = -0.6 * i, 1
    for j in range(1, M + 1):
        S[0, j], T[0, j] = -0.6 * j, 2
    for i in range(1, N + 1):
        for j in range(1, M + 1):
            opts = (S[i - 1, j - 1] + 2 * sim(said[i - 1][1], heard[j - 1]) - 0.9, S[i - 1, j] - 0.6, S[i, j - 1] - 0.6)
            T[i, j] = int(np.argmax(opts))
            S[i, j] = max(opts)
    match = {}
    i, j = N, M
    while i > 0 or j > 0:
        if T[i, j] == 0:
            if sim(said[i - 1][1], heard[j - 1]) >= 0.4:
                match[i - 1] = keep[j - 1]
            i, j = i - 1, j - 1
        elif T[i, j] == 1:
            i -= 1
        else:
            j -= 1
    times: list = [None] * len(tks)
    for k, (wi, _) in enumerate(said):
        if k in match:
            a = asr[match[k]]
            s, e = float(a["start"]), float(a["end"])
            times[wi] = (min(times[wi][0], s), max(times[wi][1], e)) if times[wi] else (s, e)
    found = sum(t is not None for t in times)
    # words the recogniser did not give: spread them between their neighbours by expected length
    i = 0
    while i < len(times):
        if times[i] is None:
            j = i
            while j < len(times) and times[j] is None:
                j += 1
            lo = times[i - 1][1] if i > 0 else max(0.0, (times[j][0] if j < len(times) else 0.0) - sum(weight(tks[k]["spoken"]) for k in range(i, j)))
            hi = times[j][0] if j < len(times) else lo + sum(weight(tks[k]["spoken"]) for k in range(i, j))
            wts = np.array([weight(tks[k]["spoken"]) for k in range(i, j)])
            cum = np.concatenate([[0], np.cumsum(wts)]) / wts.sum()
            for n, k in enumerate(range(i, j)):
                times[k] = (lo + (hi - lo) * cum[n], lo + (hi - lo) * cum[n + 1])
            i = j
        else:
            i += 1
    return times, found


# --------------------------------------------------------------------------- commands
def cmd_align(args) -> None:
    import soundfile as sf
    cfg = load_cfg()
    tks = tokens(cfg)
    x = decode(args.audio)
    chunks = speech_chunks(x)
    if not chunks:
        raise SystemExit("no speech found in the file")
    if args.asr:
        asr = json.load(open(args.asr, encoding="utf-8"))
        times, found = align_by_asr(tks, asr)
        times, notes = snap_to_sound(times, speech_chunks(x, min_pause=0.06))
        late = sorted(n["stated"] - n["sound"] for n in notes)
        method = (f"recognised words ({found} of {len(tks)} matched), starts corrected against the sound: "
                  f"{len(notes)} words that follow a pause set to the measured start of sound "
                  f"(the stated times were {late[0]:.2f} to {late[-1]:.2f} s later, median {late[len(late) // 2]:.2f} s), "
                  f"the others to the stated end of the word before")
    else:
        times = align_by_pauses(tks, chunks)
        method = "pauses and expected word length"
    onset = chunks[0][0]
    offset = cfg["start"] - onset                                  # the first sound lands on the film's start time
    for a, b in zip(times, times[1:]):                             # in order, never overlapping
        assert b[0] >= a[0] - 1e-6, "word order lost in alignment"
    words = []
    for k, (tk, (s, e)) in enumerate(zip(tks, times)):
        nxt = times[k + 1][0] if k + 1 < len(times) else e
        words.append({"text": tk["text"], "t": round(s + offset, 3), "end": round(min(e, max(nxt, s + 0.05)) + offset, 3)})

    # every pause of 0.11 s or more: does it fall between two words (then a caption word must start where
    # the sound resumes) or inside one (the closure of a consonant such as t or q, nothing to do)?
    starts = np.array([w["t"] for w in words])
    check, worst = [], 0.0
    for (s0, e0), (s1, e1) in zip(chunks, chunks[1:]):
        k = int(np.argmin(np.abs(starts - (s1 + offset))))
        d = round(words[k]["t"] - (s1 + offset), 3)
        between = abs(d) <= 0.12
        check.append({"pause_s": round(s1 - e0, 2), "sound_resumes_s": round(s1 + offset, 3),
                      "where": "between words" if between else "inside a word",
                      "word": words[k]["text"] if between else next(w["text"] for w in reversed(words) if w["t"] <= s1 + offset),
                      **({"caption_minus_sound_s": d} if between else {})})
        if between:
            worst = max(worst, abs(d))
    n_between = sum(c["where"] == "between words" for c in check)

    # the voice as it will sit under the picture
    peak = float(np.abs(x).max())
    tail = min(len(x), int((chunks[-1][1] + 0.35) * SR))
    head = int(round(offset * SR))
    y = x[:tail]
    y = np.concatenate([np.zeros(head, np.float32), y]) if head >= 0 else y[-head:]
    os.makedirs(os.path.join(ROOT, "assets", "audio"), exist_ok=True)
    sf.write(os.path.join(ROOT, "assets", "audio", "voice.wav"), y, SR, subtype="PCM_24")
    out = {"voice": args.voice, "source_file": os.path.basename(args.audio), "method": method,
           "speech_starts_s": round(onset + offset, 3), "speech_ends_s": round(chunks[-1][1] + offset, 3),
           "pauses_found": len(chunks) - 1, "level_threshold_dbfs": round(speech_threshold(level_db(x)), 1),
           "check_at_pauses": {"worst_s": round(worst, 3), "places": check}, "words": words}
    json.dump(out, open(os.path.join(ROOT, "config", "word_times.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    rate = len(tks) / (chunks[-1][1] - onset)
    print(f"voice     {len(x) / SR:.2f} s file, speech {onset:.2f}-{chunks[-1][1]:.2f} s, {len(chunks) - 1} pauses, {rate:.2f} words/s, peak {20 * math.log10(peak + 1e-9):.1f} dBFS")
    print(f"aligned   by {method}")
    print(f"check     {len(check)} pauses of 0.11 s or more: {n_between} between words (caption word within {worst:.3f} s of the sound resuming, at worst), "
          f"{len(check) - n_between} inside a word")
    print(f"wrote     assets/audio/voice.wav ({len(y) / SR:.2f} s)  config/word_times.json ({len(words)} words)")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("text")
    al = sub.add_parser("align")
    al.add_argument("audio")
    al.add_argument("--asr")
    al.add_argument("--voice", default="not stated")
    args = ap.parse_args()
    if args.cmd == "text":
        print(spoken_text(load_cfg()))
    else:
        cmd_align(args)


if __name__ == "__main__":
    main()
