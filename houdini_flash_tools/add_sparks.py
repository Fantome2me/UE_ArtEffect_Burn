"""Add a reference-style spark layer to the gun lightning.

Read straight off the hammer project (lightning_hammer_v08.hip), the things that
give it its look are:

  add_sbirth_attr      each arc gets its own birth frame inside a window
  remove_useless_pts   an arc is only visible inside that window -> discrete flashes
  add_width_attr1      width = max * anim
  set_width_attr3      @width *= @fade_start * @fade_end
  do_noise             1D fBm displacement driven by curveu + id*12 + seed, plus a
                       per-point "jump" for the sharp kinks
  add_elements_attr    main / loop / secondaries exposed to the shader

This adds that layer as a SECOND generator merged into the existing trunk layer,
so the continuous muzzle-to-body bolt stays and the flickering sparks give it the
density the reference has.  Built headless with hython: nothing is typed into the
GUI.
"""
import json
import os
import traceback

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
OUT_JSON = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\spark_build.json"
ASSETS = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\assets"

AX = 0.0024
AY = 0.065
NB = 46
BINW = 0.010
LOOPLEN = 160.0

report = {"errors": []}
PROFILE = []


def note(k, v):
    report[k] = v
    print("SPARK %s = %r" % (k, v), flush=True)


def compute_profile(rifle):
    global PROFILE
    g = rifle.geometry()
    raw = [0.0] * NB
    cnt = [0] * NB
    for p in g.points():
        x, y, z = p.position()
        r = ((x - AX) ** 2 + (y - AY) ** 2) ** 0.5
        i = int(z / BINW)
        if 0 <= i < NB:
            if r > raw[i]:
                raw[i] = r
            cnt[i] += 1
    for i in range(NB):
        if cnt[i] == 0:
            lo = hi = None
            for j in range(i - 1, -1, -1):
                if cnt[j]:
                    lo = j
                    break
            for j in range(i + 1, NB):
                if cnt[j]:
                    hi = j
                    break
            raw[i] = raw[lo] if lo is not None else (raw[hi] if hi is not None else 0.0)
    out = list(raw)
    for i in range(NB):
        out[i] = max(raw[max(0, i - 1):min(NB, i + 2)])
    PROFILE = out


def fill(text):
    prof = ", ".join("%.4f" % v for v in (PROFILE or [0.0] * NB))
    return (text.replace("@@AX@@", "%.5f" % AX)
                .replace("@@AY@@", "%.5f" % AY)
                .replace("@@BINW@@", "%.5f" % BINW)
                .replace("@@NB@@", str(NB))
                .replace("@@LOOP@@", "%.1f" % LOOPLEN)
                .replace("@@PROFILE@@", prof))


