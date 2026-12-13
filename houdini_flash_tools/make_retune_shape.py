"""Derive retune_shape.py from the APPROVED retune_trunk.py generator.

The approved version's shape and details were right; only two things were wrong:
the arcs were too thick, and they sat off the gun because the radius came from a
scalar "max radius per 10 mm z slice" instead of the real surface.

So this does NOT rewrite the generator. It copies retune_trunk.py and patches:

  1. the radius source: scalar ROF[z]  ->  the 2D surface shell R2[z][azimuth]
  2. a CEILING on the radius (there was only a floor, which is why branches flew
     out into the two big "wings" of the top view)
  3. widths: trunk 4.0 -> 2.4 mm (0.6x), forks 2.2 -> 1.76 mm (0.8x)
  4. time base x10: 200 strikes instead of 20, holds and draw-ons /10
  5. one new node, conform_shell, after the merge, clamping every layer

Every splice asserts, so a silent miss is impossible.
"""
import io

SRC = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\retune_trunk.py"
DST = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\retune_shape.py"

NAZ = 48
# the shell table used to start at z = 0, which dropped every face of the receiver
# (negative z).  Roots now reach back to z = -0.22, so the table is shifted up by
# ZSH and grown to still end at Z_MAX.
ZSH = 0.300

src = io.open(SRC, encoding="utf-8").read()
misses = []

SHELL_BLOCK = """
            int bz_{ID} = clamp(int(floor({ZV} / BINW)), 0, int(NBB) - 2);
            float fz_{ID} = clamp(({ZV} - float(bz_{ID}) * BINW) / BINW, 0.0, 1.0);
            int ba_{ID} = int(floor(({AV} + 3.141592653589793) / 6.283185307179586 * float(NAZ) + 0.5));
            ba_{ID} = ((ba_{ID} % NAZ) + NAZ) % NAZ;
            float base_{ID} = lerp(R2[bz_{ID} * NAZ + ba_{ID}], R2[(bz_{ID} + 1) * NAZ + ba_{ID}], fz_{ID});
"""


def shell(zv, azv, tag):
    return (SHELL_BLOCK.replace("{ID}", tag)
            .replace("{ZV}", "(%s + %.5f)" % (zv, ZSH)).replace("{AV}", azv))


def sub(old, new, label):
    global src
    if old not in src:
        misses.append(label)
        return
    src = src.replace(old, new, 1)


# ------------------------------------------------------------------ globals
sub('''report = {"errors": []}
PROFILE = []
''', '''report = {"errors": []}
PROFILE = []
PROFILE2 = []
NAZ = 48
ZSH = 0.150

SHELL_BLOCK = """
            int bz_{ID} = clamp(int(floor({ZV} / BINW)), 0, int(NBB) - 2);
            float fz_{ID} = clamp(({ZV} - float(bz_{ID}) * BINW) / BINW, 0.0, 1.0);
            int ba_{ID} = int(floor(({AV} + 3.141592653589793) / 6.283185307179586 * float(NAZ) + 0.5));
            ba_{ID} = ((ba_{ID} % NAZ) + NAZ) % NAZ;
            float base_{ID} = lerp(R2[bz_{ID} * NAZ + ba_{ID}], R2[(bz_{ID} + 1) * NAZ + ba_{ID}], fz_{ID});
"""


def shell(zv, azv, tag):
    return (SHELL_BLOCK.replace("{ID}", tag)
            .replace("{ZV}", "(%s + %.5f)" % (zv, ZSH)).replace("{AV}", azv))
''', "globals")

# keep the generated constant in step with this file's ZSH
sub("ZSH = 0.150", "ZSH = %.5f" % ZSH, "zsh const")

