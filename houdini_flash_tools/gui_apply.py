"""Give the arcs real clearance from the gun.

The viewport was drawing blue/black speckle instead of a bolt, and that is
z-fighting: the standoff was 2.5 mm against a profile taken as a MAX radius per
10 mm bin, so in places the tube surface sat exactly on the handguard surface.
(That also explains why a 4.4 mm tube and an 16 mm tube looked the same in a
render -- neither was ever resolved, only the parts poking through were.)

standoff 2.5 mm -> 15 mm, plus a 20 mm lift, and a 4 mm core so the bolt reads
as a bolt rather than a hair.
"""
import hou

geo = hou.node("/obj/UE_Lightning")
gen = geo.node("gen_fractal")
want = {"standoff": 0.015, "trunk_lift": 0.020, "root_width": 0.004}
applied = []
for k, v in want.items():
    p = gen.parm(k)
    if p is None:
        applied.append("%s MISSING" % k)
        continue
    p.set(v)
    applied.append("%s=%.4f" % (k, v))

hou.setFrame(80)
geo.displayNode().cook(force=True)
print("APPLY " + ", ".join(applied))
