"""Final view setup: effect only, framed, coloured by Cd so it reads against the gun."""
import hou

msgs = []

for path in ("/obj/zz_studio", "/obj/cam_arcs", "/obj/cam_muzzle", "/obj/cam_look",
             "/obj/env_arcs", "/obj/key_arcs", "/obj/UE_ElectricArcs", "/obj/UE_ArcPOP",
             "/obj/zz_emit_test", "/obj/zz_sdfbake", "/obj/cam_emit"):
    n = hou.node(path)
    if n is None:
        continue
    try:
        n.setGenericFlag(hou.nodeFlag.Display, False)
        n.setGenericFlag(hou.nodeFlag.Render, False)
        msgs.append("hid " + path.split("/")[-1])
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

node = hou.node("/obj/UE_Lightning")
try:
    node.setCurrent(True, clear_all_selected=True)
    node.setSelected(True, clear_all_selected=True)
except Exception:
    pass

for tab in hou.ui.curDesktop().paneTabs():
    if tab.type().name() != "SceneViewer":
        continue
    vp = tab.curViewport()
    # colour the arcs by their Cd: the rifle has no Cd, so it stays neutral and the
    # bright bolt gets the contrast it needs on a white gun
    st = vp.settings()
    for name, val in (("showMaterials", False), ("showGeometryColor", True),
                      ("setRemoveBackfaces", False), ("setBloom", True),
                      ("setAmbientOcclusion", True)):
        fn = getattr(st, name, None)
        if fn is None:
            msgs.append("no " + name)
            continue
        try:
            fn(val)
        except Exception:
            msgs.append("fail " + name)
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

try:
    hou.node("/obj/UE_Lightning").setSelected(False)
    hou.node("/obj").setCurrent(True, clear_all_selected=True)
except Exception:
    pass

print("FINALVIEW: " + " | ".join(msgs))
