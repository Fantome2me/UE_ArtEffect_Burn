"""Report what is actually in /obj and /mat so a bad render can be diagnosed
without guessing (stray studio boxes, cameras, materials)."""
import json

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
res = {"obj": [], "mat": [], "out": []}
for n in hou.node("/obj").children():
    res["obj"].append({"name": n.name(), "type": n.type().name(),
                       "display": n.isDisplayFlagSet() if n.type().name() == "geo" else None})
for n in hou.node("/mat").children():
    res["mat"].append(n.name())
for n in hou.node("/out").children():
    res["out"].append({"name": n.name(), "type": n.type().name()})
cam = hou.node("/obj/cam_arcs")
if cam is not None:
    res["cam_arcs"] = {"t": list(cam.parmTuple("t").eval()),
                       "r": list(cam.parmTuple("r").eval()),
                       "focal": cam.parm("focal").eval() if cam.parm("focal") else None,
                       "aperture": list(cam.parmTuple("aperture").eval()) if cam.parmTuple("aperture") else None}
g = hou.node("/obj/UE_Lightning/OUT_Lightning")
if g is not None:
    hou.setFrame(50)
    try:
        gg = g.geometry()
        bb = gg.boundingBox()
        res["lightning"] = {"pts": len(gg.points()), "prims": len(gg.prims()),
                            "bbox": [round(v, 3) for v in list(bb.minvec()) + list(bb.maxvec())]}
        mats = set()
        for pr in gg.prims()[:50]:
            mats.add(pr.attribValue("shop_materialpath") if "shop_materialpath" in
                     [a.name() for a in gg.primAttribs()] else "?")
        res["lightning"]["mats"] = list(mats)[:4]
    except Exception as exc:
        res["lightning"] = {"error": str(exc)[:200]}
print("DIAG " + json.dumps(res, ensure_ascii=False, indent=1, default=str))
