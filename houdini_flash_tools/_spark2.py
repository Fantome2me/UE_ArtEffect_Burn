import hou
hou.hipFile.load(r"C:/Users/BH20250611/Desktop/Houdini_flash.hip", suppress_save_prompt=True, ignore_load_warnings=True)
g = hou.node("/obj/UE_Lightning/gen_sparks")
for p in g.parms():
    if p.name().startswith("spark_") or p.name() in ("z_start","z_end","az_min","az_max","standoff"):
        print("%-18s %s" % (p.name(), p.eval()))
print("--- gen_fractal")
f = hou.node("/obj/UE_Lightning/gen_fractal")
for p in f.parms():
    if p.name() in ("strikes","trunk_runs","branch_count","branch_runs","hold","strike_frames","z_root"):
        print("%-18s %s" % (p.name(), p.eval()))
