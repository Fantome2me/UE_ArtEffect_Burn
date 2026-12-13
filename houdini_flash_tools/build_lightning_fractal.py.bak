"""Fractal lightning: midpoint displacement + recursive branching + glow shell.

This replaces the sine-noise bolt with the algorithm that actually produces the
look in the reference image:

  1. a channel is a straight segment repeatedly subdivided, each midpoint pushed
     sideways proportional to its segment length  -> the characteristic large
     waves plus small zigzag, not sine wobble
  2. every channel spawns children at random points along itself, children spawn
     grandchildren, each level thinner / dimmer / shorter  -> the dense fine web
  3. each chain is emitted twice: a thin bright core and a fat dim shell, which
     gives a glow in any renderer (no post bloom needed)
  4. the main channels are snapped onto the gun surface by a ray cast, branches
     fly free but are kept out of the mesh

Animation follows the reference too: the shape is frozen per strike and only the
reveal head and the fade move along the curve.
"""
import json
import os
import traceback

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
OUT_JSON = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\fractal_build.json"
NOSAVE = os.environ.get("DSH_NOSAVE") == "1"

RIFLE = "/obj/UE_AR_Rifle/OUT_AR_Rifle"
ASSETS = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\assets"
ASSET_RIFLE = ASSETS + r"\rifle.bgeo.sc"
ASSET_SDF = ASSETS + r"\gun_sdf.vdb"
POP_OBJ = "/obj/UE_ArcPOP"
GEO_NAME = "UE_Lightning"

AX = 0.0024
AY = 0.065
Z_TIP = 0.389
Z_ROOT = 0.085
Z_MAX = 0.470
NB = 46
BINW = 0.010
LOOPLEN = 160.0

report = {"errors": []}
PROFILE = []


def note(k, v):
    report[k] = v
    print("FRACTAL %s = %r" % (k, v), flush=True)


def add_spares(node, specs):
    group = node.parmTemplateGroup()
    for kind, name, label, default in specs:
        tmpl = (hou.IntParmTemplate(name, label, 1, default_value=(default,))
                if kind == "int" else hou.FloatParmTemplate(name, label, 1, default_value=(default,)))
        group.addParmTemplate(tmpl)
    node.setParmTemplateGroup(group)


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
                .replace("@@ZROOT@@", "%.5f" % Z_ROOT)
                .replace("@@ZTIP@@", "%.5f" % Z_TIP)
                .replace("@@ZMAX@@", "%.5f" % Z_MAX)
                .replace("@@BINW@@", "%.5f" % BINW)
                .replace("@@NB@@", str(NB))
                .replace("@@LOOP@@", "%.1f" % LOOPLEN)
                .replace("@@PROFILE@@", prof))


