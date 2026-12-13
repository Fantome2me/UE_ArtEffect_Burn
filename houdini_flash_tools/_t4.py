import io
p = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\make_retune_shape.py"
s = io.open(p, encoding="utf-8").read()
def rep(a, b, tag):
    global s
    if a not in s: raise SystemExit("MISS " + tag)
    s = s.replace(a, b, 1)
# 1. revert the two regressions
rep("float calm = 0.08 + 0.92 * clamp((u - 0.080) / 0.270, 0.0, 1.0);",
    "float calm = 0.22 + 0.78 * clamp((u - 0.080) / 0.270, 0.0, 1.0);", "calm")
rep('("float", "trunk_azstep", "Azimuth Corner (rad)", 0.42),',
    '("float", "trunk_azstep", "Azimuth Corner (rad)", 0.30),', "azstep")
# 2. one bolt pair per strike: doubles azimuth coverage WITHOUT adding strikes,
#    which is the only thing that can fill the visible flank at any instant
rep('("int", "trunk_sides", "Trunks per Strike (opposite)", 1),',
    '("int", "trunk_sides", "Trunks per Strike (opposite)", 2),', "sides")
io.open(p, "w", encoding="utf-8").write(s)
print("ok")
