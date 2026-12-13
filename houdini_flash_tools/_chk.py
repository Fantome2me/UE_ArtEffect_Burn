import hou
hou.hipFile.load(r"C:/Users/BH20250611/Desktop/Houdini_flash.hip", suppress_save_prompt=True, ignore_load_warnings=True)
n = hou.node("/obj/UE_Lightning/OUT_Lightning")
print("node", n, "type", n.type().name() if n else None)
hou.setFrame(1)
n.cook(force=True)
g = n.geometry()
print("geo", g, "points", len(g.points()) if g else None)
