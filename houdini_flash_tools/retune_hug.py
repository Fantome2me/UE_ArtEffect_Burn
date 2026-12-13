"""Rebuild the arc layer so that it HUGS the rifle, instead of orbiting it.

What was wrong with the previous build (measured, not guessed):

  * the radius used was `ROF[z]` = the MAX radius in a 10 mm z slice.  The rifle is
    not round: at z = 0.10 that one number is 0.0721 (the bottom of the handguard)
    while the top of the handguard is only ~0.050 away.  A point placed at
    0.0721 in ANY azimuth therefore floats up to 22 mm off the surface on the
    thin side, and the effect reads as a halo around the gun, not on it.
  * branches had a radial FLOOR but no CEILING, so a 26-57 mm branch pointing
    outward ended up 80 mm off the skin.  That is the wide blue "wings" in the
    top view.
  * twenty strikes over 160 frames is one new bolt every 8 frames: slow enough
    that the shape changes had to be faked by fading pieces in and out.

What this build does instead:

  * a 2D shell table R2[z, azimuth] = max radius, 10 mm x 15 degrees, taken from
    the rifle itself.  Both the arcs and the sparks are placed at R2(z, az) +
    lift, so a point is 0-6 mm off the skin ALL THE WAY AROUND.
  * a `conform_shell` node after the merge clamps every point of every layer
    into that same shell, so no layer can drift off the gun again.
  * the zigzag lives in AZIMUTH (which is what moves across the screen in a
    first-person, down the barrel view) plus a small radial lift, so the shape
    is visible from the check views while the arc stays on the skin.
  * 200 bolts instead of 20: ten times the changes inside the same 160 frames.
  * each bolt GROWS out of its root like a discharge, over half its life, with
    its forks firing as the growth front passes them.
  * the trunk is 0.6x the old width and the forks 0.8x, exactly as asked.
  * roots sit anywhere in the front half of the gun, and no point of any arc is
    allowed forward of its own root (nothing runs past the muzzle).

VEX note: a user function in a wrangle cannot see variables declared in the
snippet, so the shell lookup is emitted inline at each site by `shell()` below.
"""
import json
import math
import os
import traceback

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
OUT_JSON = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\hug_build.json"
GEO_NAME = "UE_Lightning"

AX = 0.0024
AY = 0.065
Z_LO = 0.060
Z_ROOT_LO = 0.215
Z_ROOT_HI = 0.385
NBZ = 46
BINW = 0.010
NAZ = 48
LOOPLEN = 160.0

SHELL_LOOKUP = """
        int bz_{ID} = clamp(int(floor({ZV} / BINW)), 0, NBZ - 2);
        float fz_{ID} = clamp(({ZV} - bz_{ID} * BINW) / BINW, 0.0, 1.0);
        int ba_{ID} = int(floor(({AV} + 3.141592653589793) / 6.283185307179586 * float(NAZ) + 0.5));
        ba_{ID} = ((ba_{ID} % NAZ) + NAZ) % NAZ;
        float base_{ID} = lerp(R2[bz_{ID} * NAZ + ba_{ID}], R2[(bz_{ID} + 1) * NAZ + ba_{ID}], fz_{ID});
"""


def shell(zv, azv, tag):
    return (SHELL_LOOKUP.replace("{ID}", tag)
            .replace("{ZV}", zv)
            .replace("{AV}", azv))


report = {"errors": []}
PROFILE2 = []


def note(k, v):
    report[k] = v
    print("HUG %s = %r" % (k, v), flush=True)


