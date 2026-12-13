"""Rebuild the trunk layer of /obj/UE_Lightning as short jagged runs.

Measured on the shipped build (probe_chains.py, f080, f024):

    trunk layer   57 chains | arc up to 742 mm | 161 direction changes | bend 47 mm
                  bend MEDIAN 3.3 mm,  max single segment 23 mm

The arc/chord ratio of 2.8 looked like "very fractal" but the bend is 47 mm
across 266 mm and the kinks are 1.5 mm apart: the shape lives entirely at a
scale 1 px wide on screen, so what renders is a hairline rope with a shallow
bow.  That is the "long straight diagonal" the look-dev render shows, and it is
not a lighting problem or a shader problem.

What the reference actually does at this scale, and what is put back here:

  * the trunk walks the measured barrel profile as STRAIGHT RUNS (25-30 mm)
    joined at 30-60 degree corners -- the coarse jaggedness, not sub-mm noise
  * each trunk is cut into TSEG pieces, and each piece carries its OWN birth and
    fade inside the strike (the reference's add_sbirth_attr / remove_useless_pts
    window), so the trunk flashes along its length instead of hanging as a rope
  * a dim continuous spine stays under the pieces, so muzzle -> handguard is
    still readable in every frame
  * branches are 4-run cone walks 40-80 mm long (they were 80-150 mm near-straight
    chords) and each gets its own short window
  * 12 short strikes instead of 8 long holds: the loop shows 12 different bolts
    instead of one rope re-drawn in 8 places

Everything is built headless through hython.  No keystroke, no focus change.
"""
import json
import os
import traceback

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
OUT_JSON = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\trunk_build.json"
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
    print("TRUNK %s = %r" % (k, v), flush=True)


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
float LOOPS  = @@LOOP@@;
float ROF[] = { @@PROFILE@@ };

int   NSTRIKE = max(chi("strikes"), 1);
float WROOT   = chf("root_width");
float TIPW    = clamp(chf("tip_width"), 0.02, 1.0);
float STAND   = chf("standoff");
float DUR     = clamp(chf("strike_frames"), 0.001, 0.5);
float HOLD    = clamp(chf("hold"), 0.005, 1.0);

int   TRUN    = clamp(chi("trunk_runs"), 3, 24);
int   RSUB    = clamp(chi("run_samples"), 1, 6);
float TOFF    = chf("trunk_off");
float TLIFT   = chf("trunk_lift");
float AZSTEP  = chf("trunk_azstep");
int   SIDES   = clamp(chi("trunk_sides"), 1, 4);
int   TSEG    = clamp(chi("trunk_segments"), 0, 16);
float CDUTY   = clamp(chf("trunk_chunk_duty"), 0.05, 1.0);
float SBRT    = clamp(chf("spine_bright"), 0.0, 1.0);
float TBRK    = chf("trunk_break");

int   KIDS    = max(chi("branch_count"), 0);
float BLMIN   = chf("branch_len_min");
float BLMAX   = chf("branch_len_max");
int   BRUN    = clamp(chi("branch_runs"), 1, 10);
float BJUMP   = chf("branch_jump");
float BSPRD   = chf("branch_spread");
float WFAC    = chf("branch_width_factor");
float BFAC    = clamp(chf("branch_bright_factor"), 0.05, 1.0);
float BWIN    = clamp(chf("branch_window"), 0.05, 1.0);
int   BLEV    = clamp(chi("branch_levels"), 0, 3);

float GWID    = chf("glow_width");
float GBRT    = chf("glow_bright");

// ---------------------------------------------------------------- helpers
// There is no usable SDF in this scene.  Measured on assets/gun_sdf.vdb:
//   volumesample at the barrel axis  = -0.0102   (should be -0.072)
//   volumesample 300 mm away         = +0.0036   (should be +0.30)
// i.e. a clamped narrow band, so `outside()` passed every test and the arcs
// stayed inside the handguard.  The profile ROF[] is a measured MAX radius per
// 10 mm bin, so r >= ROF(z) + need already guarantees a point is outside the
// whole gun.  That floor is now analytic and inlined where it is used.

float tNow = (@Frame - 1.0) / LOOPS;
tNow = tNow - floor(tNow);

