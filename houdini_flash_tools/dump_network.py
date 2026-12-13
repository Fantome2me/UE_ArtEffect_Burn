"""Dump the arc networks out of the saved hip so the VEX can be recovered."""
import json
import os

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
OUT = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\dump_network.json"

hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)

res = {"objects": [n.name() for n in hou.node("/obj").children()], "nets": {}}
for oname in ("UE_ElectricArcs", "UE_ArcPOP"):
    obj = hou.node("/obj/" + oname)
    if obj is None:
        res["nets"][oname] = "<missing>"
        continue
    nodes = []
    for n in obj.children():
        d = {"name": n.name(), "type": n.type().name(), "flags": {
            "display": n.isDisplayFlagSet(), "render": n.isRenderFlagSet()}}
        t = n.type().name()
        if t == "attribwrangle":
            d["class"] = str(n.evalParm("class"))
            snip = n.parm("snippet")
            if snip is not None:
                d["snippet"] = snip.eval()
        elif t == "dopnet":
            d["children"] = [c.name() + ":" + c.type().name() for c in n.children()]
        nodes.append(d)
    res["nets"][oname] = nodes

text = json.dumps(res, ensure_ascii=False, indent=1)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as fh:
    fh.write(text)
print("DUMP_OK %d bytes -> %s" % (len(text), OUT))
print("nets:", {k: (len(v) if isinstance(v, list) else v) for k, v in res["nets"].items()})