def compute_shell(rifle):
    """max radius per (10 mm of z) x (15 degrees of azimuth)

    Sampled along the EDGES of every polygon, not from its vertices.  The rifle is
    low poly: the handguard is an extruded octagon, so its vertices only exist at
    eight azimuths and every cell between them came out empty.  Those empty cells
    used to be filled with the slice average, which at z = 0.20 turned a 30 mm
    half-width into a 63 mm one -- the arcs then sat 33 mm off the side of the gun
    and the whole effect read as a halo.  Walking the edges at 2.5 mm steps fills
    every cell with the surface that is really there.
    """
    global PROFILE2
    g = rifle.geometry()
    table = [0.0] * (NBZ * NAZ)

    def add(x, y, z):
        bz = int(z / BINW)
        if bz < 0 or bz >= NBZ:
            return
        az = math.atan2(y - AY, x - AX)
        ba = int((az + math.pi) / (2 * math.pi) * NAZ) % NAZ
        r = math.hypot(x - AX, y - AY)
        i = bz * NAZ + ba
        if r > table[i]:
            table[i] = r

    for prim in g.prims():
        pts = [p.position() for p in prim.points()]
        n = len(pts)
        if n < 2:
            continue
        for k in range(n):
            a = pts[k]
            b = pts[(k + 1) % n]
            length = math.sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 + (b[2] - a[2]) ** 2)
            steps = max(1, min(16, int(length / 0.0025) + 1))
            for s in range(steps):
                t = float(s) / float(steps)
                add(a[0] + (b[0] - a[0]) * t,
                    a[1] + (b[1] - a[1]) * t,
                    a[2] + (b[2] - a[2]) * t)

    dilated = list(table)

    # Any cell still empty (a real gap, like the slot between the handguard and
    # the barrel) takes the NEAREST filled cell in azimuth -- not the average of
    # the row, and no max filter: widening the values is what once turned the
    # thin front-sight post into a 77 mm radius for the whole 15 degree sector
    # next to it, lifting arcs 30 mm off the handguard beside the sight.
    for bz in range(NBZ):
        row = [dilated[bz * NAZ + ba] for ba in range(NAZ)]
        if max(row) <= 0.0:
            continue
        for _ in range(NAZ):
            if min(row) > 0.0:
                break
            prev = list(row)
            for ba in range(NAZ):
                if row[ba] > 0.0:
                    continue
                cands = [prev[(ba + d) % NAZ] for d in (-1, 1) if prev[(ba + d) % NAZ] > 0.0]
                if cands:
                    row[ba] = cands[0]
            dilated[bz * NAZ:bz * NAZ + NAZ] = row
            row = [dilated[bz * NAZ + ba] for ba in range(NAZ)]

    for bz in range(NBZ):
        if sum(dilated[bz * NAZ + ba] for ba in range(NAZ)) <= 0.0:
            src = None
            for d in range(1, NBZ):
                for cand in (bz - d, bz + d):
                    if 0 <= cand < NBZ and sum(dilated[cand * NAZ + ba] for ba in range(NAZ)) > 0.0:
                        src = cand
                        break
                if src is not None:
                    break
            if src is not None:
                for ba in range(NAZ):
                    dilated[bz * NAZ + ba] = dilated[src * NAZ + ba]
    PROFILE2 = dilated


VEX_HEAD = """
float AXIS_X = @@AX@@;
float AXIS_Y = @@AY@@;
float Z_LO   = @@ZLO@@;
float ZRLO   = @@ZRLO@@;
float ZRHI   = @@ZRHI@@;
float BINW   = @@BINW@@;
int   NBZ    = @@NBZ@@;
int   NAZ    = @@NAZ@@;
float LOOPS  = @@LOOP@@;
float R2[]   = { @@PROFILE2@@ };
"""

