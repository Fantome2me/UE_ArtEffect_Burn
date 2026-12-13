"""Bake the rifle mesh and the gun SDF to disk.

Why: the effect network used object_merge on /obj/UE_AR_Rifle and vdbfrompolygons
on top of it. Both depend on that object's DISPLAY flag, so hiding the rifle to
render the arcs alone silently emptied the SDF - every arc got flung 8 cm outward
and left the frame. Baking to disk removes the coupling: the effect reads two
files and the rifle can be hidden or deleted.
"""
import json
import os

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
ASSETS = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\assets"
RIFLE_SOP = "/obj/UE_AR_Rifle/OUT_AR_RIFLE"
RIFLE_SOP = "/obj/UE_AR_Rifle/OUT_AR_Rifle"

os.makedirs(ASSETS, exist_ok=True)
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)

rep = {}
rifle = hou.node("/obj/UE_AR_Rifle")
rifle.setDisplayFlag(True)
rep["rifle_sop"] = RIFLE_SOP
rep["has_rifle_sop"] = hou.node(RIFLE_SOP) is not None

# the SDF currently lives inside the effect object
sdf_sop = "/obj/UE_Lightning/gun_sdf"
rep["has_sdf_sop"] = hou.node(sdf_sop) is not None

out = hou.node("/out")
for n in list(out.children()):
    if n.name().startswith("bake_"):
        n.destroy()

jobs = [("bake_rifle", RIFLE_SOP, os.path.join(ASSETS, "rifle.bgeo.sc")),
        ("bake_sdf", sdf_sop, os.path.join(ASSETS, "gun_sdf.vdb"))]

for name, sop, dest in jobs:
    row = {"sop": sop, "dest": dest}
    try:
        if os.path.exists(dest):
            os.remove(dest)
    except Exception:
        pass
    try:
        rop = out.createNode("geometry", name)
        rop.parm("soppath").set(sop)
        rop.parm("sopoutput").set(dest)
        if rop.parm("trange") is not None:
            rop.parm("trange").set("off")
        rop.render(verbose=False, output_progress=False)
        row["exists"] = os.path.exists(dest)
        row["size"] = os.path.getsize(dest) if os.path.exists(dest) else 0
        rop.destroy()
    except Exception as exc:
        row["error"] = str(exc)[:300]
    rep[name] = row

# leave the scene as it was: the bake ROPs are removed above
hou.hipFile.save(file_name=HIP, save_to_recent_files=True)
rep["saved"] = hou.hipFile.path()
print("BAKE " + json.dumps(rep, ensure_ascii=False, indent=1, default=str))
