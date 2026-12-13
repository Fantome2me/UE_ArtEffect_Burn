"""Spine + crackle lightning generator (replaces the pure midpoint-displacement one).

Two measured defects in the previous build:

  1. the trunk was a straight chord whose only deviation came from midpoint
     displacement at every scale, so the result was self-similar zigzag that read
     as straight crossing needles
  2. measured tube width had a max of 0.5 mm - the 3.4 mm trunk never actually
     appeared, everything visible was a deep thin branch

Fix 1: the path is now built in two stages.
  a. a SMOOTH spine: control points placed one by one along the chord, offset
     laterally by a sum of low-frequency sinusoids, then resampled with a
     Catmull-Rom spline  -> the large sinuous wander of a real bolt
  b. midpoint displacement on top of that spine with only 1-2 levels
     -> the fine crackle, at a scale the tube radius can actually show
Because (b) starts from points ~4 mm apart, its offsets are ~2 mm and ~1 mm: the
big shape stays smooth, only the edge crackles.

Fix 2: the trunk is placed in CYLINDRICAL space around the barrel. Its radius is
read from the measured 46-bin barrel profile, so it rides the handguard and dives
onto the exposed barrel at the muzzle instead of floating on a straight chord.
The trunk grows muzzle -> body (electrical, thick at the source) and converges
into a tight pinch at the muzzle, which is what makes the bolt look anchored.

Everything else from the loop-safe build is kept: per-chain frozen shape, reveal
head, lifetime clamped to end before frame 157, zero geometry at f1/f159/f160.
"""
import json
import os
import traceback

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
OUT_JSON = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\spine_build.json"
NOSAVE = os.environ.get("DSH_NOSAVE") == "1"
# DSH_NOLOAD=1: build into the scene that is already open (used when injecting
# into the live GUI, so the Python Shell pane is not destroyed by a reload and
# the timeline immediately shows the new effect)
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

report = {"errors": []}
PROFILE = []


def note(k, v):
    report[k] = v
    print("SPINE %s = %r" % (k, v), flush=True)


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
int   LVL     = clamp(chi("subdiv_levels"), 0, 4);
int   BLEV    = clamp(chi("branch_levels"), 0, 3);
int   KIDS    = max(chi("children"), 0);
float WROOT   = chf("root_width");
float WFAC    = chf("branch_width_factor");
float JIT     = chf("jitter");
float SPRD    = chf("branch_spread");
float STAND   = chf("standoff");
float SWAY    = chf("spine_sway");
float BULGE   = chf("spine_bulge");
int   NCP     = clamp(chi("spine_ctrl"), 3, 20);
int   SSP     = clamp(chi("spine_samples"), 2, 12);
float GWID    = chf("glow_width");
float GBRT    = chf("glow_bright");
float DUR     = chf("strike_frames");
float HOLD    = chf("hold");
float TIPW    = clamp(chf("tip_width"), 0.02, 1.0);

// ---------------------------------------------------------------- helpers
// Catmull-Rom point.  Takes every input explicitly: VEX user functions cannot
// see outer-scope variables.
vector cr(vector p0; vector p1; vector p2; vector p3; float t) {
    float t2 = t * t;
    float t3 = t2 * t;
    vector a = p1 * 2.0;
    vector b = (p2 - p0) * t;
    vector c = (p0 * 2.0 - p1 * 5.0 + p2 * 4.0 - p3) * t2;
    vector d = (p1 * 3.0 - p0 - p2 * 3.0 + p3) * t3;
    return (a + b + c + d) * 0.5;
}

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

float tNow = (@Frame - 1.0) / LOOPLEN;
tNow = tNow - floor(tNow);
float env = smooth(0.0, 0.05, tNow) * (1.0 - smooth(0.95, 1.0, tNow));

// ---------------------------------------------------------------- queue
vector QA[];      // start (body side for trunks)
vector QB[];      // end   (muzzle side for trunks)
int    QLVL[];    // midpoint levels added on top of the spine
int    QDEP[];    // branch depth
float  QW[];      // root width
float  QTS[];     // strike start
float  QDUR[];    // reveal duration
float  QHOLD[];   // hold
float  QSEED[];   // shape seed
float  QHUG[];    // spine placed in cylindrical space round the barrel
float  QSWAY[];   // spine lateral amplitude (m)
float  QBULGE[];  // spine radial amplitude (m)
float  QROFF[];   // per-chain radial offset (m) -> depth in the web
int    QNC[];     // spine control point count
float  QPAR[];    // arrival offset along the parent (0..1)

