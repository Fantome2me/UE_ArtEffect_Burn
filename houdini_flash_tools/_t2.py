import io
p = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\make_retune_shape.py"
s = io.open(p, encoding="utf-8").read()
a = "float calm = 0.22 + 0.78 * clamp((u - 0.080) / 0.270, 0.0, 1.0);"
b = "float calm = 0.08 + 0.92 * clamp((u - 0.080) / 0.270, 0.0, 1.0);"
if a not in s: raise SystemExit("MISS calm")
s = s.replace(a, b, 1)
# wider azimuth walk so a bolt crosses more of the visible flank
a2 = '("float", "trunk_azstep", "Azimuth Corner (rad)", 0.30),'
b2 = '("float", "trunk_azstep", "Azimuth Corner (rad)", 0.42),'
if a2 not in s: raise SystemExit("MISS azstep")
s = s.replace(a2, b2, 1)
io.open(p, "w", encoding="utf-8").write(s)
print("ok")
