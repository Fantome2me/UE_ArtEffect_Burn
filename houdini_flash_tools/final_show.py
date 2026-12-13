"""Bring the open editor onto the current saved version and leave it on frame 60."""
import json

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)

obj = hou.node("/obj")
for name, on in (("UE_Lightning", True), ("UE_ArcPOP", False),
                 ("UE_ElectricArcs", False), ("UE_AR_Rifle", True)):
    n = obj.node(name)
    if n is not None:
        n.setDisplayFlag(on)
        try:
            n.setGenericFlag(hou.nodeFlag.Render, on)
        except Exception:
            pass

hou.playbar.setFrameRange(1, 160)
hou.playbar.setPlaybackRange(1, 160)
obj.setCurrent(True, clear_all_selected=True)

cam = obj.node("cam_arcs")
cam.parmTuple("t").set((0.66, 0.125, 0.265))
cam.parmTuple("r").set((0.0, 90.0, -7.0))
if cam.parm("focal") is not None:
    cam.parm("focal").set(32.0)

sv = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
if sv is not None:
    vp = sv.curViewport()
    vp.setCamera(cam)

sop = obj.node("UE_Lightning").displayNode()
counts = {}
for f in (20, 60, 100, 145, 160):
    hou.setFrame(f)
    counts[str(f)] = sop.geometry().intrinsicValue("pointcount")

hou.setFrame(60)
print("SHOW " + json.dumps({"frame": hou.frame(), "counts": counts}, ensure_ascii=False))
