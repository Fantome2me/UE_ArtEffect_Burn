"""Turn off light shadows (the arcs were painting black bands on the receiver)."""
import json

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)

rep = {"lights": {}, "mat": {}}
for n in hou.node("/obj").children():
    if "light" not in n.type().name().lower() and "light" not in n.name().lower():
        continue
    hits = {}
    for prm in n.parms():
        low = prm.name().lower()
        if "shadow" in low:
            try:
                prm.set(0)
                hits[prm.name()] = "set 0"
            except Exception as exc:
                hits[prm.name()] = "ERR " + str(exc)[:60]
    rep["lights"][n.name()] = hits

mat = hou.node("/mat/ElectricArc")
if mat is not None:
    for prm in mat.parms():
        k = prm.name().lower()
        try:
            if k == "emitcolorr":
                prm.set(1.30)
            elif k == "emitcolorg":
                prm.set(2.80)
            elif k == "emitcolorb":
                prm.set(5.60)
        except Exception:
            pass
    rep["mat"]["emission"] = [1.30, 2.80, 5.60]

hou.hipFile.save(file_name=HIP, save_to_recent_files=True)
rep["saved"] = hou.hipFile.path()
print("SHADOWS " + json.dumps(rep, ensure_ascii=False, indent=1, default=str))
