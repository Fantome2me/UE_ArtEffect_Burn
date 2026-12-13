"""A little more to the left, a little further back along the barrel."""
import io
import sys

PATH = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\make_retune_shape.py"

EDITS = [
    # left: azimuth centre 2.65 -> 2.85
    ("float azCam  = 2.6500000;", "float azCam  = 2.8500000;"),
    ("az = 2.65 + clamp(az - 2.65, -0.95, 0.95);",
     "az = 2.85 + clamp(az - 2.85, -0.95, 0.95);"),
    # back: another 2 cm toward the player.  The zBody splice's anchor side keeps
    # -0.040 (the base file's text); only the replacement side moves.
    ("float zMuz  = Z_TIP - 0.070 - 0.180 * rand(fs * 9.37 + fsub * 2.3 + 0.53);",
     "float zMuz  = Z_TIP - 0.090 - 0.180 * rand(fs * 9.37 + fsub * 2.3 + 0.53);"),
    ('"float zBody = Z_ROOT - 0.070 + 0.100 * rand(fs * 7.13 + fsub * 4.7 + 0.11);", "scatter root")',
     '"float zBody = Z_ROOT - 0.090 + 0.100 * rand(fs * 7.13 + fsub * 4.7 + 0.11);", "scatter root")'),
]

src = io.open(PATH, encoding="utf-8").read()
report = []
for old, new in EDITS:
    if old not in src:
        report.append("MISS " + old[:44])
        continue
    src = src.replace(old, new)
    report.append("ok   " + old[:44])

io.open(PATH, "w", encoding="utf-8", newline="\n").write(src)
print("\n".join(report))
sys.exit(1 if any(r.startswith("MISS") for r in report) else 0)
