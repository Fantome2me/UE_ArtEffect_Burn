"""Prove an extracted reference .hip really loads: version, node counts, and the
top-level networks."""
import json
import os
import traceback

import hou

path = os.environ["DSH_HIP"]
rep = {"path": path, "size": os.path.getsize(path),
       "magic": open(path, "rb").read(24).hex()}
try:
    hou.hipFile.load(path, suppress_save_prompt=True, ignore_load_warnings=True)
    rep["loaded"] = True
    rep["hip_version"] = hou.hipFile.version() if hasattr(hou.hipFile, "version") else None
    rep["app"] = hou.applicationVersionString()
    for net in ("/obj", "/mat", "/out", "/img", "/stage", "/tasks", "/ch"):
        n = hou.node(net)
        if n is not None:
            kids = [c.name() for c in n.children()]
            rep[net] = {"count": len(kids), "nodes": kids[:40]}
    total = 0
    types = {}
    for tname in ("obj", "sop", "cop2", "vop", "lop", "dop", "mat"):
        pass
    # count every node of every type in the file
    def walk(node, depth=0):
        global total
        c = 0
        for ch in node.children():
            c += 1
            c += walk(ch, depth + 1)
        return c
    rep["total_nodes"] = walk(hou.node("/"))
    rep["frames"] = [hou.playbar.frameRange()[0], hou.playbar.frameRange()[1]]
    rep["fps"] = hou.fps()
except Exception:
    rep["loaded"] = False
    rep["error"] = traceback.format_exc()

print("HIPCHECK " + json.dumps(rep, ensure_ascii=False, indent=1, default=str))