// ================================================================ trunk queue
for (int s = 0; s < NSTRIKE; s++) {
    float fs = float(s);
    float tS = 0.012 + 0.72 * (fs / float(max(NSTRIKE, 1))) + 0.018 * rand(fs * 2.31 + 0.7);
    float az0 = (rand(fs * 3.17 + 0.31) - 0.5) * 2.0;
    float z0 = Z_ROOT + 0.045 * rand(fs * 7.13 + 0.11);
    float z1 = Z_TIP - 0.030 + 0.030 * rand(fs * 9.37 + 0.53);

    // radius of the barrel at both ends, from the measured profile
    int b0 = clamp(int(z0 / BINW), 0, int(NBB) - 1);
    int b1 = clamp(int(z1 / BINW), 0, int(NBB) - 1);
    float r0 = ROF[b0] + STAND;
    float r1 = ROF[b1] + STAND;
    vector A = set(AXIS_X + cos(az0) * r0, AXIS_Y + sin(az0) * r0, z0);
    vector B = set(AXIS_X + cos(az0) * r1, AXIS_Y + sin(az0) * r1, z1);

    // never let a strike live past the end of the loop: hold 0.30 with a late tS
    // ran the geometry over frames 159-160 and broke the seamless loop
    float hh = HOLD;
    if (tS + DUR + hh > 0.955) hh = max(0.955 - tS - DUR, 0.02);

    push(QA, A); push(QB, B);
    push(QLVL, LVL); push(QDEP, 0);
    push(QW, WROOT); push(QTS, tS); push(QDUR, DUR); push(QHOLD, hh);
    push(QSEED, fs * 13.7 + 1.3);
    push(QHUG, 1.0);
    push(QSWAY, SWAY); push(QBULGE, BULGE); push(QNC, NCP);
    push(QROFF, 0.0015 + 0.006 * rand(fs * 4.73 + 1.9));
    push(QPAR, 0.0);
}

