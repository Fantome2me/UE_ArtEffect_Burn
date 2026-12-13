import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
geo = hou.node("/obj/UE_Lightning")
gen = geo.node("gen_fractal")
for f in (1, 41, 137, 160):
    hou.setFrame(f)
    gen.cook(force=True)
    g = gen.geometry()
    sizes = [len(pr.points()) for pr in g.prims()]
    sizes.sort()
    print("f%-4d pts=%-5d prims=%-4d  sizes_low=%s sizes_high=%s nan=%d" % (
        f, len(g.points()), len(g.prims()), sizes[:6], sizes[-4:],
        sum(1 for p in g.points() if any(v != v for v in p.position()))))
    # widths and Cd sanity
    ws = [p.floatAttribValue("width") for p in g.points()]
    if ws:
        print("      width mm  min=%.3f  max=%.3f" % (min(ws) * 1000, max(ws) * 1000))
