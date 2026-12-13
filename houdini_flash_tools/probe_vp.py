"""Runs inside the Houdini GUI: find the Scene Viewer via desktop.paneTabs()
(a scene viewer is a tab inside a split, so desktop.panes() misses it) and report
what display settings Python can drive."""
import json
import traceback

import hou

res = {"errors": []}
try:
    d = hou.ui.curDesktop()
    tabs = d.paneTabs()
    res["tabs"] = [[t.name(), str(t.type())] for t in tabs]
    view = None
    for t in tabs:
        if t.type() == hou.paneTabType.SceneViewer:
            view = t
            break
    if view is None:
        res["errors"].append("no SceneViewer tab")
    else:
        vp = view.curViewport()
        res["viewport_methods"] = [m for m in dir(vp) if not m.startswith("_")]
        s = vp.settings()
        res["settings_methods"] = [m for m in dir(s) if not m.startswith("_")]
        res["sceneviewer_methods"] = [m for m in dir(view) if not m.startswith("_")]
except Exception:
    res["errors"].append(traceback.format_exc())

with open(r"E:\UE_ArtEffect_Burn\houdini_flash_tools\vp_probe.json", "w", encoding="utf-8") as fh:
    fh.write(json.dumps(res, ensure_ascii=False, indent=1, default=str))
print("VP PROBE WRITTEN")