// ---------------------------------------------------------------- queue
vector QA[];   // chain start
vector QB[];   // chain end / direction x length
int    QD[];   // depth
float  QW[];   // root width
float  QTS[];  // birth (loop fraction)
float  QDU[];  // draw-on duration
float  QHO[];  // hold
float  QSE[];  // shape seed

// ================================================================ trunks
// SIDES trunks per strike, half a turn apart, so the effect exists on BOTH sides
// of the barrel.  The UE first-person view looks down the barrel and sees both
// sides, and a one-sided effect reads as a lopsided smear from there.
for (int s = 0; s < NSTRIKE; s++) {
    for (int sub = 0; sub < SIDES; sub++) {
        float fs = float(s);
        float fsub = float(sub);
        // short strikes: each lives a fraction of the loop, so the bolt appears in a
        // new place every few frames instead of one rope being redrawn
        float tS = (fs + 0.06 + 0.42 * rand(fs * 2.31 + 0.7) + 0.10 * fsub) / float(NSTRIKE);
        // golden-angle spacing puts the strikes evenly around the barrel, and the
        // +0.5 turn offset puts this strike's partner on the opposite side
        float az0 = fs * 2.3999632 + fsub * 3.1415926 + (rand(fs * 3.17 + 0.31) - 0.5) * 0.9;
        // LENGTH variety.  Both sides of a strike used to share one zBody, so every
        // pair came out the same length and the whole effect read as "all bolts are
        // the same length".  fsub is now part of the seed, and the spread is wider.
        float zBody = Z_ROOT - 0.040 + 0.100 * rand(fs * 7.13 + fsub * 4.7 + 0.11);
        float zMuz  = Z_TIP - 0.040 * rand(fs * 9.37 + fsub * 2.3 + 0.53);
        int b0 = clamp(int(zBody / BINW), 0, int(NBB) - 1);
        int b1 = clamp(int(zMuz / BINW), 0, int(NBB) - 1);
        float r0 = ROF[b0] + STAND;
        float r1 = ROF[b1] + STAND;
        vector A = set(AXIS_X + cos(az0) * r0, AXIS_Y + sin(az0) * r0, zBody);
        vector B = set(AXIS_X + cos(az0) * r1, AXIS_Y + sin(az0) * r1, zMuz);
        push(QA, A); push(QB, B);
        push(QD, 0);
        // per-strike width so one channel dominates instead of three co-equal ones
        push(QW, WROOT * (0.62 + 0.75 * rand(fs * 6.13 + fsub * 3.1 + 2.7)));
        push(QTS, tS - floor(tS)); push(QDU, DUR); push(QHO, HOLD);
        push(QSE, fs * 13.7 + fsub * 5.9 + 1.3);
    }
}