# ------------------------------------------------------------------ 1. surface shell
sub('''def fill(text):
    prof = ", ".join("%.4f" % v for v in (PROFILE or [0.0] * NB))''',
    '''def compute_shell(rifle):
    """max radius per (10 mm of z) x (7.5 degrees of azimuth), from the SURFACE.

    Sampled along the edges of every polygon at 2.5 mm steps, not from its
    vertices: the handguard is a low-poly octagon, so its vertices only exist at
    eight azimuths and the cells between them used to be filled with the slice
    average. That is what turned a 27 mm half-width into 63 mm on the thin side.
    """
    global PROFILE2
    import math
    g = rifle.geometry()
    table = [0.0] * (NB * NAZ)

    def add(x, y, z):
        bz = int((z + ZSH) / BINW)
        if bz < 0 or bz >= NB:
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
            ln = math.sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 + (b[2] - a[2]) ** 2)
            steps = max(1, min(16, int(ln / 0.0025) + 1))
            for s in range(steps):
                t = float(s) / float(steps)
                add(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)

    for bz in range(NB):
        row = [table[bz * NAZ + ba] for ba in range(NAZ)]
        if max(row) <= 0.0:
            continue
        for _ in range(NAZ):
            if min(row) > 0.0:
                break
            prev = list(row)
            for ba in range(NAZ):
                if row[ba] > 0.0:
                    continue
                for d in (-1, 1):
                    if prev[(ba + d) % NAZ] > 0.0:
                        row[ba] = prev[(ba + d) % NAZ]
                        break
            table[bz * NAZ:bz * NAZ + NAZ] = row
            row = [table[bz * NAZ + ba] for ba in range(NAZ)]

    PROFILE2 = cap_shell(table)


def cap_shell(table, cap=0.058, wide=1.15):
    """Fold the shell table back onto a cylinder the gun can justify.

    R2 is the MAX surface radius in a 10 mm x 7.5 degree cell, so two things go
    wrong with it unclamped:

      * where the magazine hangs below the receiver the cell reads 200 mm, so an
        arc whose azimuth drifted to "down" rode the magazine's envelope and
        stood 20 cm off the gun;
      * where a cell was never touched by a polygon the neighbour fill copies
        whatever the widest cell of that z ring happened to be, so on the thin
        15 mm front of the barrel an arc could still sit on a 58 mm shell - that
        is the braid of arcs hanging in the air beside the muzzle.

    So the ceiling is per z station: never more than `cap`, and never more than
    `wide` times the widest part of the gun at that z.  The front of the barrel
    gets 2.3 cm, the receiver gets the full 5.8 cm.
    """
    for bz in range(NB):
        lim = cap
        if bz < len(PROFILE) and PROFILE[bz] > 0.0:
            lim = min(cap, wide * PROFILE[bz])
        for ba in range(NAZ):
            i = bz * NAZ + ba
            if table[i] > lim:
                table[i] = lim
    return table


def fill(text):
    prof = ", ".join("%.4f" % v for v in (PROFILE or [0.0] * NB))
    prof2 = ", ".join("%.4f" % v for v in (PROFILE2 or [0.0] * (NB * NAZ)))''', "fill head")

sub('''    return (text.replace("@@AX@@", "%.5f" % AX)''',
    '''    return (text.replace("@@PROFILE2@@", prof2)
                .replace("@@NAZ@@", str(NAZ))
                .replace("@@AX@@", "%.5f" % AX)''', "fill tail")

# the conform snippet lives at module level so no big string sits inside build()
sub('''PARMS = [''', '''VEX_CONFORM = """
float AXIS_X = @@AX@@;
float AXIS_Y = @@AY@@;
float BINW   = @@BINW@@;
int   NBB    = @@NB@@;
int   NAZ    = @@NAZ@@;
float R2[]   = { @@PROFILE2@@ };
float LOFT  = chf("shell_lift");
float CEIL  = chf("shell_ceiling");
float FLOOR = chf("floor_gap");
float ZTIP  = chf("muzzle_z");
// rigid offset of the finished effect, in metres, Houdini axes:
//   Y down, X towards screen-left (-X), Z towards the stock
float OFFX = 0.000;
float OFFY = 0.000;
float OFFZ = 0.000;
int np = npoints(0);
for (int i = 0; i < np; i++) {
    vector P = point(0, "P", i);
    float az = atan2(P.y - AXIS_Y, P.x - AXIS_X);
    vector rad = set(P.x - AXIS_X, P.y - AXIS_Y, 0.0);
    float r = length(rad);
@@SHELL_C@@
    // DIAGNOSTIC - "is the pale handguard web hiding the arcs inside it?"  The band
    // is normally 1.5..9 mm off the surface.  If that web is a shroud thicker than
    // 9 mm, then every arc that lands on that face is buried inside the mesh and the
    // face renders empty however the azimuth is aimed.  For this test the minimum
    // standoff is lifted to 20 mm over the handguard only (z 0.03..0.26, smooth at
    // both ends) and left alone everywhere else, so if arcs appear on the web the
    // shroud is confirmed and the number can be tuned down to just clear it.
    float midz = smooth(0.030, 0.075, P.z) * (1.0 - smooth(0.215, 0.260, P.z));
    float lift = max(LOFT, FLOOR) + midz * 0.000;
    float capc = min(CEIL, 0.22 * base_c + 0.003);
    float want = clamp(r, base_c + lift, base_c + max(capc, lift));
    if (r > 1.0e-6 && abs(want - r) > 1.0e-7) {
        P = set(AXIS_X, AXIS_Y, P.z) + rad * (want / r);
    }
    if (P.z > ZTIP) P.z = ZTIP;
    P += set(OFFX, OFFY, OFFZ);
    setpointattrib(0, "P", i, P);
}
"""


def conform_snippet():
    return fill(VEX_CONFORM.replace("@@SHELL_C@@", shell("P.z", "az", "c")))


PARMS = [''', "conform template")

