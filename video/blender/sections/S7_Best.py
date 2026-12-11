# S7_Best builder. exec(open(r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video\blender\sections\S7_Best.py").read())
# Needs the walk3 clips under generated\walk3\<cfg>\####.png (rendered headless from the walk segment 250-550).
ROOT = r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video"
exec(open(ROOT + r"\blender\sections\_mg.py").read())
exec(open(ROOT + r"\blender\sections\_mg_ext.py").read())
T = load_beats('S7_Best'); B = T['beats']; LEN = T['length']
SC = make_section_scene('S7_Best', LEN, viz=False)
cam = add_section_camera(SC, (4.9, 3.0, 1.45), (2.8, 1.8, 1.0), drift=.05, push=.1)
ST0 = make_stage(cam, dist=1.4, width_frac=.9)
FROST_KEYS = None
RA = B['reaches']; SB = B['same_boxes']

# ---------- phase A: three-way split (synced walk clips of the synthetic room)
cfgs = (('true2d_perfect', 'True 2D + perfect depth', 'green', '0.707', 1, -5.3),
        ('yoloe_perfect', 'YOLOE + perfect depth', 'steel', '0.585', 1, 0),
        ('yoloe_da3n', 'YOLOE + DA3-Nested', 'gold', '0.541', 1, 5.3))   # v6: all three cards and clips start together
CLIP0 = 1    # all three clips share the same start frame (same walk segment, synced)
for k, (cfg, lbl, col, sc_, f0, x) in enumerate(cfgs):
    STAGE = ST0
    card, ct = panel(ST0, f0, RA - 6, (5.1, 6.6), (x, 0, -.3), 'v%d' % k)
    seq_plane('clip%d' % k, cfg, 4.8, 3.6, ct, (0, 0, .7), f_start=CLIP0)
    rect('vf%d' % k, -2.4, .7 - 1.8, 2.4, .7 + 1.8, col, .025, ct, 1.6, 'xz', -.01)
    text('vl%d' % k, lbl, 'body', 'stone', False, 'CENTER', (0, 0, -1.6), ct)
    text('vs%d' % k, sc_, 'title', col, True, 'CENTER', (0, 0, -2.5), ct)
STAGE = ST0
footnote('syn', 'Synthetic demo scene, illustrative. Per-frame mAP.', 6, RA - 6, ST0)

# ---------- phase B: headline (CA-1M)
STAGE = ST0
hc, h = panel(ST0, RA - 4, LEN, (15.6, 8.8), (0, 0, 0), 'head')
heading(h, 'Best camera + IMU pipeline', RA - 2)
o = text('hsub', 'YOLOE + DA3-Nested + Boxer fusion, per-frame mAP on CA-1M', 'body', 'stone', False, 'CENTER', (0, 0, 2.85), h); pop(o, RA + 2, None, 6)
big = text('big', '0.188', 'display', 'gold', True, 'CENTER', (0, 0, 1.45), h); pop(big, RA, None, 6)
def hbar(name, label, val, col, z, f):
    r = empty('br_'+name, (-2.6, 0, z), h)
    text('bl_'+name, label, 'body', 'stone', False, 'RIGHT', (-.3, 0, 0), r)
    g = empty('bg_'+name, (0, 0, 0), r)
    b = cube('bar_'+name, 1.0, .06, .45, col, (.5, 0, 0), g, strength=1.2, bevel=.03)
    g.scale = (.001, 1, 1); g.keyframe_insert('scale', frame=f); g.scale = (val/.22*5.6, 1, 1); g.keyframe_insert('scale', frame=f + 14)
    text('bv_'+name, '%.3f' % val, 'body', col, True, 'LEFT', (val/.22*5.6 + .25, 0, 0), r)
    pop(r, f - 2, None, 6)
    return r
hbar('nd', 'No depth', .100, 'grey', -.35, RA + 18); hbar('ours', 'Ours', .188, 'gold', -1.1, RA + 22); hbar('li', 'LiDAR', .216, 'teal', -1.85, RA + 26)
# v5: the three comparisons stack and stay (one at a time gave "87% of LiDAR" only 1.1 s)
tx_ = lambda n, body, col, f0, z: pop(text(n, body, 'head', col, True, 'CENTER', (0, 0, z), h), f0, None, 6)
tx_('c1', '89% better than no depth', 'white', B['better'] - 3, -2.75)
tx_('c2', '87% of LiDAR', 'teal', B['lidar'] - 3, -3.35)
tx_('c3', 'Closes 76% of the gap', 'gold', B['gap'] - 3, -3.95)

# ---------- phase C: 55% + CA-1M room map
STAGE = ST0
# v6: room-map / 55% card removed with its VO sentence
STAGE = None
restore_scene(); SC.frame_set(1)
print('S7 built', len(SC.objects), 'gt_id', sum(1 for o in bpy.data.objects if 'gt_id' in o.keys()))
