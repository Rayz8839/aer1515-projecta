# Render a few check frames of a section scene in the live Blender (EEVEE, compositor on).
# exec with CHECK = ('S1_Motivation', [frames...]) and optional PCT (default 40) defined first.
# Writes C:\AER1515_Video\scratch\chk\<scene>_<frame>.png and restores the window scene.
import bpy, os, time
_scn, _frames = CHECK
_pct = globals().get('PCT', 40)
os.makedirs(r"C:\AER1515_Video\scratch\chk", exist_ok=True)
_w = bpy.context.window; _prev = _w.scene
_sc = bpy.data.scenes[_scn]
_w.scene = _sc                      # make it the active scene before frame_set (drivers/sequences evaluate correctly)
_old = (_sc.render.resolution_percentage, _sc.render.filepath, _sc.eevee.taa_render_samples)
_sc.render.resolution_percentage = _pct; _sc.eevee.taa_render_samples = 24
_t = []
for f in _frames:
    _sc.frame_set(f)
    _sc.render.filepath = r"C:\AER1515_Video\scratch\chk\%s_%04d.png" % (_scn, f)
    t0 = time.time(); bpy.ops.render.render(write_still=True, scene=_sc.name); _t.append(round(time.time() - t0, 2))
_sc.render.resolution_percentage, _sc.render.filepath, _sc.eevee.taa_render_samples = _old
_w.scene = _prev
print('rendered', _scn, _frames, 'sec/frame', _t)
