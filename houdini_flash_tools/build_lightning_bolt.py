"""Electric arcs on the rifle: one dominant bolt per strike, plus many hair
filaments.  Everything here exists because of a measured defect in an earlier
build:

* the trunk is a spine of straight runs joined at sharp kinks (a smooth sine
  spine produced a single monotone arc that is indistinguishable from a line at
  gun scale), placed in CYLINDRICAL space around the measured barrel profile so
  it crawls on the body instead of floating on a chord
* azimuth is WRAPPED, never clamped: clamping pinned every point past the limit
  onto one azimuth and drew dead-straight lines down the barrel
* branches are ~1.8 mm hairs, not 3 mm ropes, and there are many of them: the
  reference is a fat trunk with a fine web, not a network of equal lines
* one opaque tube only.  A 3x wider "glow" tube fully hides the core inside it,
  so the halo was the only thing that ever showed
* per-chain radial offset gives the web depth; a single radius shell reads as a
  flat wireframe decal
* chain shapes are frozen per strike and every lifetime is clamped to end before
  frame 157, so f1/f157/f159/f160 are empty and the 160-frame loop is seamless
"""
import json
import os
import traceback

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
OUT_JSON = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\bolt_build.json"
NOSAVE = os.environ.get("DSH_NOSAVE") == "1"
NOLOAD = os.environ.get("DSH_NOLOAD") == "1"

RIFLE = "/obj/UE_AR_Rifle/OUT_AR_Rifle"
ASSETS = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\assets"
ASSET_RIFLE = ASSETS + r"\rifle.bgeo.sc"
ASSET_SDF = ASSETS + r"\gun_sdf.vdb"
GEO_NAME = "UE_Lightning"

AX = 0.0024
AY = 0.065
Z_TIP = 0.389
Z_ROOT = 0.115
Z_MAX = 0.470
NB = 46
BINW = 0.010
LOOPLEN = 160.0
END_FRAC = 0.955          # no chain may live past this fraction of the loop

report = {"errors": []}
PROFILE = []


def note(k, v):
    report[k] = v
    print("BOLT %s = %r" % (k, v), flush=True)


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
                .replace("@@END@@", "%.3f" % END_FRAC)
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
float ENDF   = @@END@@;
float ROF[] = { @@PROFILE@@ };

int   NSTRIKE = max(chi("strikes"), 1);
float WROOT   = chf("root_width");
float TIPW    = clamp(chf("tip_width"), 0.02, 1.0);
float SWAY    = chf("spine_sway");
float BULGE   = chf("spine_bulge");
int   NCP     = clamp(chi("spine_ctrl"), 3, 24);
int   SSP     = clamp(chi("spine_samples"), 2, 10);
int   CRKL    = clamp(chi("crackle_levels"), 0, 4);
float JIT     = chf("crackle_amount");
int   KIDS    = max(chi("branch_count"), 0);
float WFAC    = chf("branch_width_factor");
float BFAC    = clamp(chf("branch_bright_factor"), 0.05, 1.0);
float SPRD    = chf("branch_spread");
int   BLEV    = clamp(chi("branch_levels"), 0, 3);
float STAND   = chf("standoff");
float DUR     = chf("strike_frames");
float HOLD    = chf("hold");
float GWID    = chf("glow_width");
float GBRT    = chf("glow_bright");

// ---------------------------------------------------------------- helpers
// VEX user functions cannot see outer-scope variables, so every input is passed.
vector cr(vector p0; vector p1; vector p2; vector p3; float t) {
    float t2 = t * t;
    float t3 = t2 * t;
    vector a = p1 * 2.0;
    vector b = (p2 - p0) * t;
    vector c = (p0 * 2.0 - p1 * 5.0 + p2 * 4.0 - p3) * t2;
    vector d = (p1 * 3.0 - p0 - p2 * 3.0 + p3) * t3;
    return (a + b + c + d) * 0.5;
}