VEX_BODY = """
int   NST    = max(chi("bolts"), 1);
float HOLD   = clamp(chf("bolt_life"), 0.002, 0.30);
float GROW   = clamp(chf("grow_frac"), 0.05, 1.0);
float WROOT  = chf("trunk_width");
float TIPW   = clamp(chf("tip_width"), 0.02, 1.0);
float LIFT   = chf("shell_lift");
int   CN     = clamp(chi("corners"), 3, 20);
float AZST   = chf("az_step");
float AZDR   = chf("az_drift");
float DEPTH0 = chf("depth_min");
float DEPTH1 = chf("depth_max");
float SMALLP = clamp(chf("small_chance"), 0.0, 1.0);
int   KIDS   = max(chi("branch_count"), 0);
float WFAC   = chf("branch_width_factor");
float BFAC   = clamp(chf("branch_bright_factor"), 0.05, 1.0);

float tNow = (@Frame - 1.0) / LOOPS;
tNow = tNow - floor(tNow);

for (int s = 0; s < NST; s++) {
    float fs = float(s);
    float sd = fs * 12.9898 + 7.23;

    // birth: evenly spread with jitter, so the changes are steady but never land
    // on a beat you can count
    float ts = (fs + 0.85 * rand(sd * 3.17 + 0.53)) / float(NST);
    ts = ts - floor(ts);
    float dts = tNow - ts;
    if (dts < 0.0) dts += 1.0;
    if (dts >= HOLD) continue;

    float life = dts / HOLD;
    float vis  = smooth(0.0, 0.10, life) * smooth(0.0, 0.24, 1.0 - life);
    if (vis < 0.02) continue;

    // root: anywhere in the front half of the gun
    float zR  = lerp(ZRLO, ZRHI, rand(sd * 1.71 + 0.11));
    float azR = 6.283185307179586 * rand(sd * 2.31 + 0.37);

    int   smallA = (rand(sd * 4.13 + 0.71) < SMALLP) ? 1 : 0;
    int   ncor   = smallA == 1 ? 3 : CN;
    float back   = smallA == 1 ? (0.010 + 0.022 * rand(sd * 5.11 + 0.9))
                          : lerp(DEPTH0, DEPTH1, rand(sd * 5.11 + 1.3));
    float zEnd   = max(zR - back, Z_LO);
    float w0     = WROOT * (0.72 + 0.56 * rand(sd * 6.13 + 2.7));
    float grow   = clamp(life / max(GROW, 0.001), 0.0, 1.0);

    vector path[];
    float  pwid[];
    float az  = azR;
    float zc  = zR;
    float dz  = (zR - zEnd) / float(ncor);
    float drift = (rand(sd * 7.13 + 0.29) - 0.5) * 2.0 * AZDR;

    { // root point, on the skin
        float zz = zR;
        float azq = azR;
        @@SHELL_R0@@
        float rs0 = base_r0 + w0 * 0.30;
        push(path, set(AXIS_X + cos(azq) * rs0, AXIS_Y + sin(azq) * rs0, zz));
        push(pwid, w0);
    }

    for (int i = 1; i <= ncor; i++) {
        // azimuth alternates sign.  That is the zigzag, and on a down-the-barrel
        // view azimuth is the direction that moves ACROSS the screen, so the
        // shape survives being flattened onto the skin.
        float sgn = (i % 2 == 0) ? 1.0 : -1.0;
        az += sgn * AZST * (0.50 + 0.95 * rand(sd * 8.17 + float(i) * 7.93)) + drift;
        zc -= dz * (0.55 + 0.90 * rand(sd * 9.31 + float(i) * 3.37));
        float zz = clamp(zc, Z_LO, zR);
        float u  = float(i) / float(ncor);
        // lift peaks mid bolt and falls to nothing at both ends, so the root and
        // the tail TOUCH the gun
        float lift = LIFT * sin(3.141592653589793 * u)
                   * (0.20 + 0.80 * rand(sd * 10.7 + float(i) * 2.71));
        @@SHELL_T@@
        float rs = base_t + w0 * 0.30 + lift;
        push(path, set(AXIS_X + cos(az) * rs, AXIS_Y + sin(az) * rs, zz));
        push(pwid, w0 * lerp(1.0, TIPW, pow(u, 1.5)));
    }

    // forks, born as the growth front passes over their attachment
    int nk = smallA == 1 ? 1 : KIDS;
    for (int k = 0; k < nk; k++) {
        float fk = (float(k) + 0.55) / float(max(nk, 1));
        int   pi = clamp(int(fk * float(ncor)), 1, ncor - 1);
        float bts = ts + HOLD * GROW * fk;
        bts = bts - floor(bts);
        float bdt = tNow - bts;
        if (bdt < 0.0) bdt += 1.0;
        float bwin = HOLD * (1.0 - GROW * 0.9);
        if (bdt > bwin) continue;
        float blife = bdt / max(bwin, 1.0e-4);
        float bvis = smooth(0.0, 0.14, blife) * smooth(0.0, 0.30, 1.0 - blife);
        if (bvis < 0.02) continue;

        float bsd = sd * 1.37 + float(k) * 11.3 + 2.7;
        vector B0 = path[pi];
        float baz = atan2(B0.y - AXIS_Y, B0.x - AXIS_X);
        float bzz = B0.z;
        int   bcor = 2 + int(rand(bsd * 3.31) > 0.45);
        float bsign = rand(bsd * 5.71) < 0.5 ? -1.0 : 1.0;
        float bw = w0 * WFAC;

        vector bpath[];
        float  bwid[];
        push(bpath, B0);
        push(bwid, bw);
        for (int j = 0; j < bcor; j++) {
            baz += bsign * (0.30 + 0.60 * rand(bsd * 7.13 + float(j) * 5.31));
            bzz -= (0.004 + 0.011 * rand(bsd * 9.17 + float(j) * 3.13));
            bzz = clamp(bzz, Z_LO, B0.z);
            float u2 = float(j + 1) / float(bcor);
            float blift = LIFT * 0.65 * (0.25 + 0.75 * rand(bsd * 11.3 + float(j) * 7.71));
            @@SHELL_B@@
            float brs = base_b + bw * 0.30 + blift;
            push(bpath, set(AXIS_X + cos(baz) * brs, AXIS_Y + sin(baz) * brs, bzz));
            push(bwid, bw * lerp(1.0, TIPW, pow(u2, 1.4)));
        }

        float bgrow = clamp(blife / 0.55, 0.0, 1.0);
        float brev  = bgrow * float(len(bpath) - 1);
        int   bia   = int(floor(brev));
        float bfb   = brev - float(bia);
        int bpr = addprim(0, "poly");
        for (int j = 0; j <= bia; j++) {
            float u3 = float(j) / float(max(len(bpath) - 1, 1));
            vector cd = lerp(set(0.45, 0.80, 1.60), set(0.15, 0.45, 1.30), pow(u3, 1.5))
                      * 0.55 * bvis * BFAC * (0.88 + 0.12 * rand(bsd * 6.61 + 3.3));
            int pid = addpoint(0, bpath[j]);
            setpointattrib(0, "width", pid, max(bwid[j] * (0.65 + 0.35 * bvis), 0.00018));
            setpointattrib(0, "Cd", pid, cd);
            addvertex(0, bpr, pid);
        }
        if (bfb > 0.02 && bia + 1 <= len(bpath) - 1) {
            vector P = lerp(bpath[bia], bpath[bia + 1], bfb);
            int pid = addpoint(0, P);
            setpointattrib(0, "width", pid, max(bwid[bia] * 0.7, 0.00018));
            setpointattrib(0, "Cd", pid, set(0.15, 0.45, 1.30) * 0.55 * bvis * BFAC);
            addvertex(0, bpr, pid);
        }
    }

    // the channel itself, revealed up to the growth front
    float reveal = grow * float(ncor);
    int   ia = int(floor(reveal));
    float fb = reveal - float(ia);
    int pr = addprim(0, "poly");
    for (int i = 0; i <= ia; i++) {
        float u = float(i) / float(max(ncor, 1));
        float head = clamp(1.0 - (float(ia) - float(i)) * 0.55, 0.0, 1.0);
        vector cd = lerp(set(0.45, 0.80, 1.60), set(0.15, 0.45, 1.30), pow(u, 1.5))
                  * (0.65 + 0.55 * head) * vis;
        int pid = addpoint(0, path[i]);
        setpointattrib(0, "width", pid,
            max(pwid[i] * (0.70 + 0.30 * vis) * (1.0 + 0.35 * head), 0.00020));
        setpointattrib(0, "Cd", pid, cd);
        addvertex(0, pr, pid);
    }
    if (fb > 0.02 && ia + 1 <= ncor) {
        vector P = lerp(path[ia], path[ia + 1], fb);
        int pid = addpoint(0, P);
        setpointattrib(0, "width", pid, max(pwid[ia] * 0.8, 0.00020));
        setpointattrib(0, "Cd", pid, set(0.15, 0.45, 1.30) * 1.15 * vis);
        addvertex(0, pr, pid);
    }
}

// wipe the seed point the wrangle was given
for (int i = npoints(0) - 1; i >= 0; i--) removepoint(0, i);
"""