// ================================================================ generate
for (int qi = 0; qi < len(QA); qi++) {
    int lv = QLVL[qi];
    float seed = QSEED[qi];
    float jit = JIT * (1.0 + 0.30 * float(QDEP[qi]));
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
    int nc = QNC[qi];

    float ph1 = rand(seed * 1.11 + 0.30) * 6.2831853;

    // ---- stage A: spine of straight runs joined at kinks
    vector cp[];
    for (int i = 0; i < nc; i++) {
        float u = float(i) / float(max(nc - 1, 1));
        // A trunk is pinned to the gun at BOTH ends (it leaves and comes back); a
        // branch is pinned only where it leaves its parent, so its offset grows
        // toward the tip instead of looping back and forming closed rectangles.
        float anchor = QDEP[qi] == 0 ? sin(3.1415926 * u) : pow(u, 0.7);
        // INDEPENDENT offset per control point.  A smooth low-frequency sine gave
        // one shallow monotone arc, which at gun scale is indistinguishable from a
        // straight line.  Lightning is long straight runs meeting at sharp kinks,
        // so the offsets have to be uncorrelated from point to point.
        float r1 = rand(seed * 2.13 + float(i) * 7.31 + 0.70) * 2.0 - 1.0;
        float r2 = rand(seed * 3.97 + float(i) * 5.17 + 2.30) * 2.0 - 1.0;
        float r3 = rand(seed * 5.41 + float(i) * 9.73 + 4.10) * 2.0 - 1.0;
        float a1 = (0.74 * r1 + 0.26 * r3) * anchor;
        float a2 = (0.52 * r2 + 0.20 * r1) * anchor;
        vector q = A + Tv * (u * chlen) + N1v * (a1 * sw) + N2v * (a2 * sw);

        if (QHUG[qi] > 0.5) {
            // cylindrical override: radius comes from the measured barrel profile,
            // plus the tube radius, so the tube's own thickness cannot clip
            float zc = clamp(q.z, Z_ROOT - 0.030, Z_MAX);
            int bq = clamp(int(zc / BINW), 0, int(NBB) - 2);
            float fr = clamp((zc - float(bq) * BINW) / BINW, 0.0, 1.0);
            float rp = lerp(ROF[bq], ROF[bq + 1], fr);
            float bulge = 0.25 + 0.75 * (0.5 + 0.5 * r2);
            float rad = rp + STAND + QW[qi] * 0.95 + QROFF[qi] + bulge * bul;
            float dx = q.x - AXIS_X;
            float dy = q.y - AXIS_Y;
            float rl = length(set(dx, dy, 0.0));
            float azq = rl > 1.0e-6 ? atan2(dy, dx) : 0.0;
            // azimuth is PERIODIC: wrap it.  Clamping instead pins every point that
            // runs past the limit onto one azimuth, which draws a dead-straight
            // line down the barrel and is a big part of the "wireframe" look.
            if (azq > 3.1415926) azq -= 6.2831853;
            if (azq < -3.1415926) azq += 6.2831853;
            q = set(AXIS_X + cos(azq) * rad, AXIS_Y + sin(azq) * rad, zc);
        }
        push(cp, q);
    }

    // ---- stage A2: Catmull-Rom resample -> the path is a curve, not a polyline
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

    // ---- trunks grow muzzle -> body, branches grow away from the parent
    vector path[];
    if (QDEP[qi] == 0) {
        for (int i = len(S) - 1; i >= 0; i--) push(path, S[i]);
    } else {
        for (int i = 0; i < len(S); i++) push(path, S[i]);
    }

    // ---- stage B: fractal crackle on top of the spine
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
            m.z = clamp(m.z, Z_ROOT - 0.050, Z_MAX + 0.040);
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

    // ---- emit: core + glow shell
    float ts = QTS[qi];
    float du = QDUR[qi];
    float hd_ = QHOLD[qi];
    float head = clamp((tNow - ts) / max(du, 1.0e-4), 0.0, 1.0);
    float tailv = clamp(1.0 - (tNow - ts - du) / max(hd_, 1.0e-4), 0.0, 1.0);
    tailv = smooth(0.0, 0.22, tailv);
    int last = clamp(int(head * float(cnt - 1)) + 1, 1, cnt - 1);
    float depthf = 1.0 - 0.20 * float(QDEP[qi]);

    if (tailv > 0.0 && head > 0.0 && env > 0.001) {
        // No glow shell: an opaque tube 3.2x wider completely HIDES the core
        // inside it, so the "halo" was the only thing that ever showed. One tube
        // with a bright colour; the real bloom comes from Unreal's post process.
        int npass = GBRT > 0.001 ? 2 : 1;
        for (int pass = 0; pass < npass; pass++) {
            float wmul = pass == 0 ? 1.0 : GWID;
            float bmul = pass == 0 ? 1.0 : GBRT;
            int pr = addprim(0, "poly");
            for (int i = 0; i <= last; i++) {
                float u = float(i) / float(last);
                // stay fat for most of the run, then come to a point: the linear
                // taper made the back half a 0.7 mm hair that never showed up
                float taper = lerp(1.0, TIPW, pow(u, 1.8));
                float w = QW[qi] * taper * depthf * wmul * env;
                float hs = 0.82 + 0.18 * sin(u * 41.0 + seed * 0.7);
                // deeper branches are dimmer: uniform brightness is what made the
                // web look like drawn vectors rather than one bolt with children
                float b = tailv * bmul * depthf * hs
                          * (1.0 - 0.26 * float(QDEP[qi]))
                          * (0.85 + 0.15 * rand(seed * 6.61 + 3.3));
                vector core = set(0.96, 0.99, 1.0);
                vector tipc = set(0.34, 0.62, 1.0);
                vector haloc = set(0.12, 0.36, 0.95);
                vector cd = pass == 0 ? lerp(core, tipc, pow(u, 1.4)) : haloc;
                cd *= b;
                int pid = addpoint(0, path[i]);
                setpointattrib(0, "width", pid, max(w, 0.00001));
                setpointattrib(0, "Cd", pid, cd);
                addvertex(0, pr, pid);
            }
        }
    }

    // ---- children
    if (QDEP[qi] < BLEV && KIDS > 0 && QW[qi] > 0.00025) {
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
            float clen = (0.016 + 0.038 * rand(seed * 7.1 + float(k) * 3.3))
                         * pow(0.85, float(QDEP[qi]));
            vector P1 = P0 + dir2 * clen;
            P1.z = clamp(P1.z, Z_ROOT - 0.080, Z_MAX + 0.090);
            P1 = outside(P1, STAND * 0.6, AXIS_X, AXIS_Y);

            float cts = QTS[qi] + (float(pi) / float(cnt)) * QDUR[qi];
            float cdur = QDUR[qi] * 0.8;
            float chh = QHOLD[qi] * 0.85;
            if (cts + cdur + chh > 0.955) chh = max(0.955 - cts - cdur, 0.02);

            push(QA, P0); push(QB, P1);
            push(QLVL, max(lv - 1, 0));
            push(QDEP, QDEP[qi] + 1);
            push(QW, QW[qi] * WFAC);
            push(QTS, cts);
            push(QDUR, cdur);
            push(QHOLD, chh);
            push(QSEED, seed * 1.37 + float(k) * 11.3 + 2.7);
            // branches hug the weapon too: free-flying branches read as detached
            // sparks, and the cylindrical override keeps them crawling on the body
            push(QHUG, 1.0);
            push(QSWAY, sw * 0.85); push(QBULGE, BULGE * 2.2); push(QNC, 4);
            // different radius per branch: everything on one radius shell reads as
            // a flat wireframe decal instead of a web with depth
            push(QROFF, 0.0015 + 0.030 * rand(seed * 8.31 + float(k) * 4.17 + 5.5));
            push(QPAR, float(pi) / float(cnt));
        }
    }
}

