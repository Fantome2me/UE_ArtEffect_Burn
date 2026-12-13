import hou
hou.hipFile.load(r"C:/Users/BH20250611/Desktop/Houdini_flash.hip", suppress_save_prompt=True, ignore_load_warnings=True)
geo = hou.node("/obj/UE_Lightning")
for nm in ("spark_seed", "gen_sparks", "conform_shell"):
    n = geo.node(nm)
    if n is None:
        print(nm, "MISSING"); continue
    print("==", nm, n.type().name())
    for p in n.parms():
        try:
            print("   ", p.name(), "=", p.eval())
        except Exception as e:
            print("   ", p.name(), "?", e)
