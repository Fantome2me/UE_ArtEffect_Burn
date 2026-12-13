"""Pull the camera back and jump to another frame, to prove scrubbing updates."""
import json

import hou

res = {}
obj = hou.node("/obj")
cam = obj.node("cam_arcs")
cam.parmTuple("t").set((0.66, 0.125, 0.265))
cam.parmTuple("r").set((0.0, 90.0, -7.0))
if cam.parm("focal") is not None:
    cam.parm("focal").set(32.0)

sv = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
if sv is not None:
    vp = sv.curViewport()
    vp.setCamera(cam)
    vp.useCameraView(True)

for f in (25, 95, 150):
    hou.setFrame(f)
    g = obj.node("UE_Lightning").displayNode().geometry()
    res[str(f)] = g.intrinsicValue("pointcount")

hou.setFrame(25)
print("SCRUB " + json.dumps(res))
