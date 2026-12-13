"""Roll back the rigid offset: the arcs return to the previous bake.

The offset was the only change in the last step, so zeroing the three constants
reproduces the previous geometry exactly (azCam 3.00 and the 0.215 m back shift
stay as they were).  The constants are kept, at zero, so a later nudge is still
one edit away.
"""
import io
import sys

PATH = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\make_retune_shape.py"

EDITS = [
    ("float OFFX = -0.010;", "float OFFX = 0.000;"),
    ("float OFFY = -0.030;", "float OFFY = 0.000;"),
    ("float OFFZ = -0.010;", "float OFFZ = 0.000;"),
]

src = io.open(PATH, encoding="utf-8").read()
report = []
for old, new in EDITS:
    if old not in src:
        report.append("MISS " + old)
        continue
    src = src.replace(old, new)
    report.append("ok   " + old + " -> " + new)

io.open(PATH, "w", encoding="utf-8", newline="\n").write(src)
print("\n".join(report))
sys.exit(1 if any(r.startswith("MISS") for r in report) else 0)
