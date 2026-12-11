"""Re-render the S7 walk clips: WalkCam frames 250-550 at 640x480, one Viz_Boxes per-frame layer each.
blender.exe -b C:\\AER1515_Video\\blend\\proto_lite.blend --python render_walk3.py"""
import bpy, os
OUT = r"C:\AER1515_Video\assets\generated\walk3"
CFG = {'true2d_perfect': 'Box_gt2d_perfect_frame', 'yoloe_perfect': 'Box_yoloe_perfect_frame', 'yoloe_da3n': 'Box_yoloe_da3n_frame'}
sc = bpy.data.scenes['Scene']
# v5: render through a smoothed copy of WalkCam (WalkCam itself stays: the synthetic results were computed from it).
# Same positions; position and view direction Gaussian-smoothed (sigma 8 frames), keyed per frame, LINEAR.
import math
from mathutils import Vector
src = bpy.data.objects['WalkCam']
F0, F1, SIG = 230, 570, 8.0
smp = {}
for f in range(F0, F1 + 1):
    sc.frame_set(f); M = src.matrix_world.copy()
    smp[f] = (M.translation.copy(), (M.to_3x3() @ Vector((0, 0, -1))).normalized())
cam = bpy.data.objects.get('WalkCamSmooth')
if cam is None:
    cam = bpy.data.objects.new('WalkCamSmooth', src.data); sc.collection.objects.link(cam)
cam.animation_data_clear(); prev = None
for f in range(250, 551):
    ws = {k: math.exp(-.5*((k - f)/SIG)**2) for k in range(max(F0, f - 24), min(F1, f + 24) + 1)}; W = sum(ws.values())
    loc = sum((smp[k][0]*w for k, w in ws.items()), Vector()) / W
    fwd = sum((smp[k][1]*w for k, w in ws.items()), Vector()).normalized()
    e = fwd.to_track_quat('-Z', 'Y').to_euler('XYZ', prev) if prev else fwd.to_track_quat('-Z', 'Y').to_euler('XYZ')
    cam.location = loc; cam.rotation_euler = e; prev = e
    cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_euler', frame=f)
sc.camera = cam
pk = 0
for f in range(250, 550):
    sc.frame_set(f); a = cam.matrix_world.to_quaternion(); sc.frame_set(f + 1); b = cam.matrix_world.to_quaternion()
    x = a.rotation_difference(b).angle; pk = max(pk, math.degrees(min(x, 2*math.pi - x)))
print('walk3 smoothed camera: peak rotation %.2f deg/frame' % pk)
r = sc.render; r.resolution_x, r.resolution_y, r.resolution_percentage = 640, 480, 100
r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'
try: sc.eevee.taa_render_samples = 32
except Exception: pass
sc.frame_start, sc.frame_end = 250, 550
viz = bpy.data.collections['Viz_Boxes']
for cfg, keep in CFG.items():
    for o in [o for o in bpy.data.objects if o.name.startswith('Box_')]: o.hide_render = (o.name != keep)
    os.makedirs(os.path.join(OUT, cfg), exist_ok=True)
    r.filepath = os.path.join(OUT, cfg) + "\\"
    bpy.ops.render.render(animation=True, scene=sc.name)
    print('walk3', cfg, 'done')
