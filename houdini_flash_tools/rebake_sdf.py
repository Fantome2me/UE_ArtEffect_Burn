"""Rebake the gun SDF with a WIDE band.

Measured on the shipped volume:
    volumesample at the barrel axis (0.0024, 0.065, 0.250) = -0.0095
    volumesample at (0.300, 0.300, 0.250)                  = +0.0600

The barrel axis is 72 mm inside the handguard, so -0.0095 is wrong by 8x, and a
point 300 mm away cannot be 60 mm outside.  That is a narrow-band level set whose
values are clamped to roughly +/-0.06 m outside the band.

Consequence: `outside()` in the arc VEX tests `volumesample >= need`; for any point
more than 6 cm from the surface the test passes immediately, and for a point inside
the band the value is meaningless.  The arcs therefore sat INSIDE the handguard and
rendered as dark shapes with a thin bright rim -- which is what every "the arc is
invisible" render since then actually was.

This bakes a real signed distance field over the whole working volume.
"""
import json
import os

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
ASSETS = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\assets"
RIFLE = os.path.join(ASSETS, "rifle.bgeo.sc")
SDF = os.path.join(ASSETS, "gun_sdf.vdb")

rep = {}
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)

# a scratch object for the bake, removed at the end
old = hou.node("/obj/zz_sdfbake")
if old is not None:
    old.destroy()
geo = hou.node("/obj").createNode("geo", "zz_sdfbake")
src = geo.createNode("file", "rifle")
src.parm("file").set(RIFLE)
vdb = geo.createNode("vdbfrompolygons", "sdf")
vdb.setInput(0, src)

SET = {
    "voxelsize": 0.0012,
    "isovalue": 0.0,
    "exteriorband": 0.60,
    "interiorband": 0.60,
    "fillinterior": 1,
    "distprecision": "float",
}
applied = {}
for k, v in SET.items():
    p = vdb.parm(k)
    if p is None:
        rep.setdefault("missing", []).append(k)
        continue
    try:
        p.set(v)
        applied[k] = v
    except Exception as exc:
        rep.setdefault("bad", []).append("%s: %s" % (k, exc))
rep["applied"] = applied

vdb.setDisplayFlag(True)
vdb.setRenderFlag(True)
rep["vdb_pts"] = None
try:
    vdb.cook(force=True)
    g = vdb.geometry()
    rep["vdb_prims"] = len(g.prims())
    rep["vdb_bbox"] = [round(v, 4) for v in list(g.boundingBox().minvec()) + list(g.boundingBox().maxvec())]
except Exception as exc:
    rep["vdb_error"] = str(exc)[:300]

# sanity check the new field before writing it
chk = geo.createNode("attribwrangle", "chk")
chk.parm("class").set("detail")
chk.setInput(0, geo.createNode("line", "one"))
chk.setInput(1, vdb)
chk.parm("snippet").set(r"""
f@d_axis = volumesample(1, "surface", set(0.0024, 0.065, 0.250));
f@d_hand = volumesample(1, "surface", set(0.0800, 0.065, 0.250));
f@d_far  = volumesample(1, "surface", set(0.3000, 0.300, 0.250));
f@d_tip  = volumesample(1, "surface", set(0.0024, 0.065, 0.430));
""")
try:
    chk.cook(force=True)
    g = chk.geometry()
    rep["probe"] = {k: round(g.attribValue(k), 4)
                    for k in ("d_axis", "d_hand", "d_far", "d_tip")}
except Exception as exc:
    rep["probe_error"] = str(exc)[:300]

out = hou.node("/out")
for n in list(out.children()):
    if n.name().startswith("sdfbake_"):
        n.destroy()
rop = out.createNode("geometry", "sdfbake_rop")
rop.parm("soppath").set(vdb.path())
rop.parm("sopoutput").set(SDF)
if rop.parm("trange") is not None:
    rop.parm("trange").set("off")
try:
    if os.path.exists(SDF):
        os.remove(SDF)
except Exception:
    pass
rop.render(verbose=False, output_progress=False)
rep["written"] = os.path.exists(SDF)
rep["size"] = os.path.getsize(SDF) if os.path.exists(SDF) else 0
rop.destroy()
geo.destroy()
hou.hipFile.save(file_name=HIP, save_to_recent_files=True)
rep["saved"] = True
print("SDFBAKE " + json.dumps(rep, ensure_ascii=False, indent=1))
