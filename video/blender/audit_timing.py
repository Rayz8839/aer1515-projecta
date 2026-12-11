# On-screen timing audit of the built section scenes (live Blender, no rendering).
#   exec(open(r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video\blender\audit_timing.py").read())
# Optional AUDIT_SCENES = ['S4_Gaps', ...] before exec. Writes video/timing/audit.json and prints a table.
# An element counts as visible on a frame when its fade (v4fade mix factor) is > .5, its scale and every ancestor's
# scale is > half its peak, and it isn't render-hidden. Reading time needed = max(MIN_S, chars / CPS) seconds.
import bpy, json, re
ROOT = r"\\wsl.localhost\Ubuntu-22.04\home\ogo\AER1515_Project\video"
MIN_S, CPS = 2.0, 15.0
from bpy_extras import anim_utils

def fcs(idb):
    ad = getattr(idb, 'animation_data', None)
    if not ad or not ad.action: return []
    cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    return list(cb.fcurves) if cb else []

def mats(o):
    out = [s.material for s in o.material_slots if s.material]
    for md in o.modifiers:
        if md.type == 'NODES' and md.node_group:
            out += [n.inputs['Material'].default_value for n in md.node_group.nodes
                    if n.bl_idname == 'GeometryNodeSetMaterial' and n.inputs['Material'].default_value]
    return out

def vis_fn(o):
    """returns f -> bool for o alone (fade, scale, hide_render)"""
    tests = []
    for fc in fcs(o):
        if fc.data_path == 'scale' and fc.array_index == 0:
            pk = max(abs(k.co.y) for k in fc.keyframe_points) or 1
            tests.append(lambda f, fc=fc, pk=pk: abs(fc.evaluate(f)) > .5*pk)
        elif fc.data_path == 'hide_render':
            tests.append(lambda f, fc=fc: fc.evaluate(f) < .5)
    for m in mats(o):
        for fc in fcs(m.node_tree) if m.node_tree else []:
            if 'v4fade' in fc.data_path:
                tests.append(lambda f, fc=fc: fc.evaluate(f) > .5); break
    return lambda f: all(t(f) for t in tests)

def spans(test, n):
    out, s = [], None
    for f in range(1, n + 1):
        v = test(f)
        if v and s is None: s = f
        if not v and s is not None: out.append((s, f - 1)); s = None
    if s is not None: out.append((s, n))
    return out

names = globals().get('AUDIT_SCENES') or [s.name for s in bpy.data.scenes if re.match(r'S\d+_', s.name)]
names = sorted(names, key=lambda n: int(n.split('_')[0][1:]))
report = {}
for sn in names:
    sc = bpy.data.scenes[sn]; P = sn.split('_')[0] + '_'; n = sc.frame_end
    beats = json.load(open(ROOT + r"\timing\%s.json" % sn))['beats']
    cache = {}
    def V(o):
        if o.name not in cache: cache[o.name] = vis_fn(o)
        return cache[o.name]
    rows = []
    for o in sc.objects:
        if not o.name.startswith(P) or o.type != 'FONT': continue
        chain = []; a = o
        while a is not None: chain.append(V(a)); a = a.parent
        sp = spans(lambda f: all(t(f) for t in chain), n)
        body = o.data.body.replace('\n', ' / ')
        need = max(MIN_S, len(body) / CPS)
        for a_, b_ in sp:
            dur = (b_ - a_ + 1) / 30
            cue = min(beats.items(), key=lambda kv: abs(kv[1] - a_))
            rows.append(dict(obj=o.name, text=body, start=a_, end=b_, sec=round(dur, 2), need=round(need, 2),
                             short=dur + 1e-6 < need, cue=cue[0], off=a_ - cue[1]))
    rows.sort(key=lambda r: r['start'])
    report[sn] = rows
    bad = [r for r in rows if r['short']]
    print('== %s: %d text spans, %d too short' % (sn, len(rows), len(bad)))
    for r in bad:
        print('   %5d-%5d %5.2fs (needs %.1fs)  %-28s %s' % (r['start'], r['end'], r['sec'], r['need'], r['obj'][:28], r['text'][:60]))
json.dump(report, open(ROOT + r"\timing\audit.json", 'w'), indent=1, ensure_ascii=False)
print('wrote timing/audit.json')
