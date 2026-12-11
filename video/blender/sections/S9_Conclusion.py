# S9_Conclusion builder. exec(open(r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video\blender\sections\S9_Conclusion.py").read())
ROOT = r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video"
exec(open(ROOT + r"\blender\sections\_mg.py").read())
exec(open(ROOT + r"\blender\sections\_mg_ext.py").read())
T = load_beats('S9_Conclusion'); B = T['beats']; LEN = T['length']
SC = make_section_scene('S9_Conclusion', LEN, viz=False, exposure=-0.5)
cam = add_section_camera(SC, (1.8, 1.5, 1.3), (3.5, 2.2, .9), drift=.0, lens=34)
ST0 = make_stage(cam, dist=1.4, width_frac=.88, drift=.0)
SO, YO, FA, BO, LI, RG, UN, FL, CL, RO, EX, TH = (B[k] for k in ('so', 'yoloe', 'faster', 'bottleneck', 'limits', 'registered', 'untested', 'failures', 'close', 'robot', 'explores', 'thanks'))
FROST_KEYS = [(1, .025), (RO - 14, .025), (RO + 6, 0)]
# camera: slow drift while frosted; final slow pull-back through the sharp room toward the doorway
cam_poses(cam, [(1, (2.0, 1.6, 1.3), (3.5, 2.2, .9)), (RO - 14, (2.3, 1.7, 1.3), (3.5, 2.2, .9)), (RO + 6, (2.1, 1.6, 1.35), (3.6, 2.3, .85)),
                (TH, (1.0, 1.35, 1.45), (3.6, 2.3, .9), 'via'), (LEN, (.42, 1.3, 1.5), (3.4, 2.3, .9))])
# ---------- summary table (per-frame mAP, CA-1M; numbers from results/report/tables.txt)
STAGE = ST0
tcard, t = panel(ST0, SO, LI - 4, (15.6, 8.8), (0, 0, 0), 'tbl')
heading(t, 'Per-frame mAP on CA-1M', SO + 2)
rows = (('No depth', '0.100', 'grey', SO + 4), ('OWLv2 + DA3-Nested + poses', '0.162', 'white', SO + 20),
        ('YOLOE + DA3-Nested (ours)', '0.188', 'gold', YO - 6), ('LiDAR', '0.216', 'teal', YO + 8),
        ('True 2D + LiDAR', '0.450', 'green', YO + 16))
z0 = 2.35; LX, VX = -5.6, 5.6
for i, (lb, v, col, f) in enumerate(rows):
    z = z0 - 1.05*i
    if col == 'gold':
        hl = plate('hlrow', 12.6, .9, (0, .02, z), t, .55); pop(hl, f, None, 6)
    pop(text('rl%d' % i, lb, 'head', col if col == 'gold' else 'white', i == 2, 'LEFT', (LX, 0, z), t), f, None, 6)
    pop(text('rv%d' % i, v, 'head', col, True, 'RIGHT', (VX, 0, z), t), f + 4, None, 6)
tk = lambda n, body, col, f0, f1: pop(text(n, body, 'head', col, True, 'CENTER', (0, 0, -3.35), t), f0, f1, 6)
tk('c1', 'Multi-view depth closes most of the gap', 'gold', SO + 16, YO - 4)   # v6: VO has no 'bottleneck' line
tk('c2', 'YOLOE: nearly 3\u00d7 faster, same accuracy', 'gold', YO, None)
# ---------- limits
STAGE = ST0
lc, l = panel(ST0, LI, FL - 4, (15.6, 8.8), (0, 0, 0), 'lim')
heading(l, 'Limits', LI + 2)
pop(text('l1', 'We use CA-1M\u2019s poses', 'title', 'white', True, 'CENTER', (0, 0, 1.4), l), LI + 10, None, 6)
pop(text('l2', 'registered to a laser scan, cleaner than live ARKit tracking', 'head', 'stone', False, 'CENTER', (0, 0, .4), l), RG, None, 6)
pop(text('l3', 'Fully estimated poses: untested', 'title', 'white', True, 'CENTER', (0, 0, -1.3), l), UN - 6, None, 6)
# ---------- small and distant objects: walk clip + fig_distance
STAGE = ST0
vc, v = panel(ST0, FL, RO + 4, (15.6, 8.8), (0, 0, 0), 'dist')   # v5: holds into "robot" so "Up close" gets 2 s
heading(v, 'Failures: small and distant objects', FL + 2)
# v6: real CA-1M video with our per-frame boxes (video/real_extra.py clip), bigger; figure bigger
clip = seq_plane('clip', 'real_ours', 4.2, 5.6, v, (-5.3, 0, .15), f_start=FL, first=250, n=180, cyclic=True); pop(clip, FL + 4, None, 6)
rect('clipf', -5.3-2.1, .15-2.8, -5.3+2.1, .15+2.8, 'dim', .02, v, 1.0, 'xz', -.01)
pop(img_plane('dist', r"C:\AER1515_Video\assets\figs\fig_distance.png", 10.0, 10.0*533/1071, v, (2.35, 0, .35), 1.3), FL + 12, None, 6)
footnote('syn9', 'Left: real CA-1M video; our boxes gold, true boxes white', FL + 6, None, v)
pop(text('c4', 'Up close, we match LiDAR', 'title', 'teal', True, 'CENTER', (2.35, 0, -2.85), v), CL - 3, None, 6)
# ---------- sharp room: our fused boxes appear, final pull-back
STAGE = None
fus = walk_boxes('fused_blue', 'Box_yoloe_da3n_fused', [(1, 0)], col='gold', radius=.009, f_in=EX - 20)
STAGE = ST0
caption('r1', 'As a robot gets closer, objects come into range', RO + 6, TH - 24)
caption('r2', 'Thanks for watching', TH - 18, LEN, 'white', 'title')
STAGE = None
restore_scene(); SC.frame_set(1)
print('S9 built', len(SC.objects), 'gt_id', sum(1 for o in bpy.data.objects if 'gt_id' in o.keys()))
