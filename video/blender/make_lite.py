"""Write a render-friendly copy of the file: every texture over MAX px is downscaled and saved as 8-bit PNG.

blender.exe -b <in.blend> --python make_lite.py -- --out C:\\AER1515_Video\\blend\\proto_lite.blend [--max 1024]
Why: the room uses ~885 MP of textures, many 32-bit EXR (rough/normal) and the 4K tea set; on a 16 GB GPU EEVEE
overflows memory and renders at ~12 s/frame. 1K 8-bit textures are invisible at 960x540 / behind the frost blur.
Image sequences and movies (walk3 clips, figures) are left alone.
"""
import bpy, os, sys, hashlib
argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[argv.index("--out") + 1]
MAX = int(argv[argv.index("--max") + 1]) if "--max" in argv else 1024
CACHE = os.path.join(os.path.dirname(OUT), f"tex_{MAX}")
os.makedirs(CACHE, exist_ok=True)
n = 0
for im in bpy.data.images:
    if im.source != "FILE" or not im.filepath or im.size[0] == 0:
        continue
    src = bpy.path.abspath(im.filepath)
    w, h = im.size
    is_exr = src.lower().endswith((".exr", ".hdr"))
    if max(w, h) <= MAX and not is_exr:
        continue
    if im.name.lower().startswith(("studio_country", "kiara")) or "hdri" in src.lower():
        continue  # keep the world HDRI as is
    s = MAX / max(w, h) if max(w, h) > MAX else 1.0
    key = hashlib.md5(src.encode()).hexdigest()[:8]
    dst = os.path.join(CACHE, f"{os.path.splitext(os.path.basename(src))[0]}_{key}.png")
    if not os.path.exists(dst):
        im.scale(max(1, int(w * s)), max(1, int(h * s)))
        im.filepath_raw = dst
        im.file_format = "PNG"
        im.save()
    cs = im.colorspace_settings.name
    im.filepath = dst
    im.source = "FILE"
    im.reload()
    im.colorspace_settings.name = cs
    n += 1
bpy.ops.wm.save_as_mainfile(filepath=OUT, copy=True)
print(f"LITE: {n} textures -> <= {MAX}px PNG in {CACHE}; saved {OUT}")
