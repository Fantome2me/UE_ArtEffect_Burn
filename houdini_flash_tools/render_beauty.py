"""Karma preview for the gun lightning: dark studio box + key/fill + camera."""
import hashlib
import json
import os

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
DIRP = r"C:\Users\BH20250611\Desktop\Houdini_flash_files"
TAG = os.environ.get("DSH_TAG", "layers")
FRAMES = [int(x) for x in os.environ.get("DSH_FRAMES", "40,80,120").split(",")]
CAM = os.environ.get("DSH_CAM", "side")
SHOW = [s for s in os.environ.get("DSH_SHOW", "UE_AR_Rifle,UE_ArcPOP,UE_Lightning").split(",") if s]

hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
obj = hou.node("/obj")
report = {"frames": {}, "objects": {}}

for n in obj.children():
    if n.type().name() == "geo" and n.name().startswith("UE_"):
        on = n.name() in SHOW
        try:
            n.setDisplayFlag(on)
            n.setGenericFlag(hou.nodeFlag.Render, on)
        except Exception:
            pass
        report["objects"][n.name()] = on

# dark enclosing box: Karma's fallback background here is white, which swallows
# emissive blue arcs
old = obj.node("zz_studio")
if old is not None:
    old.destroy()
studio = obj.createNode("geo", "zz_studio")
box = studio.createNode("box", "room")
try:
    box.parmTuple("size").set((8.0, 8.0, 8.0))
except Exception:
    pass
box.parmTuple("t").set((0.0, 0.0, 0.2))
rev = studio.createNode("reverse", "flip")
rev.setInput(0, box)
mat = hou.node("/mat/ArcBackdrop")
if mat is None:
    mat = hou.node("/mat").createNode("principledshader::2.0", "ArcBackdrop")
for parm in mat.parms():
    k = parm.name().lower()
    try:
        if k in ("basecolorr", "basecolorg", "basecolorb"):
            parm.set(0.010)
        elif k == "rough":
            parm.set(0.9)
        elif k == "emitint":
            parm.set(0.0)
    except Exception:
        pass
am = studio.createNode("attribwrangle", "mat")
am.parm("class").set("primitive")
am.parm("snippet").set('s@shop_materialpath = "/mat/ArcBackdrop";')
am.setInput(0, rev)
studio.layoutChildren()

# soft environment light instead of hard point lights: point lights made the arcs
# cast black shadow bands across the receiver
for nm in ("key_arcs", "fill_arcs"):
    n = obj.node(nm)
    if n is not None:
        n.destroy()
env = obj.node("env_arcs")
if env is None:
    env = obj.createNode("envlight", "env_arcs")
try:
    if env.parmTuple("light_color") is not None:
        env.parmTuple("light_color").set((0.62, 0.68, 0.82))
    for pn in ("light_intensity", "intensity"):
        if env.parm(pn) is not None:
            env.parm(pn).set(1.6)
            break
except Exception:
    pass
cam = obj.node("cam_arcs")
if CAM == "side":
    cam.parmTuple("t").set((0.58, 0.115, 0.235))
    cam.parmTuple("r").set((0.0, 90.0, -6.0))
    foc = 50.0
else:
    cam.parmTuple("t").set((0.34, 0.26, 0.30))
    cam.parmTuple("r").set((-16.0, 46.0, 0.0))
    foc = 50.0
if cam.parm("focal") is not None:
    cam.parm("focal").set(foc)
if cam.parm("near") is not None:
    cam.parm("near").set(0.02)

outnet = hou.node("/out")
for n in list(outnet.children()):
    if n.name().startswith("karma_"):
        n.destroy()
rop = outnet.createNode("karma", "karma_layers")
rop.parm("camera").set(cam.path())
rop.parm("resolutionx").set(1280)
rop.parm("resolutiony").set(720)
if rop.parm("engine") is not None:
    try:
        rop.parm("engine").set("cpu")
    except Exception:
        pass
if rop.parm("trange") is not None:
    rop.parm("trange").set("off")

for f in FRAMES:
    path = os.path.join(DIRP, "arc_%s_%s_f%03d.png" % (CAM, TAG, f))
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
        report["frames"][f] = {"error": str(exc)[:300]}
        continue
    if os.path.exists(path):
        with open(path, "rb") as fh:
            data = fh.read()
        report["frames"][f] = {"path": path, "size": len(data),
                               "md5": hashlib.md5(data).hexdigest()[:16]}

print("POP_BEAUTY " + json.dumps(report, ensure_ascii=False))
