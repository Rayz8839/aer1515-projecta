#!/usr/bin/env python3
"""Lay the per-section VO (timing/<S>.json "audio_file", starts at section start + audio_offset_frames) and the one
sound effect on one track, and mux it onto a rendered video.
    python3 video/mix_audio.py <video.mp4> <out.mp4>
Sections are concatenated in order with their timing lengths (frames at 30 fps), exactly as render_prototype.sh joins them.
SFX (used once, on purpose): the soft UI pop's first 0.3 s under the 0.188 reveal in S7, 10 dB under the voice."""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ORDER = ["S1_Motivation", "S2_Method", "S3_Eval", "S4_Gaps", "S5_Depth", "S6_Detect", "S7_Best", "S8_Refine", "S9_Conclusion", "S10_End"]
SFX = "/mnt/c/AER1515_Video/assets/audio/sfx_pop.wav"
wsl = lambda p: "/mnt/" + p[0].lower() + p[2:].replace("\\", "/") if len(p) > 2 and p[1] == ":" else p

vid, out = sys.argv[1], sys.argv[2]
inputs, filt, t = [], [], 0
for s in ORDER:
    T = json.load(open(os.path.join(HERE, "timing", s + ".json")))
    if T.get("audio_file"):
        ms = round((t + T.get("audio_offset_frames", 0)) / 30 * 1000)
        inputs += ["-i", wsl(T["audio_file"])]; k = len(inputs) // 2
        filt.append(f"[{k}:a]aresample=48000,adelay={ms}:all=1[a{k}]")
    if s == "S7_Best":
        ms = round((t + T["beats"]["reaches"] - 1) / 30 * 1000)
        inputs += ["-i", SFX]; k = len(inputs) // 2
        filt.append(f"[{k}:a]atrim=0:0.3,afade=t=out:st=0.18:d=0.12,aresample=48000,pan=mono|c0=0.5*c0+0.5*c1,volume=0.55,adelay={ms}:all=1[a{k}]")
    t += T["length"]
n = len(inputs) // 2
filt.append("".join(f"[a{k}]" for k in range(1, n + 1)) + f"amix=inputs={n}:normalize=0:dropout_transition=0,"
            f"apad,atrim=0:{t / 30:.3f},afade=t=out:st={t / 30 - 0.6:.3f}:d=0.6[mix]")
cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", vid] + inputs + ["-filter_complex", ";".join(filt), "-map", "0:v", "-map", "[mix]",
       "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-shortest", out]
subprocess.run(cmd, check=True)
print(f"muxed {n} audio inputs over {t} frames ({t / 30:.1f} s) -> {out}")
