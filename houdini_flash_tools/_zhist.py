import hou, math
hou.hipFile.load(r"C:/Users/BH20250611/Desktop/Houdini_flash.hip", suppress_save_prompt=True, ignore_load_warnings=True)
hou.setFrame(80)
g = hou.node("/obj/UE_Lightning/OUT_Lightning").geometry()
AX, AY = 0.0024, 0.065
z = [p.position()[2] for p in g.points()]
r = [math.hypot(p.position()[0]-AX, p.position()[1]-AY) for p in g.points()]
n = len(z)
print("points", n, "z range %.3f .. %.3f" % (min(z), max(z)))
bins = [(-0.20,-0.05),(-0.05,0.0),(0.0,0.05),(0.05,0.10),(0.10,0.15),(0.15,0.20),(0.20,0.25),(0.25,0.30),(0.30,0.35),(0.35,0.40)]
for lo,hi in bins:
    sel = [rr for zz,rr in zip(z,r) if lo <= zz < hi]
    if sel:
        print("  z %+.2f..%+.2f  n=%4d  r avg %.3f max %.3f" % (lo,hi,len(sel),sum(sel)/len(sel),max(sel)))
    else:
        print("  z %+.2f..%+.2f  n=   0" % (lo,hi))
