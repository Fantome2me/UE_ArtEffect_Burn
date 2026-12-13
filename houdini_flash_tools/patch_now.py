"""One-shot patcher for retune_shape's generator source.

Applied by the user's last note:
  * a third less zigzag / complexity   (trunk runs 7 -> 5, branches 3 -> 2)
  * shift the arcs a little to the right   (azimuth centre 2.40 -> 2.15)
  * shift the arcs a little back toward the player along the barrel (3 cm)
"""
import io
import sys

PATH = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\make_retune_shape.py"

EDITS = [
    # 1. less zigzag and less branching
    ('''("int", "trunk_runs", "Trunk Straight Runs", 7),''',
     '''("int", "trunk_runs", "Trunk Straight Runs", 5),'''),
    ('''("int", "branch_count", "Branches per Chain", 3),''',
     '''("int", "branch_count", "Branches per Chain", 2),'''),
    # 2. a little to the right
    ("float azCam  = 2.4000000;", "float azCam  = 2.1500000;"),
    ("az = 2.40 + clamp(az - 2.40, -0.95, 0.95);",
     "az = 2.15 + clamp(az - 2.15, -0.95, 0.95);"),
    # 3. a little back toward the player, along the barrel
    ("float zMuz  = Z_TIP - 0.040 - 0.180 * rand(fs * 9.37 + fsub * 2.3 + 0.53);",
     "float zMuz  = Z_TIP - 0.070 - 0.180 * rand(fs * 9.37 + fsub * 2.3 + 0.53);"),
    ("float zBody = Z_ROOT - 0.040 + 0.100 * rand(fs * 7.13 + fsub * 4.7 + 0.11);",
     "float zBody = Z_ROOT - 0.070 + 0.100 * rand(fs * 7.13 + fsub * 4.7 + 0.11);"),
]

src = io.open(PATH, encoding="utf-8").read()
report = []
for old, new in EDITS:
    if new in src and old not in src:
        report.append("already  %s" % old[:44])
        continue
    if old not in src:
        report.append("MISS     %s" % old[:44])
        continue
    src = src.replace(old, new)
    report.append("ok       %s" % old[:44])

io.open(PATH, "w", encoding="utf-8", newline="\n").write(src)
print("\n".join(report))
sys.exit(1 if any(r.startswith("MISS") for r in report) else 0)
