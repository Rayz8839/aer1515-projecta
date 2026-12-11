#!/usr/bin/env python3
"""VO edit v2 (natural speed): pick takes, cut whole sentences, shorten only long pauses, loudness-match. No time-stretch,
no compressor (v1's 1.08 rubberband + compression sounded rushed and degraded; its fade-to-zero joins popped).
    .venv/bin/python video/audio_prep.py [Section ...]   -> C:\\AER1515_Video\\assets\\audio\\vo\\<Section>.wav
All edit points come from the audio energy (WhisperX word ENDS are unreliable around numbers: v1 truncated "887", "3.5%",
"55%"): a piece ends where the first silence >= 0.25 s after its last word's START begins (+0.2 s of room tone).
Joins are 40 ms equal-power crossfades of room tone into room tone (no dips to zero, so no pops). Silences longer than
MAXP are shortened to KEEP. Loudness: one linear gain per section to -16 LUFS (two-pass loudnorm, linear), peak <= -1.5 dBTP.
Sentence cuts: video/timing/vo_cuts.json {section: [[take, first word idx, last word idx], ...]}."""
import json, os, subprocess, sys
import numpy as np
from scipy.io import wavfile

ROOT = os.path.dirname(os.path.abspath(__file__))
A = "/mnt/c/AER1515_Video/assets/audio"
MAXP, KEEP, XF = 0.50, 0.40, 0.040
TAKES = {
    'S1_Motivation': [('Ogo_S1', 0, None)],
    'S2_Method': [('Rayan_S2_v2', 0, None)],          # user choice 2026-12-06: Rayan's S2 and S7
    'S3_Eval': [('Ogo_S3', 0, None)],
    'S4_Gaps': [('Ogo_S4', 0, None)],
    'S5_Depth': [('Ogo_S5', 0, None)],
    'S6_Detect': [('Ogo_S6', 0, None)],
    'S7_Best': [('Rayan_s7', 0, None)],
    'S8_Refine': [('Rayan_s8', 0, None)],
    'S9_Conclusion': [('Ogo_S9', 0, 'performance.'), ('Ogo_end_redone', 0, None)],   # ending re-recorded 2026-12-06
}
KEEP_TAKE = {'Ogo_end_redone': 0.80}   # the beat before "Thanks for watching" stays (a short one was jarring)
TEMPO = {'S2_Method': 1.09, 'S7_Best': 1.09}   # section -> rubberband tempo (Rayan speaks slower; user OK'd a slight speed-up for him)
CJ = os.path.join(ROOT, "timing", "vo_cuts.json")
CUTS = json.load(open(CJ)) if os.path.exists(CJ) else {}


def load(take):
    sr, x = wavfile.read(f"{A}/raw/{take}.wav")
    x = x.astype(np.float32) / (32768.0 if x.dtype == np.int16 else 1.0)
    return sr, x, json.load(open(f"{ROOT}/timing/words/{take}.json"))


def silences(x, sr, thr_db=-45, hop=.01, min_len=.12):
    n = int(hop * sr); m = len(x) // n
    db = 20 * np.log10(np.sqrt((x[:m * n].reshape(m, n).astype(np.float64) ** 2).mean(1)) + 1e-9)
    runs, s0 = [], None
    for i, v in enumerate(list(db < thr_db) + [False]):
        if v and s0 is None: s0 = i
        if not v and s0 is not None:
            if (i - s0) * hop >= min_len: runs.append((s0 * hop, i * hop))
            s0 = None
    return runs


def sil_before(S, t):
    c = [r for r in S if r[1] <= t + .05]
    return c[-1] if c else (0.0, 0.0)


def sil_after(S, t, min_len=.25):
    c = [r for r in S if r[0] >= t and r[1] - r[0] >= min_len]
    return c[0] if c else None


def word_idx(w, key):
    if key is None: return len(w) - 1
    if isinstance(key, int): return key
    return next(i for i, x in enumerate(w) if x['word'] == key)


def piece(take, i0, i1, cuts):
    sr, x, w = load(take); S = silences(x, sr)
    i1 = word_idx(w, i1)
    start = max(sil_before(S, w[i0]['start'])[1] - .12, 0)
    a1 = sil_after(S, w[i1]['start'] + .05)
    end = min(a1[0] + .20, len(x) / sr) if a1 else len(x) / sr
    rm = []
    for c in cuts:
        if c[0] != take: continue
        p = sil_before(S, w[c[1]]['start']); q = sil_after(S, w[c[2]]['start'] + .05, .12)
        rm.append(((p[0] + p[1]) / 2, (q[0] + q[1]) / 2 if q else end))
    keep_ = KEEP_TAKE.get(take, KEEP)
    for s0, s1 in S:
        if s0 > start and s1 < end and s1 - s0 > max(MAXP, keep_ + .1):
            rm.append((s0 + keep_ / 2, s1 - keep_ / 2))
    rm.sort(); keep, t = [], start
    for a, b in rm:
        if a > t: keep.append((t, a))
        t = max(t, b)
    if end > t: keep.append((t, end))
    return sr, [x[int(a * sr):int(b * sr)] for a, b in keep if b - a > 2 * XF]


def xfade_join(segs, sr):
    n = int(XF * sr); fi = np.sin(np.linspace(0, np.pi / 2, n)) ** 2; fo = fi[::-1]
    y = segs[0].copy()
    for s in segs[1:]:
        y[-n:] = y[-n:] * fo + s[:n] * fi
        y = np.concatenate([y, s[n:]])
    return y


def build(section):
    segs, sr = [], 48000
    for take, i0, i1 in TAKES[section]:
        sr, s = piece(take, i0, i1, [tuple(c) for c in CUTS.get(section, [])])
        segs += s
    y = xfade_join(segs, sr)
    nf = int(.03 * sr); y[:nf] *= np.linspace(0, 1, nf); y[-nf:] *= np.linspace(1, 0, nf)
    tmp = f"{A}/vo/_{section}.wav"; os.makedirs(f"{A}/vo", exist_ok=True)
    wavfile.write(tmp, sr, (np.clip(y, -1, 1) * 32767).astype(np.int16))
    tp = TEMPO.get(section, 1.0)
    pre = "highpass=f=60," + (f"rubberband=tempo={tp}:pitchq=quality:formant=preserved," if tp != 1.0 else "")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", tmp, "-af", pre + "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    m = json.loads(r[r.rindex("{"):r.rindex("}") + 1])
    ln = (f"loudnorm=I=-16:TP=-1.5:LRA=11:linear=true:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}")
    dst = f"{A}/vo/{section}.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-af", pre + ln + ",aresample=48000", "-ac", "1", dst], check=True)
    os.remove(tmp)
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", dst], capture_output=True, text=True).stdout)
    print(f"{section:15s} {d:5.1f}s")
    return d


if __name__ == "__main__":
    secs = sys.argv[1:] or list(TAKES)
    tot = sum(build(s) for s in secs)
    print(f"VO total {tot:.1f}s")
