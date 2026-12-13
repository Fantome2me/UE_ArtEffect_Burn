"""Clean up the GUI view so the arcs are what you see.

  * hide the look-dev scaffolding that got saved into the hip (studio box, lights,
    cameras) and the two abandoned arc objects
  * look through cam_arcs if the viewport API allows it
  * frame the arcs, then clear the selection so they draw in their own material
    instead of the current-node highlight (that is why they looked yellow)
"""
import hou

msgs = []

for path in ("/obj/zz_studio", "/obj/UE_ElectricArcs", "/obj/UE_ArcPOP"):
    n = hou.node(path)
    if n is None:
        continue
    for flag in (hou.nodeFlag.Display, hou.nodeFlag.Render):
        try:
            n.setGenericFlag(flag, False)
        except Exception:
            pass
    msgs.append("hid " + path)

for path in ("/obj/cam_arcs", "/obj/cam_muzzle", "/obj/env_arcs", "/obj/key_arcs",
             "/obj/cam_look", "/obj/cam_emit", "/obj/zz_emit_test", "/obj/zz_sdfbake"):
    n = hou.node(path)
    if n is None:
        continue
    try:
        n.setGenericFlag(hou.nodeFlag.Display, False)
        msgs.append("hid " + path)
    except Exception:
        pass

for path in ("/obj/UE_AR_Rifle", "/obj/UE_Lightning"):
    n = hou.node(path)
    if n is not None:
        for flag in (hou.nodeFlag.Display, hou.nodeFlag.Render):
            try:
                n.setGenericFlag(flag, True)
            except Exception:
                pass

cam = hou.node("/obj/cam_arcs")
node = hou.node("/obj/UE_Lightning")
try:
    node.setCurrent(True, clear_all_selected=True)
except Exception:
    pass

for tab in hou.ui.curDesktop().paneTabs():
    if tab.type().name() != "SceneViewer":
        continue
    vp = tab.curViewport()
    if cam is not None:
        for name in ("setCamera", "setDefaultCamera"):
            fn = getattr(vp, name, None)
            if fn is None:
                continue
            try:
                fn(cam)
                msgs.append("camera -> cam_arcs via " + name)
                break
            except Exception:
                continue
    for call in ("frameSelection", "frameAll"):
        fn = getattr(vp, call, None)
        if fn is None:
            continue
        try:
            fn()
            msgs.append("framed via " + call)
            break
        except Exception:
            continue
    st = vp.settings()
    for name, val in (("showMaterials", True), ("setBloom", True),
                      ("setAmbientOcclusion", True), ("setHdrRendering", True)):
        fn = getattr(st, name, None)
        if fn is None:
            continue
        try:
            fn(val)
        except Exception:
            pass

try:
    hou.node("/obj").setCurrent(True, clear_all_selected=True)
    msgs.append("selection cleared")
except Exception:
    pass

try:
    hou.setFrame(80)
    msgs.append("frame 80")
except Exception:
    pass

print("VIEW: " + " | ".join(msgs))
