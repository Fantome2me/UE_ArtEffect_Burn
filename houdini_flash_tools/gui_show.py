"""Reload the fixed hip into the GUI and make the arcs the thing you see."""
import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
msgs = []

try:
    hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
    msgs.append("loaded")
except Exception as exc:
    msgs.append("load FAILED %r" % (exc,))

for path in ("/obj/zz_studio", "/obj/UE_ElectricArcs", "/obj/UE_ArcPOP",
             "/obj/cam_muzzle", "/obj/env_arcs", "/obj/key_arcs",
             "/obj/zz_emit_test", "/obj/zz_sdfbake", "/obj/cam_emit", "/obj/cam_look"):
    n = hou.node(path)
    if n is None:
        continue
    try:
        n.setGenericFlag(hou.nodeFlag.Display, False)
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

try:
    hou.setFrame(80)
    hou.playbar.setFrameRange(1, 160)
except Exception:
    pass

node = hou.node("/obj/UE_Lightning")
try:
    node.setCurrent(True, clear_all_selected=True)
except Exception:
    pass

for tab in hou.ui.curDesktop().paneTabs():
    if tab.type().name() != "SceneViewer":
        continue
    vp = tab.curViewport()
    for call in ("frameSelection", "frameAll"):
        fn = getattr(vp, call, None)
        if fn is None:
            continue
        try:
            fn()
            msgs.append(call)
            break
        except Exception:
            continue
    st = vp.settings()
    for name, val in (("showMaterials", True), ("setBloom", True),
                      ("setAmbientOcclusion", True), ("setHdrRendering", True),
                      ("setRemoveBackfaces", False)):
        fn = getattr(st, name, None)
        if fn is None:
            continue
        try:
            fn(val)
        except Exception:
            pass

try:
    hou.node("/obj").setCurrent(True, clear_all_selected=True)
except Exception:
    pass

# report what the displayed mesh actually is
try:
    d = hou.node("/obj/UE_Lightning").displayNode()
    d.cook(force=True)
    g = d.geometry()
    spans = []
    for pr in g.prims():
        P = [p.position() for p in pr.points()]
        if len(P) < 3:
            continue
        spans.append(max((P[i] - P[j]).length() for i in range(len(P)) for j in range(i + 1, len(P))))
    spans.sort()
    msgs.append("display %s prims=%d quadspan max %.3f m" % (d.name(), len(g.prims()), spans[-1]))
except Exception as exc:
    msgs.append("probe failed %r" % (exc,))

print("SHOW: " + " | ".join(msgs))
