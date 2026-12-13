"""Validate the tube mesh: NaN points, zero-length segments, zero-area quads.
Karma aborts the whole render child on any of these, so they must be found
before blaming the render settings."""
import json
import math

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
geo = hou.node("/obj/UE_Lightning")
tubes = geo.node("arc_tubes")
gen = geo.node("gen_fractal")

res = {}
for f in (20, 50, 80, 110):
    hou.setFrame(f)
    row = {}
    try:
        gen.cook(force=True)
        g = gen.geometry()
        bad = 0
        widths_bad = 0
        for p in g.points():
            for c in p.position():
                if not math.isfinite(c):
                    bad += 1
                    break
            w = p.floatAttribValue("width")
            if not math.isfinite(w) or w <= 0:
                widths_bad += 1
        row["gen_nan_pts"] = bad
        row["gen_bad_width"] = widths_bad
        row["gen_pts"] = len(g.points())
    except Exception as exc:
        row["gen_error"] = str(exc)[:200]
    try:
        tubes.cook(force=True)
        tg = tubes.geometry()
        nbad = 0
        for p in tg.points():
            for c in p.position():
                if not math.isfinite(c):
                    nbad += 1
                    break
        tiny = 0
        for pr in tg.prims():
            pts = [p.position() for p in pr.points()]
            if len(pts) >= 3:
                a = hou.Vector3()
                for i in range(len(pts) - 1):
                    a += pts[i].cross(pts[i + 1])
                a += pts[-1].cross(pts[0])
                if a.length() * 0.5 < 1e-12:
                    tiny += 1
        row["tube_nan_pts"] = nbad
        row["tube_zero_area_prims"] = tiny
        row["tube_prims"] = len(tg.prims())
    except Exception as exc:
        row["tube_error"] = str(exc)[:200]
    res[f] = row
print("VALIDATE " + json.dumps(res, ensure_ascii=False, indent=1, default=str))