VEX_GEN = r"""
float AXIS_X = @@AX@@;
float AXIS_Y = @@AY@@;
float Z_ROOT = @@ZROOT@@;
float Z_TIP  = @@ZTIP@@;
float Z_MAX  = @@ZMAX@@;
float BINW   = @@BINW@@;
float NBB    = @@NB@@;
float LOOPLEN = @@LOOP@@;
float ROF[] = { @@PROFILE@@ };

int   NSTRIKE = max(chi("strikes"), 1);
int   LVL     = clamp(chi("subdiv_levels"), 2, 9);
int   BLEV    = clamp(chi("branch_levels"), 0, 4);
int   KIDS    = max(chi("children"), 0);
float WROOT   = chf("root_width");
float WFAC    = chf("branch_width_factor");
float JIT     = chf("jitter");
float SPRD    = chf("branch_spread");
float STAND   = chf("standoff");
float HUGV    = chf("hug_surface");
float GWID    = chf("glow_width");
float GBRT    = chf("glow_bright");
float DUR     = chf("strike_frames");
float HOLD    = chf("hold");

// keep a point outside the gun
vector outside(vector P; float need; float ax; float ay) {
    for (int i = 0; i < 26; i++) {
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

// outermost surface radius along one azimuth
float surf_r(float z; float az; float ax; float ay; float fb) {
    vector org = set(ax, ay, z);
    vector dirv = set(cos(az), sin(az), 0.0);
    vector ph[];
    int prh[];
    vector uvh[];
    int n = intersect_all(2, org, dirv, ph, prh, uvh);
    float rmax = 0.0;
    for (int i = 0; i < n; i++) {
        float d = length(ph[i] - org);
        if (d > rmax) rmax = d;
    }
    return rmax > 0.0008 ? rmax : fb;
}

float tNow = (@Frame - 1.0) / LOOPLEN;
tNow = tNow - floor(tNow);
float env = smooth(0.0, 0.09, tNow) * (1.0 - smooth(0.90, 1.0, tNow));

// ---------------------------------------------------------------- queue
vector QA[];      // start
vector QB[];      // end
int    QLVL[];    // subdivision levels
int    QDEP[];    // branch depth
float  QW[];      // root width
float  QTS[];     // strike start
float  QDUR[];    // reveal duration
float  QHOLD[];   // hold
float  QSEED[];   // shape seed
float  QHUG[];    // snap to the surface
float  QPAR[];    // arrival offset along the parent (0..1)

// ================================================================ root strikes
for (int s = 0; s < NSTRIKE; s++) {
    float fs = float(s);
    float tS = 0.012 + 0.72 * (fs / float(max(NSTRIKE, 1))) + 0.018 * rand(fs * 2.31 + 0.7);
    float az0 = (rand(fs * 3.17 + 0.31) - 0.5) * 2.6;
    float z0 = Z_ROOT + 0.030 * rand(fs * 7.13 + 0.11);
    float z1 = Z_TIP - 0.010 + 0.030 * rand(fs * 9.37 + 0.53);
    float r0 = surf_r(z0, az0, AXIS_X, AXIS_Y, ROF[10]) + STAND;
    float r1 = surf_r(z1, az0, AXIS_X, AXIS_Y, ROF[38]) + STAND;
    vector A = set(AXIS_X + cos(az0) * r0, AXIS_Y + sin(az0) * r0, z0);
    vector B = set(AXIS_X + cos(az0) * r1, AXIS_Y + sin(az0) * r1, z1);

    // never let a strike live past the end of the loop: hold 0.30 with a late tS
    // ran the geometry over frames 159-160 and broke the seamless loop
    float hh = HOLD;
    if (tS + DUR + hh > 0.960) hh = max(0.960 - tS - DUR, 0.02);
    push(QA, A); push(QB, B); push(QLVL, LVL); push(QDEP, 0);
    push(QW, WROOT); push(QTS, tS); push(QDUR, DUR); push(QHOLD, hh);
    push(QSEED, fs * 13.7 + 1.3); push(QHUG, HUGV); push(QPAR, 0.0);
}

// ---------------------------------------------------------------- generate
for (int qi = 0; qi < len(QA); qi++) {
    int lvl = QLVL[qi];
    float seed = QSEED[qi];
    float jit = JIT * (1.0 + 0.35 * float(QDEP[qi]));
    vector A = QA[qi];
    vector B = QB[qi];

    // ---- midpoint displacement
    vector path[];
    push(path, A);
    push(path, B);
    for (int L = 0; L < lvl; L++) {
        vector np[];
        int seg = len(path) - 1;
        for (int i = 0; i < seg; i++) {
            vector p0 = path[i];
            vector p1 = path[i + 1];
            vector dv = p1 - p0;
            float ln = length(dv);
            vector dirv = ln > 1.0e-7 ? dv / ln : set(0.0, 0.0, 1.0);
            vector upv = abs(dirv.z) < 0.9 ? set(0.0, 0.0, 1.0) : set(1.0, 0.0, 0.0);
            vector n1 = normalize(cross(dirv, upv));
            vector n2 = cross(dirv, n1);
            float a1 = (rand(seed + float(L) * 17.13 + float(i) * 3.71) - 0.5) * 2.0;
            float a2 = (rand(seed + float(L) * 29.71 + float(i) * 5.33 + 11.0) - 0.5) * 2.0;
            vector m = (p0 + p1) * 0.5 + (n1 * a1 + n2 * a2) * ln * jit;
            m.z = clamp(m.z, Z_ROOT - 0.020, Z_MAX);
            if (QHUG[qi] > 0.5) {
                // crawl on the surface: snap the radius to the outermost hit
                float relx = m.x - AXIS_X;
                float rely = m.y - AXIS_Y;
                float rl = length(set(relx, rely, 0.0));
                float azm = rl > 1.0e-6 ? atan2(rely, relx) : 0.0;
                float zc = clamp(m.z, 0.0, BINW * (NBB - 1.0));
                int bi = clamp(int(zc / BINW), 0, int(NBB) - 2);
                float fr = clamp((zc - float(bi) * BINW) / BINW, 0.0, 1.0);
                float fb = lerp(ROF[bi], ROF[bi + 1], fr);
                float rs = surf_r(m.z, azm, AXIS_X, AXIS_Y, fb);
                float rr = rs + STAND + 0.004 * rand(seed + float(L) * 3.1 + float(i));
                m.x = AXIS_X + cos(azm) * rr;
                m.y = AXIS_Y + sin(azm) * rr;
            }
            m = outside(m, STAND * 0.8, AXIS_X, AXIS_Y);
            push(np, p0);
            push(np, m);
        }
        push(np, path[seg]);
        resize(path, 0);
        for (int i = 0; i < len(np); i++) push(path, np[i]);
    }

    int cnt = len(path);
    if (cnt < 2) continue;

    // ---- emit: core + glow shell
    float ts = QTS[qi];
    float du = QDUR[qi];
    float hd_ = QHOLD[qi];
    float head = clamp((tNow - ts) / max(du, 1.0e-4), 0.0, 1.0);
    float tailv = clamp(1.0 - (tNow - ts - du) / max(hd_, 1.0e-4), 0.0, 1.0);
    tailv = smooth(0.0, 0.22, tailv);
    int last = clamp(int(head * float(cnt - 1)) + 1, 1, cnt - 1);
    float depthf = 1.0 - 0.24 * float(QDEP[qi]);

    if (tailv > 0.0 && head > 0.0) {
        for (int pass = 0; pass < 2; pass++) {
            float wmul = pass == 0 ? 1.0 : GWID;
            float bmul = pass == 0 ? 1.0 : GBRT;
            int pr = addprim(0, "poly");
            for (int i = 0; i <= last; i++) {
                float u = float(i) / float(last);
                float taper = pow(1.0 - 0.92 * u, 0.85);
                float w = QW[qi] * taper * depthf * wmul * env;
                float b = tailv * bmul * depthf;
                vector cd = lerp(set(0.30, 0.55, 1.0), set(0.92, 0.97, 1.0), taper) * b;
                int pid = addpoint(0, path[i]);
                setpointattrib(0, "width", pid, max(w, 0.00002));
                setpointattrib(0, "Cd", pid, cd);
                addvertex(0, pr, pid);
            }
        }
    }

    // ---- children
    if (QDEP[qi] < BLEV && KIDS > 0 && QW[qi] > 0.00030) {
        // children spread ALONG the channel (the reference has a dense web, not
        // a couple of stubs at random points)
        int cstep = max(int(float(cnt) / float(KIDS + 1)), 4);
        int kk = 0;
        for (int pi = cstep; pi < cnt - 3; pi += cstep) {
            int k = kk;
            kk++;
            if (pi < 0) pi = 0;
            if (pi > cnt - 1) pi = cnt - 1;
            vector P0 = path[pi];
            vector dirv;
            if (pi + 1 < cnt) dirv = normalize(path[pi + 1] - P0);
            else dirv = normalize(P0 - path[pi - 1]);
            // bend away from the parent
            vector upv = abs(dirv.z) < 0.9 ? set(0.0, 0.0, 1.0) : set(1.0, 0.0, 0.0);
            vector n1 = normalize(cross(dirv, upv));
            vector n2 = cross(dirv, n1);
            float ang = (rand(seed * 3.7 + float(k) * 5.1 + 1.7) - 0.5) * 2.0;
            vector side = normalize(n1 * cos(ang) + n2 * sin(ang));
            float spread = SPRD * (0.45 + 0.9 * rand(seed * 5.3 + float(k) * 2.9));
            // guard the normalize: if the two contributions cancel the vector is
            // zero length, normalize() gives NaN and USD refuses to render the mesh
            vector raw2 = dirv * (1.0 - spread) + side * spread;
            float dl2 = length(raw2);
            vector dir2 = dl2 > 1.0e-6 ? raw2 / dl2 : side;
            float len = (length(B - A)) * (0.28 + 0.55 * rand(seed * 7.1 + float(k) * 3.3))
                        * pow(0.72, float(QDEP[qi]));
            vector P1 = P0 + dir2 * len;
            P1.z = clamp(P1.z, Z_ROOT - 0.060, Z_MAX + 0.080);
            P1 = outside(P1, STAND * 0.7, AXIS_X, AXIS_Y);

            push(QA, P0); push(QB, P1);
            push(QLVL, max(lvl - 2, 2));
            push(QDEP, QDEP[qi] + 1);
            push(QW, QW[qi] * WFAC);
            push(QTS, QTS[qi] + (float(pi) / float(cnt)) * QDUR[qi]);
            push(QDUR, QDUR[qi] * 0.8);
            float chh = QHOLD[qi] * 0.85;
            float cts = QTS[qi] + (float(pi) / float(cnt)) * QDUR[qi];
            if (cts + QDUR[qi] * 0.8 + chh > 0.960) chh = max(0.960 - cts - QDUR[qi] * 0.8, 0.02);
            push(QHOLD, chh);
            push(QSEED, seed * 1.37 + float(k) * 11.3 + 2.7);
            push(QHUG, 0.0);
            push(QPAR, float(pi) / float(cnt));
        }
    }
}

// wipe the seed point
for (int i = npoints(0) - 1; i >= 0; i--) removepoint(0, i);
"""

