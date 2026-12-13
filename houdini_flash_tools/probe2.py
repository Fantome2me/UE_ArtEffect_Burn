"""Dump actual coordinates so the shape can be reasoned about instead of guessed
from a render: the trunk's y(z), and whether the tube rings are sane."""
import json

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
hou.setFrame(50)
geo = hou.node("/obj/UE_Lightning")
gen = geo.node("gen_fractal")
tubes = geo.node("arc_tubes")
gen.cook(force=True)
g = gen.geometry()

prims = sorted(g.prims(), key=lambda p: -len(p.points()))
res = {"nprims": len(prims), "counts": [len(p.points()) for p in prims[:10]]}
big = prims[0]
pts = big.points()
step = max(len(pts) // 24, 1)
res["trunk_zyxw_mm"] = [[round(p.position()[2] * 1000, 1), round(p.position()[1] * 1000, 1),
                         round(p.position()[0] * 1000, 1),
                         round(p.floatAttribValue("width") * 1000, 2)]
                        for p in pts[::step]]
ys = [p.position()[1] for p in pts]
res["trunk_y_range_mm"] = [round(min(ys) * 1000, 1), round(max(ys) * 1000, 1)]
zs = [p.position()[2] for p in pts]
res["trunk_y_per_z"] = []
# how far does y swing between the first tenth and the last tenth
res["seg_len_mm"] = [round((pts[i + 1].position() - pts[i].position()).length() * 1000, 2)
                     for i in range(0, min(len(pts) - 1, 40), 4)]

# a short child chain, to explain the fan shapes
chatty = None
for p in prims:
    if 20 <= len(p.points()) <= 60:
        chatty = p
        break
if chatty is not None:
    cp = chatty.points()
    res["child"] = {"n": len(cp),
                    "pts_mm": [[round(q.position()[2] * 1000, 1), round(q.position()[1] * 1000, 1),
                                round(q.position()[0] * 1000, 1), round(q.floatAttribValue("width") * 1000, 2)]
                               for q in cp[::max(len(cp) // 8, 1)]],
                    "span_mm": round((cp[-1].position() - cp[0].position()).length() * 1000, 1)}

tubes.cook(force=True)
tg = tubes.geometry()
res["tube"] = {"pts": len(tg.points()), "prims": len(tg.prims())}
if tg.prims():
    tp = tg.prims()[0].points()
    res["tube_prim0_n"] = len(tp)
    res["tube_ring0"] = [[round(v * 1000, 2) for v in q.position()] for q in tp[:6]]
    if len(tp) >= 12:
        c0 = sum((q.position() for q in tp[:6]), hou.Vector3()) / 6.0
        res["tube_ring_radius0_mm"] = round(max((q.position() - c0).length() for q in tp[:6]) * 1000, 2)
print("PROBE2 " + json.dumps(res, ensure_ascii=False, indent=1, default=str))
