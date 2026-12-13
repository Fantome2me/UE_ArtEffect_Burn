"""Second pass: deselect so the arcs shade with the emission material, and look
through cam_arcs."""
import json

import hou

res = {"steps": []}


def step(label, fn):
    try:
        res["steps"].append([label, fn()])
    except Exception as exc:
        res["steps"].append([label, "ERR " + str(exc)[:160]])


obj = hou.node("/obj")


def deselect():
    hou.clearAllSelected()
    for n in obj.children():
        try:
            n.setSelected(False)
        except Exception:
            pass
    return "ok"


step("deselect", deselect)


def ctx():
    obj.setCurrent(True, clear_all_selected=True)
    return "ok"


step("context", ctx)
step("frame", lambda: (hou.setFrame(80), hou.frame())[1])


def view():
    sv = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
    if sv is None:
        return "no scene viewer"
    vp = sv.curViewport()
    cam = obj.node("cam_arcs")
    out = {}
    try:
        vp.setCamera(cam)
        vp.useCameraView(True)
        out["cam"] = True
    except Exception as exc:
        out["cam"] = "ERR " + str(exc)[:120]
    try:
        st = vp.settings()
        st.setShadingMode(hou.glShadingType.Smooth)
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
        out["shading"] = "material"
    except Exception as exc:
        out["shading"] = "ERR " + str(exc)[:120]
    return out


step("viewport", view)
step("frame2", lambda: (hou.setFrame(80), hou.frame())[1])
res["unsaved"] = hou.hipFile.hasUnsavedChanges()
print("SETUP2 " + json.dumps(res, ensure_ascii=False))
