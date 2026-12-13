"""Verify the layered lightning: loop closure, no clipping, per frame uniqueness."""
import hashlib
import json

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)

obj = hou.node("/obj")
geo = obj.node("UE_Lightning")
out = geo.node("OUT_Lightning")
sdf = geo.node("gun_sdf")
pop = obj.node("UE_ArcPOP")
popout = pop.node("OUT_ArcPOP")
# the reference object (rifle) must be visible for object_merge based nodes
obj.node("UE_AR_Rifle").setDisplayFlag(True)

rep = {"loop": {}, "clip": {}, "unique": {}, "bbox": {}}

for f in (1, 2, 158, 159, 160):
    hou.setFrame(f)
    out.cook(force=True)
    g = out.geometry()
    rep["loop"][f] = {"lightning_pts": g.intrinsicValue("pointcount") if g else 0}

for f in (20, 60, 100, 140):
    hou.setFrame(f)
    out.cook(force=True)
    g = out.geometry()
    bb = g.boundingBox()
    rep["bbox"][f] = [round(v, 3) for v in list(bb.minvec()) + list(bb.maxvec())]

sigs = {}
for f in range(20, 141, 10):
    hou.setFrame(f)
    out.cook(force=True)
    g = out.geometry()
    h = hashlib.md5()
    for p in list(g.points())[:400]:
        q = p.position()
        h.update(("%.5f,%.5f,%.5f;" % (q[0], q[1], q[2])).encode())
    sigs[f] = h.hexdigest()[:12]
rep["unique"] = {"distinct": len(set(sigs.values())), "sampled": len(sigs), "sigs": sigs}

probe = geo.node("zz_verify") or geo.createNode("attribwrangle", "zz_verify")
probe.parm("class").set("point")
probe.parm("snippet").set(r'f@sd = volumesample(1, "surface", @P);')
probe.setInput(0, out)
probe.setInput(1, sdf)
for f in (30, 70, 110):
    hou.setFrame(f)
    probe.cook(force=True)
    g = probe.geometry()
    n = len(g.points())
    if not n:
        rep["clip"][f] = {"points": 0}
        continue
    sds = [p.floatAttribValue("sd") for p in g.points()]
    rep["clip"][f] = {"points": n,
                      "inside": len([s for s in sds if s < -0.0005]),
                      "sdf_min": round(min(sds), 5),
                      "sdf_mean": round(sum(sds) / n, 5)}
probe.destroy()

rep["objects"] = [n.name() for n in obj.children() if n.type().name() == "geo"]
rep["unsaved"] = hou.hipFile.hasUnsavedChanges()
print("VERIFY " + json.dumps(rep, ensure_ascii=False, indent=1, default=str))
