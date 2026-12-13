"""Third pass: material shading with the correct API, a wider camera, and close
the Python Shell pane so it stops covering the effect."""
import json

import hou

res = {"steps": []}


def step(label, fn):
    try:
        res["steps"].append([label, fn()])
    except Exception as exc:
        res["steps"].append([label, "ERR " + str(exc)[:160]])


obj = hou.node("/obj")


def shading():
    sv = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
    if sv is None:
        return "no scene viewer"
    vp = sv.curViewport()
    st = vp.settings()
    st.showMaterials(True)
    st.showEmission(True)
    st.setHdrRendering(True)
    st.setBloom(True)
    try:
        st.setBloomIntensity(1.6)
    except Exception:
        pass
    vp.setSettings(st)
    return {"materials": st.showingMaterials(), "emission": st.showingEmission()}


step("material shading", shading)


def camera():
    cam = obj.node("cam_arcs")
    cam.parmTuple("t").set((0.52, 0.120, 0.260))
    cam.parmTuple("r").set((0.0, 90.0, -6.0))
    if cam.parm("focal") is not None:
        cam.parm("focal").set(35.0)
    sv = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
    vp = sv.curViewport()
    vp.setCamera(cam)
    vp.useCameraView(True)
    return "cam_arcs"


step("camera", camera)
step("frame", lambda: (hou.setFrame(80), hou.frame())[1])


def close_shell():
    p = hou.ui.paneTabOfType(hou.paneTabType.PythonShell)
    if p is None:
        return "not open"
    p.close()
    return "closed"


step("close python shell", close_shell)
res["unsaved"] = hou.hipFile.hasUnsavedChanges()
print("SETUP3 " + json.dumps(res, ensure_ascii=False))