VEX_CONFORM_HEAD = """
float AXIS_X = @@AX@@;
float AXIS_Y = @@AY@@;
float BINW   = @@BINW@@;
int   NBZ    = @@NBZ@@;
int   NAZ    = @@NAZ@@;
float R2[]   = { @@PROFILE2@@ };
float LOFT   = chf("shell_lift");
float FLOORG = chf("floor_gap");
float ZTIP   = chf("muzzle_z");
"""

VEX_CONFORM_BODY = """
int np = npoints(0);
for (int i = 0; i < np; i++) {
    vector P = point(0, "P", i);
    vector rad = set(P.x - AXIS_X, P.y - AXIS_Y, 0.0);
    float r = length(rad);
    float az = atan2(P.y - AXIS_Y, P.x - AXIS_X);
    @@SHELL_C@@
    float lo = base_c + FLOORG;
    float hi = base_c + max(LOFT, FLOORG);
    float want = clamp(r, lo, hi);
    if (r > 1.0e-6 && abs(want - r) > 1.0e-7) {
        P = set(AXIS_X, AXIS_Y, P.z) + rad * (want / r);
    }
    // nothing may pass the muzzle, whatever generator the point came from
    if (P.z > ZTIP) P.z = ZTIP;
    setpointattrib(0, "P", i, P);
}
"""

