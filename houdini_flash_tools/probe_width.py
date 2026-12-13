"""Does the tube actually have the width the generator asked for?"""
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

chains = []
for pr in g.prims():
    pts = pr.points()
    if not pts:
        continue
    ws = [p.floatAttribValue("width") for p in pts]
    zs = [p.position()[2] for p in pts]
    chains.append({"n": len(pts), "w0": round(ws[0] * 1000, 2), "wmax": round(max(ws) * 1000, 2),
                   "z": [round(min(zs), 3), round(max(zs), 3)]})
chains.sort(key=lambda c: -c["wmax"])
res = {"chains": len(chains), "widest": chains[:6], "typical": chains[len(chains) // 2]}

tubes.cook(force=True)
tg = tubes.geometry()
# a ring edge of a 6-sided tube has length = radius (2*r*sin(pi/6))
edges = []
for pr in tg.prims():
    pts = [p.position() for p in pr.points()]
    if len(pts) == 4:
        edges.append(min((pts[1] - pts[0]).length(), (pts[3] - pts[0]).length()))
edges.sort()
if edges:
    res["ring_edge_mm"] = {"n": len(edges),
                           "min": round(edges[0] * 1000, 2),
                           "p50": round(edges[len(edges) // 2] * 1000, 2),
                           "p95": round(edges[int(len(edges) * 0.95)] * 1000, 2),
                           "max": round(edges[-1] * 1000, 2)}
print("WIDTH " + json.dumps(res, ensure_ascii=False, indent=1, default=str))
