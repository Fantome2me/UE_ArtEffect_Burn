import io
p = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\make_retune_shape.py"
s = io.open(p, encoding="utf-8").read()
old = '''                az += sgn * AZSTEP * (0.55 + 0.90 * rand(seed * 5.71 + float(i) * 7.93));\'\'\', "radius-aware az step")'''
new = '''                float calm = 0.22 + 0.78 * clamp((u - 0.080) / 0.270, 0.0, 1.0);
                az += sgn * AZSTEP * calm * (0.55 + 0.90 * rand(seed * 5.71 + float(i) * 7.93));\'\'\', "radius-aware az step")'''
if old not in s:
    raise SystemExit("MISS anchor")
s = s.replace(old, new, 1)
io.open(p, "w", encoding="utf-8").write(s)
print("patched calm factor")
