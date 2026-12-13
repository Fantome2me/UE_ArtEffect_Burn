"""Layered lightning generator, part 2 (fixed VEX).

Changes vs part 1:
  * VEX rejects `float ROF[46] = {...}` -> plain `float ROF[] = {...}`
  * VEX rejects array parameters in user functions -> all chains are collected
    into flat arrays first, then emitted in one pass, so the attribute code
    (reveal / fade / taper) exists exactly once.
"""
import json
import os
import traceback

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
OUT_JSON = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\layers_build.json"
NOSAVE = os.environ.get("DSH_NOSAVE") == "1"

RIFLE = "/obj/UE_AR_Rifle/OUT_AR_Rifle"
POP_OBJ = "/obj/UE_ArcPOP"
GEO_NAME = "UE_Lightning"

AX = 0.0024
AY = 0.065
Z_TIP = 0.389
Z_ROOT = 0.100
Z_MAX = 0.445
NB = 46
BINW = 0.010
LOOPLEN = 160.0

report = {"errors": [], "applied": []}
PROFILE = []


def note(k, v):
    report[k] = v
    print("LAYERS %s = %r" % (k, v), flush=True)


def setp(node, name, value):
    p = node.parm(name)
    if p is None:
        return False
    try:
        p.set(value)
        report["applied"].append(node.name() + "." + name)
        return True
    except Exception:
        return False


def add_spares(node, specs):
    group = node.parmTemplateGroup()
    for kind, name, label, default in specs:
        tmpl = (hou.IntParmTemplate(name, label, 1, default_value=(default,))
                if kind == "int" else hou.FloatParmTemplate(name, label, 1, default_value=(default,)))
        group.addParmTemplate(tmpl)
    node.setParmTemplateGroup(node.parmTemplateGroup())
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
// ---------------------------------------------------------------- constants
float AXIS_X = @@AX@@;
float AXIS_Y = @@AY@@;
float Z_ROOT = @@ZROOT@@;
float Z_TIP  = @@ZTIP@@;
float Z_MAX  = @@ZMAX@@;
float BINW   = @@BINW@@;
float NBB    = @@NB@@;
float LOOPLEN = @@LOOP@@;
float ROF[] = { @@PROFILE@@ };

// kernel knobs
int   NHERO = max(chi("hero_count"), 0);
int   NSEG  = max(chi("hero_segments"), 4);
int   NL1   = max(chi("branches_l1"), 0);
int   NL2   = max(chi("branches_l2"), 0);
int   NBSEG = max(chi("branch_segments"), 3);
int   NMUZ  = max(chi("muzzle_count"), 0);
float wRoot = chf("root_radius");
float wander = chf("wander");
float hold  = chf("hold");
float flick = chf("flicker");
float stand = chf("standoff");

// ---------------------------------------------------------------- helpers
float crackle(float tt; float ph) {
    float s = 0.0;
    s += 0.50 * sin(6.2831853 * ( 1.0 * tt + ph * 1.000));
    s += 0.30 * sin(6.2831853 * ( 2.0 * tt + ph * 1.713 + 0.31));
    s += 0.20 * sin(6.2831853 * ( 3.0 * tt + ph * 2.331 + 0.71));
    s += 0.14 * sin(6.2831853 * ( 5.0 * tt + ph * 3.113 + 1.13));
    s += 0.10 * sin(6.2831853 * ( 7.0 * tt + ph * 4.071 + 1.79));
    s += 0.08 * sin(6.2831853 * (11.0 * tt + ph * 5.131 + 2.31));
    s += 0.07 * sin(6.2831853 * (17.0 * tt + ph * 6.191 + 2.87));
    s += 0.06 * sin(6.2831853 * (23.0 * tt + ph * 7.271 + 3.41));
    s += 0.05 * sin(6.2831853 * (31.0 * tt + ph * 8.313 + 4.11));
    return s / 1.55;
}