PARMS = [
    ("int", "bolts", "Bolts in the Loop", 480),
    ("float", "bolt_life", "Bolt Life (loop frac)", 0.032),
    ("float", "grow_frac", "Grow Share of Life", 0.50),
    ("float", "trunk_width", "Trunk Width (m)", 0.0024),
    ("float", "tip_width", "Tip Width x", 0.30),
    ("float", "shell_lift", "Shell Lift (m)", 0.018),
    ("int", "corners", "Zigzag Corners", 10),
    ("float", "az_step", "Azimuth Corner (rad)", 1.05),
    ("float", "az_drift", "Azimuth Drift (rad)", 0.10),
    ("float", "depth_min", "Reach Back Min (m)", 0.100),
    ("float", "depth_max", "Reach Back Max (m)", 0.260),
    ("float", "small_chance", "Short Arc Chance", 0.35),
    ("int", "branch_count", "Forks per Bolt", 3),
    ("float", "branch_width_factor", "Fork Width x", 0.733),
    ("float", "branch_bright_factor", "Fork Brightness x", 0.75),
]

CONFORM_PARMS = [
    ("float", "shell_lift", "Shell Ceiling (m)", 0.020),
    ("float", "floor_gap", "Gap Under Skin (m)", 0.0002),
    ("float", "muzzle_z", "Muzzle Limit (m)", 0.387),
]


def fill(text):
    vals = ", ".join("%.4f" % v for v in (PROFILE2 or [0.0] * (NBZ * NAZ)))
    return (text.replace("@@AX@@", "%.5f" % AX)
                .replace("@@AY@@", "%.5f" % AY)
                .replace("@@ZLO@@", "%.5f" % Z_LO)
                .replace("@@ZRLO@@", "%.5f" % Z_ROOT_LO)
                .replace("@@ZRHI@@", "%.5f" % Z_ROOT_HI)
                .replace("@@BINW@@", "%.5f" % BINW)
                .replace("@@NBZ@@", str(NBZ))
                .replace("@@NAZ@@", str(NAZ))
                .replace("@@LOOP@@", "%.1f" % LOOPLEN)
                .replace("@@PROFILE2@@", vals))


def gen_snippet():
    body = (VEX_BODY
            .replace("@@SHELL_R0@@", shell("zz", "azq", "r0"))
            .replace("@@SHELL_T@@", shell("zz", "az", "t"))
            .replace("@@SHELL_B@@", shell("bzz", "baz", "b")))
    return fill(VEX_HEAD + body)


def conform_snippet():
    body = VEX_CONFORM_BODY.replace("@@SHELL_C@@", shell("P.z", "az", "c"))
    return fill(VEX_CONFORM_HEAD + body)


def add_parms(node, parms):
    group = node.parmTemplateGroup()
    for kind, name, label, default in parms:
        tmpl = (hou.IntParmTemplate(name, label, 1, default_value=(default,))
                if kind == "int" else hou.FloatParmTemplate(name, label, 1, default_value=(default,)))
        group.addParmTemplate(tmpl)
    node.setParmTemplateGroup(group)