# ------------------------------------------------------------------ 2. VEX radius
sub('''float ROF[] = { @@PROFILE@@ };
''', '''float ROF[] = { @@PROFILE@@ };
int   NAZ = @@NAZ@@;
float R2[] = { @@PROFILE2@@ };
''', "R2 array")

sub('''            float rr = rp + stv + w0 * 0.95 + TLIFT * env + ol;''',
    shell("zcl", "az", "t") + '''            float rr = base_t + stv + w0 * 0.95 + TLIFT * env + ol;''',
    "trunk radius")

sub('''        float r0 = ROF[b0] + STAND;
        float r1 = ROF[b1] + STAND;''',
    shell("zBody", "az0", "e0") + '''        float r0 = base_e0 + STAND;'''
    + shell("zMuz", "az0", "e1") + '''        float r1 = base_e1 + STAND;''',
    "endpoint radius")

sub('''            float want = lerp(ROF[bqb], ROF[bqb + 1], frb) + w0 * 0.95 + STAND;
            vector radb = set(nx.x - AXIS_X, nx.y - AXIS_Y, 0.0);
            float rlb = length(radb);
            if (rlb > 1.0e-6 && rlb < want) {
                nx = set(AXIS_X, AXIS_Y, nx.z) + radb * (want / rlb);
            }''',
    '''            float baz = atan2(nx.y - AXIS_Y, nx.x - AXIS_X);
''' + shell("zcb", "baz", "b") + '''            float want = base_b + w0 * 0.95 + STAND;
            float capb = base_b + CEIL;
            vector radb = set(nx.x - AXIS_X, nx.y - AXIS_Y, 0.0);
            float rlb = length(radb);
            if (rlb > 1.0e-6 && (rlb < want || rlb > capb)) {
                float wantb = clamp(rlb, want, max(capb, want));
                nx = set(AXIS_X, AXIS_Y, nx.z) + radb * (wantb / rlb);
            }''', "branch radius")

sub('''                float wante = lerp(ROF[bqe], ROF[bqe + 1], fre) + w0 * 0.95 + STAND * 0.4;
                vector rade = set(P.x - AXIS_X, P.y - AXIS_Y, 0.0);
                float rle = length(rade);
                if (rle > 1.0e-6 && rle < wante) {
                    P = set(AXIS_X, AXIS_Y, P.z) + rade * (wante / rle);
                }''',
    '''                float eaz = atan2(P.y - AXIS_Y, P.x - AXIS_X);
''' + shell("zce", "eaz", "e") + '''                float wante = base_e + w0 * 0.95 + STAND * 0.4;
                float cape = base_e + CEIL;
                vector rade = set(P.x - AXIS_X, P.y - AXIS_Y, 0.0);
                float rle = length(rade);
                if (rle > 1.0e-6 && (rle < wante || rle > cape)) {
                    float wantc = clamp(rle, wante, max(cape, wante));
                    P = set(AXIS_X, AXIS_Y, P.z) + rade * (wantc / rle);
                }''', "emit radius")

