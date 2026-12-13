"""Layered lightning v2 - surface snapping + afterglow trail layer.

What changed vs v1, and why (all from the reference tutorials):

1. SURFACE SNAP. v1 placed the bolts on a circular sheath around the barrel
   axis, so they leapt in big chords over the gun. Now every point is snapped to
   the real outermost surface hit by a ray from the axis (intersect_all), plus a
   small offset. That is the reference's "obstacle avoidance / clearance" and it
   is what makes the arc wrap the handguard instead of hovering over it.

2. AFTERGLOW (the reference's "trail" episode). Each hero also emits a
   perturbed, thinner copy that appears as the main strike finishes and lingers
   twice as long: the residual filament layer.

3. CLIPPING. out_of_gun() now falls back to a radial direction when the SDF
   gradient degenerates, and the emit stage offsets each point by its own tube
   radius, so the tube surface - not just the centreline - clears the mesh.
"""
import json
import os
import traceback

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
OUT_JSON = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\layers_v2_build.json"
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
    print("L2 %s = %r" % (k, v), flush=True)


def setp(node, name, value):
    p = node.parm(name)
    if p is None:
        return False
    try:
        p.set(value)
        return True
    except Exception:
        return False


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
// ================================================================ constants
float AXIS_X = @@AX@@;
float AXIS_Y = @@AY@@;
float Z_ROOT = @@ZROOT@@;
float Z_TIP  = @@ZTIP@@;
float Z_MAX  = @@ZMAX@@;
float BINW   = @@BINW@@;
float NBB    = @@NB@@;
float LOOPLEN = @@LOOP@@;
float ROF[] = { @@PROFILE@@ };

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
float snap  = chf("surface_snap");
float trailw = chf("trail_width");

// ================================================================ helpers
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

// outermost surface radius along one azimuth, from the barrel axis outward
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

