import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
geo = hou.node("/obj/UE_Lightning")
gen = geo.node("gen_fractal")
print("--- parms")
for p in gen.parms():
    if p.name() in ("root_width", "tip_width", "trunk_runs", "trunk_lift", "spine_bright",
                    "strikes", "hold", "trunk_chunk_duty", "trunk_segments", "standoff",
                    "branch_width_factor", "branch_len_min", "branch_len_max",
                    "trunk_azjump", "trunk_azpull", "trunk_zjit"):
        print("   %-22s %r" % (p.name(), p.eval()))

hou.setFrame(80)
gen.cook(force=True)
g = gen.geometry()
ws = []
for pr in g.prims():
    for pt in pr.points():
        ws.append((pt.floatAttribValue("width"), len(pr.points())))
ws.sort()
if ws:
    print("--- width at f80: min %.5f  med %.5f  max %.5f  (mm: %.2f %.2f %.2f)"
          % (ws[0][0], ws[len(ws)//2][0], ws[-1][0],
             ws[0][0]*1000, ws[len(ws)//2][0]*1000, ws[-1][0]*1000))
    print("--- prim sizes:", sorted(set(n for _, n in ws)))

tubes = geo.node("arc_tubes")
tubes.cook(force=True)
tg = tubes.geometry()
print("--- tubes: pts=%d prims=%d" % (len(tg.points()), len(tg.prims())))
# measure an actual tube cross section: for the first prim, bbox of a 6-point ring
bb = tg.boundingBox()
print("--- tubes bbox", [round(v, 4) for v in list(bb.minvec()) + list(bb.maxvec())])

# ring diameter of the first quad-strip: take prim 0's first 6 points
for pi in (0, 30, 60):
    if pi >= len(tg.prims()):
        continue
    pts = tg.prims()[pi].points()
    if len(pts) < 6:
        continue
    ring = [p.position() for p in pts[:6]]
    c = ring[0]
    for p in ring[1:]:
        c = c + p
    c = c / 6.0
    r = sum((p - c).length() for p in ring) / 6.0
    print("--- prim %d ring radius %.5f m (%.2f mm)" % (pi, r, r * 1000))
