"""Cut the stock sources to the exact slots the section builders wrote into timing/<S>.json "stock".
   python3 video/stock_prep.py            (re-run after any retime: lengths come from the beats)
Each entry: slot, file (cut output), at, len (section frames, 30 fps), src, kind photo|video, crop [x y w h] in source px,
zoom [z0 z1] for photos (slow push-in), t_in (s) for videos. Output: 1920x1080, 30 fps, H.264, no audio.
Photos: supersampled 4x before zoompan, so the push-in moves in quarter-pixel steps (zoompan alone steps whole pixels: jitter).
Videos: 24 fps sources are frame-blended to 30 (no 3:2 judder). Entries with "stab": true are locked with vidstab in tripod
mode (every frame aligned to the first: no camera motion at all); detection runs before the crop, on the whole source frame,
so the static background outweighs the moving subject."""
import json, glob, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
def wsl(p): return "/mnt/" + p[0].lower() + p[2:].replace("\\", "/") if len(p) > 2 and p[1] == ":" else p

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: sys.exit("ffmpeg failed: " + " ".join(cmd) + "\n" + r.stderr[-1500:])

for jf in sorted(glob.glob(os.path.join(HERE, "timing", "*.json"))):
    for e in json.load(open(jf)).get("stock", []):
        if "src" not in e: continue
        src, out, n = wsl(e["src"]), wsl(e["file"]), int(e["len"]) + 2   # +2 spare frames: the overlay's enable window makes the exact cut
        if not os.path.exists(src): print("MISSING source", e["slot"], src); continue
        os.makedirs(os.path.dirname(out), exist_ok=True)
        x, y, w, h = e["crop"]
        enc = ["-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-r", "30", "-an", out]
        if e["kind"] == "photo":
            z0, z1 = e.get("zoom", [1.0, 1.0])
            vf = (f"crop={w}:{h}:{x}:{y},scale=7680:4320:flags=lanczos,"
                  f"zoompan=z='{z0}+({z1}-{z0})*on/{max(n - 1, 1)}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={n}:s=1920x1080:fps=30")
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-vf", vf, "-frames:v", str(n)] + enc)
        else:
            dur = n / 30 + 1.0; t_in = ["-ss", f"{e.get('t_in', 0):.3f}", "-t", f"{dur:.2f}"]
            pre = ""
            if e.get("stab"):
                trf = wsl(r"C:\AER1515_Video\scratch") + f"/{e['slot']}.trf"; os.makedirs(os.path.dirname(trf), exist_ok=True)
                run(["ffmpeg", "-y", "-loglevel", "error"] + t_in + ["-i", src,
                     "-vf", f"vidstabdetect=shakiness=8:accuracy=15:tripod=1:result={trf}", "-f", "null", "-"])
                pre = f"vidstabtransform=input={trf}:tripod=1:optzoom=0:crop=black:interpol=bicubic,"
            vf = pre + f"crop={w}:{h}:{x}:{y},scale=1920:1080:flags=lanczos,framerate=fps=30"
            run(["ffmpeg", "-y", "-loglevel", "error"] + t_in + ["-i", src, "-vf", vf, "-frames:v", str(n)] + enc)
        print(f"{e['slot']}: {n - 2} frames ({(n - 2) / 30:.1f} s) at section frame {e['at']} -> {out}")