// push a point out of the gun along the SDF gradient
vector out_of_gun(vector P; float need) {
    for (int i = 0; i < 24; i++) {
        float d = volumesample(1, "surface", P);
        if (d >= need) break;
        vector g = volumegradient(1, "surface", P);
        float gl = length(g);
        vector dir = gl > 1.0e-6 ? g / gl : set(0.0, 0.0, 1.0);
        P += dir * max(need - d, 0.0012);
    }
    return P;
}

// NOTE: VEX functions cannot see outer scope variables, and array parameters are
// not reliable here, so the profile lookup is inlined at each use site.


// ---------------------------------------------------------------- time
float tNow = (@Frame - 1.0) / LOOPLEN;
tNow = tNow - floor(tNow);
float env = smooth(0.0, 0.11, tNow) * (1.0 - smooth(0.88, 1.0, tNow));

// chain buffer
vector PTS[];
int    START[];
int    CNT[];
float  CTS[];
float  CDUR[];
float  CWS[];
float  CPH[];

// ================================================================ hero bolts
for (int h = 0; h < NHERO; h++) {
    float hs = float(h);
        // stagger the heroes deterministically so some bolt is always mid strike
    float tS  = 0.04 + 0.64 * (hs / float(max(NHERO, 1))) + 0.035 * rand(hs * 2.31 + 0.7);
    float dur = 0.040 + 0.035 * rand(hs * 4.13 + 1.9);

    float az0 = 6.2831853 * rand(hs * 3.17 + 0.31);
    float az1 = az0 + 6.2831853 * (rand(hs * 5.71 + 2.03) - 0.5) * 1.25;
    float z0 = Z_ROOT + 0.030 * rand(hs * 7.13 + 0.11);
    float z1 = Z_TIP + 0.020 + 0.030 * rand(hs * 9.37 + 0.53);

    int s0 = len(PTS);
    vector sp[];
    for (int s = 0; s <= NSEG; s++) {
        float u = float(s) / float(NSEG);
        float zz = lerp(z0, z1, u);
        float az = lerp(az0, az1, u) + crackle(u * 1.15 + tNow, hs * 0.77 + 0.13) * wander;
        float zt = clamp(zz, 0.0, BINW * (NBB - 1.0));
        int bi = clamp(int(zt / BINW), 0, int(NBB) - 2);
        float fr = clamp((zt - float(bi) * BINW) / BINW, 0.0, 1.0);
        float rofv = lerp(ROF[bi], ROF[bi + 1], fr);
        float rr = rofv + 0.004 + 0.016 * abs(crackle(u * 2.3 + tNow * 0.7, hs * 1.31 + 0.51));
        vector P = set(AXIS_X + cos(az) * rr, AXIS_Y + sin(az) * rr, zz);
        P = out_of_gun(P, stand);
        push(PTS, P);
        push(sp, P);
    }
    push(START, s0); push(CNT, len(sp)); push(CTS, tS); push(CDUR, dur);
    push(CWS, wRoot * env); push(CPH, hs * 0.61 + 0.2);

    // ------------------------------------------------------------ L1 forks
    for (int b = 0; b < NL1; b++) {
        float bs = hs * 0.37 + float(b) * 1.91 + 0.11;
        int i0 = 1 + int(rand(bs * 2.7 + 0.3) * float(NSEG - 2));
        int ib = i0;
        if (ib < 0) ib = 0;
        if (ib >= len(sp)) ib = len(sp) - 1;
        float ob = float(ib) / float(NSEG);
        vector P0 = sp[ib];
        float az = 6.2831853 * rand(bs * 5.3 + 1.7);
        float slope = (rand(bs * 7.1 + 0.9) - 0.35) * 0.9;
        vector dirn = normalize(set(cos(az), sin(az), slope));
        float blen = (0.030 + 0.070 * rand(bs * 3.9 + 2.2)) * (1.0 - 0.45 * ob);

        int b0 = len(PTS);
        int bcnt = 0;
        vector cur = P0;
        for (int k = 0; k <= NBSEG; k++) {
            float ku = float(k) / float(NBSEG);
            vector stepv = dirn * (blen / float(NBSEG));
            stepv += set(crackle(ku * 2.1 + tNow * 1.3, bs * 2.3 + 0.7),
                         crackle(ku * 2.4 + tNow * 1.7, bs * 3.1 + 1.3),
                         crackle(ku * 1.7 + tNow * 0.9, bs * 4.7 + 2.1)) * blen * 0.42;
            cur = cur + stepv;
            cur.z = clamp(cur.z, Z_ROOT - 0.010, Z_MAX);
            cur = out_of_gun(cur, stand * 2.2);
            push(PTS, cur);
            bcnt++;
        }
        push(START, b0); push(CNT, bcnt); push(CTS, tS + ob * dur);
        push(CDUR, dur * 0.55); push(CWS, wRoot * 0.42 * env);
        push(CPH, bs * 1.13 + 0.5);

        // -------------------------------------------------------- L2 twigs
        for (int c = 0; c < NL2; c++) {
            float cs = bs * 1.7 + float(c) * 2.53 + 0.41;
            int j0 = 1 + int(rand(cs * 3.1 + 0.6) * float(max(NBSEG - 1, 1)));
            vector Q0 = P0;
            int qidx = b0 + j0;
            if (qidx < len(PTS)) Q0 = PTS[qidx];
            float az2 = 6.2831853 * rand(cs * 6.1 + 2.9);
            vector d2 = normalize(set(cos(az2), sin(az2), (rand(cs * 8.3) - 0.4) * 0.8));
            float l2 = blen * (0.30 + 0.25 * rand(cs * 4.3 + 1.1));
            int NS2 = max(NBSEG - 2, 2);

            int c0 = len(PTS);
            vector q = Q0;
            for (int k = 0; k <= NS2; k++) {
                float ku = float(k) / float(NS2);
                q = q + d2 * (l2 / float(NS2))
                      + set(crackle(ku * 3.1 + tNow * 1.9, cs * 2.7 + 0.3),
                            crackle(ku * 2.7 + tNow * 2.3, cs * 3.7 + 1.7),
                            crackle(ku * 2.3 + tNow * 1.1, cs * 5.1 + 2.9)) * l2 * 0.5;
                q.z = clamp(q.z, Z_ROOT - 0.010, Z_MAX);
                q = out_of_gun(q, stand * 2.0);
                push(PTS, q);
            }
            push(START, c0); push(CNT, NS2 + 1);
            push(CTS, tS + ob * dur + (float(j0) / float(NBSEG)) * dur * 0.55);
            push(CDUR, dur * 0.40); push(CWS, wRoot * 0.20 * env);
            push(CPH, cs * 1.71 + 0.9);
        }
    }
}

