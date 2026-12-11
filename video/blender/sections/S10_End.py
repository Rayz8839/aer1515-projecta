# S10_End builder (end card on the room backdrop). Run in live Blender: exec(open(r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video\blender\sections\S10_End.py").read())
ROOT = r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video"
exec(open(ROOT + r"\blender\sections\_mg.py").read())
exec(open(ROOT + r"\blender\sections\_mg_ext.py").read())
T = load_beats('S10_End'); B = T['beats']; LEN = T['length']
SC = make_section_scene('S10_End', LEN)
# slow push toward the dining table / tea set
CAM_POS, CAM_LOOK = (5.4, 0.6, 1.4), (2.75, 1.7, 0.85)
cam = add_section_camera(SC, CAM_POS, CAM_LOOK, focus_distance=1.4, fstop=0.7, drift=.0, push=.55)
make_stage(cam, dist=1.4, width_frac=.88)
card = glass_card(SC, size=(15.0, 8.2), alpha=.96); card_content(card)
lerp_pref('BEZIER')
# v5: one group at the start (the drip left the credits 1.9 s); credits on two short lines
F0 = B['title'] - 4
t = text('title', 'Camera-only open-world\n3D object detection', 'title', 'white', True, loc=(0, 0, 1.55)); pop(t, F0, None, 8)
s_ = text('sub', 'AER1515 final project', 'head', 'stone', False, loc=(0, 0, -.1)); pop(s_, F0, None, 6)
tm = text('team', 'Ogo-Oluwa Alege (Student No. 1008240244)', 'head', 'white', False, loc=(0, 0, -1.0)); pop(tm, F0, None, 6)
tm2 = text('team2', 'Syed Rayyan Albeez (Student No. 1013902859)', 'head', 'white', False, loc=(0, 0, -1.75)); pop(tm2, F0, None, 6)
c1 = text('cr1', 'Models: Boxer (Meta), Depth Anything 3, YOLOE \u00b7 Data: CA-1M (Apple)', 'note', 'stone', False, loc=(0, 0, -3.2)); pop(c1, F0, None, 6)
c2 = text('cr2', 'Assets: Poly Haven (CC0) \u00b7 Stock photos and video: Pexels', 'note', 'stone', False, loc=(0, 0, -3.65)); pop(c2, F0, None, 6)
restore_scene(); SC.frame_set(1)
print('S10 built', len(SC.objects))
