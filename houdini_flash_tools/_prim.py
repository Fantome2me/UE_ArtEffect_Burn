import hou, math
hou.hipFile.load(r"C:/Users/BH20250611/Desktop/Houdini_flash.hip", suppress_save_prompt=True, ignore_load_warnings=True)
hou.setFrame(80)
g = hou.node("/obj/UE_Lightning/OUT_Lightning").geometry()
rows = []
for pr in g.prims():
    ps = [p.position() for p in pr.points()]
    zs = [p[2] for p in ps]
    rows.append((len(ps), min(zs), max(zs)))
rows.sort(key=lambda t: t[1])
print("prims", len(rows))
print("zmin distribution:", [round(t[1],3) for t in rows[::max(1,len(rows)//24)]])
long = [t for t in rows if t[1] < -0.02]
print("prims reaching z<-0.02:", len(long), "of", len(rows))
for t in long[:10]:
    print("   npts %2d z %.3f .. %.3f" % t)
short = [t for t in rows if t[2] - t[1] < 0.02]
print("prims shorter than 20mm:", len(short))
