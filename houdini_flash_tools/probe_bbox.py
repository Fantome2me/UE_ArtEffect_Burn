import json

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)


def bbox(path):
    n = hou.node(path)
    if not hasattr(n, "geometry"):
        n = n.displayNode() or n
    g = n.geometry()
    b = g.boundingBox()
    return [round(v, 4) for v in (b.minvec()[0], b.minvec()[1], b.minvec()[2],
                                  b.maxvec()[0], b.maxvec()[1], b.maxvec()[2])]


out = {}
for name in ("UE_AR_Rifle", "UE_Lightning"):
    try:
        out[name] = bbox("/obj/%s" % name)
    except Exception as exc:
        out[name] = str(exc)

# where does the rifle actually end along z, per x/y slice?
g = hou.node("/obj/UE_AR_Rifle").displayNode().geometry()
zs = [p.position()[2] for p in g.points()]
zs.sort()
out["rifle_z_min"] = round(zs[0], 4)
out["rifle_z_max"] = round(zs[-1], 4)
# radius of the rifle surface at a few z, to find the muzzle
import math
AX, AY = 0.0024, 0.0650
for probe in (0.20, 0.25, 0.30, 0.35, 0.389, 0.45):
    rs = [math.hypot(p.position()[0] - AX, p.position()[1] - AY)
          for p in g.points() if abs(p.position()[2] - probe) < 0.01]
    out["r@%.3f" % probe] = (len(rs), round(max(rs), 4) if rs else None)

print("PROBE " + json.dumps(out))
