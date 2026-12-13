"""Is the midpoint displacement actually producing fractal detail?"""
import json

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
hou.node("/obj/UE_AR_Rifle").setDisplayFlag(True)

geo = hou.node("/obj/UE_Lightning")
gen = geo.node("gen_fractal")
hou.setFrame(50)
gen.cook(force=True)
g = gen.geometry()

lens = sorted((len(p.points()) for p in g.prims()), reverse=True)
res = {"prims": len(lens), "top_point_counts": lens[:10],
       "median": lens[len(lens) // 2] if lens else 0}

# walk the longest prim and report the segment lengths, which show whether the
# curve is subdivided at multiple scales
if g.prims():
    big = max(g.prims(), key=lambda p: len(p.points()))
    pts = [p.position() for p in big.points()]
    segs = [(pts[i + 1] - pts[i]).length() for i in range(len(pts) - 1)]
    res["longest_prim_points"] = len(pts)
    res["seg_len_min_mm"] = round(min(segs) * 1000, 2)
    res["seg_len_max_mm"] = round(max(segs) * 1000, 2)
    res["seg_len_median_mm"] = round(sorted(segs)[len(segs) // 2] * 1000, 2)
    res["first_8_seg_mm"] = [round(s * 1000, 2) for s in segs[:8]]
    res["span_z"] = [round(min(p[2] for p in pts), 3), round(max(p[2] for p in pts), 3)]

    # how wide are the emitted tubes
    ws = [p.floatAttribValue("width") for p in big.points()]
    res["width_mm"] = [round(min(ws) * 1000, 2), round(max(ws) * 1000, 2)]

print("FRACTCHECK " + json.dumps(res, ensure_ascii=False, indent=1, default=str))
