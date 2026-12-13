"""Move the arc window LEFT instead of right.

The last patch moved azCam 2.40 -> 2.15, which is to the RIGHT; the note said left.
This restores the direction and takes it one step past where it was: 2.15 -> 2.65.
Everything else from the last patch (5 runs, 2 branches, 7 cm back off the muzzle)
is left alone.
"""
import io
import sys

PATH = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\make_retune_shape.py"

EDITS = [
    ("float azCam  = 2.1500000;", "float azCam  = 2.6500000;"),
    ("az = 2.15 + clamp(az - 2.15, -0.95, 0.95);",
     "az = 2.65 + clamp(az - 2.65, -0.95, 0.95);"),
]

src = io.open(PATH, encoding="utf-8").read()
report = []
for old, new in EDITS:
    if old not in src:
        report.append("MISS " + old[:40])
        continue
    src = src.replace(old, new)
    report.append("ok   " + old[:40])

io.open(PATH, "w", encoding="utf-8", newline="\n").write(src)
print("\n".join(report))
sys.exit(1 if any(r.startswith("MISS") for r in report) else 0)
