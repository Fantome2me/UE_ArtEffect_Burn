"""Look-dev render: the gun IS lit (so attachment can be judged), the arcs are
emissive, and the camera framing is chosen per shot.

DSH_TAG    filename tag
DSH_FRAMES comma separated frames
DSH_VIEW   full | mid | close | q34   (default mid)
"""
import hashlib
import json
import os

import hou

HIP = os.environ.get("DSH_HIP", r"C:\Users\BH20250611\Desktop\Houdini_flash.hip")
DIRP = r"C:\Users\BH20250611\Desktop\Houdini_flash_files"
TAG = os.environ.get("DSH_TAG", "look")
FRAMES = [int(x) for x in os.environ.get("DSH_FRAMES", "50").split(",")]
VIEW = os.environ.get("DSH_VIEW", "mid")
SHOW = [s for s in os.environ.get("DSH_SHOW", "UE_AR_Rifle,UE_Lightning").split(",") if s]

# (camera position, look-at target, focal)
VIEWS = {
    "full":  ((0.62, 0.09, 0.26), (0.00, 0.075, 0.235), 50.0),
    "mid":   ((0.30, 0.09, 0.26), (0.00, 0.080, 0.240), 50.0),
    "close": ((0.16, 0.10, 0.27), (0.03, 0.085, 0.250), 50.0),
    "q34":   ((0.38, 0.28, 0.30), (0.00, 0.070, 0.240), 50.0),
    "fps":   ((0.075, 0.165, -0.330), (0.002, 0.072, 0.250), 30.0),
    "top":   ((0.002, 0.420, 0.245), (0.002, 0.065, 0.245), 55.0),
    "topq":  ((0.060, 0.400, 0.245), (0.002, 0.065, 0.245), 55.0),
    "topwide": ((0.002, 1.100, 0.245), (0.002, 0.065, 0.245), 40.0),
    # aim-down-sights: eye on the sight line, 6.4 cm above the barrel axis, looking
    # straight down it.  focal 25.7 mm == UE's AimFOV 70 degrees on a 36 mm back.
    "ads":   ((0.0024, 0.1290, -0.120), (0.0024, 0.1290, 0.389), 25.7),
    # the real hip-fire eye, measured in game (ULightningArcComponent logs it):
    # UE mesh space X=+9.50 Y=-26.21 Z=+19.55 cm -> Houdini (-X, Z, Y) = (-0.0950,
    # 0.1955, -0.2621).  Looking horizontally forward, focal 18 mm == UE's 90 deg.
    "hip":   ((-0.0950, 0.1955, -0.2621), (-0.0950, 0.1955, 0.7381), 18.0),
}

hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
obj = hou.node("/obj")
rep = {"frames": {}, "view": VIEW}
pos, target, focal = VIEWS.get(VIEW, VIEWS["mid"])

for n in obj.children():
    if n.type().name() == "geo" and n.name().startswith("UE_"):
        on = n.name() in SHOW
        # DSH_SHOW only used to touch the DISPLAY flag, so the two abandoned arc
        # objects (UE_ElectricArcs, UE_ArcPOP) kept RENDERING their frozen geometry
        # in every frame.  Turn the render flag off as well, or nothing that is
        # changed in UE_Lightning shows up in a render at all.
        for flag, state in ((hou.nodeFlag.Display, on), (hou.nodeFlag.Render, on)):
            try:
                n.setGenericFlag(flag, state)
            except Exception:
                pass


def look_cam(name, pos, target, focal, near=0.01):
    cam = obj.node(name) or obj.createNode("cam", name)
    p = hou.Vector3(*pos)
    f = (hou.Vector3(*target) - p)
    f = f.normalized()
    zax = -f
    up = hou.Vector3(0, 1, 0)
    if abs(zax.dot(up)) > 0.99:
        up = hou.Vector3(1, 0, 0)
    xax = up.cross(zax).normalized()
    yax = zax.cross(xax).normalized()
    # Houdini matrices are row-vector convention: each ROW is a basis axis and the
    # translation lives in the last row.  (Writing the basis as columns aims the
    # camera at nothing and renders an empty box.)
    m = hou.Matrix4(((xax[0], xax[1], xax[2], 0.0),
                     (yax[0], yax[1], yax[2], 0.0),
                     (zax[0], zax[1], zax[2], 0.0),
                     (p[0], p[1], p[2], 1.0)))
    cam.setWorldTransform(m)
    wm = cam.worldTransform().asTupleOfTuples()
    back = hou.Vector3(wm[2][0], wm[2][1], wm[2][2])
    rep.setdefault("cam_aim_dot", round(back.normalized().dot(-f), 4))
    cam.parm("focal").set(focal)
    if cam.parm("near") is not None:
        cam.parm("near").set(near)
    if cam.parm("far") is not None:
        cam.parm("far").set(20.0)
    return cam


# dark enclosing box: Karma's fallback background is white, which swallows the arcs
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

# light the gun: a broad uniform dome plus one soft key, so the barrel reads
# without hard shadows cutting black bands across it
env = obj.node("env_arcs") or obj.createNode("envlight", "env_arcs")
for pn in ("light_intensity", "intensity"):
    if env.parm(pn) is not None:
        env.parm(pn).set(3.5)
        break
if env.parmTuple("light_color") is not None:
    env.parmTuple("light_color").set((0.70, 0.76, 0.90))

# A key light in FRONT of the gun makes the emissive arcs cast hard black shadows
# across the receiver, which reads as graffiti.  Put it behind instead: the gun
# still shades, and every arc shadow lands on the far side where the camera cannot
# see it.
key = obj.node("key_arcs")
if key is None:
    key = obj.createNode("hlight", "key_arcs")
key.parmTuple("t").set((-0.95, 0.55, 0.50))
for pn, v in (("light_intensity", 5.0), ("light_colorr", 0.92),
              ("light_colorg", 0.95), ("light_colorb", 1.0),
              ("light_arearadius", 0.30)):
    if key.parm(pn) is not None:
        key.parm(pn).set(v)

outnet = hou.node("/out")
for n in list(outnet.children()):
    if n.name().startswith("karma_"):
        n.destroy()
rop = outnet.createNode("karma", "karma_look")
pos, target, focal = VIEWS.get(VIEW, VIEWS["mid"])
cam = look_cam("cam_look", pos, target, focal)
rop.parm("camera").set(cam.path())
rop.parm("resolutionx").set(1280)
rop.parm("resolutiony").set(720)
rop.parm("trange").set("off")
for pn, v in (("samplesperpixel", 40), ("pathtracedsamples", 40),
              ("varianceaa_maxsamples", 64)):
    if rop.parm(pn) is not None:
        try:
            rop.parm(pn).set(v)
        except Exception:
            pass
# Without a denoiser the emissive arcs come out as a field of speckle that reads
# as smoke.  It is a plain String parm, so the token has to be set by name.
if rop.parm("denoiser") is not None:
    for tok in ("optix", "oidn"):
        try:
            rop.parm("denoiser").set(tok)
            rep["denoiser"] = tok
            break
        except Exception:
            continue

for f in FRAMES:
    path = os.path.join(DIRP, "look_%s_%s_f%03d.png" % (VIEW, TAG, f))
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

print("LOOK " + json.dumps(rep, ensure_ascii=False))
