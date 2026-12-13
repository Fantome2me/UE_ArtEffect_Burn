import hou, math, sys
hou.hipFile.load(r"C:/Users/BH20250611/Desktop/Houdini_flash.hip", suppress_save_prompt=True, ignore_load_warnings=True)
tot = []
for fr in (40, 80, 120, 160):
    hou.setFrame(fr)
    g = hou.node("/obj/UE_Lightning/OUT_Lightning").geometry()
    acc = 0.0
    for pr in g.prims():
        ps = [p.position() for p in pr.points()]
        if len(ps) < 2: continue
        # tube prims are quads: take the longest edge pair as the segment length
        L = max(math.dist(ps[0], ps[1]), math.dist(ps[2], ps[3])) if len(ps) == 4 else math.dist(ps[0], ps[-1])
        acc += L
    tot.append(acc)
    print("frame %3d  total arc length %.3f m  prims %d" % (fr, acc, len(g.prims())))
print("mean %.3f m" % (sum(tot)/len(tot)))
