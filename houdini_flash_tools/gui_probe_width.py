"""Does the width attribute reach the displayed tube?

Sets the trunk root width to 8 mm, cooks the display node and reports the real
quad sizes, so the answer comes from the node the viewport draws -- not from an
intermediate SOP in a separate process.
"""
import hou

geo = hou.node("/obj/UE_Lightning")
gen = geo.node("gen_fractal")
old = gen.parm("root_width").eval()
gen.parm("root_width").set(0.008)
hou.setFrame(80)

disp = geo.displayNode()
disp.cook(force=True)
g = disp.geometry()
spans = []
for pr in g.prims():
    P = [p.position() for p in pr.points()]
    n = len(P)
    if n < 3:
        continue
    spans.append(max((P[i] - P[j]).length() for i in range(n) for j in range(i + 1, n)))
spans.sort()
big = [s for s in spans if s > 0.006]
print("PROBE display=%s pts=%d prims=%d root_width %.4f -> %.4f | quad span max %.4f m | >6mm: %d"
      % (disp.name(), len(g.points()), len(g.prims()), old, 0.008,
         spans[-1] if spans else 0.0, len(big)))

# and the width attribute on the source chains, for comparison
gen.cook(force=True)
ws = sorted(p.floatAttribValue("width") for p in gen.geometry().points())
print("PROBE source widths mm: max %.2f  median %.2f" % (ws[-1] * 1000, ws[len(ws) // 2] * 1000))
