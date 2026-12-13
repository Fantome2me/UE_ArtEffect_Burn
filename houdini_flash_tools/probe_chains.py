"""Measure the chains that draw the long straight lines.

The f080 look render still shows several dead-straight runs 150-250 mm long
crossing the gun.  Before touching anything, measure which chains they belong
to: arc length, straightness (chord / arc), longest single segment, peak width.
"""
import json
import math
import traceback

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
OUT = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\chain_probe.json"
report = {"errors": []}


def chains(geo):
    rows = []
    P = [p.position() for p in geo.points()]
    for pr in geo.prims():
        pts = pr.points()
        if len(pts) < 2:
            continue
        idx = [p.number() for p in pts]
        segs = 0.0
        mx = 0.0
        for a, b in zip(idx, idx[1:]):
            d = (P[a] - P[b]).length()
            segs += d
            mx = max(mx, d)
        chord = (P[idx[0]] - P[idx[-1]]).length()
        ws = [pt.floatAttribValue("width") for pt in pts]
        # BEND: how far the chain actually departs from the straight line between
        # its endpoints.  A chain with arc >> chord but bend ~1 mm is a dead
        # straight line with sub-pixel zigzag -- which is exactly what the f080
        # render shows.  Arc length alone cannot tell these apart.
        bend = 0.0
        if chord > 1e-6:
            u = (P[idx[-1]] - P[idx[0]]) / chord
            for k in idx:
                d = P[k] - P[idx[0]]
                bend = max(bend, (d - u * d.dot(u)).length())
        # KINKS: direction changes sharper than 30 degrees
        kinks = 0
        for a, b, c in zip(idx, idx[1:], idx[2:]):
            v1 = P[b] - P[a]
            v2 = P[c] - P[b]
            if v1.length() > 1e-9 and v2.length() > 1e-9:
                cs = max(-1.0, min(1.0, v1.normalized().dot(v2.normalized())))
                if math.degrees(math.acos(cs)) > 30.0:
                    kinks += 1
        rows.append({
            "n": len(pts),
            "arc": round(segs, 4),
            "chord": round(chord, 4),
            "straight": round(chord / segs, 3) if segs > 1e-9 else 0.0,
            "bend": round(bend, 4),
            "kinks": kinks,
            "maxseg": round(mx, 4),
            "wmax": round(max(ws) * 1000, 2),
            "wmid": round(sorted(ws)[len(ws) // 2] * 1000, 2),
        })
    return rows


def summarize(name, rows, frame):
    if not rows:
        report[name] = {"frame": frame, "chains": 0}
        return
    arcs = sorted(r["arc"] for r in rows)
    stra = sorted(r["straight"] for r in rows)
    bends = sorted(r["bend"] for r in rows)
    long_chains = [r for r in rows if r["arc"] > 0.09]
    # a chain reads as a LINE when it is long and barely departs from its chord
    line_like = [r for r in rows if r["arc"] > 0.09 and r["bend"] < 0.010]
    segs = sorted(r["maxseg"] for r in rows)
    report[name] = {
        "frame": frame,
        "chains": len(rows),
        "arc_max_mm": round(arcs[-1] * 1000, 1),
        "arc_med_mm": round(arcs[len(arcs) // 2] * 1000, 1),
        "straight_max": stra[-1],
        "straight_med": stra[len(stra) // 2],
        "bend_max_mm": round(bends[-1] * 1000, 1),
        "bend_med_mm": round(bends[len(bends) // 2] * 1000, 1),
        "maxseg_mm": round(segs[-1] * 1000, 1),
        "maxseg_med_mm": round(segs[len(segs) // 2] * 1000, 1),
        "long_chains_gt90mm": len(long_chains),
        "line_like_long": len(line_like),
        "worst": sorted(rows, key=lambda r: -r["arc"])[:8],
        "line_like": sorted(line_like, key=lambda r: -r["arc"])[:8],
    }


def main():
    hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
    geo = hou.node("/obj/UE_Lightning")
    gen = geo.node("gen_fractal")
    sparks = geo.node("gen_sparks")
    sdf = geo.node("gun_sdf_file")
    out = geo.node("OUT_Lightning")
    report["nodes"] = [n.name() for n in geo.children()]

    sdf.cook(force=True)
    sg = sdf.geometry()
    report["sdf_prims"] = len(sg.prims())
    # is the SDF actually readable from a wrangle?
    probe = geo.node("probe_vs")
    if probe is None:
        probe = geo.createNode("attribwrangle", "probe_vs")
        probe.parm("class").set("detail")
        probe.setInput(0, geo.node("seed_line"))
        probe.setInput(1, sdf)
        probe.parm("snippet").set(r"""
vector P = set(0.0024, 0.065, 0.250);
f@d_axis = volumesample(1, "surface", P);
f@d_out  = volumesample(1, "surface", set(0.0024, 0.065, 0.400));
f@d_far  = volumesample(1, "surface", set(0.300, 0.300, 0.250));
""")
    probe.cook(force=True)
    pg = probe.geometry()
    report["volumesample"] = {
        "at_barrel_axis": round(pg.attribValue("d_axis"), 4),
        "at_muzzle_tip": round(pg.attribValue("d_out"), 4),
        "far_away": round(pg.attribValue("d_far"), 4),
    }
    probe.destroy()

    for f in (80, 24):
        hou.setFrame(f)
        try:
            gen.cook(force=True)
            summarize("trunk_layer_f%d" % f, chains(gen.geometry()), f)
        except Exception:
            report["errors"].append("gen f%d: %s" % (f, traceback.format_exc()))
        try:
            sparks.cook(force=True)
            summarize("spark_layer_f%d" % f, chains(sparks.geometry()), f)
        except Exception:
            report["errors"].append("sparks f%d: %s" % (f, traceback.format_exc()))
    report["ok"] = True


try:
    main()
except Exception:
    report["errors"].append(traceback.format_exc())
    report["ok"] = False

text = json.dumps(report, ensure_ascii=False, indent=1, default=str)
open(OUT, "w", encoding="utf-8").write(text)
print("CHAIN_PROBE " + text)