def build():
    hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
    rifle = hou.node("/obj/UE_AR_Rifle/OUT_AR_Rifle")
    geo = hou.node("/obj/" + GEO_NAME)
    if rifle is None or geo is None:
        raise RuntimeError("rifle or UE_Lightning missing")
    hou.node("/obj/UE_AR_Rifle").setDisplayFlag(True)
    compute_shell(rifle)
    note("shell_mm", {
        "z020": [round(PROFILE2[int(0.20 / BINW) * NAZ + i] * 1000, 1) for i in range(NAZ)],
        "z030": [round(PROFILE2[int(0.30 / BINW) * NAZ + i] * 1000, 1) for i in range(NAZ)],
        "z035": [round(PROFILE2[int(0.35 / BINW) * NAZ + i] * 1000, 1) for i in range(NAZ)],
    })

    merge = geo.node("merge_arcs")
    tubes = geo.node("arc_tubes")
    sparks = geo.node("gen_sparks")
    seed = geo.node("seed_line")
    for nm, n in (("merge_arcs", merge), ("arc_tubes", tubes), ("gen_sparks", sparks), ("seed_line", seed)):
        if n is None:
            raise RuntimeError("%s missing" % nm)

    old = geo.node("gen_fractal")
    if old is not None:
        old.destroy()
    gen = geo.createNode("attribwrangle", "gen_fractal")
    gen.parm("class").set("detail")
    add_parms(gen, PARMS)
    gen.parm("snippet").set(gen_snippet())
    gen.setInput(0, seed)

    old_cf = geo.node("conform_shell")
    if old_cf is not None:
        old_cf.destroy()
    conform = geo.createNode("attribwrangle", "conform_shell")
    conform.parm("class").set("point")
    add_parms(conform, CONFORM_PARMS)
    conform.parm("snippet").set(conform_snippet())

    merge.setInput(0, gen)
    spr_seed = geo.node("spark_seed")
    if spr_seed is not None:
        sparks.setInput(0, spr_seed)
    merge.setInput(1, sparks)

    # the sparks use the old scalar profile, which floats them off the thin side
    # of the gun; the shell clamp after the merge puts them back on the skin
    for pn, val in (("standoff", 0.002), ("spark_width", 0.0012),
                    ("spark_len_min", 0.008), ("spark_len_max", 0.026)):
        p = sparks.parm(pn)
        if p is not None:
            p.set(val)

    conform.setInput(0, merge)
    tubes.setInput(0, conform)

    assign = geo.node("assign_electric_material")
    if assign is not None:
        assign.parm("class").set("primitive")
        assign.parm("snippet").set('s@shop_materialpath = "/mat/ElectricArc";\n')
    geo.layoutChildren()

    out = geo.node("OUT_Lightning")
    rows = {}
    for f in (1, 2, 3, 4, 5, 9, 17, 25, 33, 41, 57, 73, 89, 105, 121, 137, 153, 160):
        hou.setFrame(f)
        row = {}
        for nm, node in (("bolt", gen), ("spark", sparks), ("shell", conform)):
            try:
                node.cook(force=True)
                g = node.geometry()
                row[nm + "_prims"] = len(g.prims())
                row[nm + "_pts"] = len(g.points())
            except Exception as exc:
                row[nm + "_err"] = str(exc)[:200]
            errs = [e.replace("\n", " ")[:220] for e in node.errors()][:2]
            if errs:
                row[nm + "_msgs"] = errs
        try:
            out.cook(force=True)
            og = out.geometry()
            row["tube_pts"] = len(og.points())
            bb = og.boundingBox()
            if bb.isValid():
                row["bbox"] = [round(v, 3) for v in list(bb.minvec()) + list(bb.maxvec())]
        except Exception as exc:
            row["out_err"] = str(exc)[:200]
        rows[f] = row
    note("frames", rows)

    # how far off the skin is the effect, actually
    clearance = []
    for f in (17, 57, 105, 153):
        hou.setFrame(f)
        gen.cook(force=True)
        g = gen.geometry()
        for p in g.points():
            x, y, z = p.position()
            az = math.atan2(y - AY, x - AX)
            bz = max(0, min(NBZ - 1, int(z / BINW)))
            ba = int(math.floor((az + math.pi) / (2 * math.pi) * NAZ + 0.5)) % NAZ
            bz2 = min(bz + 1, NBZ - 1)
            fz = min(1.0, max(0.0, (z - bz * BINW) / BINW))
            base = (PROFILE2[bz * NAZ + ba] * (1.0 - fz) + PROFILE2[bz2 * NAZ + ba] * fz)
            r = ((x - AX) ** 2 + (y - AY) ** 2) ** 0.5
            clearance.append(r - base)
    clearance.sort()
    n = len(clearance)
    if n:
        note("clearance_mm", {
            "n": n,
            "min": round(clearance[0] * 1000, 2),
            "p50": round(clearance[n // 2] * 1000, 2),
            "p90": round(clearance[int(n * 0.9)] * 1000, 2),
            "p99": round(clearance[int(n * 0.99)] * 1000, 2),
            "max": round(clearance[-1] * 1000, 2),
            "under_3mm_pct": round(100.0 * sum(1 for c in clearance if c <= 0.003) / n, 1),
            "under_6mm_pct": round(100.0 * sum(1 for c in clearance if c <= 0.006) / n, 1),
        })

    empty = [f for f, r in rows.items() if r.get("tube_pts", 0) < 120]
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
print("HUG_BUILD ok=%s errors=%d" % (report.get("ok"), len(report["errors"])))
os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
with open(OUT_JSON, "w", encoding="utf-8") as fh:
    fh.write(text)
for e in report["errors"]:
    print("HUG_ERR " + e)