VEX_SPARKS = r"""
float AXIS_X = @@AX@@;
float AXIS_Y = @@AY@@;
float BINW   = @@BINW@@;
float NBB    = @@NB@@;
float LOOPS  = @@LOOP@@;
float ROF[] = { @@PROFILE@@ };

int   N      = max(chi("spark_count"), 0);
int   SEG    = clamp(chi("spark_segments"), 2, 24);
float W0     = chf("spark_width");
float BR     = chf("spark_bright");
float MINL   = chf("spark_len_min");
float MAXL   = chf("spark_len_max");
float WIN    = clamp(chf("spark_window"), 0.002, 0.9);
float FORK   = clamp(chf("spark_fork"), 0.0, 1.0);
float STAND  = chf("standoff");
float Z0     = chf("z_start");
float Z1     = chf("z_end");
float AZ0    = chf("az_min");
float AZ1    = chf("az_max");

vector outside(vector P; float need; float ax; float ay) {
    for (int it = 0; it < 18; it++) {
        float d = volumesample(1, "surface", P);
        if (d >= need) break;
        vector g = volumegradient(1, "surface", P);
        float gl = length(g);
        vector dirv;
        if (gl > 1.0e-6) {
            dirv = g / gl;
        } else {
            vector rr = set(P.x - ax, P.y - ay, 0.0);
            float rl = length(rr);
            dirv = rl > 1.0e-6 ? rr / rl : set(0.0, 0.0, 1.0);
        }
        P += dirv * max(need - d, 0.0010);
    }
    return P;
}

float tNow = (@Frame - 1.0) / LOOPS;
tNow = tNow - floor(tNow);

// every spark is one chain; branch 0 is the spark itself, branches 1.. are forks
for (int i = 0; i < N; i++) {
    float fs = float(i);
    float seed = fs * 7.31 + 0.5;

    // ---- placement: on the measured barrel profile, on the camera side
    float z0 = lerp(Z0, Z1, rand(seed * 1.71 + 0.11));
    int bi = clamp(int(z0 / BINW), 0, int(NBB) - 2);
    float fr = clamp((z0 - float(bi) * BINW) / BINW, 0.0, 1.0);
    float rp = lerp(ROF[bi], ROF[bi + 1], fr);
    float az = lerp(AZ0, AZ1, rand(seed * 2.31 + 0.31));
    vector P = set(AXIS_X + cos(az) * (rp + STAND + W0),
                   AXIS_Y + sin(az) * (rp + STAND + W0), z0);

    // ---- timing: this spark only exists inside a short window of the loop.
    //      This is the reference's add_sbirth_attr / remove_useless_pts pair and
    //      it is what makes the effect read as separate flaring arcs.
    float ts = rand(seed * 3.17 + 0.7);
    float dtw = tNow - ts;
    if (dtw < 0.0) dtw += 1.0;
    if (dtw > WIN) continue;
    float a = dtw / WIN;
    // width = max * anim, with fade_start/fade_end exactly as set_width_attr3
    float fade = smooth(0.0, 0.22, a) * smooth(0.0, 0.34, 1.0 - a);
    if (fade < 0.02) continue;

    // ---- direction: mostly along the barrel, some lateral spread
    float dl = MINL + (MAXL - MINL) * rand(seed * 4.13 + 1.3);
    float zdir = rand(seed * 8.11 + 0.4) < 0.72 ? -1.0 : 1.0;
    vector dirv = normalize(set(
        (rand(seed * 5.33 + 2.1) - 0.5) * 0.9,
        (rand(seed * 6.71 + 3.1) - 0.5) * 0.9,
        zdir * (0.40 + 0.60 * rand(seed * 9.71 + 1.9))));

    int nfork = rand(seed * 10.3 + 5.9) < FORK ? 1 : 0;

    for (int b = 0; b <= nfork; b++) {
        float fseed = seed + float(b) * 31.7;
        int n = SEG;
        vector A = P;
        vector D = dirv;
        float L = dl;
        if (b > 0) {
            // fork leaves part-way along the spark at ~35 degrees
            A = P + dirv * (dl * (0.25 + 0.45 * rand(fseed * 1.7 + 0.9)));
            vector side = normalize(set(rand(fseed * 2.9 + 1.1) - 0.5,
                                        rand(fseed * 3.7 + 2.3) - 0.5,
                                        rand(fseed * 4.9 + 3.5) - 0.5));
            D = normalize(dirv * 0.6 + side * 0.8);
            L = dl * (0.35 + 0.35 * rand(fseed * 6.1 + 4.2));
            n = max(SEG / 2, 2);
        }

        int prim = addprim(0, "poly");
        for (int k = 0; k <= n; k++) {
            float ck = float(k) / float(n);
            // 1D fBm displacement driven by curveu + id*12 + seed, the reference's
            // do_noise: coherent along the arc, decorrelated between arcs
            float drv = ck * 1.35 + fseed * 12.0;
            vector nv = curlnoise(set(drv, fseed * 3.1, 0.7 * fseed));
            // a couple of hard "jumps" so the arc kinks instead of waving
            float jmp = 0.0;
            for (int j = 0; j < 1; j++) {
                float jp = 0.18 + 0.64 * rand(fseed * 11.3 + float(j) * 7.7);
                float jw = 0.13 + 0.09 * rand(fseed * 13.1 + float(j) * 3.3);
                jmp += (rand(fseed * 17.3 + float(j) * 5.1) - 0.5)
                       * exp(-pow((ck - jp) / jw, 2.0));
            }
            vector Q = A + D * (L * ck)
                       + nv * (L * 0.24)
                       + set(jmp, jmp * 0.6, 0.0) * (L * 0.9);
            Q = outside(Q, W0 * 0.9 + STAND * 0.5, AXIS_X, AXIS_Y);

            float taper = lerp(1.0, 0.12, pow(ck, 0.85));
            float w = W0 * taper * fade * (b > 0 ? 0.55 : 1.0);
            int pid = addpoint(0, Q);
            setpointattrib(0, "width", pid, max(w, 0.00002));
            // hotter at the root, bluer at the tip
            vector cd = lerp(set(0.98, 1.00, 1.00), set(0.42, 0.72, 1.00), pow(ck, 1.2));
            setpointattrib(0, "Cd", pid, cd * BR * fade * (b > 0 ? 0.6 : 1.0));
            addvertex(0, prim, pid);
        }
    }
}

for (int i = npoints(0) - 1; i >= 0; i--) removepoint(0, i);
"""

