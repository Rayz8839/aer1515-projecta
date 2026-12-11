"""Time one frame under different EEVEE settings. blender.exe -b C:\\AER1515_Video\\blend\\proto_lite.blend --python bench_frame.py -- <scene> <frame>"""
import bpy, sys, time
argv = sys.argv[sys.argv.index("--") + 1:]
sc = bpy.data.scenes[argv[0]]; F = int(argv[1])
bpy.context.window_manager  # noqa
r = sc.render; r.resolution_percentage = 50; r.image_settings.file_format = 'PNG'
e = sc.eevee
base = dict(taa_render_samples=32, use_raytracing=True, use_shadows=True)
LIGHTS = [o for o in sc.objects if o.type == 'LIGHT']
print('lights in scene', len(LIGHTS), [(o.name, o.data.type, o.data.use_shadow) for o in LIGHTS][:12])
print('view layers', [(vl.name, vl.use) for vl in sc.view_layers], 'shadow res', e.shadow_resolution_scale, 'rays', e.shadow_ray_count, 'steps', e.shadow_step_count)
variants0 = [('current (32 spp, RT on)', {}), ('RT off', dict(use_raytracing=False)), ('8 spp', dict(taa_render_samples=8)),
            ('8 spp, RT off', dict(taa_render_samples=8, use_raytracing=False)), ('1 spp, RT off', dict(taa_render_samples=1, use_raytracing=False)),
            ('32 spp, shadows off', dict(use_shadows=False)), ('no compositor', dict(_comp=False))]
variants = [("current", {}), ("shadowcombo", dict(shadow_resolution_scale=.5, shadow_step_count=1, _pts=False))]
B0 = dict(shadow_resolution_scale=e.shadow_resolution_scale, shadow_step_count=e.shadow_step_count)
for name, v in variants:
    for k, val in B0.items(): setattr(e, k, val)
    sc.view_layers['FG'].use = True
    for o in LIGHTS: o.data.use_shadow = True
    if v.get('_fg') is False: sc.view_layers['FG'].use = False
    if v.get('_pts') is False:
        for o in LIGHTS:
            if o.data.type == 'POINT': o.data.use_shadow = False
    v = {k: val for k, val in v.items() if k not in ('_fg', '_pts')}
    for k, val in base.items(): setattr(e, k, val)
    r.use_compositing = True
    for k, val in v.items():
        if k == '_comp': r.use_compositing = val
        else: setattr(e, k, val)
    ts = []
    for i in range(4):
        t0 = time.perf_counter(); sc.frame_set(F + i); t1 = time.perf_counter()
        r.filepath = r"C:\AER1515_Video\scratch\bench\%s_%s.png" % (sc.name, name.split()[0])
        bpy.ops.render.render(write_still=True, scene=sc.name); t2 = time.perf_counter()
        ts.append((t1 - t0, t2 - t1))
    ts = ts[1:]  # drop warm-up
    print("BENCH %-26s frame_set %.3fs  render %.3fs" % (name, sum(a for a, b in ts)/len(ts), sum(b for a, b in ts)/len(ts)))