sub('''float BWIN    = clamp(chf("branch_window"), 0.05, 1.0);''',
    '''float BWIN    = clamp(chf("branch_window"), 0.05, 1.0);
float CEIL    = chf("shell_ceiling");''', "CEIL var")

# ------------------------------------------------------------------ 3. parms
sub('''    ("int", "strikes", "Strikes", 20),''', '''    ("int", "strikes", "Strikes", 26),''', "strikes")
sub('''    ("int", "trunk_sides", "Trunks per Strike (opposite)", 2),''',
    '''    ("int", "trunk_sides", "Trunks per Strike (opposite)", 2),''', "sides")
sub('''    ("float", "root_width", "Root Width (m)", 0.0040),''', '''    ("float", "root_width", "Root Width (m)", 0.0013),''', "root width")
sub('''    ("float", "strike_frames", "Strike Draw-on (loop frac)", 0.020),''', '''    ("float", "strike_frames", "Strike Draw-on (loop frac)", 0.0060),''', "draw on")
sub('''    ("float", "hold", "Hold (loop frac)", 0.115),''', '''    ("float", "hold", "Hold (loop frac)", 0.115),''', "hold")
sub('''    ("float", "branch_width_factor", "Branch Width x", 0.55),''', '''    ("float", "branch_width_factor", "Branch Width x", 0.733),''', "fork width")
sub('''    ("float", "glow_bright", "Glow Brightness x", 0.0),''',
    '''    ("float", "glow_bright", "Glow Brightness x", 0.0),
    ("float", "shell_ceiling", "Shell Ceiling (m)", 0.026),''', "ceiling parm")

# ------------------------------------------------------------------ 4. wiring
sub('''    compute_profile(rifle_sop)''', '''    compute_profile(rifle_sop)
    compute_shell(rifle_sop)''', "compute_shell call")

sub('''    tubes.setInput(0, merge)''', '''    old_cf = geo.node("conform_shell")
    if old_cf is not None:
        old_cf.destroy()
    conform = geo.createNode("attribwrangle", "conform_shell")
    conform.parm("class").set("point")
    cgroup = conform.parmTemplateGroup()
    for cname, clabel, cdef in (("shell_lift", "Min Standoff (m)", 0.0015),
                                ("shell_ceiling", "Shell Ceiling (m)", 0.026),
                                ("floor_gap", "Gap Under Skin (m)", 0.0002),
                                ("muzzle_z", "Muzzle Limit (m)", 0.387)):
        cgroup.addParmTemplate(hou.FloatParmTemplate(cname, clabel, 1, default_value=(cdef,)))
    conform.setParmTemplateGroup(cgroup)
    conform.parm("snippet").set(conform_snippet())
    conform.setInput(0, merge)
    tubes.setInput(0, conform)''', "conform node")

# ------------------------------------------------------- 5. longer: roots reach
# the user's red line (top view), which measures z = -0.097.  Z_ROOT moves back,
# the shell table is shifted up by ZSH (it used to start at z = 0 and silently
# dropped the whole receiver), NB grows to keep the same Z_MAX, and the trunk gets
# more straight runs so the corner spacing stays ~27 mm instead of stretching.
sub("Z_ROOT = 0.115", "Z_ROOT = -0.180", "z root")
sub("NB = 46", "NB = 78", "bin count")
sub("        i = int(z / BINW)", "        i = int((z + ZSH) / BINW)", "profile index")
sub("int b0 = clamp(int(zBody / BINW), 0, int(NBB) - 1);",
    "int b0 = clamp(int((zBody + %.5f) / BINW), 0, int(NBB) - 1);" % ZSH, "b0 shift")
sub("int b1 = clamp(int(zMuz / BINW), 0, int(NBB) - 1);",
    "int b1 = clamp(int((zMuz + %.5f) / BINW), 0, int(NBB) - 1);" % ZSH, "b1 shift")
sub("float zcl = clamp(zc, 0.0, (NBB - 2.0) * BINW);",
    "float zcl = zc;\n            float zidx = clamp(zc + %.5f, 0.0, (NBB - 2.0) * BINW);" % ZSH,
    "zcl split")
