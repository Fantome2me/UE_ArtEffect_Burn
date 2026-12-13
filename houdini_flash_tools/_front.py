import hou
hou.hipFile.load(r"C:/Users/BH20250611/Desktop/Houdini_flash.hip", suppress_save_prompt=True, ignore_load_warnings=True)
for fr in (40, 80, 120):
    hou.setFrame(fr)
    g = hou.node("/obj/UE_Lightning/OUT_Lightning").geometry()
    b = [0,0,0,0]
    for p in g.points():
        z = p.position()[2]
        b[0 if z < -0.05 else 1 if z < 0.10 else 2 if z < 0.25 else 3] += 1
    print("f%-3d  rear(< -0.05) %5d  lower-mid %5d  upper-mid %5d  front(>0.25) %5d  total %d"
          % (fr, b[0], b[1], b[2], b[3], len(g.points())))
