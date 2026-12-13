"""Dump where the generated bolt points actually are at one frame."""
import json

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
hou.node("/obj/UE_AR_Rifle").setDisplayFlag(True)

geo = hou.node("/obj/UE_Lightning")
gen = geo.node("gen_lightning")
out = geo.node("OUT_Lightning")

res = {}
for f in (84,):
    hou.setFrame(f)
    gen.cook(force=True)
    g = gen.geometry()
    pts = list(g.points())
    prims = list(g.prims())
    zs = [p.position()[2] for p in pts]
    ys = [p.position()[1] for p in pts]
    xs = [p.position()[0] for p in pts]
    radii = [((p.position()[0] - 0.0024) ** 2 + (p.position()[1] - 0.065) ** 2) ** 0.5 for p in pts]
    widths = [p.floatAttribValue("width") for p in pts]
    hist = {}
    for z in zs:
        b = int(z / 0.05) * 0.05
        hist["%.2f" % b] = hist.get("%.2f" % b, 0) + 1
    res[f] = {
        "points": len(pts), "prims": len(prims),
        "x": [round(min(xs), 3), round(max(xs), 3)],
        "y": [round(min(ys), 3), round(max(ys), 3)],
        "z": [round(min(zs), 3), round(max(zs), 3)],
        "radius": [round(min(radii), 4), round(max(radii), 4)],
        "width": [round(min(widths), 5), round(max(widths), 5)],
        "z_hist": dict(sorted(hist.items())),
    }
    # first prim as a path sample
    if prims:
        p0 = prims[0]
        res[f]["first_prim"] = [{"z": round(p.position()[2], 3),
                                 "r": round(((p.position()[0] - 0.0024) ** 2
                                             + (p.position()[1] - 0.065) ** 2) ** 0.5, 3),
                                 "w_mm": round(p.floatAttribValue("width") * 1000, 2)}
                                for p in p0.points()][:28]
    out.cook(force=True)
    og = out.geometry()
    lt = [p.floatAttribValue("width") for p in og.points()]
    res[f]["tube_width_mm"] = [round(min(lt) * 1000, 3), round(max(lt) * 1000, 3)]

print("DUMP " + json.dumps(res, ensure_ascii=False, indent=1, default=str))