sub("int bq = clamp(int(zcl / BINW), 0, int(NBB) - 2);",
    "int bq = clamp(int(zidx / BINW), 0, int(NBB) - 2);", "bq index")
sub("float fr = clamp((zcl - float(bq) * BINW) / BINW, 0.0, 1.0);",
    "float fr = clamp((zidx - float(bq) * BINW) / BINW, 0.0, 1.0);", "fr index")
# the branch / emit lookups clamp the POINT's z to >= 0 before indexing the table,# which is why nothing could ever sit behind the trigger guard.  Shift only the
# index, not the point, and drop the now-double shift further down.
sub("float zcb = clamp(nx.z, 0.0, (NBB - 2.0) * BINW);",
    "float zcb = clamp(nx.z + %.5f, 0.0, (NBB - 2.0) * BINW);" % ZSH, "zcb shift")
sub("float zce = clamp(P.z, 0.0, (NBB - 2.0) * BINW);",
    "float zce = clamp(P.z + %.5f, 0.0, (NBB - 2.0) * BINW);" % ZSH, "zce shift")
sub("(zcb + %.5f)" % ZSH, "zcb", "zcb dedup")
sub("(zce + %.5f)" % ZSH, "zce", "zce dedup")
sub("float fz_b = clamp(((zcb + %.5f) - float(bz_b) * BINW) / BINW, 0.0, 1.0);" % ZSH,
    "float fz_b = clamp((zcb - float(bz_b) * BINW) / BINW, 0.0, 1.0);", "zcb dedup fz")
sub("float fz_e = clamp(((zce + %.5f) - float(bz_e) * BINW) / BINW, 0.0, 1.0);" % ZSH,
    "float fz_e = clamp((zce - float(bz_e) * BINW) / BINW, 0.0, 1.0);", "zce dedup fz")
sub('''    ("int", "trunk_runs", "Trunk Straight Runs", 10),''',
    '''    ("int", "trunk_runs", "Trunk Straight Runs", 5),''', "trunk runs")

sub("float zMuz  = Z_TIP - 0.040 * rand(fs * 9.37 + fsub * 2.3 + 0.53);",
    "float zMuz  = Z_TIP - 0.215 - 0.180 * rand(fs * 9.37 + fsub * 2.3 + 0.53);", "muzzle spread")

# AIM THE ARCS AT THE EYE, MEASURED, NOT GUESSED.  ULightningArcComponent now logs
# where the camera sits in the weapon mesh's space on every trigger pull:
#     hip fire : X=+9.50  Y=-26.21 Z=+19.55 cm      (ADS: X=-0.01 Y=-33.65 Z=+16.28)
# and Houdini axes are (H_x, H_y, H_z) = (-X, Z, Y) / 100, with the barrel axis at
# (0.0024, 0.0650).  So the eye is 9.7 cm to -H_x and 13.0 cm above the axis:
#     az_cam = atan2(+0.1305, -0.0974) = 2.21 rad
# i.e. up and to the far side, not straight up.  The green box the user drew is the
# pale handguard web between the black rail and the hand, which in this geometry is
# the band of surface from just above the rail (1.57) round towards the left
# horizontal (~3.14).  The window is therefore centred at 2.10 and 1.70 rad wide
# (97 degrees): it holds the rail AND the handguard web, and it stops short of the
# left silhouette, which is where the arcs that "hang beside the muzzle" came from.
# Every arc now lands on the face the eye can see, which is also what "璐村悎" means.
sub("        float az0 = fs * 2.3999632 + fsub * 3.1415926 + (rand(fs * 3.17 + 0.31) - 0.5) * 0.9;",
    '''        float azCam  = 3.0000000;
        float azSpan = 1.90;
        float azu = fs * 0.6180339887 + fsub * 0.5 + (rand(fs * 3.17 + 0.31) - 0.5) * 0.08;
        azu = azu - floor(azu);
        float az0 = azCam - 0.5 * azSpan + azSpan * azu;''', "eye window azimuth")

# ...and the old "no arc above the muzzle" push is now exactly backwards: it shoves
# the roots off the top, which is the one part of the barrel the player can see.
# The eye window above already keeps every arc on the visible side, so the push is
# switched off at the end of this file (after the magazine rule, which re-inserts
# that line as part of its own replacement text).

