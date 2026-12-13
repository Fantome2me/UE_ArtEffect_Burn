"""Is the trunk layer reaching Karma at all?

Renders f80 twice: once with the spark layer disconnected, once with the trunk
layer disconnected.  If the trunk-only frame is empty, the trunk never renders
and the shape work has been invisible the whole time.
"""
import json
import os

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
DIRP = r"C:\Users\BH20250611\Desktop\Houdini_flash_files"
rep = {}

hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
obj = hou.node("/obj")
geo = hou.node("/obj/UE_Lightning")
merge = geo.node("merge_arcs")
sparks = geo.node("gen_sparks")
gen = geo.node("gen_fractal")
out = geo.node("OUT_Lightning")

for n in obj.children():
    if n.type().name() == "geo" and n.name().startswith("UE_"):
        on = n.name() in ("UE_AR_Rifle", "UE_Lightning")
        for flag in (hou.nodeFlag.Display, hou.nodeFlag.Render):
            try:
                n.setGenericFlag(flag, on)
            except Exception:
                pass


def look_cam(name, pos, target, focal, near=0.01):
    cam = obj.node(name) or obj.createNode("cam", name)
    p = hou.Vector3(*pos)
    f = (hou.Vector3(*target) - p).normalized()
    zax = -f
    up = hou.Vector3(0, 1, 0)
    if abs(zax.dot(up)) > 0.99:
        up = hou.Vector3(1, 0, 0)
    xax = up.cross(zax).normalized()
    yax = zax.cross(xax).normalized()
    cam.setWorldTransform(hou.Matrix4(((xax[0], xax[1], xax[2], 0.0),
                                       (yax[0], yax[1], yax[2], 0.0),
                                       (zax[0], zax[1], zax[2], 0.0),
                                       (p[0], p[1], p[2], 1.0))))
    cam.parm("focal").set(focal)
    if cam.parm("near") is not None:
        cam.parm("near").set(near)
    if cam.parm("far") is not None:
        cam.parm("far").set(20.0)
    return cam


# studio + lights, same as render_look
old = obj.node("zz_studio")
if old is not None:
    old.destroy()
studio = obj.createNode("geo", "zz_studio")
box = studio.createNode("box", "room")
box.parmTuple("size").set((6.0, 6.0, 6.0))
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
            parm.set(0.012)
        elif k == "rough":
            parm.set(0.85)
        elif k == "emitint":
            parm.set(0.0)
    except Exception:
        pass
am = studio.createNode("attribwrangle", "mat")
am.parm("class").set("primitive")
am.parm("snippet").set('s@shop_materialpath = "/mat/ArcBackdrop";')
am.setInput(0, rev)
studio.layoutChildren()
env = obj.node("env_arcs") or obj.createNode("envlight", "env_arcs")
for pn in ("light_intensity", "intensity"):
    if env.parm(pn) is not None:
        env.parm(pn).set(3.5)
        break
if env.parmTuple("light_color") is not None:
    env.parmTuple("light_color").set((0.70, 0.76, 0.90))
key = obj.node("key_arcs") or obj.createNode("hlight", "key_arcs")
key.parmTuple("t").set((-0.95, 0.55, 0.50))
for pn, v in (("light_intensity", 5.0), ("light_colorr", 0.92),
              ("light_colorg", 0.95), ("light_colorb", 1.0),
              ("light_arearadius", 0.30)):
    if key.parm(pn) is not None:
        key.parm(pn).set(v)

outnet = hou.node("/out")
for n in list(outnet.children()):
    if n.name().startswith("iso_"):
        n.destroy()
rop = outnet.createNode("karma", "iso_rop")
cam = look_cam("cam_look", (0.62, 0.09, 0.26), (0.00, 0.075, 0.235), 50.0)
rop.parm("camera").set(cam.path())
rop.parm("resolutionx").set(1280)
rop.parm("resolutiony").set(720)
rop.parm("trange").set("off")
for pn, v in (("samplesperpixel", 20), ("pathtracedsamples", 20)):
    if rop.parm(pn) is not None:
        try:
            rop.parm(pn).set(v)
        except Exception:
            pass
if rop.parm("denoiser") is not None:
    for tok in ("optix", "oidn"):
        try:
            rop.parm("denoiser").set(tok)
            break
        except Exception:
            continue

hou.setFrame(80)
gen.cook(force=True)
g = gen.geometry()
bb = g.boundingBox()
rep["trunk_at_80"] = {
    "points": len(g.points()), "prims": len(g.prims()),
    "bbox": [round(v, 4) for v in list(bb.minvec()) + list(bb.maxvec())] if bb.isValid() else None,
}
out.cook(force=True)
og = out.geometry()
rep["out_at_80"] = {"points": len(og.points()), "prims": len(og.prims())}

for tag, in0, in1 in (("trunk_only", gen, None), ("spark_only", None, sparks)):
    merge.setInput(0, in0)
    merge.setInput(1, in1)
    path = os.path.join(DIRP, "iso_%s_f080.png" % tag)
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass
    rop.parm("picture").set(path)
    try:
        rop.render(verbose=False, output_progress=False)
        rep[tag] = {"path": path, "size": os.path.getsize(path) if os.path.exists(path) else None}
    except Exception as exc:
        rep[tag] = {"error": str(exc)[:300]}

merge.setInput(0, gen)
merge.setInput(1, sparks)
print("ISO " + json.dumps(rep, ensure_ascii=False))