PARMS = [
    ("int", "spark_count", "Spark Count", 220),
    ("int", "spark_segments", "Segments per Spark", 9),
    ("float", "spark_width", "Spark Width (m)", 0.0014),
    ("float", "spark_bright", "Spark Brightness", 0.80),
    ("float", "spark_len_min", "Spark Length Min (m)", 0.012),
    ("float", "spark_len_max", "Spark Length Max (m)", 0.034),
    ("float", "spark_window", "Spark Window (loop frac)", 0.060),
    ("float", "spark_fork", "Fork Chance", 0.45),
    ("float", "standoff", "Standoff (m)", 0.0030),
    ("float", "z_start", "Z Start", 0.105),
    ("float", "z_end", "Z End", 0.400),
    ("float", "az_min", "Azimuth Min", -0.90),
    ("float", "az_max", "Azimuth Max", 1.30),
]


def build():
    hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
    # the OBJ node has no .geometry(); the profile has to be measured on its SOP
    rifle = hou.node("/obj/UE_AR_Rifle")
    rifle_sop = hou.node("/obj/UE_AR_Rifle/OUT_AR_Rifle")
    if rifle is None or rifle_sop is None:
        raise RuntimeError("rifle missing")
    rifle.setDisplayFlag(True)
    compute_profile(rifle_sop)

    geo = hou.node("/obj/UE_Lightning")
    if geo is None:
        raise RuntimeError("UE_Lightning missing")
    gen = geo.node("gen_fractal")
    tubes = geo.node("arc_tubes")
    if gen is None or tubes is None:
        raise RuntimeError("expected gen_fractal + arc_tubes")

    for old_name in ("gen_sparks", "merge_arcs", "spark_sdf_file"):
        n = geo.node(old_name)
        if n is not None:
            n.destroy()

    sdf_src = geo.node("gun_sdf_file")
    if sdf_src is None:
        sdf_src = geo.createNode("file", "gun_sdf_file")
        sdf_src.parm("file").set(ASSETS + r"\gun_sdf.vdb")

    sparks = geo.createNode("attribwrangle", "gen_sparks")
    sparks.parm("class").set("detail")
    group = sparks.parmTemplateGroup()
    for kind, name, label, default in PARMS:
        tmpl = (hou.IntParmTemplate(name, label, 1, default_value=(default,))
                if kind == "int" else hou.FloatParmTemplate(name, label, 1, default_value=(default,)))
        group.addParmTemplate(tmpl)
    sparks.setParmTemplateGroup(group)
    sparks.parm("snippet").set(fill(VEX_SPARKS))

    seed = geo.createNode("line", "spark_seed")
    seed.parm("points").set(1)
    sparks.setInput(0, seed)
    sparks.setInput(1, sdf_src)

    merge = geo.createNode("merge", "merge_arcs")
    merge.setInput(0, gen)
    merge.setInput(1, sparks)
    tubes.setInput(0, merge)
    geo.layoutChildren()

    out = geo.node("OUT_Lightning")
    rows = {}
    for f in (1, 20, 50, 80, 110, 145, 155, 160):
        hou.setFrame(f)
        row = {}
        try:
            sparks.cook(force=True)
            sg = sparks.geometry()
            row["spark_pts"] = sg.intrinsicValue("pointcount")
            row["spark_chains"] = len(sg.prims())
        except Exception as exc:
            row["spark_error"] = str(exc)[:250]
        row["spark_msgs"] = [e.replace("\n", " ")[:250] for e in sparks.errors()][:2]
        try:
            out.cook(force=True)
            og = out.geometry()
            row["tube_pts"] = og.intrinsicValue("pointcount")
            bb = og.boundingBox()
            if bb.isValid():
                row["bbox"] = [round(v, 3) for v in list(bb.minvec()) + list(bb.maxvec())]
        except Exception as exc:
            row["out_error"] = str(exc)[:250]
        rows[f] = row
    note("frames", rows)
    note("saved", None)
    hou.hipFile.save(file_name=HIP, save_to_recent_files=True)
    note("saved", hou.hipFile.path())
    report["ok"] = True


try:
    build()
except Exception:
    report["errors"].append(traceback.format_exc())
    report["ok"] = False

text = json.dumps(report, ensure_ascii=False, indent=1, default=str)
with open(OUT_JSON, "w", encoding="utf-8") as fh:
    fh.write(text)
print("SPARK_BUILD " + text[:2500])
