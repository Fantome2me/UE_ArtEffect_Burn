"""Isolated Karma render of the arcs: the rifle stays DISPLAYED (object_merge and
the SDF need it) but is excluded from the render with candidateobjects."""
import hashlib
import json
import os

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
DIRP = r"C:\Users\BH20250611\Desktop\Houdini_flash_files"
TAG = os.environ.get("DSH_TAG", "iso")
FRAMES = [int(x) for x in os.environ.get("DSH_FRAMES", "50").split(",")]
ONLY = os.environ.get("DSH_ONLY", "/obj/UE_Lightning")

hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
obj = hou.node("/obj")
rep = {"frames": {}}

# the rifle MUST keep its display flag: rifle_reference (object_merge) and gun_sdf
# collapse without it, which flings every arc 8 cm outward
for name in ("UE_AR_Rifle", "UE_Lightning"):
    n = obj.node(name)
    if n is not None:
        n.setDisplayFlag(True)
n = obj.node("UE_ArcPOP")
if n is not None:
    n.setDisplayFlag(False)
n = obj.node("UE_ElectricArcs")
if n is not None:
    n.setDisplayFlag(False)

outnet = hou.node("/out")
for n in list(outnet.children()):
    if n.name().startswith("karma_"):
        n.destroy()
rop = outnet.createNode("karma", "karma_iso")
cam = obj.node("cam_arcs")
cam.parmTuple("t").set((0.58, 0.115, 0.235))
cam.parmTuple("r").set((0.0, 90.0, -6.0))
if cam.parm("focal") is not None:
    cam.parm("focal").set(50.0)
rop.parm("camera").set(cam.path())
rop.parm("resolutionx").set(1280)
rop.parm("resolutiony").set(720)
if rop.parm("trange") is not None:
    rop.parm("trange").set("off")

cand = None
for nm in ("candidateobjects", "candidates", "forceobjects"):
    if rop.parm(nm) is not None:
        cand = nm
        rop.parm(nm).set(ONLY)
rep["candidate_parm"] = cand

# bright emissive material so the shape reads on black
m = hou.node("/mat/ElectricArc")
if m is not None:
    for prm in m.parms():
        k = prm.name().lower()
        try:
            if k == "emitcolor_usepointcolor":
                prm.set(1)
            elif k == "emitint":
                prm.set(1.0)
            elif k == "emitillum":
                prm.set(1)
            elif k == "emitcolorr":
                prm.set(2.4)
            elif k == "emitcolorg":
                prm.set(3.4)
            elif k == "emitcolorb":
                prm.set(6.0)
            elif k in ("basecolorr", "basecolorg", "basecolorb"):
                prm.set(0.0)
        except Exception:
            pass

for f in FRAMES:
    path = os.path.join(DIRP, "arc_%s_f%03d.png" % (TAG, f))
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass
    rop.parm("picture").set(path)
    hou.setFrame(f)
    try:
        rop.render(verbose=False, output_progress=False)
    except Exception as exc:
        rep["frames"][f] = {"error": str(exc)[:300]}
        continue
    if os.path.exists(path):
        with open(path, "rb") as fh:
            data = fh.read()
        rep["frames"][f] = {"path": path, "size": len(data),
                            "md5": hashlib.md5(data).hexdigest()[:16]}

print("ISO " + json.dumps(rep, ensure_ascii=False))