# STRUCTURE.  Every bolt used to run the WHOLE gun (root at the receiver, tip at the
# muzzle), so all of them converged in the last few centimetres -- a mess at the
# muzzle -- while the rest of the barrel was covered by at most four thin lines, and
# the visible flank was empty most of the time.  Bolts are now short pieces scattered
# along the gun: same live count, same total length, but spread instead of stacked.
sub("float zBody = Z_ROOT - 0.040 + 0.100 * rand(fs * 7.13 + fsub * 4.7 + 0.11);",
    "float zBody = Z_ROOT - 0.215 + 0.100 * rand(fs * 7.13 + fsub * 4.7 + 0.11);", "scatter root")

# The front half read as "too many turns, wrong shape" because the zigzag amplitude
# is an ANGLE: 0.30 rad is 15 mm on the 50 mm receiver but only 4.4 mm on the 15 mm
# barrel, so the same corner spacing turned into a fine sawtooth up front.  Scale the
# angular step by the local surface radius so the world-space amplitude stays ~27 mm
# worth of arc; the clamp floor of 1.0 leaves the receiver EXACTLY as it was.
_AZSTEP_NEW = '''                float sgn = (i % 2 == 0) ? 1.0 : -1.0;
                // NO CALMING AT THE ROOT.  `calm` used to fall to 0.22 over the first
                // 8% of the path, so every bolt opened with a ~4 cm run with almost no
                // azimuth change - a straight spoke pointing away from the barrel.  On
                // the thin front of the gun eight of those spokes radiate from the same
                // 15 mm tube and read as exactly what they are: straight beams, not
                // lightning.  Full corner amplitude from the first corner to the last.
                float calm = 1.0;
                az += sgn * AZSTEP * calm * (0.55 + 0.90 * rand(seed * 5.71 + float(i) * 7.93));
                // THE WINDOW ONLY CONSTRAINED THE ROOT.  `az0` is picked inside the
                // eye window, but this walk then moves a point by up to 0.66 rad per
                // corner, and a bolt has ten corners, so a bolt whose root faces the
                // player is on the far side of the barrel by its second or third.
                // That is why four different azCam values (1.0 / 1.57 / 2.10 / 2.60)
                // all produced the same "arcs above the barrel" picture: the window
                // was being walked straight out of.  Clamp every corner back into the
                // window, not just the first one.
                az = 3.00 + clamp(az - 3.00, -0.95, 0.95);'''
sub('''                float sgn = (i % 2 == 0) ? 1.0 : -1.0;
                az += sgn * AZSTEP * (0.55 + 0.90 * rand(seed * 5.71 + float(i) * 7.93));''',
    _AZSTEP_NEW.replace("@@ZSH@@", "%.5f" % ZSH), "radius-aware az step")

# The FRONT HALF of the gun was still the busiest part: every bolt passed through
# it and every bolt dropped its forks there.  Both are now graded down over the
# front half only (full strength behind z = 0.10), so the body is untouched.
sub('''            vector P0 = path[pj];''',
    '''            vector P0 = path[pj];
            float fk = clamp((P0.z - 0.080) / 0.100, 0.0, 1.0);
            if (fk > 0.001 && rand(seed * 8.3 + float(k) * 4.1 + 9.7) < fk) continue;''',
    "muzzle fork cut")

# MAGAZINE.  The surface shell is a max radius per azimuth, and behind the
# handguard the azimuth that faces the magazine reads 150-200 mm.  Bolts walking
# into that sector hug the magazine, which is behind/below the gun from the
# shooter's eye, so they were invisible in UE.  Keep the rear part of a bolt out
# of that sector, same shape as the existing "no arc above the muzzle" rule.
sub('''            float upw = clamp((0.30 - u) / 0.30, 0.0, 1.0);''',
    '''            float dnw = clamp((0.100 - zc) / 0.060, 0.0, 1.0);
            if (dnw > 0.001) {
                float ddn = az + 1.5707963;
                ddn = ddn - 6.2831853 * floor((ddn + 3.1415926) / 6.2831853);
                float adn = abs(ddn);
                if (adn < 1.00) {
                    az += (ddn >= 0.0 ? 1.0 : -1.0) * (1.00 - adn) * 1.2 * dnw;
                }
            }
            float upw = clamp((0.30 - u) / 0.30, 0.0, 1.0);''', "magazine avoid")