// wipe the seed point
for (int i = npoints(0) - 1; i >= 0; i--) removepoint(0, i);
"""

VEX_TUBES = open(r"E:\UE_ArtEffect_Burn\houdini_flash_tools\vex_tubes.vex", "r",
                 encoding="utf-8-sig").read().lstrip("\ufeff").strip()

PARMS = [
    ("int", "strikes", "Strikes", 6),
    ("int", "subdiv_levels", "Crackle Levels", 2),
    ("int", "branch_levels", "Branch Levels", 2),
    ("int", "children", "Children per Channel", 6),
    ("float", "root_width", "Root Width (m)", 0.0050),
    ("float", "branch_width_factor", "Branch Width x", 0.55),
    ("float", "jitter", "Crackle Amount", 0.55),
    ("float", "branch_spread", "Branch Spread", 0.72),
    ("float", "standoff", "Standoff (m)", 0.0025),
    ("float", "spine_sway", "Spine Sway (m)", 0.030),
    ("float", "spine_bulge", "Spine Bulge (m)", 0.008),
    ("int", "spine_ctrl", "Spine Control Points", 14),
    ("int", "spine_samples", "Spine Samples per Span", 4),
    ("float", "glow_width", "Glow Width x", 3.2),
    ("float", "glow_bright", "Glow Brightness x", 0.0),
    ("float", "strike_frames", "Strike Reveal (loop frac)", 0.020),
    ("float", "hold", "Hold (loop frac)", 0.30),
    ("float", "tip_width", "Tip Width x", 0.16),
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
                    prm.set(1.30)
                elif k == "emitcolorg":
                    prm.set(1.85)
                elif k == "emitcolorb":
                    prm.set(3.10)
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
    for f in (1, 20, 50, 80, 110, 145, 157, 159, 160):
        hou.setFrame(f)
        row = {}
        try:
            gen.cook(force=True)
            hg = gen.geometry()
            row["curve_pts"] = hg.intrinsicValue("pointcount")
            ws = []
            zs = []
            for pr in hg.prims():
                for pt in pr.points():
                    ws.append(pt.floatAttribValue("width"))
                    zs.append(pt.position()[2])
            if ws:
                ws.sort()
                row["wmax_mm"] = round(ws[-1] * 1000, 2)
                row["wp99_mm"] = round(ws[int(len(ws) * 0.99)] * 1000, 2)
                row["wmed_mm"] = round(ws[len(ws) // 2] * 1000, 2)
                row["fat_frac"] = round(sum(1 for w in ws if w > 0.0018) / float(len(ws)), 3)
                row["z"] = [round(min(zs), 3), round(max(zs), 3)]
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
print("SPINE_BUILD " + text)
os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
with open(OUT_JSON, "w", encoding="utf-8") as fh:
    fh.write(text)