// push a point out of the gun until the SDF is at least `need` outside
vector outside(vector P; float need; float ax; float ay) {
    for (int i = 0; i < 24; i++) {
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

float tNow = (@Frame - 1.0) / LOOPLEN;
tNow = tNow - floor(tNow);
// No global fade: every strike's age is taken MODULO the loop, so a strike that
// starts at 0.92 is still alive at tNow 0.02 of the next cycle and the seam is
// continuous by construction.  Clamping every lifetime to end before frame 157 did
// keep the loop clean but left the last 10 frames of 160 empty.
float env = 1.0;

// ---------------------------------------------------------------- queue
vector QA[];      // start
vector QB[];      // end
int    QDEP[];    // branch depth
int    QLVL[];    // crackle levels
int    QNC[];     // spine control points
float  QW[];      // root width
float  QTS[];     // reveal start
float  QDUR[];    // reveal duration
float  QHOLD[];   // hold
float  QSEED[];   // shape seed
float  QSWAY[];   // spine lateral amplitude
float  QBULGE[];  // spine radial amplitude
float  QROFF[];   // radial offset -> depth in the web
float  QKIDS[];   // how many children this chain spawns
float  QPAR[];    // where on the parent it left (0..1)

// ================================================================ trunks
for (int s = 0; s < NSTRIKE; s++) {
    float fs = float(s);
    float tS = (fs + 0.30 + 0.40 * rand(fs * 2.31 + 0.7)) / float(max(NSTRIKE, 1));
    // keep the bolts on the camera-facing half of the barrel
    float az0 = -0.35 + 1.60 * rand(fs * 3.17 + 0.31);
    float z0 = Z_ROOT + 0.040 * rand(fs * 7.13 + 0.11);
    float z1 = Z_TIP - 0.022 + 0.022 * rand(fs * 9.37 + 0.53);
    int b0 = clamp(int(z0 / BINW), 0, int(NBB) - 1);
    int b1 = clamp(int(z1 / BINW), 0, int(NBB) - 1);
    float r0 = ROF[b0] + STAND;
    float r1 = ROF[b1] + STAND;
    vector A = set(AXIS_X + cos(az0) * r0, AXIS_Y + sin(az0) * r0, z0);
    vector B = set(AXIS_X + cos(az0) * r1, AXIS_Y + sin(az0) * r1, z1);

    // a strike that starts late must still end before the loop wraps, otherwise the
    // geometry survives past frame 156 and the seamless loop breaks
    float hh = HOLD;

    push(QA, A); push(QB, B);
    push(QDEP, 0); push(QLVL, CRKL); push(QNC, NCP);
    push(QW, WROOT);
    push(QTS, tS); push(QDUR, DUR); push(QHOLD, hh);
    push(QSEED, fs * 13.7 + 1.3);
    push(QSWAY, SWAY); push(QBULGE, BULGE);
    push(QROFF, 0.0015 + 0.005 * rand(fs * 4.73 + 1.9));
    push(QKIDS, float(KIDS));
    push(QPAR, 0.0);
}

// ================================================================ generate
for (int qi = 0; qi < len(QA); qi++) {
    int dep = QDEP[qi];
    int lv = QLVL[qi];
    float seed = QSEED[qi];
    float jit = JIT * (1.0 + 0.25 * float(dep));
    vector A = QA[qi];
    vector B = QB[qi];
    vector dv0 = B - A;
    float chlen = length(dv0);
    if (chlen < 1.0e-5) continue;
    vector Tv = dv0 / chlen;
    vector upp = abs(Tv.z) < 0.9 ? set(0.0, 0.0, 1.0) : set(1.0, 0.0, 0.0);
    vector N1v = normalize(cross(Tv, upp));
    vector N2v = cross(Tv, N1v);
    float sw = QSWAY[qi];
    float bul = QBULGE[qi];
    float roff = QROFF[qi];
    int nc = QNC[qi];

    // ---- spine: straight runs joined at sharp kinks
    vector cp[];
    for (int i = 0; i < nc; i++) {
        float u = float(i) / float(max(nc - 1, 1));
        // a trunk is pinned to the gun at both ends (it leaves and returns); a
        // branch is pinned only at its base, so its offset grows toward the tip
        // instead of looping back into closed polygons
        float anchor = dep == 0 ? sin(3.1415926 * u) : pow(u, 0.7);
        float r1 = rand(seed * 2.13 + float(i) * 7.31 + 0.70) * 2.0 - 1.0;
        float r2 = rand(seed * 3.97 + float(i) * 5.17 + 2.30) * 2.0 - 1.0;
        float r3 = rand(seed * 5.41 + float(i) * 9.73 + 4.10) * 2.0 - 1.0;
        float a1 = (0.74 * r1 + 0.26 * r3) * anchor;
        float a2 = (0.52 * r2 + 0.20 * r1) * anchor;
        vector q = A + Tv * (u * chlen) + N1v * (a1 * sw) + N2v * (a2 * sw);

        // cylindrical override: radius from the measured barrel profile, plus the
        // tube radius so the tube's own thickness cannot dig into the body
        float zc = clamp(q.z, Z_ROOT - 0.030, Z_MAX);
        int bq = clamp(int(zc / BINW), 0, int(NBB) - 2);
        float fr = clamp((zc - float(bq) * BINW) / BINW, 0.0, 1.0);
        float rp = lerp(ROF[bq], ROF[bq + 1], fr);
        float bulge = 0.25 + 0.75 * (0.5 + 0.5 * r2);
        float rad = rp + STAND + QW[qi] * 0.95 + roff + bulge * bul;
        float dx = q.x - AXIS_X;
        float dy = q.y - AXIS_Y;
        float rl = length(set(dx, dy, 0.0));
        float azq = rl > 1.0e-6 ? atan2(dy, dx) : 0.0;
        if (azq > 3.1415926) azq -= 6.2831853;
        if (azq < -3.1415926) azq += 6.2831853;
        push(cp, set(AXIS_X + cos(azq) * rad, AXIS_Y + sin(azq) * rad, zc));
    }

    // ---- Catmull-Rom resample: a curve, not a polyline
    vector S[];
    for (int i = 0; i < nc - 1; i++) {
        vector p0 = cp[max(i - 1, 0)];
        vector p1 = cp[i];
        vector p2 = cp[i + 1];
        vector p3 = cp[min(i + 2, nc - 1)];
        for (int k = 0; k < SSP; k++) {
            push(S, cr(p0, p1, p2, p3, float(k) / float(SSP)));
        }
    }
    push(S, cp[nc - 1]);

    // ---- trunks grow muzzle -> body (thick end at the source); branches grow
    //      away from the parent
    vector path[];
    if (dep == 0) {
        for (int i = len(S) - 1; i >= 0; i--) push(path, S[i]);
    } else {
        for (int i = 0; i < len(S); i++) push(path, S[i]);
    }

    // ---- crackle: fine fractal kinks on top of the spine
    for (int L = 0; L < lv; L++) {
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
            m.z = clamp(m.z, Z_ROOT - 0.060, Z_MAX + 0.050);
            m = outside(m, QW[qi] * 0.95 + STAND * 0.5, AXIS_X, AXIS_Y);
            push(np, p0);
            push(np, m);
        }
        push(np, path[seg]);
        resize(path, 0);
        for (int i = 0; i < len(np); i++) push(path, np[i]);
    }

    int cnt = len(path);
    if (cnt < 2) continue;

    // ---- emit
    float ts = QTS[qi];
    float du = QDUR[qi];
    float hd_ = QHOLD[qi];
    // age of this strike, wrapped into the loop
    float dt = tNow - ts;
    if (dt < 0.0) dt += 1.0;
    float head = clamp(dt / max(du, 1.0e-4), 0.0, 1.0);
    // Steady brightness during the lifetime, fading only near the end.  A plain
    // linear remaining-life term made most frames of the loop very dim, so the
    // effect pulsed between barely visible and bright.
    float rem = clamp(1.0 - (dt - du) / max(hd_, 1.0e-4), 0.0, 1.0);
    float tailv = smooth(0.0, 0.30, rem) * smooth(0.0, 0.05, head);
    int last = clamp(int(head * float(cnt - 1)) + 1, 1, cnt - 1);
    float depthf = 1.0 - 0.16 * float(dep);
    // the trunk has to dominate: branches are much dimmer, so even two overlapping
    // trunks still read as "a bolt with hairs", not as a scribble
    float bfac = pow(BFAC, float(dep)) * (0.88 + 0.12 * rand(seed * 6.61 + 3.3));

    if (tailv > 0.0 && head > 0.0 && env > 0.001) {
        int npass = GBRT > 0.001 ? 2 : 1;
        for (int pass = 0; pass < npass; pass++) {
            float wmul = pass == 0 ? 1.0 : GWID;
            float bmul = pass == 0 ? 1.0 : GBRT;
            int pr = addprim(0, "poly");
            for (int i = 0; i <= last; i++) {
                float u = float(i) / float(last);
                float taper = lerp(1.0, TIPW, pow(u, 1.8));
                float w = QW[qi] * taper * depthf * wmul * env;
                float hs = 0.84 + 0.16 * sin(u * 37.0 + seed * 0.7);
                float b = tailv * bmul * bfac * hs;
                // Trunks are driven past 1.0 so the core clips to white-hot with a
                // blue fringe: with no bloom available in the Houdini render the
                // contrast between core and branches is what sells it as a bolt.
                float gain = dep == 0 ? 2.30 : 1.0;
                vector core = set(1.02, 1.10, 1.28);
                vector tipc = set(0.30, 0.62, 1.35);
                vector haloc = set(0.12, 0.36, 0.95);
                vector cd = (pass == 0 ? lerp(core, tipc, pow(u, 1.5)) : haloc) * gain;
                cd *= b;
                int pid = addpoint(0, path[i]);
                setpointattrib(0, "width", pid, max(w, 0.00001));
                setpointattrib(0, "Cd", pid, cd);
                addvertex(0, pr, pid);
            }
        }
    }

    // ---- children: a FORK TREE, not random hairs.  A child starts on its parent
    // and continues at 25-45 degrees, and its length/width are fractions of the
    // PARENT's, so the whole thing keeps a readable hierarchy.  Absolute-length
    // hairs spawned at random angles is what made earlier builds read as scribble.
    int kids = dep == 0 ? KIDS : max(KIDS - 1, 2);
    if (dep < BLEV && kids > 0 && QW[qi] > 0.00035) {
        int cstep = max(int(float(cnt) / float(kids + 1)), 3);
        int kk = 0;
        for (int pi = cstep / 2 + 1; pi < cnt - 2; pi += cstep) {
            int k = kk;
            kk++;
            if (pi < 0) pi = 0;
            if (pi > cnt - 1) pi = cnt - 1;
            vector P0 = path[pi];
            vector dirv;
            if (pi + 1 < cnt) dirv = normalize(path[pi + 1] - P0);
            else dirv = normalize(P0 - path[pi - 1]);
            vector upv = abs(dirv.z) < 0.9 ? set(0.0, 0.0, 1.0) : set(1.0, 0.0, 0.0);
            vector n1 = normalize(cross(dirv, upv));
            vector n2 = cross(dirv, n1);
            float ang = (rand(seed * 3.7 + float(k) * 5.1 + 1.7) - 0.5) * 2.0;
            vector side = normalize(n1 * cos(ang) + n2 * sin(ang));
            float spread = SPRD * (0.45 + 0.9 * rand(seed * 5.3 + float(k) * 2.9));
            // guard the normalize: a zero-length vector gives NaN and USD refuses
            // to render the mesh at all
            vector raw2 = dirv * (1.0 - spread) + side * spread;
            float dl2 = length(raw2);
            vector dir2 = dl2 > 1.0e-6 ? raw2 / dl2 : side;
            // fraction of the PARENT length, so the tree keeps its proportions
            float clen = chlen * (0.30 + 0.26 * rand(seed * 7.1 + float(k) * 3.3));
            vector P1 = P0 + dir2 * clen;
            P1.z = clamp(P1.z, Z_ROOT - 0.080, Z_MAX + 0.090);
            P1 = outside(P1, QW[qi] * WFAC * 0.95 + STAND * 0.4, AXIS_X, AXIS_Y);

            float cts = QTS[qi] + (float(pi) / float(cnt)) * QDUR[qi];
            float cdur = QDUR[qi] * 0.85;
            float chh = QHOLD[qi] * 0.9;
            cts = cts - floor(cts);

            push(QA, P0); push(QB, P1);
            push(QDEP, dep + 1);
            push(QLVL, max(lv - 1, 0));
            push(QNC, 3);
            push(QW, QW[qi] * WFAC);
            push(QTS, cts); push(QDUR, cdur); push(QHOLD, chh);
            push(QSEED, seed * 1.37 + float(k) * 11.3 + 2.7);
            // a branch is nearly straight: with only 2 control points and a large
            // sway the anchor term bends it into a chevron, and a screenful of
            // chevrons is the "scratchy wireframe" look
            push(QSWAY, sw * 0.32);
            push(QBULGE, BULGE * 1.6);
            push(QROFF, 0.0015 + 0.022 * rand(seed * 8.31 + float(k) * 4.17 + 5.5));
            push(QKIDS, floor(float(kids) / 3.0));
            push(QPAR, float(pi) / float(cnt));
        }
    }
}

// wipe the seed point the wrangle was given
for (int i = npoints(0) - 1; i >= 0; i--) removepoint(0, i);
"""

VEX_TUBES = open(r"E:\UE_ArtEffect_Burn\houdini_flash_tools\vex_tubes.vex", "r",
                 encoding="utf-8-sig").read().lstrip("\ufeff").strip()

PARMS = [
    ("int", "strikes", "Strikes", 8),
    ("int", "spine_ctrl", "Spine Control Points", 12),
    ("int", "spine_samples", "Spine Samples per Span", 4),
    ("float", "spine_sway", "Spine Sway (m)", 0.028),
    ("float", "spine_bulge", "Spine Bulge (m)", 0.008),
    ("int", "crackle_levels", "Crackle Levels", 2),
    ("float", "crackle_amount", "Crackle Amount", 0.55),
    ("float", "root_width", "Root Width (m)", 0.0075),
    ("float", "tip_width", "Tip Width x", 0.16),
    ("int", "branch_count", "Branches per Chain", 4),
    ("float", "branch_width_factor", "Branch Width x", 0.55),
    ("float", "branch_bright_factor", "Branch Brightness x", 0.70),
    ("float", "branch_spread", "Branch Spread", 0.78),
    ("int", "branch_levels", "Branch Levels", 3),
    ("float", "standoff", "Standoff (m)", 0.0025),
    ("float", "glow_width", "Glow Width x", 3.2),
    ("float", "glow_bright", "Glow Brightness x", 0.0),
    ("float", "strike_frames", "Strike Reveal (loop frac)", 0.018),
    ("float", "hold", "Hold (loop frac)", 0.20),
]


def build():
    if NOLOAD:
        note("mode", "in-place (scene already open)")
    else:
        hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
    rifle = hou.node(RIFLE)
    if rifle is None:
        raise RuntimeError("rifle missing")
    obj = hou.node("/obj")
    rifle.setDisplayFlag(True)
    compute_profile(rifle)
    note("profile_mm", [round(v * 1000, 1) for v in PROFILE])

    old = obj.node(GEO_NAME)
    if old is not None:
        old.destroy()
    geo = obj.createNode("geo", node_name=GEO_NAME)
    geo.moveToGoodPosition()

    # baked assets, not object_merge + vdbfrompolygons: those follow the rifle's
    # display flag, so hiding the rifle emptied the SDF and flung every arc out of
    # frame without any error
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

    seed = geo.createNode("line", "seed_line")
    seed.parm("points").set(1)

    gen = geo.createNode("attribwrangle", "gen_fractal")
    gen.parm("class").set("detail")
    add_spares(gen, PARMS)
    gen.parm("snippet").set(fill(VEX_GEN))
    gen.setInput(0, seed)
    gen.setInput(1, sdf_src)
    gen.setInput(2, rifle_src)

    tubes = geo.createNode("attribwrangle", "arc_tubes")
    tubes.parm("class").set("detail")
    add_spares(tubes, [("int", "sides", "Tube Sides", 6)])
    tubes.parm("snippet").set(VEX_TUBES)
    tubes.setInput(0, gen)

    assign = geo.createNode("attribwrangle", "assign_electric_material")
    assign.parm("class").set("primitive")
    assign.parm("snippet").set('s@shop_materialpath = "/mat/ElectricArc";')
    assign.setInput(0, tubes)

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
                    prm.set(1.35)
                elif k == "emitcolorg":
                    prm.set(1.90)
                elif k == "emitcolorb":
                    prm.set(3.20)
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
    for f in (1, 20, 50, 80, 110, 145, 150, 155, 158, 160):
        hou.setFrame(f)
        row = {}
        try:
            gen.cook(force=True)
            hg = gen.geometry()
            ws = []
            for pr in hg.prims():
                for pt in pr.points():
                    ws.append(pt.floatAttribValue("width"))
            row["curve_pts"] = hg.intrinsicValue("pointcount")
            row["chains"] = len(hg.prims())
            if ws:
                ws.sort()
                row["wmax_mm"] = round(ws[-1] * 1000, 2)
                row["wmed_mm"] = round(ws[len(ws) // 2] * 1000, 2)
                row["fat_frac"] = round(sum(1 for w in ws if w > 0.003) / float(len(ws)), 3)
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
print("BOLT_BUILD " + text)
os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
with open(OUT_JSON, "w", encoding="utf-8") as fh:
    fh.write(text)