// ================================================================ muzzle burst
for (int m = 0; m < NMUZ; m++) {
    float ms = float(m);
    float tS = 0.04 + 0.66 * rand(ms * 3.7 + 1.1);
    float dur = 0.030 + 0.025 * rand(ms * 5.1 + 0.3);
    float az = 6.2831853 * rand(ms * 2.9 + 0.7);
    float zz = Z_TIP + 0.004 + 0.020 * rand(ms * 7.3 + 1.9);
    float ztm = clamp(zz, 0.0, BINW * (NBB - 1.0));
    int bim = clamp(int(ztm / BINW), 0, int(NBB) - 2);
    float frm = clamp((ztm - float(bim) * BINW) / BINW, 0.0, 1.0);
    float r0 = lerp(ROF[bim], ROF[bim + 1], frm) + 0.006;
    vector P0 = set(AXIS_X + cos(az) * r0, AXIS_Y + sin(az) * r0, zz);
    vector dirn = normalize(set(cos(az) * (0.4 + 0.9 * rand(ms * 4.1 + 0.5)),
                               sin(az) * (0.4 + 0.9 * rand(ms * 6.7 + 1.3)),
                               0.5 + 0.9 * rand(ms * 8.9 + 2.1)));
    float len = 0.030 + 0.055 * rand(ms * 9.1 + 0.9);
    int NS3 = 5;

    int m0 = len(PTS);
    vector cur = P0;
    for (int k = 0; k <= NS3; k++) {
        float ku = float(k) / float(NS3);
        cur = cur + dirn * (len / float(NS3))
              + set(crackle(ku * 2.9 + tNow * 2.1, ms * 3.1 + 0.2),
                    crackle(ku * 3.3 + tNow * 1.6, ms * 4.3 + 1.4),
                    crackle(ku * 2.1 + tNow * 2.7, ms * 5.7 + 2.6)) * len * 0.45;
        cur.z = clamp(cur.z, Z_TIP - 0.030, Z_MAX);
        push(PTS, cur);
    }
    push(START, m0); push(CNT, NS3 + 1); push(CTS, tS);
    push(CDUR, dur); push(CWS, wRoot * 0.30 * env); push(CPH, ms * 1.37 + 0.4);
}

