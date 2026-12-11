r"""Assemble the section scenes into scene "EDIT" (Video Sequencer) and set up the output.

exec(open(r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video\blender\edit_assemble.py").read())

- Channel 2: one strip per section: its rendered MP4 from RENDERS if present, else a scene strip, back to back, length = timing/<scene>.json "length".
- Channel 1: VO audio per section if video/timing/<scene>.json has "audio_file" (absolute Windows path);
  it starts at the section start + "audio_offset_frames" (default 0).
- Channel 3: optional stock clips listed in "stock": [{"file": path, "at": frame_in_section, "len": frames}].
- Short cross-dissolves (6 frames) between sections are omitted for now: hard cuts, which keeps it fast-paced.
Output: FFmpeg MPEG-4/H.264 + AAC, 30 fps. PROTO=True renders at 50% (960x540).
"""
import bpy, json, os

REPO = r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project"
ORDER = ["S1_Motivation", "S2_Method", "S3_Eval", "S4_Gaps", "S5_Depth", "S6_Detect",
         "S7_Best", "S8_Refine", "S9_Conclusion", "S10_End"]
OUT = r"C:\AER1515_Video\renders\prototype_v1_"
PROTO = True
RENDERS = r"C:\AER1515_Video\renders\sections"  # per-section MP4s (render_sections.sh) win over scene strips


def timing(name):
    p = os.path.join(REPO, "video", "timing", name + ".json")
    return json.load(open(p)) if os.path.exists(p) else {"length": 150}


def build():
    ed = bpy.data.scenes.get("EDIT") or bpy.data.scenes.new("EDIT")
    ed.render.resolution_x, ed.render.resolution_y = 1920, 1080
    ed.render.resolution_percentage = 50 if PROTO else 100
    ed.render.fps = 30
    se = ed.sequence_editor_create()
    strips = se.strips if hasattr(se, "strips") else se.sequences
    for s in list(strips):
        strips.remove(s)
    t, report = 1, []
    for name in ORDER:
        sc = bpy.data.scenes.get(name)
        T = timing(name)
        L = int(T["length"])
        movie = os.path.join(RENDERS, name + ".mp4")
        if os.path.exists(movie):
            st = strips.new_movie(name=name, filepath=movie, channel=2, frame_start=t)
            st.frame_final_duration = L
            try:
                st.fit_method = "FIT"
            except Exception:
                pass
            report.append(f"{name}: movie {t}-{t + L - 1}")
        elif sc is None:
            col = strips.new_effect(name=f"MISSING_{name}", type="COLOR", channel=2, frame_start=t, length=L) \
                if hasattr(strips, "new_effect") else None
            report.append(f"{name}: MISSING")
        else:
            sc.frame_start, sc.frame_end = 1, L
            st = strips.new_scene(name=name, scene=sc, channel=2, frame_start=t)
            st.frame_final_duration = L
            report.append(f"{name}: {t}-{t + L - 1}")
        if T.get("audio_file") and os.path.exists(T["audio_file"]):
            strips.new_sound(name=f"VO_{name}", filepath=T["audio_file"], channel=1,
                             frame_start=t + int(T.get("audio_offset_frames", 0)))
        for k, clip in enumerate(T.get("stock", [])):
            if os.path.exists(clip["file"]):
                m = strips.new_movie(name=f"stock_{name}_{k}", filepath=clip["file"], channel=3 + k % 2,
                                     frame_start=t + int(clip["at"]))
                m.frame_final_duration = int(clip["len"])
                try:
                    m.transform.scale_x = m.transform.scale_y = 1.0
                    m.fit_method = "FILL"
                except Exception:
                    pass
        t += L
    ed.frame_start, ed.frame_end = 1, t - 1
    r = ed.render
    r.image_settings.file_format = "FFMPEG"
    r.ffmpeg.format = "MPEG4"
    r.ffmpeg.codec = "H264"
    r.ffmpeg.constant_rate_factor = "MEDIUM"
    r.ffmpeg.audio_codec = "AAC"
    r.filepath = OUT
    print("EDIT:", f"{(t - 1) / 30:.1f}s", "|", "; ".join(report))


build()
