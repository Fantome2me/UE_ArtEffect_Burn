"""Is the viewport actually refreshing?

If Auto Update is off (the checkbox at the bottom right of the playbar), parameter
changes made from Python cook the node but the viewport keeps showing the old
geometry -- which would explain a fat 16 mm tube being drawn as the old 4 mm one.
"""
import hou

lines = []
try:
    mode = hou.ui.updateMode()
    lines.append("updateMode before = %s" % mode)
except Exception as exc:
    lines.append("updateMode unavailable: %r" % (exc,))

try:
    hou.ui.setUpdateMode(hou.updateMode.AutoUpdate)
    lines.append("updateMode set AutoUpdate")
except Exception as exc:
    lines.append("setUpdateMode failed: %r" % (exc,))

for name in ("triggerRedraw", "redraw", "updateSceneViewers"):
    fn = getattr(hou.ui, name, None)
    if fn is None:
        continue
    try:
        fn()
        lines.append("called hou.ui.%s()" % name)
    except Exception as exc:
        lines.append("%s failed: %r" % (name, exc))

geo = hou.node("/obj/UE_Lightning")
gen = geo.node("gen_fractal")
lines.append("standoff=%.4f lift=%.4f root_width=%.4f" % (
    gen.parm("standoff").eval(), gen.parm("trunk_lift").eval(), gen.parm("root_width").eval()))

d = geo.displayNode()
d.cook(force=True)
g = d.geometry()
spans = []
for pr in g.prims():
    P = [p.position() for p in pr.points()]
    n = len(P)
    if n < 3:
        continue
    spans.append(max((P[i] - P[j]).length() for i in range(n) for j in range(i + 1, n)))
spans.sort()
lines.append("display %s pts=%d prims=%d span max %.4f m, >8mm: %d"
             % (d.name(), len(g.points()), len(g.prims()),
                spans[-1] if spans else 0.0, len([s for s in spans if s > 0.008])))

# what the viewport thinks it is looking at
try:
    for tab in hou.ui.curDesktop().paneTabs():
        if tab.type().name() == "SceneViewer":
            vp = tab.curViewport()
            st = vp.settings()
            lines.append("materials=%s bloom=%s" % (st.showMaterials(), st.setBloom() if hasattr(st, "setBloom") else "?"))
            break
except Exception as exc:
    lines.append("vp query failed: %r" % (exc,))

for ln in lines:
    print("UPD " + ln)
