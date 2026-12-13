"""Zoom the viewport onto the arcs themselves."""
import hou

geo = hou.node("/obj/UE_Lightning")
d = geo.displayNode()
d.cook(force=True)
bb = d.geometry().boundingBox()
msgs = ["bbox " + str([round(v, 3) for v in list(bb.minvec()) + list(bb.maxvec())])]

for tab in hou.ui.curDesktop().paneTabs():
    if tab.type().name() != "SceneViewer":
        continue
    vp = tab.curViewport()
    done = False
    fn = getattr(vp, "frameBoundingBox", None)
    if fn is not None:
        try:
            fn(bb)
            msgs.append("frameBoundingBox ok")
            done = True
        except Exception as exc:
            msgs.append("frameBoundingBox failed %r" % (exc,))
    if not done:
        for name in ("frameSelection", "frameAll"):
            fn = getattr(vp, name, None)
            if fn is None:
                continue
            try:
                fn()
                msgs.append(name)
                break
            except Exception:
                pass
    st = vp.settings()
    for name, val in (("showMaterials", False), ("showGeometryColor", True)):
        fn = getattr(st, name, None)
        if fn is not None:
            try:
                fn(val)
            except Exception:
                pass

print("ZOOM: " + " | ".join(msgs))
