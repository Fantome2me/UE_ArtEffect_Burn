import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
geo = hou.node("/obj/UE_Lightning")
hou.setFrame(80)
tubes = geo.node("arc_tubes")
tubes.cook(force=True)
tg = tubes.geometry()
rows = []
for pr in tg.prims():
    pts = pr.points()
    if len(pts) < 4:
        continue
    P = [p.position() for p in pts]
    xs = [p[0] for p in P]
    ys = [p[1] for p in P]
    zs = [p[2] for p in P]
    # a quad of a 6-sided tube: the ring face is ~2r across, the long side is the
    # step between rings.  Take the shorter of the two edge lengths as the diameter.
    e = []
    for i in range(4):
        e.append((P[i] - P[(i + 1) % 4]).length())
    e.sort()
    rows.append((e[0] if e[0] > 0 else e[1], e[1], max(xs) - min(xs)))
rows.sort()
n = len(rows)
print("quads=%d" % n)
for q in (0, n // 10, n // 4, n // 2, 3 * n // 4, 9 * n // 10, n - 1):
    print("  p%-3d ring=%.5f m (%.2f mm)  side=%.5f" % (int(q * 100 / n),
          rows[q][0], rows[q][0] * 1000, rows[q][1]))
# and the raw widths that fed it
merge = geo.node("merge_arcs")
merge.cook(force=True)
mg = merge.geometry()
ws = sorted(p.floatAttribValue("width") for p in mg.points())
print("merge widths mm: min %.2f  med %.2f  p75 %.2f  max %.2f" % (
    ws[0] * 1000, ws[len(ws) // 2] * 1000, ws[3 * len(ws) // 4] * 1000, ws[-1] * 1000))
# how many prims carry a "Cd" above 1 (bright core)?
bright = sum(1 for p in mg.points() if p.attribValue("Cd")[2] > 0.8)
print("points with Cd.b > 0.8: %d / %d" % (bright, len(mg.points())))
