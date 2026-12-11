"""Quick preview renders from the live Blender session (MCP execute_blender_code).

Usage inside Blender:
    exec(open(r"\\\\wsl.localhost\\Ubuntu\\home\\ogo\\AER1515_Project\\video\\blender\\preview.py").read())
    preview("name", target=[objs], view=(1,-1,0.6), dist=None, engine="BLENDER_WORKBENCH")
Writes C:\\AER1515_Video\\scratch\\prev_<name>.png (WSL: /mnt/c/AER1515_Video/scratch/prev_<name>.png) and restores every setting it touched.
Exists because the MCP `look` tool can't hand files across the WSL/Windows boundary until the server restarts.
"""
import bpy, mathutils


def preview(name, target=None, view=(1, -1, 0.6), dist=None, engine="BLENDER_WORKBENCH",
            res=(960, 540), lens=35, use_scene_camera=False):
    sc = bpy.context.scene
    r = sc.render
    saved = (sc.camera, r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath)
    cam = cd = None
    try:
        if not use_scene_camera:
            cd = bpy.data.cameras.new("_prevcam"); cd.lens = lens; cd.clip_start = 0.01
            cam = bpy.data.objects.new("_prevcam", cd); sc.collection.objects.link(cam)
            sc.camera = cam
            dv = mathutils.Vector(view).normalized()
            cam.rotation_euler = (-dv).to_track_quat('-Z', 'Y').to_euler()
            objs = target or [o for o in sc.objects if o.type == 'MESH' and o.visible_get()]
            pts = [o.matrix_world @ mathutils.Vector(c) for o in objs for c in o.bound_box]
            if dist is None:
                cam.location = dv * 10
                bpy.context.view_layer.update()
                co, _ = cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), [c for p in pts for c in p])
                cam.location = co
            else:
                ctr = sum(pts, mathutils.Vector()) / len(pts)
                cam.location = ctr + dv * dist
        try:
            r.engine = engine
        except TypeError as e:
            print(e)
        if r.engine == 'BLENDER_WORKBENCH':
            sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'TEXTURE'
        r.resolution_x, r.resolution_y = res; r.resolution_percentage = 100
        r.filepath = f"C:\\AER1515_Video\\scratch\\prev_{name}.png"
        bpy.ops.render.render(write_still=True)
        return r.filepath
    finally:
        if cam:
            bpy.data.objects.remove(cam); bpy.data.cameras.remove(cd)
        sc.camera, r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath = saved