// ================================================================ generate
for (int qi = 0; qi < len(QA); qi++) {
    int dep = QD[qi];
    float seed = QSE[qi];
    vector A = QA[qi];
    vector B = QB[qi];
    vector dv0 = B - A;
    float chlen = length(dv0);
    if (chlen < 1.0e-5) continue;
    float w0 = QW[qi];
    float ts = QTS[qi];
    float du = QDU[qi];
    float hd_ = QHO[qi];
    vector path[];

    if (dep == 0) {
        // -------- trunk: a 3D arc on the barrel skin
        //
        // The planar model that worked from the +X look-dev camera collapsed in the
        // UE first-person view: that view looks straight down the barrel, and a
        // zigzag confined to the X-facing plane is edge-on there, so all of it
        // stacked into one blob.  The zigzag has to live in the CROSS-SECTION plane
        // instead: alternate the azimuth by +/- step each corner, which displaces
        // the point around the barrel and stays visible from every viewpoint.
        //
        // Radius is still ROF(z) + standoff, so the arc rides the skin (the profile
        // is a max radius per 10 mm bin, hence the small standoff it really needs),
        // and the azimuth is free, so the same generator puts arcs on the left, the
        // right, the top and the bottom depending on where the strike starts.
        float az0 = atan2(A.y - AXIS_Y, A.x - AXIS_X);
        float zm = B.z;
        float zb = A.z;
        float stepz = abs(zm - zb) / float(max(TRUN, 1));
        float az = az0;
        vector cornerP = B;
        for (int i = 0; i <= TRUN; i++) {
            float u = float(i) / float(max(TRUN, 1));
            float env = sin(3.1415926 * u);
            float zc = lerp(zm, zb, u);
            if (i > 0 && i < TRUN) {
                zc += (rand(seed * 3.31 + float(i) * 3.37) - 0.5) * 0.45 * stepz;
            }
            float zcl = clamp(zc, 0.0, (NBB - 2.0) * BINW);
            int bq = clamp(int(zcl / BINW), 0, int(NBB) - 2);
            float fr = clamp((zcl - float(bq) * BINW) / BINW, 0.0, 1.0);
            float rp = lerp(ROF[bq], ROF[bq + 1], fr);
            if (i > 0) {
                // alternate sides: a zigzag, not a random walk (a walk averages out
                // and reads as a smooth line from any angle)
                float sgn = (i % 2 == 0) ? 1.0 : -1.0;
                az += sgn * AZSTEP * (0.55 + 0.90 * rand(seed * 5.71 + float(i) * 7.93));
            }
            // NO MAIN ARC ABOVE THE MUZZLE.  Near the muzzle end keep the azimuth out
            // of the +/-0.75 rad sector around "straight up" (+Y); the weight fades
            // out by u = 0.30, so the arc is still free over the handguard.
            float upw = clamp((0.30 - u) / 0.30, 0.0, 1.0);
            if (upw > 0.001) {
                float dtop = az - 1.5707963;
                dtop = dtop - 6.2831853 * floor((dtop + 3.1415926) / 6.2831853);
                float ad = abs(dtop);
                if (ad < 0.75) {
                    az += (dtop >= 0.0 ? 1.0 : -1.0) * (0.75 - ad) * 1.7 * upw;
                }
            }
            // small radial jag so corners also come off the skin a little, and a
            // per-corner standoff so some corners dip back toward the surface: that
            // is what makes it read as touching the gun rather than orbiting it
            float ol = (rand(seed * 4.13 + float(i) * 3.37) - 0.5) * 2.0 * TOFF * env;
            float stv = STAND * (0.60 + 0.70 * rand(seed * 8.17 + float(i) * 2.71));
            float rr = rp + stv + w0 * 0.95 + TLIFT * env + ol;
            vector C = set(AXIS_X + cos(az) * rr, AXIS_Y + sin(az) * rr, zcl);
            if (i == 0) {
                push(path, C);
                cornerP = C;
            } else {
                for (int k = 1; k <= RSUB; k++) {
                    push(path, lerp(cornerP, C, float(k) / float(RSUB)));
                }
                cornerP = C;
            }
        }
    } else {
        // -------- branch: a cone walk, so it zigzags instead of being a chord
        vector dirb = dv0 / chlen;
        vector cur = A;
        push(path, cur);
        int nrun = max(BRUN, 1);
        float stepl = chlen / float(nrun);
        for (int i = 0; i < nrun; i++) {
            float ph = rand(seed * 3.17 + float(i) * 5.71) * 6.2831853;
            // 26-57 degree corners.  The old 5-23 degrees over a 15 mm run measured
            // as bend 2-6 mm on a 45-76 mm branch, i.e. a straight hair -- which is
            // what drew the long near-straight lines across the frame.
            float th = (0.45 + 0.55 * rand(seed * 7.93 + float(i) * 3.13)) * BJUMP;
            vector upv = abs(dirb.z) < 0.9 ? set(0.0, 0.0, 1.0) : set(1.0, 0.0, 0.0);
            vector n1v = normalize(cross(dirb, upv));
            vector n2v = cross(dirb, n1v);
            dirb = normalize(dirb * cos(th) + (n1v * cos(ph) + n2v * sin(ph)) * sin(th));
            // unequal runs: equal-length runs read as a ruler even when they kink
            float li = stepl * (0.55 + 0.90 * rand(seed * 11.3 + float(i) * 4.9));
            vector nx = cur + dirb * li;
            // Global z window.  This used to clamp to A.z (the BODY end of the trunk),
            // which squashed every branch towards the receiver, and before that it let
            // them run 90 mm past the muzzle as a straight "laser".
            nx.z = clamp(nx.z, Z_ROOT - 0.030, Z_TIP + 0.020);
            // RADIAL floor.  It used to be a camera-side floor (x >= axisX + ...),
            // which was right for one look-dev camera and wrong for the effect: the
            // UE view looks down the barrel and needs arcs on BOTH sides, and a
            // camera-side floor pins every point to the +X skin.  Radial keeps the
            // whole circumference available and still cannot enter the gun.
            float zcb = clamp(nx.z, 0.0, (NBB - 2.0) * BINW);
            int bqb = clamp(int(zcb / BINW), 0, int(NBB) - 2);
            float frb = clamp((zcb - float(bqb) * BINW) / BINW, 0.0, 1.0);
            float want = lerp(ROF[bqb], ROF[bqb + 1], frb) + w0 * 0.95 + STAND;
            vector radb = set(nx.x - AXIS_X, nx.y - AXIS_Y, 0.0);
            float rlb = length(radb);
            if (rlb > 1.0e-6 && rlb < want) {
                nx = set(AXIS_X, AXIS_Y, nx.z) + radb * (want / rlb);
            }
            for (int k = 1; k <= 2; k++) push(path, lerp(cur, nx, float(k) / 2.0));
            cur = nx;
        }
    }

    int cnt = len(path);
    if (cnt < 2) continue;
    float depthf = 1.0 - 0.16 * float(dep);
    float bfac = pow(BFAC, float(dep)) * (0.88 + 0.12 * rand(seed * 6.61 + 3.3));

    // ------------------------------------------------------- pieces + timing
    int     PI0[];
    int     PI1[];
    float   PVIS[];
    float   PWS[];
    vector  PBRK[];

    if (dep == 0) {
        // dim continuous spine: keeps "muzzle -> half the body" readable
        float dts = tNow - ts;
        if (dts < 0.0) dts += 1.0;
        float aS = clamp(dts / max(hd_, 1.0e-4), 0.0, 1.0);
        float visS = smooth(0.0, 0.05, aS) * smooth(0.0, 0.22, 1.0 - aS) * SBRT;
        if (visS > 0.01) {
            push(PI0, 0); push(PI1, cnt - 1); push(PVIS, visS);
            push(PWS, 1.00); push(PBRK, set(0.0, 0.0, 0.0));
        }
        // bright pieces, each with its own birth inside the strike
        float cwin = CDUTY * hd_;
        float room = max(hd_ - cwin, 1.0e-4);
        int per = max((cnt - 1) / max(TSEG, 1), 2);
        for (int k = 0; k < TSEG; k++) {
            int i0 = k * per;
            int i1 = min(i0 + per, cnt - 1);
            if (i0 >= cnt - 1 || i1 - i0 < 1) break;
            float slot = (float(k) + 0.75 * rand(seed * 9.13 + float(k) * 4.71)) / float(max(TSEG, 1));
            float kt = ts + du * 0.4 + room * slot;
            kt = kt - floor(kt);
            float dk = tNow - kt;
            if (dk < 0.0) dk += 1.0;
            if (dk >= cwin) continue;
            float a = dk / cwin;
            float vis = smooth(0.0, 0.08, a) * smooth(0.0, 0.45, 1.0 - a);
            if (vis < 0.02) continue;
            float rv = clamp(dk / (cwin * 0.40), 0.0, 1.0);
            int j1 = i0 + max(int(rv * float(i1 - i0)), 1);
            if (j1 > i1) j1 = i1;
            // a break so neighbouring pieces never line up into a rope again
            vector kb = set(rand(seed * 3.31 + float(k) * 5.13) - 0.5,
                           rand(seed * 4.77 + float(k) * 2.91) - 0.5,
                           (rand(seed * 6.13 + float(k) * 7.31) - 0.5) * 0.5)
                      * TBRK * (0.35 + 0.65 * a);
            push(PI0, i0); push(PI1, j1); push(PVIS, vis);
            push(PWS, 1.12); push(PBRK, kb);
        }
    } else {
        float dt = tNow - ts;
        if (dt < 0.0) dt += 1.0;
        float head = clamp(dt / max(du, 1.0e-4), 0.0, 1.0);
        float rem = clamp(1.0 - (dt - du) / max(hd_, 1.0e-4), 0.0, 1.0);
        float tailv = smooth(0.0, 0.30, rem) * smooth(0.0, 0.05, head);
        int last = clamp(int(head * float(cnt - 1)) + 1, 1, cnt - 1);
        if (tailv > 0.015) {
            push(PI0, 0); push(PI1, last); push(PVIS, tailv);
            push(PWS, 1.0); push(PBRK, set(0.0, 0.0, 0.0));
        }
    }

    // ------------------------------------------------------- emit
    int npass = GBRT > 0.001 ? 2 : 1;
    for (int pi = 0; pi < len(PI0); pi++) {
        int i0 = PI0[pi];
        int i1 = PI1[pi];
        if (i1 <= i0) continue;
        float vis = PVIS[pi];
        vector kb = PBRK[pi];
        for (int pass = 0; pass < npass; pass++) {
            float wmul = pass == 0 ? PWS[pi] : GWID;
            float bmul = pass == 0 ? 1.0 : GBRT;
            int pr = addprim(0, "poly");
            for (int i = i0; i <= i1; i++) {
                float u = float(i) / float(max(cnt - 1, 1));
                vector P = path[i] + kb;
                // radial floor, same rule as the branch path (see there)
                float zce = clamp(P.z, 0.0, (NBB - 2.0) * BINW);
                int bqe = clamp(int(zce / BINW), 0, int(NBB) - 2);
                float fre = clamp((zce - float(bqe) * BINW) / BINW, 0.0, 1.0);
                float wante = lerp(ROF[bqe], ROF[bqe + 1], fre) + w0 * 0.95 + STAND * 0.4;
                vector rade = set(P.x - AXIS_X, P.y - AXIS_Y, 0.0);
                float rle = length(rade);
                if (rle > 1.0e-6 && rle < wante) {
                    P = set(AXIS_X, AXIS_Y, P.z) + rade * (wante / rle);
                }
                float taper = lerp(1.0, TIPW, pow(u, 1.6));
                // WIDTH must NOT be multiplied by the fade.  The reference sets width
                // from a short "anim" pop and lets brightness carry the fade; fading
                // the width too turned every late frame into a 1 px hair.
                float w = w0 * taper * depthf * wmul * (0.65 + 0.35 * vis);
                float hs = 0.84 + 0.16 * sin(u * 41.0 + seed * 0.7);
                float b = vis * bmul * bfac * hs;
                // Emission is NOT free: at 2.8 the core clipped to pure white and the
                // whole arc became a flat sheet, which also hid every shape change
                // (two different builds rendered pixel-identical).  Karma has no
                // bloom, so keep the peak just above 1 and let the tonemap roll it off.
                float gain = dep == 0 ? 1.05 : 0.55;
                vector core = set(0.45, 0.80, 1.60);
                vector tipc = set(0.15, 0.45, 1.30);
                vector haloc = set(0.10, 0.30, 0.95);
                vector cd = (pass == 0 ? lerp(core, tipc, pow(u, 1.5)) : haloc) * gain * b;
                int pid = addpoint(0, P);
                setpointattrib(0, "width", pid, max(w, 0.00020));
                setpointattrib(0, "Cd", pid, cd);
                addvertex(0, pr, pid);
            }
        }
    }

    // ------------------------------------------------------- children
    int kids = dep == 0 ? KIDS : max(KIDS - 1, 2);
    if (dep < BLEV && kids > 0 && w0 > 0.00035) {
        int cstep = max(int(float(cnt) / float(kids + 1)), 3);
        int kk = 0;
        for (int pj = cstep / 2 + 1; pj < cnt - 2; pj += cstep) {
            int k = kk;
            kk++;
            if (pj < 0) pj = 0;
            if (pj > cnt - 1) pj = cnt - 1;
            vector P0 = path[pj];
            vector dirv;
            if (pj + 1 < cnt) dirv = normalize(path[pj + 1] - P0);
            else dirv = normalize(P0 - path[pj - 1]);
            vector upv = abs(dirv.z) < 0.9 ? set(0.0, 0.0, 1.0) : set(1.0, 0.0, 0.0);
            vector n1v = normalize(cross(dirv, upv));
            vector n2v = cross(dirv, n1v);
            float ang = (rand(seed * 3.7 + float(k) * 5.1 + 1.7) - 0.5) * 2.0;
            vector side = normalize(n1v * cos(ang) + n2v * sin(ang));
            float spread = BSPRD * (0.45 + 0.9 * rand(seed * 5.3 + float(k) * 2.9));
            vector raw2 = dirv * (1.0 - spread) + side * spread;
            float dl2 = length(raw2);
            vector dir2 = dl2 > 1.0e-6 ? raw2 / dl2 : side;
            // 26-57 mm off a 238 mm trunk, hard-capped: a branch that is longer
            // than this reads as a hair laid across the gun
            float bl = min(chlen * lerp(BLMIN, BLMAX, rand(seed * 7.1 + float(k) * 3.3)), 0.080);
            vector P1 = P0 + dir2 * bl;
            P1.z = clamp(P1.z, Z_ROOT - 0.030, Z_TIP + 0.020);
            // NOTE: P1 is deliberately NOT pushed out to the profile here.  Doing
            // that used to move a branch end 70 mm outward when it pointed at the
            // barrel, which inflated |P1-P0| -- and since the branch's own run
            // length is derived from |P1-P0|, it produced 150 mm "branches" with a
            // 0.11-0.24 length fraction.  Each point of the branch path is floored
            // individually instead, so nothing can get inside the gun anyway.

            float bwin = BWIN * hd_;
            float broom = max(hd_ - bwin - du, 1.0e-4);
            float cts = ts + du * 0.3 + broom * rand(seed * 11.7 + float(k) * 3.1);
            cts = cts - floor(cts);

            push(QA, P0); push(QB, P1);
            push(QD, dep + 1);
            push(QW, w0 * WFAC);
            push(QTS, cts); push(QDU, du * 0.7); push(QHO, bwin);
            push(QSE, seed * 1.37 + float(k) * 11.3 + 2.7);
        }
    }
}