// push a point out of the gun; falls back to the radial direction when the SDF
// gradient degenerates (that degenerate case left a few verts clipping before)
vector out_of_gun(vector P; float need; float ax; float ay) {
    for (int i = 0; i < 30; i++) {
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

// ================================================================ time
float tNow = (@Frame - 1.0) / LOOPLEN;
tNow = tNow - floor(tNow);
float env = smooth(0.0, 0.11, tNow) * (1.0 - smooth(0.88, 1.0, tNow));

// chain buffers
vector PTS[];
int    START[];
int    CNT[];
float  CTS[];
float  CDUR[];
float  CWS[];
float  CPH[];
float  CHOLD[];

// ================================================================ heroes
for (int h = 0; h < NHERO; h++) {
    float hs = float(h);
    float tS  = 0.020 + 0.66 * (hs / float(max(NHERO, 1))) + 0.022 * rand(hs * 2.31 + 0.7);
    float dur = 0.012 + 0.012 * rand(hs * 4.13 + 1.9);

    // one bolt is the dominant straight strike, the rest wander
    float heroLead = (h == 0) ? 0.35 : 1.0;
    float wnd = wander * heroLead;

    // Keep the bolts on the camera side of the barrel. A bolt whose azimuth lands
    // on the far side is completely hidden by the gun body, which is exactly why
    // only the muzzle (thin, nothing to hide behind) ever showed anything.
    float az0 = (rand(hs * 3.17 + 0.31) - 0.5) * 3.0;        // +-86 deg around +X
    float az1 = az0 + (rand(hs * 5.71 + 2.03) - 0.5) * 0.9 * heroLead;
    float z0 = Z_ROOT + 0.030 * rand(hs * 7.13 + 0.11);
    float z1 = Z_TIP - 0.014 + 0.026 * rand(hs * 9.37 + 0.53);

    int s0 = len(PTS);
    vector sp[];
    for (int s = 0; s <= NSEG; s++) {
        float u = float(s) / float(NSEG);
        float zz = lerp(z0, z1, u) + 0.010 * crackle(u * 2.7, hs * 1.9 + 0.4);
        zz = clamp(zz, Z_ROOT - 0.010, Z_MAX);
        float az = lerp(az0, az1, u) + crackle(u * 1.15, hs * 0.77 + 0.13) * wnd;

        // fallback radius from the measured silhouette profile
        float zt = clamp(zz, 0.0, BINW * (NBB - 1.0));
        int bi = clamp(int(zt / BINW), 0, int(NBB) - 2);
        float fr = clamp((zt - float(bi) * BINW) / BINW, 0.0, 1.0);
        float prof_r = lerp(ROF[bi], ROF[bi + 1], fr);

        // snap to the real surface, then stand off by a small varying amount
        float rs = surf_r(zz, az, AXIS_X, AXIS_Y, prof_r);
        float off = lerp(0.0035, 0.0100, abs(crackle(u * 3.1, hs * 2.3 + 1.1)));
        float rr = lerp(prof_r, rs, snap) + off;
        vector P = set(AXIS_X + cos(az) * rr, AXIS_Y + sin(az) * rr, zz);
        P = out_of_gun(P, stand, AXIS_X, AXIS_Y);
        push(PTS, P);
        push(sp, P);
    }
    push(START, s0); push(CNT, len(sp)); push(CTS, tS); push(CDUR, dur);
    float hh0 = hold;
    if (tS + dur + hh0 > 0.965) hh0 = max(0.965 - tS - dur, 0.02);
    push(CWS, wRoot * env); push(CPH, hs * 0.61 + 0.2); push(CHOLD, hh0);

    // ------------------------------------------------ afterglow filament layer
    int g0 = len(PTS);
    int gcnt = 0;
    for (int s = 0; s <= NSEG; s++) {
        float u = float(s) / float(NSEG);
        vector P = sp[s];
        vector away = set(P.x - AXIS_X, P.y - AXIS_Y, 0.0);
        float al = length(away);
        away = al > 1.0e-6 ? away / al : set(0.0, 0.0, 1.0);
        float wob = 0.004 * crackle(u * 4.3, hs * 5.7 + 3.3);
        P += away * (0.006 + wob);
        P += set(crackle(u * 3.7, hs * 6.1 + 1.9),
                 crackle(u * 4.1, hs * 7.3 + 0.7),
                 0.0) * 0.006;
        push(PTS, P);
        gcnt++;
    }
    push(START, g0); push(CNT, gcnt); push(CTS, tS + dur * 0.85);
    float hg0 = hold * 2.4;
    float tgs = tS + dur * 0.85;
    if (tgs + dur * 1.20 + hg0 > 0.968) hg0 = max(0.968 - tgs - dur * 1.20, 0.02);
    push(CDUR, dur * 1.60); push(CWS, wRoot * trailw * env);
    push(CPH, hs * 1.41 + 2.2); push(CHOLD, hg0);

    // ---------------------------------------------------------- L1 forks
    for (int b = 0; b < NL1; b++) {
        float bs = hs * 0.37 + float(b) * 1.91 + 0.11;
        int i0 = 1 + int(rand(bs * 2.7 + 0.3) * float(NSEG - 2));
        if (i0 < 0) i0 = 0;
        if (i0 >= len(sp)) i0 = len(sp) - 1;
        float ob = float(i0) / float(NSEG);
        vector P0 = sp[i0];

        // forks leave the surface: start on it, drift outward along the branch
        vector away0 = set(P0.x - AXIS_X, P0.y - AXIS_Y, 0.0);
        float al0 = length(away0);
        away0 = al0 > 1.0e-6 ? away0 / al0 : set(0.0, 0.0, 1.0);
        float az = 6.2831853 * rand(bs * 5.3 + 1.7);
        vector tangd = set(cos(az), sin(az), 0.0);
        vector dirn = normalize(away0 * 0.55 + tangd * 0.75
                                + set(0.0, 0.0, (rand(bs * 7.1 + 0.9) - 0.40) * 1.1));
        float blen = (0.022 + 0.055 * rand(bs * 3.9 + 2.2)) * (1.0 - 0.45 * ob);

        int b0 = len(PTS);
        int bcnt = 0;
        vector cur = P0;
        for (int k = 0; k <= NBSEG; k++) {
            float ku = float(k) / float(NBSEG);
            vector stepv = dirn * (blen / float(NBSEG));
            stepv += set(crackle(ku * 3.1, bs * 2.3 + 0.7),
                         crackle(ku * 3.4, bs * 3.1 + 1.3),
                         crackle(ku * 2.7, bs * 4.7 + 2.1)) * blen * 0.55;
            cur = cur + stepv;
            cur.z = clamp(cur.z, Z_ROOT - 0.010, Z_MAX);
            cur = out_of_gun(cur, stand * 1.6, AXIS_X, AXIS_Y);
            push(PTS, cur);
            bcnt++;
        }
        push(START, b0); push(CNT, bcnt); push(CTS, tS + ob * dur);
        push(CDUR, dur * 0.55); push(CWS, wRoot * 0.60 * env);
        float hb0 = hold * 1.2;
        float tbs = tS + ob * dur;
        if (tbs + dur * 0.55 + hb0 > 0.965) hb0 = max(0.965 - tbs - dur * 0.55, 0.02);
        push(CPH, bs * 1.13 + 0.5); push(CHOLD, hb0);

        // ------------------------------------------------------ L2 twigs
        for (int c = 0; c < NL2; c++) {
            float cs = bs * 1.7 + float(c) * 2.53 + 0.41;
            int j0 = 1 + int(rand(cs * 3.1 + 0.6) * float(max(NBSEG - 1, 1)));
            int qidx = b0 + j0;
            vector Q0 = qidx < len(PTS) ? PTS[qidx] : P0;
            float az2 = 6.2831853 * rand(cs * 6.1 + 2.9);
            vector d2 = normalize(set(cos(az2) * 0.9, sin(az2) * 0.9,
                                     (rand(cs * 8.3) - 0.4) * 0.9));
            float l2 = blen * (0.28 + 0.24 * rand(cs * 4.3 + 1.1));
            int NS2 = max(NBSEG - 2, 2);

            int c0 = len(PTS);
            vector q = Q0;
            for (int k = 0; k <= NS2; k++) {
                float ku = float(k) / float(NS2);
                q = q + d2 * (l2 / float(NS2))
                      + set(crackle(ku * 3.1, cs * 2.7 + 0.3),
                            crackle(ku * 2.7, cs * 3.7 + 1.7),
                            crackle(ku * 2.3, cs * 5.1 + 2.9)) * l2 * 0.6;
                q.z = clamp(q.z, Z_ROOT - 0.010, Z_MAX);
                q = out_of_gun(q, stand * 1.4, AXIS_X, AXIS_Y);
                push(PTS, q);
            }
            push(START, c0); push(CNT, NS2 + 1);
            push(CTS, tS + ob * dur + (float(j0) / float(NBSEG)) * dur * 0.55);
            push(CDUR, dur * 0.40); push(CWS, wRoot * 0.32 * env);
            float hc0 = hold * 0.9;
            float tcs = CTS[len(CTS) - 1];
            if (tcs + dur * 0.40 + hc0 > 0.965) hc0 = max(0.965 - tcs - dur * 0.40, 0.02);
            push(CPH, cs * 1.71 + 0.9); push(CHOLD, hc0);
        }
    }
}

// ================================================================ muzzle burst
for (int m = 0; m < NMUZ; m++) {
    float ms = float(m);
    float tS = 0.035 + 0.66 * rand(ms * 3.7 + 1.1);
    float dur = 0.030 + 0.025 * rand(ms * 5.1 + 0.3);
    float az = 6.2831853 * rand(ms * 2.9 + 0.7);
    float zz = Z_TIP + 0.004 + 0.020 * rand(ms * 7.3 + 1.9);

    float zt = clamp(zz, 0.0, BINW * (NBB - 1.0));
    int bi = clamp(int(zt / BINW), 0, int(NBB) - 2);
    float fr = clamp((zt - float(bi) * BINW) / BINW, 0.0, 1.0);
    float prof_r = lerp(ROF[bi], ROF[bi + 1], fr);

    float r0 = prof_r + 0.006;
    vector P0 = set(AXIS_X + cos(az) * r0, AXIS_Y + sin(az) * r0, zz);
    vector dirn = normalize(set(cos(az) * (0.4 + 0.9 * rand(ms * 4.1 + 0.5)),
                               sin(az) * (0.4 + 0.9 * rand(ms * 6.7 + 1.3)),
                               0.5 + 0.9 * rand(ms * 8.9 + 2.1)));
    float len = 0.018 + 0.030 * rand(ms * 9.1 + 0.9);
    int NS3 = 5;

    int m0 = len(PTS);
    vector cur = P0;
    for (int k = 0; k <= NS3; k++) {
        float ku = float(k) / float(NS3);
        cur = cur + dirn * (len / float(NS3))
              + set(crackle(ku * 2.9, ms * 3.1 + 0.2),
                    crackle(ku * 3.3, ms * 4.3 + 1.4),
                    crackle(ku * 2.1, ms * 5.7 + 2.6)) * len * 0.45;
        cur.z = clamp(cur.z, Z_TIP - 0.030, Z_MAX);
        push(PTS, cur);
    }
    push(START, m0); push(CNT, NS3 + 1); push(CTS, tS);
    push(CDUR, dur); push(CWS, wRoot * 0.42 * env);
    float hm0 = hold * 0.7;
    if (tS + dur + hm0 > 0.965) hm0 = max(0.965 - tS - dur, 0.02);
    push(CPH, ms * 1.37 + 0.4); push(CHOLD, hm0);
}

// ================================================================ emit
for (int i = npoints(0) - 1; i >= 0; i--) removepoint(0, i);

int nchain = len(START);
for (int c = 0; c < nchain; c++) {
    int cnt = CNT[c];
    if (cnt < 2) continue;
    float ts = CTS[c];
    float du = CDUR[c];
    float hd_ = CHOLD[c];
    float head = clamp((tNow - ts) / max(du, 1.0e-4), 0.0, 1.0);
    float tailv = clamp(1.0 - (tNow - ts - du) / max(hd_, 1.0e-4), 0.0, 1.0);
    tailv = smooth(0.0, 0.25, tailv);
    if (tailv <= 0.0 || head <= 0.0) continue;

    // only emit the part the reveal head has reached. Emitting the whole chain and
    // fading the unreached tail to a 0.02 mm tube left a cloud of stray points
    // hanging over the receiver, which is what the viewport was showing.
    int last = clamp(int(head * float(cnt - 1)) + 1, 1, cnt - 1);
    int pr = addprim(0, "poly");
    for (int i = 0; i <= last; i++) {
        float u = float(i) / float(cnt - 1);
        float behind = 1.0 - smooth(head - 0.09, head + 0.02, u);
        float taper = pow(1.0 - 0.55 * u, 0.5);
        float fl = 1.0 - flick * 0.22 * (1.0 + crackle(u * 2.7, CPH[c] * 1.7));
        float w = CWS[c] * taper * behind * tailv * fl;
        float hdl = 1.0 - clamp(abs(u - head) / 0.16, 0.0, 1.0);
        vector cd = lerp(set(0.16, 0.44, 1.0), set(0.88, 0.95, 1.0), hdl);
        // the tube is built around the point with radius w: clear the mesh by w
        vector P = PTS[START[c] + i];
        P = out_of_gun(P, w * 1.7 + 0.0026, AXIS_X, AXIS_Y);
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
    note("profile_mid", [round(v, 4) for v in PROFILE[10:16]])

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
        ("int", "hero_count", "Hero Bolts", 16),
        ("int", "hero_segments", "Hero Segments", 20),
        ("int", "branches_l1", "L1 Forks per Bolt", 2),
        ("int", "branches_l2", "L2 Twigs per Fork", 0),
        ("int", "branch_segments", "Fork Segments", 5),
        ("int", "muzzle_count", "Muzzle Bursts", 6),
        ("float", "root_radius", "Hero Width (m)", 0.0055),
        ("float", "wander", "Wander (rad)", 0.30),
        ("float", "hold", "Hold After Strike", 0.22),
        ("float", "flicker", "Flicker", 0.10),
        ("float", "standoff", "Standoff (m)", 0.0032),
        ("float", "surface_snap", "Surface Snap", 1.0),
        ("float", "trail_width", "Afterglow Width x", 0.55),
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

    try:
        popobj = hou.node(POP_OBJ)
        if popobj is not None:
            shp = popobj.node("arc_shaping")
            if shp is not None and shp.parm("root_radius") is not None:
                shp.parm("root_radius").set(0.0012)
            src = popobj.node("popnet/source")
            if src is not None and src.parm("constantrate") is not None:
                src.parm("constantrate").setExpression(
                    '70 * pow(__import__("math").sin(3.141592653589793 * '
                    'min(max((hou.frame() - 1.0) / 131.0, 0.0), 1.0)), 2.0)',
                    language=hou.exprLanguage.Python)
            popobj.setDisplayFlag(False)
            try:
                popobj.setGenericFlag(hou.nodeFlag.Render, False)
            except Exception:
                pass
            note("pop_detail_hidden", True)
    except Exception:
        report["errors"].append("pop tune: " + traceback.format_exc())

    assign = geo.createNode("attribwrangle", "assign_electric_material")
    assign.parm("class").set("primitive")
    assign.parm("snippet").set('s@shop_materialpath = "/mat/ElectricArc";')
    assign.setInput(0, tubes)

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
            row["gen_error"] = str(exc)[:200]
        row["gen_msgs"] = [e.replace("\n", " ")[:260] for e in gen.errors()][:2]
        try:
            out.cook(force=True)
            og = out.geometry()
            bb = og.boundingBox()
            row["out_pts"] = og.intrinsicValue("pointcount")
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
print("L2_BUILD " + text)
os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
with open(OUT_JSON, "w", encoding="utf-8") as fh:
    fh.write(text)
