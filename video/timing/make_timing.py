"""Voice-over -> beat frames.

1) Transcribe (word-level, WhisperX, GPU):
     .venv-whisperx/bin/python video/timing/make_timing.py transcribe <audio.wav> [...]
   writes video/timing/words/<audio stem>.json: [{"word","start","end","score"}, ...] (seconds)

2) Retime a section:
     .venv-whisperx/bin/python video/timing/make_timing.py retime S3_Eval --audio <stem> [--offset_s 0.4] [--tail_s 0.8]
   Reads video/timing/<scene>.json, which needs "cues": {"<beat>": "<phrase from the VO>"} (or beat names that are
   themselves phrases). Each cue is matched, in order, to the first fuzzy match of its words after the previous cue
   in the transcript. Its beat frame = round((start - section_start + offset) * fps) + 1, where section_start is the
   start of the first matched word. Sets "length" to the end of the last word + tail.
   Unmatched cues keep their old frame and are reported.
"""
import json, os, re, sys, difflib

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30


def norm(w):
    return re.sub(r"[^a-z0-9.]", "", w.lower().replace("–", "-")).strip(".")


def transcribe(paths, model="large-v3", lang="en"):
    import whisperx, torch
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    m = whisperx.load_model(model, dev, compute_type="float16" if dev == "cuda" else "int8", language=lang)
    am, meta = whisperx.load_align_model(language_code=lang, device=dev)
    os.makedirs(os.path.join(HERE, "words"), exist_ok=True)
    for p in paths:
        audio = whisperx.load_audio(p)
        res = m.transcribe(audio, batch_size=16, language=lang)
        res = whisperx.align(res["segments"], am, meta, audio, dev, return_char_alignments=False)
        words = [dict(word=w["word"], start=w.get("start"), end=w.get("end"), score=w.get("score"))
                 for s in res["segments"] for w in s.get("words", [])]
        # words without timestamps (numbers etc.) inherit neighbours
        for i, w in enumerate(words):
            if w["start"] is None:
                prev = next((x["end"] for x in reversed(words[:i]) if x["end"] is not None), 0.0)
                w["start"] = w["end"] = prev
        out = os.path.join(HERE, "words", os.path.splitext(os.path.basename(p))[0] + ".json")
        json.dump(words, open(out, "w"), indent=0)
        print(f"{p}: {len(words)} words -> {out}")
        print("   " + " ".join(w["word"] for w in words)[:300])


def find(words, phrase, start_idx):
    target = [norm(t) for t in phrase.split() if norm(t)]
    toks = [norm(w["word"]) for w in words]
    best = (0.0, None)
    for i in range(start_idx, len(toks) - len(target) + 1):
        r = difflib.SequenceMatcher(None, " ".join(toks[i:i + len(target)]), " ".join(target)).ratio()
        if r > best[0]:
            best = (r, i)
        if r > 0.92:
            break
    return best if best[0] >= 0.6 else (best[0], None)


def retime(scene, audio, offset_s=0.0, tail_s=0.8):
    tpath = os.path.join(HERE, f"{scene}.json")
    T = json.load(open(tpath))
    words = json.load(open(os.path.join(HERE, "words", f"{audio}.json")))
    cues = T.get("cues") or {b: b.replace("_", " ") for b in T["beats"]}
    t0, idx, missing = words[0]["start"], 0, []
    for beat, phrase in cues.items():
        score, i = find(words, phrase, idx)
        if i is None:
            missing.append((beat, phrase, round(score, 2))); continue
        T["beats"][beat] = int(round((words[i]["start"] - t0 + offset_s) * FPS)) + 1
        idx = i + 1
    T["length"] = int(round((words[-1]["end"] - t0 + tail_s) * FPS)) + 1
    T["audio"] = dict(stem=audio, start_s=t0)
    json.dump(T, open(tpath, "w"), indent=1)
    print(f"{scene}: {len(cues) - len(missing)}/{len(cues)} cues matched, length {T['length']} frames")
    for m in missing:
        print("   NOT MATCHED:", m)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "transcribe":
        transcribe(sys.argv[2:])
    elif cmd == "retime":
        a = sys.argv[2:]
        kw = dict(audio=a[a.index("--audio") + 1])
        if "--offset_s" in a: kw["offset_s"] = float(a[a.index("--offset_s") + 1])
        if "--tail_s" in a: kw["tail_s"] = float(a[a.index("--tail_s") + 1])
        retime(a[0], **kw)