// wipe the seed point the wrangle was given
for (int i = npoints(0) - 1; i >= 0; i--) removepoint(0, i);
"""

PARMS = [
    ("int", "strikes", "Strikes", 20),
    ("int", "trunk_sides", "Trunks per Strike (opposite)", 2),
    ("float", "root_width", "Root Width (m)", 0.0040),
    ("float", "tip_width", "Tip Width x", 0.30),
    ("float", "standoff", "Standoff (m)", 0.005),
    ("float", "strike_frames", "Strike Draw-on (loop frac)", 0.020),
    ("float", "hold", "Hold (loop frac)", 0.115),
    ("int", "trunk_runs", "Trunk Straight Runs", 10),
    ("int", "run_samples", "Samples per Run", 3),
    ("float", "trunk_off", "Radial Jag (m)", 0.008),
    ("float", "trunk_azstep", "Azimuth Corner (rad)", 0.30),
    ("int", "trunk_segments", "Trunk Pieces", 5),
    ("float", "trunk_chunk_duty", "Piece Duty x Hold", 0.58),
    ("float", "spine_bright", "Spine Brightness x", 0.75),
    ("float", "trunk_break", "Piece Break (m)", 0.008),
    ("float", "trunk_lift", "Arc Lift (m)", 0.010),
    ("int", "branch_count", "Branches per Chain", 4),
    ("int", "branch_levels", "Branch Levels", 2),
    ("float", "branch_len_min", "Branch Length Min x", 0.11),
    ("float", "branch_len_max", "Branch Length Max x", 0.24),
    ("int", "branch_runs", "Branch Runs", 4),
    ("float", "branch_jump", "Branch Corner (rad)", 0.95),
    ("float", "branch_spread", "Branch Spread", 0.78),
    ("float", "branch_window", "Branch Duty x Hold", 0.55),
    ("float", "branch_width_factor", "Branch Width x", 0.55),
    ("float", "branch_bright_factor", "Branch Brightness x", 0.80),
    ("float", "glow_width", "Glow Width x", 3.2),
    ("float", "glow_bright", "Glow Brightness x", 0.0),
]


def build():
    hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
    rifle_sop = hou.node("/obj/UE_AR_Rifle/OUT_AR_Rifle")
    geo = hou.node("/obj/" + GEO_NAME)
    if rifle_sop is None or geo is None:
        raise RuntimeError("rifle or UE_Lightning missing")
    hou.node("/obj/UE_AR_Rifle").setDisplayFlag(True)
    compute_profile(rifle_sop)
    note("profile_mm", [round(v * 1000, 1) for v in PROFILE])

    # strays left behind by repeated add_sparks runs
    for nm in ("spark_seed1", "spark_seed2", "spark_seed3", "probe_vs"):
        n = geo.node(nm)
        if n is not None:
            n.destroy()

    merge = geo.node("merge_arcs")
    tubes = geo.node("arc_tubes")
    sparks = geo.node("gen_sparks")
    sdf_src = geo.node("gun_sdf_file")
    rifle_src = geo.node("rifle_geo_file")
    seed = geo.node("seed_line")
    for nm, n in (("merge_arcs", merge), ("arc_tubes", tubes), ("gen_sparks", sparks),
                  ("gun_sdf_file", sdf_src), ("seed_line", seed)):
        if n is None:
            raise RuntimeError("%s missing" % nm)

    old = geo.node("gen_fractal")
    if old is not None:
        old.destroy()
    gen = geo.createNode("attribwrangle", "gen_fractal")
    gen.parm("class").set("detail")
    group = gen.parmTemplateGroup()
    for kind, name, label, default in PARMS:
        tmpl = (hou.IntParmTemplate(name, label, 1, default_value=(default,))
                if kind == "int" else hou.FloatParmTemplate(name, label, 1, default_value=(default,)))
        group.addParmTemplate(tmpl)
    gen.setParmTemplateGroup(group)
    gen.parm("snippet").set(fill(VEX_GEN))
    gen.setInput(0, seed)
    gen.setInput(1, sdf_src)
    if rifle_src is not None:
        gen.setInput(2, rifle_src)
    merge.setInput(0, gen)
    spr_seed = geo.node("spark_seed")
    if spr_seed is not None:
        sparks.setInput(0, spr_seed)
    merge.setInput(1, sparks)
    # the spark layer was confined to one side of the barrel (az -0.90..1.30) for
    # the old single-camera setup; the UE first-person view sees the whole barrel,
    # so spread the fine arcs over the full circumference
    for pn, val in (("az_min", -3.1415), ("az_max", 3.1415)):
        p = sparks.parm(pn)
        if p is not None:
            p.set(val)
    tubes.setInput(0, merge)

    # Karma does NOT render emission driven by point colour in this scene
    # (emitcolor_usePointColor = 1 produced a dark tube with a white rim, twice),
    # so brightness has to be carried by the MATERIAL.  Split the chains into a
    # One material for every arc.  A second, dimmer shader was tried and the arcs
    # rendered dark: the effect sits in the key light's shadow, inside a closed
    # studio box, so there is no light for an albedo to reflect.  The restored
    # material takes both its albedo and its emission from Cd, which is the only
    # configuration in this scene that has ever rendered bright.
    assign = geo.node("assign_electric_material")
    if assign is not None:
        assign.parm("class").set("primitive")
        assign.parm("snippet").set('s@shop_materialpath = "/mat/ElectricArc";\n')
    geo.layoutChildren()

    out = geo.node("OUT_Lightning")
    rows = {}
    for f in (1, 9, 17, 25, 33, 41, 57, 73, 89, 105, 121, 137, 153, 160):
        hou.setFrame(f)
        row = {}
        for nm, node in (("bolt", gen), ("spark", sparks)):
            try:
                node.cook(force=True)
                g = node.geometry()
                row[nm + "_chains"] = len(g.prims())
                row[nm + "_pts"] = g.intrinsicValue("pointcount")
            except Exception as exc:
                row[nm + "_err"] = str(exc)[:160]
            errs = [e.replace("\n", " ")[:200] for e in node.errors()][:2]
            if errs:
                row[nm + "_msgs"] = errs
        try:
            out.cook(force=True)
            og = out.geometry()
            row["tube_pts"] = og.intrinsicValue("pointcount")
            bb = og.boundingBox()
            if bb.isValid():
                row["bbox"] = [round(v, 3) for v in list(bb.minvec()) + list(bb.maxvec())]
        except Exception as exc:
            row["out_err"] = str(exc)[:160]
        rows[f] = row
    note("frames", rows)

    # every frame of the loop must carry geometry, and the seam must be exact
    empty = [f for f, r in rows.items() if r.get("tube_pts", 0) < 200]
    note("frames_thin", empty)

    hou.playbar.setFrameRange(1, 160)
    hou.playbar.setPlaybackRange(1, 160)
    hou.setFrame(80)
    hou.hipFile.save(file_name=HIP, save_to_recent_files=True)
    note("saved", hou.hipFile.path())
    report["ok"] = True


try:
    build()
except Exception:
    report["errors"].append(traceback.format_exc())
    report["ok"] = False

text = json.dumps(report, ensure_ascii=False, indent=1, default=str)
print("TRUNK_BUILD ok=%s errors=%d" % (report.get("ok"), len(report["errors"])))
os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
with open(OUT_JSON, "w", encoding="utf-8") as fh:
    fh.write(text)
for e in report["errors"]:
    print("TRUNK_ERR " + e)