// ================================================================ emit
for (int i = npoints(0) - 1; i >= 0; i--) removepoint(0, i);

int nchain = len(START);
for (int c = 0; c < nchain; c++) {
    int cnt = CNT[c];
    if (cnt < 2) continue;
    float ts = CTS[c];
    float du = CDUR[c];
    float head = clamp((tNow - ts) / max(du, 1.0e-4), 0.0, 1.0);
    float tailv = clamp(1.0 - (tNow - ts - du) / max(hold, 1.0e-4), 0.0, 1.0);
    tailv = smooth(0.0, 0.25, tailv);
    if (tailv <= 0.0 || head <= 0.0) continue;

    int pr = addprim(0, "poly");
    for (int i = 0; i < cnt; i++) {
        float u = float(i) / float(cnt - 1);
        float behind = 1.0 - smooth(head - 0.09, head + 0.02, u);
        float taper = pow(1.0 - 0.85 * u, 0.7);
        float fl = 1.0 - flick * 0.5 * (1.0 + crackle(u * 2.7 + tNow * 1.9, CPH[c] * 1.7));
        float w = CWS[c] * taper * behind * tailv * fl;
        float hd = 1.0 - clamp(abs(u - head) / 0.16, 0.0, 1.0);
        vector cd = lerp(set(0.16, 0.44, 1.0), set(0.88, 0.95, 1.0), hd);
        // the tube is built around this point with radius w, so the point has to
        // sit w + clearance outside the surface or the tube dips into the gun
        vector P = PTS[START[c] + i];
        P = out_of_gun(P, w * 1.6 + 0.0026);
        int pid = addpoint(0, P);
        setpointattrib(0, "width", pid, max(w, 0.00002));
        setpointattrib(0, "Cd", pid, cd);
        addvertex(0, pr, pid);
    }
}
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
    note("profile_head", [round(v, 4) for v in PROFILE[8:20]])

    old = obj.node(GEO_NAME)
    if old is not None:
        old.destroy()
    geo = obj.createNode("geo", node_name=GEO_NAME)
    geo.moveToGoodPosition()

    gun_ref = geo.createNode("object_merge", "rifle_reference")
    gun_ref.parm("objpath1").set(RIFLE)
    gun_sdf = geo.createNode("vdbfrompolygons", "gun_sdf")
    gun_sdf.setInput(0, gun_ref)
    gun_sdf.parm("voxelsize").set(0.002)
    for pname, val in (("exteriorbandvoxels", 30), ("interiorbandvoxels", 30), ("fillinterior", 1)):
        if gun_sdf.parm(pname) is not None:
            gun_sdf.parm(pname).set(val)

    seed = geo.createNode("line", "seed_line")
    setp(seed, "points", 1)

    gen = geo.createNode("attribwrangle", "gen_lightning")
    gen.parm("class").set("detail")
    add_spares(gen, [
        ("int", "hero_count", "Hero Bolts", 8),
        ("int", "hero_segments", "Hero Segments", 26),
        ("int", "branches_l1", "L1 Forks per Bolt", 3),
        ("int", "branches_l2", "L2 Twigs per Fork", 2),
        ("int", "branch_segments", "Fork Segments", 5),
        ("int", "muzzle_count", "Muzzle Bursts", 20),
        ("float", "root_radius", "Hero Width (m)", 0.0042),
        ("float", "wander", "Wander (rad)", 0.95),
        ("float", "hold", "Hold After Strike", 0.20),
        ("float", "flicker", "Flicker", 0.55),
        ("float", "standoff", "Standoff (m)", 0.0030),
    ])
    gen.parm("snippet").set(fill(VEX_GEN))
    gen.setInput(0, seed)
    gen.setInput(1, gun_sdf)

    tubes = geo.createNode("attribwrangle", "arc_tubes")
    tubes.parm("class").set("detail")
    add_spares(tubes, [("int", "sides", "Tube Sides", 4)])
    tubes.parm("snippet").set(VEX_TUBES)
    tubes.setInput(0, gen)

    assign = geo.createNode("attribwrangle", "assign_electric_material")
    assign.parm("class").set("primitive")
    assign.parm("snippet").set('s@shop_materialpath = "/mat/ElectricArc";')
    assign.setInput(0, tubes)

    # ---- tune the particle detail layer: thinner + fewer so it reads as crackle
    # instead of a blue fog over the hero bolts
    try:
        popobj = hou.node(POP_OBJ)
        if popobj is not None:
            shp = popobj.node("arc_shaping")
            if shp is not None and shp.parm("root_radius") is not None:
                shp.parm("root_radius").set(0.0018)
            src = popobj.node("popnet/source")
            if src is not None and src.parm("constantrate") is not None:
                src.parm("constantrate").setExpression(
                    '150 * pow(__import__("math").sin(3.141592653589793 * '
                    'min(max((hou.frame() - 1.0) / 131.0, 0.0), 1.0)), 2.0)',
                    language=hou.exprLanguage.Python)
            note("pop_detail_tuned", True)
    except Exception:
        report["errors"].append("pop tune: " + traceback.format_exc())

    out = geo.createNode("null", "OUT_Lightning")
    out.setInput(0, assign)
    out.setDisplayFlag(True)
    out.setRenderFlag(True)
    geo.layoutChildren()
    geo.setCurrent(True)

    rows = {}
    for f in (1, 8, 20, 40, 80, 120, 150, 159, 160):
        hou.setFrame(f)
        row = {}
        try:
            gen.cook(force=True)
            hg = gen.geometry()
            row["curve_pts"] = hg.intrinsicValue("pointcount")
            row["curves"] = len(hg.prims())
        except Exception as exc:
            row["gen_error"] = str(exc)[:160]
        row["gen_msgs"] = [e.replace("\n", " ")[:200] for e in gen.errors()][:2]
        try:
            out.cook(force=True)
            og = out.geometry()
            bb = og.boundingBox()
            row["out_pts"] = og.intrinsicValue("pointcount")
            if bb.isValid():
                row["bbox"] = [round(v, 3) for v in list(bb.minvec()) + list(bb.maxvec())]
        except Exception as exc:
            row["out_error"] = str(exc)[:160]
        rows[f] = row
    note("frames", rows)

    diag = {}
    hou.setFrame(80)
    for label, node in (("tubes", tubes), ("assign", assign), ("out", out)):
        try:
            node.cook(force=True)
            g = node.geometry()
            diag[label] = {"pts": g.intrinsicValue("pointcount") if g else 0,
                           "prims": len(g.prims()) if g else 0,
                           "errors": [e.replace("\n", " ")[:220] for e in node.errors()][:2]}
        except Exception as exc:
            diag[label] = {"cook_error": str(exc)[:220],
                           "errors": [e.replace("\n", " ")[:220] for e in node.errors()][:2]}
    note("stage_diag", diag)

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
print("LAYERS_BUILD " + text)
os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
with open(OUT_JSON, "w", encoding="utf-8") as fh:
    fh.write(text)