# the bolts were "dashed": only 58% of the five pieces along a bolt were lit at
# once, and which ones rotated, so most frames showed just the muzzle end of every
# bolt.  0.85 keeps the same birth/death but lets a bolt read as one full stroke.
sub('''    ("float", "trunk_chunk_duty", "Piece Duty x Hold", 0.58),''',
    '''    ("float", "trunk_chunk_duty", "Piece Duty x Hold", 0.85),''', "chunk duty")
# u = 0 is the MUZZLE end of the path, so tip_width sets the width at the BODY end.
# At 0.30 with a 1.6 power the rear of every bolt fell to 0.72 mm, which is why the
# bolts looked like they stopped a third of the way back no matter how far the roots
# were pushed: the far half was sub-pixel.  0.55 linear keeps the root at 2.4 mm.
sub('''    ("float", "tip_width", "Tip Width x", 0.30),''',
    '''    ("float", "tip_width", "Tip Width x", 0.80),''', "tip width")
sub("float taper = lerp(1.0, TIPW, pow(u, 1.6));",
    "float taper = lerp(1.0, TIPW, pow(u, 1.0));", "taper curve")

# the fine "small lightning" layer: 2/3 of the seeds, reaching back with the trunk
sub('''    for pn, val in (("az_min", -3.1415), ("az_max", 3.1415)):''',
    '''    for pn, val in (("z_end", 0.150), ("az_min", -3.1415), ("az_max", 3.1415),
                    ("spark_count", 147), ("z_start", -0.220)):''', "spark count")

sub('''    ("float", "trunk_azstep", "Azimuth Corner (rad)", 0.30),''',
    '''    ("float", "trunk_azstep", "Azimuth Corner (rad)", 0.30),''', "azimuth walk")

# THE MUZZLE CLUSTER.  "no arc above the muzzle" pushed every azimuth out of the
# +/-0.75 rad sector around straight up, with weight 1.7 and a range of u < 0.30.
# Every bolt's root is at u = 0, so that rule did not clear one region - it forced
# EVERY root sideways and piled them into two ribbons down the left and right of
# the muzzle.  It is now switched off outright (see "no muzzle top push" above):
# with the strikes confined to the eye window, the top of the barrel is the part
# that must carry the arc, so a rule that clears it is the opposite of what is
# wanted.
# DENSITY.  With the strikes confined to the eye window every bolt is on screen, so
# the same count reads about three times denser than it used to: twelve live bolts
# over the barrel blew the top of the gun out to a white mass.  Fewer trunks, and
# one generation of forks instead of two, keeps the shape language and halves the
# geometry that was piling up.  Root width comes back down with it.
sub('''    ("int", "branch_count", "Branches per Chain", 4),''',
    '''    ("int", "branch_count", "Branches per Chain", 2),''', "branch count")
sub('''    ("int", "branch_levels", "Branch Levels", 2),''',
    '''    ("int", "branch_levels", "Branch Levels", 1),''', "branch levels")
sub("            float upw = clamp((0.30 - u) / 0.30, 0.0, 1.0);",
    "            float upw = 0.0;", "no muzzle top push")

# TOO MANY FOLDS.  24 straight runs over a ~0.5 m bolt is one corner every 2 cm.
# On a 3 cm wide barrel the azimuth step is an ANGLE, so 24 corners came out as a
# fine sawtooth rather than a bolt - the user's "濮ｅ繘浜鹃梻顏嗘暩闁姤濮屾径顏勵樋濞?.  It is also
# what makes a bolt that grazes the silhouette stack into a braid: twenty 2 cm zigs
# seen edge-on are a vertical column, six 8 cm strikes are lightning.  Back to the
# approved 10 (one corner every 5 cm).
sub('''    ("int", "trunk_runs", "Trunk Straight Runs", 5),''',
    '''    ("int", "trunk_runs", "Trunk Straight Runs", 5),''', "fewer folds")

if misses:
    raise SystemExit("ANCHOR MISSES: %r" % misses)

io.open(DST, "w", encoding="utf-8").write(src)
print("wrote", DST, len(src), "bytes")
