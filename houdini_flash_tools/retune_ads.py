"""Build the AIM-DOWN-SIGHTS variant of the lightning and save it as its own .hip.

Why a second variant: in ADS the camera sits on the sight line and looks straight
down the barrel.  The hip-fire variant hugs the skin, so from that angle every
zigzag is foreshortened into a scribble at the muzzle -- it reads as a tangle no
matter how good it looks in hip fire.  Looking down the barrel, what reads is
RADIAL excursion (perpendicular to the barrel), so the ADS variant lifts off the
skin, uses fewer and bolder corners, and carries fewer bolts.

Same generator, same shape language, different numbers -- so switching between the
two never looks like a different effect.

    hython retune_ads.py
"""
import hou

SRC = r"C:/Users/BH20250611/Desktop/Houdini_flash.hip"
DST = r"C:/Users/BH20250611/Desktop/Houdini_flash_ads.hip"

# gen_fractal parms
ARC = {
    "strikes": 70,          # fewer bolts: 200 -> 140
    "trunk_sides": 1,
    "hold": 0.022,           # 3.5 frames
    "trunk_runs": 14,        # bolder corners: 24 -> 14
    "run_samples": 3,
    "trunk_off": 0.030,      # radial jag 8 mm -> 30 mm, this is what reads in ADS
    "trunk_azstep": 0.45,    # 0.30 -> 0.45
    "trunk_lift": 0.030,     # lift off the skin
    "trunk_segments": 4,
    "trunk_chunk_duty": 0.85,
    "branch_count": 5,
    "branch_len_max": 0.34,
    "branch_bright_factor": 0.80,
    "root_width": 0.0011,    # a hair thicker than hip fire: it is seen end-on
    "tip_width": 0.60,
    "standoff": 0.012,
}

# conform_shell parms: the band is what actually decides "hug" vs "crown"
CONF = {
    "shell_lift": 0.015,     # 2.5 mm (hip) -> 15 mm
    "shell_ceiling": 0.085,  # 26 mm (hip) -> 85 mm
    "floor_gap": 0.0002,
    "muzzle_z": 0.387,
}

SPARK = {
    "spark_count": 120,
    "z_start": 0.120,
    "z_end": 0.395,
    "az_min": -3.1415,
    "az_max": 3.1415,
}

hou.hipFile.load(SRC, suppress_save_prompt=True, ignore_load_warnings=True)
geo = hou.node("/obj/UE_Lightning")

misses = []
for node_name, table in (("gen_fractal", ARC), ("conform_shell", CONF), ("gen_sparks", SPARK)):
    node = geo.node(node_name)
    if node is None:
        misses.append(node_name)
        continue
    for pn, val in table.items():
        parm = node.parm(pn)
        if parm is None:
            misses.append("%s.%s" % (node_name, pn))
            continue
        parm.set(val)

if misses:
    raise SystemExit("PARM MISSES: %r" % misses)

hou.hipFile.save(DST)
print("ADS hip saved", DST)

# quick read-back of the geometry so the build is verifiable without a render
out = geo.node("OUT_Lightning")
for fr in (1, 80, 160):
    hou.setFrame(fr)
    g = out.geometry()
    zs = [p.position()[2] for p in g.points()]
    print("f%-3d points %5d  z %.3f .. %.3f" % (fr, len(g.points()), min(zs), max(zs)))
