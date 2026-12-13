"""Reload the saved hip inside the running Houdini GUI and frame the effect.

Run from the GUI's Python Shell via:
    exec(open(r"E:\\UE_ArtEffect_Burn\\houdini_flash_tools\\gui_reload.py").read())
"""
import traceback

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
FRAME = 80
msgs = []

try:
    hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
    msgs.append("loaded %s" % hou.hipFile.path())
except Exception as exc:
    msgs.append("load FAILED: %r" % (exc,))

try:
    hou.setFrame(FRAME)
    hou.playbar.setFrameRange(1, 160)
    hou.playbar.setPlaybackRange(1, 160)
    msgs.append("frame %d" % FRAME)
except Exception as exc:
    msgs.append("frame error %r" % (exc,))

# frame the geometry in every scene viewer so the arcs are actually on screen
try:
    n = 0
    for tab in hou.ui.curDesktop().paneTabs():
        if tab.type().name() != "SceneViewer":
            continue
        vp = tab.curViewport()
        for call in ("frameAll", "homeViewport", "frameSelection"):
            fn = getattr(vp, call, None)
            if fn is None:
                continue
            try:
                fn()
                n += 1
                break
            except Exception:
                continue
    msgs.append("framed %d viewport(s)" % n)
except Exception:
    msgs.append("viewport error: " + traceback.format_exc().splitlines()[-1])

# make sure the arcs are actually drawn with their material in the viewport
try:
    n = 0
    for tab in hou.ui.curDesktop().paneTabs():
        if tab.type().name() != "SceneViewer":
            continue
        st = tab.curViewport().settings()
        for name, val in (("showMaterials", True), ("setBloom", True),
                          ("setAmbientOcclusion", True), ("setHdrRendering", True)):
            fn = getattr(st, name, None)
            if fn is None:
                continue
            try:
                fn(val)
                n += 1
            except Exception:
                pass
    msgs.append("%d viewport settings applied" % n)
except Exception:
    msgs.append("settings error")

try:
    node = hou.node("/obj/UE_Lightning")
    if node is not None:
        node.setCurrent(True, clear_all_selected=True)
        msgs.append("UE_Lightning selected")
except Exception:
    pass

print("RELOAD: " + " | ".join(msgs))
