"""Rigidly offset the whole arc set.

  down 3 cm, screen-left 1 cm, back along the barrel 1 cm

Applied as one translation at the very end of the conform stage, after the shell
clamp and the muzzle limit, so the relationship between the arcs and the barrel
surface is untouched - only where the finished effect sits relative to the gun.

Houdini axes:  +Y up,  +Z towards the muzzle,  -X is screen-left (measured: raising
azCam towards pi, i.e. towards -X, moves the arcs left on screen).
"""
import io
import sys

PATH = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\make_retune_shape.py"

DECL_OLD = 'float ZTIP  = chf("muzzle_z");'
DECL_NEW = '''float ZTIP  = chf("muzzle_z");
// rigid offset of the finished effect, in metres, Houdini axes:
//   Y down, X towards screen-left (-X), Z towards the stock
float OFFX = -0.010;
float OFFY = -0.030;
float OFFZ = -0.010;'''

APPLY_OLD = '''    if (P.z > ZTIP) P.z = ZTIP;
    setpointattrib(0, "P", i, P);'''
APPLY_NEW = '''    if (P.z > ZTIP) P.z = ZTIP;
    P += set(OFFX, OFFY, OFFZ);
    setpointattrib(0, "P", i, P);'''

EDITS = [(DECL_OLD, DECL_NEW), (APPLY_OLD, APPLY_NEW)]

src = io.open(PATH, encoding="utf-8").read()
report = []
for old, new in EDITS:
    if new in src and old not in src:
        report.append("already " + old[:38])
        continue
    if old not in src:
        report.append("MISS    " + old[:38])
        continue
    src = src.replace(old, new, 1)
    report.append("ok      " + old[:38])

io.open(PATH, "w", encoding="utf-8", newline="\n").write(src)
print("\n".join(report))
sys.exit(1 if any(r.startswith("MISS") for r in report) else 0)
