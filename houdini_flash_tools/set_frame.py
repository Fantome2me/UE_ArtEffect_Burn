"""Jump the open editor to another frame so a screenshot proves scrubbing works."""
import json
import os

import hou

obj = hou.node("/obj")
sop = obj.node("UE_Lightning").displayNode()
target = int(os.environ.get("DSH_FRAME", "25"))
hou.setFrame(target)
print("FRAME " + json.dumps({"frame": hou.frame(),
                             "pts": sop.geometry().intrinsicValue("pointcount")}))
