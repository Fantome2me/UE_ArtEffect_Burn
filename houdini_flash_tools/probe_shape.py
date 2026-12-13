"""Numeric probe of one trunk: is the spine actually curved, and how thick is it
along its length?  Also lists the Karma ROP parms so the next render can set
samples / denoise instead of guessing."""
import json

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
hou.setFrame(50)
geo = hou.node("/obj/UE_Lightning")
gen = geo.node("gen_fractal")
gen.cook(force=True)
g = gen.geometry()

prims = sorted(g.prims(), key=lambda p: -len(p.points()))
res = {"nprims": len(prims), "top_len": [len(p.points()) for p in prims[:6]]}
big = prims[0]
pts = [p.position() for p in big.points()]
ws = [p.floatAttribValue("width") for p in big.points()]
A, B = pts[0], pts[-1]
chord = (B - A).length()
dirv = (B - A) / chord if chord > 0 else hou.Vector3(0, 0, 1)
dev = []
for p in pts:
    v = p - A
    perp = v - dirv * v.dot(dirv)
    dev.append(perp.length())
res["trunk"] = {
    "points": len(pts),
    "chord_mm": round(chord * 1000, 1),
    "dev_max_mm": round(max(dev) * 1000, 2),
    "dev_mean_mm": round(sum(dev) / len(dev) * 1000, 2),
    "width_mm": [round(ws[0] * 1000, 2), round(ws[len(ws) // 2] * 1000, 2), round(ws[-1] * 1000, 2)],
    "sample_xy": [[round(p[0] * 1000, 1), round(p[1] * 1000, 1), round(p[2] * 1000, 1)] for p in pts[::16]],
}
# how many chains are fat, and how wide is the widest core tube
allw = []
for pr in prims:
    w = [p.floatAttribValue("width") for p in pr.points()]
    if w:
        allw.append((max(w), len(pr.points())))
allw.sort(reverse=True)
res["fat_chains"] = [[round(w * 1000, 2), n] for w, n in allw[:8]]

# karma rop parms, so the render script can set samples
out = hou.node("/out")
rop = out.node("karma_pop") or out.createNode("karma", "karma_probe")
names = [p.name() for p in rop.parms()]
res["karma_parms"] = [n for n in names if any(k in n.lower() for k in
                      ("sample", "noise", "denois", "engine", "resolution", "picture", "camera", "seed"))]
print("PROBE " + json.dumps(res, ensure_ascii=False, indent=1, default=str))
