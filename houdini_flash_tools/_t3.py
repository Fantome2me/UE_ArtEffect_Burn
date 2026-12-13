import io
p = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\make_retune_shape.py"
s = io.open(p, encoding="utf-8").read()
a = "float calm = 0.22 + 0.78 * clamp((u - 0.080) / 0.270, 0.0, 1.0);"
b = "float calm = 0.08 + 0.92 * clamp((u - 0.080) / 0.270, 0.0, 1.0);"
if a not in s: raise SystemExit("MISS calm")
s = s.replace(a, b, 1)
# add the azimuth-walk sub right before the anchor check
anchor = "if misses:"
add = ('sub(\'\'\'    ("float", "trunk_azstep", "Azimuth Corner (rad)", 0.30),\'\'\',\n'
       '    \'\'\'    ("float", "trunk_azstep", "Azimuth Corner (rad)", 0.42),\'\'\', "azimuth walk")\n\n')
if anchor not in s: raise SystemExit("MISS anchor-check")
s = s.replace(anchor, add + anchor, 1)
io.open(p, "w", encoding="utf-8").write(s)
print("ok")
