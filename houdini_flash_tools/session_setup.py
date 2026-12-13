"""Put the freshly opened session into a state where the effect is visible."""
import json

import hou

res = {"steps": []}


def step(label, fn):
    try:
        fn()
        res["steps"].append([label, "ok"])
    except Exception as exc:
        res["steps"].append([label, str(exc)[:160]])


obj = hou.node("/obj")

# the particle detail sheath and the layered bolts on, the old procedural net off
def flags():
    for name, on in (("UE_ArcPOP", True), ("UE_Lightning", True), ("UE_ElectricArcs", False)):
        n = obj.node(name)
        if n is None:
            continue
        n.setDisplayFlag(on)
        try:
            n.setGenericFlag(hou.nodeFlag.Render, on)
        except Exception:
            pass


step("display flags", flags)


def context():
    obj.setCurrent(True, clear_all_selected=True)
    n = obj.node("UE_Lightning")
    if n is not None:
        n.setCurrent(True, clear_all_selected=True)


step("network context", context)


def frame():
    hou.playbar.setFrameRange(1, 160)
    hou.playbar.setPlaybackRange(1, 160)
    hou.setFrame(80)


step("frame 80", frame)


def view():
    sv = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
    if sv is None:
        return
    vp = sv.curViewport()
    st = vp.settings()
    try:
        st.setShadingMode(hou.glShadingType.Smooth)
    except Exception:
        pass
    for fn, val in (("showMaterials", True), ("showEmission", True),
                    ("showDiffuse", True), ("showSpecular", True),
                    ("setHdrRendering", True), ("setBloom", True)):
        f = getattr(st, fn, None)
        if f is not None:
            try:
                f(val)
            except TypeError:
                pass
    vp.setSettings(st)
    cam = obj.node("cam_arcs")
    if cam is not None:
        cam.parmTuple("t").set((0.58, 0.115, 0.235))
        cam.parmTuple("r").set((0.0, 90.0, -6.0))
        if cam.parm("focal") is not None:
            cam.parm("focal").set(50.0)
        vp.setCamera(cam)
        vp.useCameraView(True)


step("viewport", view)

res["frame"] = hou.frame()
res["unsaved"] = hou.hipFile.hasUnsavedChanges()
print("SETUP " + json.dumps(res, ensure_ascii=False))
