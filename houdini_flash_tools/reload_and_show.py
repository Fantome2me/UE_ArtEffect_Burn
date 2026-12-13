"""Reload the saved hip in the open editor and leave it scrubbable.

The editor had an older in-memory copy (all the hython rebuilds only touched the
file on disk), so dragging the timeline showed the previous network.
"""
import json

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
res = {"steps": []}


def step(label, fn):
    try:
        res["steps"].append([label, fn()])
    except Exception as exc:
        res["steps"].append([label, "ERR " + str(exc)[:160]])


step("load hip", lambda: hou.hipFile.load(HIP, suppress_save_prompt=True,
                                         ignore_load_warnings=True) and "loaded")

obj = hou.node("/obj")


def flags():
    want = {"UE_Lightning": True, "UE_ArcPOP": False, "UE_ElectricArcs": False,
            "UE_AR_Rifle": True}
    out = {}
    for name, on in want.items():
        n = obj.node(name)
        if n is None:
            continue
        n.setDisplayFlag(on)
        try:
            n.setGenericFlag(hou.nodeFlag.Render, on)
        except Exception:
            pass
        out[name] = on
    return out


step("display flags", flags)


def context():
    obj.setCurrent(True, clear_all_selected=True)
    return "ok"


step("context", context)
step("range", lambda: (hou.playbar.setFrameRange(1, 160),
                       hou.playbar.setPlaybackRange(1, 160),
                       list(hou.playbar.frameRange()))[-1])


def camera():
    cam = obj.node("cam_arcs")
    cam.parmTuple("t").set((0.52, 0.120, 0.255))
    cam.parmTuple("r").set((0.0, 90.0, -6.0))
    if cam.parm("focal") is not None:
        cam.parm("focal").set(38.0)
    sv = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
    if sv is not None:
        vp = sv.curViewport()
        vp.setCamera(cam)
        vp.useCameraView(True)
    return "cam_arcs"


step("camera", camera)


def frame60():
    hou.setFrame(60)
    return hou.frame()


step("frame", frame60)


def counts():
    g = obj.node("UE_Lightning").displayNode().geometry()
    return {"tube_pts": g.intrinsicValue("pointcount")}


step("geometry at f60", counts)

res["unsaved"] = hou.hipFile.hasUnsavedChanges()
print("RELOADED " + json.dumps(res, ensure_ascii=False))
