"""Overlay a section's stock shots (timing/<S>.json "stock", cut by stock_prep.py) onto its rendered MP4, hard cuts.
   python3 video/overlay_stock.py <section.mp4> <S1_Motivation>      (in place; used by render_prototype.sh)
Section frame 1 = output frame 0. The final edit does the same with movie strips (blender/edit_assemble.py)."""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
def wsl(p): return "/mnt/" + p[0].lower() + p[2:].replace("\\", "/") if len(p) > 2 and p[1] == ":" else p
mp4, sec = sys.argv[1], sys.argv[2]
st = [e for e in json.load(open(os.path.join(HERE, "timing", sec + ".json"))).get("stock", []) if os.path.exists(wsl(e["file"]))]
if not st: print(sec, "no stock to overlay"); sys.exit(0)
wh = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", mp4],
                    capture_output=True, text=True).stdout.strip().split(",")
W, H = int(wh[0]), int(wh[1])
args, fc, last = ["ffmpeg", "-y", "-loglevel", "error", "-i", mp4], [], "[0:v]"
for k, e in enumerate(st, 1):
    args += ["-i", wsl(e["file"])]
    a, n = e["at"] - 1, e["len"]
    half = e.get("half")   # 'L'/'R': centre crop to half width, placed on that side (two shots side by side)
    cr = f",crop={W // 2}:{H}:{W // 4}:0" if half else ""
    fc.append(f"[{k}:v]scale={W}:{H}:flags=lanczos{cr},fps=30,tpad=start={a}[s{k}]")   # lead-in frames: aligned by frame count
    x = W // 2 if half == "R" else 0
    fc.append(f"{last}[s{k}]overlay=x={x}:eof_action=pass:enable='between(n,{a},{a + n - 1})'[o{k}]"); last = f"[o{k}]"
tmp = mp4[:-4] + "_stock.mp4"
r = subprocess.run(args + ["-filter_complex", ";".join(fc), "-map", last, "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-r", "30", tmp],
                   capture_output=True, text=True)
if r.returncode: sys.exit(r.stderr[-1500:])
os.replace(tmp, mp4); print(sec, "stock overlaid:", ", ".join(f"{e['slot']}@{e['at']}+{e['len']}" for e in st))