VEX_TUBES = open(r"E:\UE_ArtEffect_Burn\houdini_flash_tools\vex_tubes.vex", "r",
                 encoding="utf-8-sig").read().lstrip("\ufeff").strip()


def build():
    hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
    rifle = hou.node(RIFLE)
    if rifle is None:
        raise RuntimeError("rifle missing")
    obj = hou.node("/obj")
    compute_profile(rifle)

    old = obj.node(GEO_NAME)
    if old is not None:
        old.destroy()
    geo = obj.createNode("geo", node_name=GEO_NAME)
    geo.moveToGoodPosition()

    # read the baked assets instead of object_merge + vdbfrompolygons: those
    # depend on the rifle object's display flag, so hiding the rifle to render the
    # arcs alone silently emptied the SDF and flung every arc out of frame
    rifle_src = geo.createNode("file", "rifle_geo_file")
    rifle_src.parm("file").set(ASSET_RIFLE)
    sdf_src = geo.createNode("file", "gun_sdf_file")
    sdf_src.parm("file").set(ASSET_SDF)
    rifle_ok = sdf_ok = False
    try:
        rifle_src.cook(force=True)
        rifle_ok = rifle_src.geometry().intrinsicValue("pointcount") > 0
    except Exception:
        report["errors"].append("rifle file: " + traceback.format_exc())
    try:
        sdf_src.cook(force=True)
        sdf_ok = len(sdf_src.geometry().prims()) > 0
    except Exception:
        report["errors"].append("sdf file: " + traceback.format_exc())
    note("baked_assets", {"rifle_points": rifle_ok, "sdf_prims": sdf_ok})
    gun_ref, gun_sdf = rifle_src, sdf_src

    seed = geo.createNode("line", "seed_line")
    seed.parm("points").set(1)

    gen = geo.createNode("attribwrangle", "gen_fractal")
    gen.parm("class").set("detail")
    add_spares(gen, [
        ("int", "strikes", "Strikes", 12),
        ("int", "subdiv_levels", "Subdiv Levels", 7),
        ("int", "branch_levels", "Branch Levels", 2),
        ("int", "children", "Children per Channel", 5),
        ("float", "root_width", "Root Width (m)", 0.0055),
        ("float", "branch_width_factor", "Branch Width x", 0.72),
        ("float", "jitter", "Jitter", 0.32),
        ("float", "branch_spread", "Branch Spread", 0.72),
        ("float", "standoff", "Standoff (m)", 0.0040),
        ("float", "hug_surface", "Hug Surface", 1.0),
        ("float", "glow_width", "Glow Width x", 1.0),
        ("float", "glow_bright", "Glow Brightness x", 0.00),
        ("float", "strike_frames", "Strike Reveal (loop frac)", 0.018),
        ("float", "hold", "Hold (loop frac)", 0.30),
    ])
    gen.parm("snippet").set(fill(VEX_GEN))
    gen.setInput(0, seed)
    gen.setInput(1, gun_sdf)
    gen.setInput(2, gun_ref)

    tubes = geo.createNode("attribwrangle", "arc_tubes")
    tubes.parm("class").set("detail")
    add_spares(tubes, [("int", "sides", "Tube Sides", 6)])
    tubes.parm("snippet").set(VEX_TUBES)
    tubes.setInput(0, gen)

    assign = geo.createNode("attribwrangle", "assign_electric_material")
    assign.parm("class").set("primitive")
    assign.parm("snippet").set('s@shop_materialpath = "/mat/ElectricArc";')
    assign.setInput(0, tubes)

    # emission on the arc material, saved with the scene
    try:
        m = hou.node("/mat/ElectricArc")
        if m is not None:
            for prm in m.parms():
                k = prm.name().lower()
                if k == "emitcolor_usepointcolor":
                    prm.set(1)
                elif k == "emitint":
                    prm.set(1.0)
                elif k == "emitillum":
                    prm.set(1)
                elif k == "emitcolorr":
                    prm.set(1.08)
                elif k == "emitcolorg":
                    prm.set(1.55)
                elif k == "emitcolorb":
                    prm.set(2.60)
                elif k in ("basecolorr", "basecolorg", "basecolorb"):
                    prm.set(0.0)
            note("material", m.path())
    except Exception:
        report["errors"].append("material: " + traceback.format_exc())

    out = geo.createNode("null", "OUT_Lightning")
    out.setInput(0, assign)
    out.setDisplayFlag(True)
    out.setRenderFlag(True)
    geo.layoutChildren()
    geo.setCurrent(True)

    rows = {}
    for f in (1, 20, 50, 80, 110, 145, 159, 160):
        hou.setFrame(f)
        row = {}
        try:
            gen.cook(force=True)
            hg = gen.geometry()
            row["curve_pts"] = hg.intrinsicValue("pointcount")
            row["chains"] = len(hg.prims())
        except Exception as exc:
            row["gen_error"] = str(exc)[:200]
        row["msgs"] = [e.replace("\n", " ")[:240] for e in gen.errors()][:2]
        try:
            out.cook(force=True)
            og = out.geometry()
            row["tube_pts"] = og.intrinsicValue("pointcount")
            bb = og.boundingBox()
            if bb.isValid():
                row["bbox"] = [round(v, 3) for v in list(bb.minvec()) + list(bb.maxvec())]
        except Exception as exc:
            row["out_error"] = str(exc)[:200]
        rows[f] = row
    note("frames", rows)

    try:
        hou.playbar.setFrameRange(1, 160)
        hou.playbar.setPlaybackRange(1, 160)
        hou.setFrame(1)
    except Exception:
        pass

    if not NOSAVE:
        hou.hipFile.save(file_name=HIP, save_to_recent_files=True)
        note("saved", hou.hipFile.path())
    report["ok"] = True


try:
    build()
except Exception:
    report["errors"].append(traceback.format_exc())
    report["ok"] = False

text = json.dumps(report, ensure_ascii=False, indent=1, default=str)
print("FRACTAL_BUILD " + text)
os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
with open(OUT_JSON, "w", encoding="utf-8") as fh:
    fh.write(text)
