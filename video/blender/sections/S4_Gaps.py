# S4_Gaps builder. Run in live Blender: exec(open(r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video\blender\sections\S4_Gaps.py").read())
ROOT = r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video"
exec(open(ROOT + r"\blender\sections\_mg.py").read())
exec(open(ROOT + r"\blender\sections\_mg_ext.py").read())
T = load_beats('S4_Gaps'); B = T['beats']; LEN = T['length']
SC = make_section_scene('S4_Gaps', LEN)
# camera spot: east end of the room, looking back across the lounge (sofa blurred behind the card)
CAM_POS, CAM_LOOK = (3.6, 3.0, 1.2), (5.3, 1.4, 0.8)
cam = add_section_camera(SC, CAM_POS, CAM_LOOK, focus_distance=1.35, fstop=0.7, drift=.035, push=-.04)
make_stage(cam, dist=1.35, width_frac=.9)
card = glass_card(SC); card_content(card)
BZ, K, BW = -2.6, 10.0, 2.0
lerp_pref('BEZIER')
H = empty('hd_root')
heading(H, 'The two gaps', 2, B['depth_first']-4)
polyline('base', [(-7.2, 0, BZ), (.4, 0, BZ)], 'dim', .03)
def bar(name, x, v, col, f, label):
    b = cube(name, BW, BW, v*K, col, (x, 0, BZ), base=True, strength=.55, bevel=.06)
    bar_grow(b, f, v*K, 16)
    t = live_text(name+'_v', 'head', 'white', 3, True, 'CENTER', (x, 0, BZ+v*K+.55))
    set_live(t, 1, v); pop(t, f+10, None, 6)
    l = text(name+'_l', label, 'body', 'stone', False, 'CENTER', (x, 0, BZ-.8)); pop(l, f, None, 6)
    return b
XS = (-5.9, -3.2, -.5)
bar('b_true', XS[0], .450, 'green', B['true_2d'], 'True 2D\n+ LiDAR')
bar('b_owl', XS[1], .216, 'steel', B['owlv2'], 'OWLv2\n+ LiDAR')
bar('b_nod', XS[2], .100, 'grey', B['without_depth'], 'OWLv2,\nno depth')
BX = 1.2
def gap(name, v_hi, v_lo, f, title, sub, xh, xl):
    zh, zl = BZ+v_hi*K, BZ+v_lo*K
    g = empty(name)
    for nm, pts, d in ((name+'_gh', [(xh, 0, zh), (BX, 0, zh)], .012), (name+'_gl', [(xl, 0, zl), (BX, 0, zl)], .012),
                       (name+'_br', [(BX-.25, 0, zh), (BX, 0, zh), (BX, 0, zl), (BX-.25, 0, zl)], .035)):
        ln = polyline(nm, pts, 'red', d, 1.2, g); grow(ln, f, f+8)
    t = text(name+'_t', title, 'head', 'red', True, 'LEFT', (BX+.45, 0, (zh+zl)/2+.32), g)
    u = text(name+'_s', sub, 'body', 'white', False, 'LEFT', (BX+.45, 0, (zh+zl)/2-.32), g)
    pop(t, f+4, None, 6); pop(u, f+10, None, 6)
    return g
g1 = gap('gap_det', .450, .216, B['detection_gap'], '2D detection gap', '0.450 \u2192 0.216', XS[0]+BW/2, XS[1]+BW/2)
g2 = gap('gap_dep', .216, .100, B['depth_gap'], 'Depth gap', '0.216 \u2192 0.100', XS[1]+BW/2, XS[2]+BW/2)
f = B['depth_first']
scale_seq(g1, [(1, 1), (f, 1), (f+8, .3)])   # dim the detection gap: depth comes first
tt = text('depth_first', 'We attacked depth first', 'title', 'white', True, 'CENTER', (0, 0, 3.3)); pop(tt, f, None, 6)
restore_scene(); SC.frame_set(1)
print('S4 built', len(SC.objects))
