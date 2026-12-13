"""Restore the anchor side of the "scatter root" splice.

patch_now.py replaced the zBody text on BOTH sides of that identity splice, so the
anchor it looks for no longer exists in the base file and the generator bailed with
ANCHOR MISSES: ['scatter root'].
"""
import io
import sys

PATH = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\make_retune_shape.py"
OLD = 'sub("float zBody = Z_ROOT - 0.070'
NEW = 'sub("float zBody = Z_ROOT - 0.040'

src = io.open(PATH, encoding="utf-8").read()
if NEW in src and OLD not in src:
    print("already fixed")
    sys.exit(0)
if OLD not in src:
    print("MISS anchor not found")
    sys.exit(1)
io.open(PATH, "w", encoding="utf-8", newline="\n").write(src.replace(OLD, NEW, 1))
print("anchor fixed")
