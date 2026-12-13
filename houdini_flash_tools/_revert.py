import io, re
p = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\make_retune_shape.py"
s = io.open(p, encoding="utf-8").read()
n = 0
def rep(a, b):
    global s, n
    if a not in s:
        raise SystemExit("MISS: " + a[:60])
    s = s.replace(a, b, 1); n += 1

# 1. back to 200 strikes
rep('("int", "strikes", "Strikes", 400),', '("int", "strikes", "Strikes", 200),')
# 2. tips back to the 0.30 spread (the state where the green box was right)
rep('"float zMuz  = min(zBody + 0.110 + 0.190 * rand(fs * 9.37 + fsub * 2.3 + 0.53), Z_TIP);", "muzzle spread")',
    '"float zMuz  = Z_TIP - 0.300 * rand(fs * 9.37 + fsub * 2.3 + 0.53);", "muzzle spread")')
# 3. roots back to the receiver (undo the scatter)
rep('sub("float zBody = Z_ROOT - 0.040 + 0.100 * rand(fs * 7.13 + fsub * 4.7 + 0.11);",\n    "float zBody = -0.220 + 0.520 * rand(fs * 7.13 + fsub * 4.7 + 0.11);", "scatter root")',
    'sub("float zBody = Z_ROOT - 0.040 + 0.100 * rand(fs * 7.13 + fsub * 4.7 + 0.11);",\n    "float zBody = Z_ROOT - 0.040 + 0.100 * rand(fs * 7.13 + fsub * 4.7 + 0.11);", "scatter root")')
# 4. plain azimuth step again (undo the radius amplification)
rep('''                float rzr = zc + @@ZSH@@;
                int bzr = clamp(int(floor(rzr / BINW)), 0, int(NBB) - 2);
                float fzr = clamp((rzr - float(bzr) * BINW) / BINW, 0.0, 1.0);
                int bar = int(floor((az + 3.141592653589793) / 6.283185307179586 * float(NAZ) + 0.5));
                bar = ((bar % NAZ) + NAZ) % NAZ;
                float rlz = lerp(R2[bzr * NAZ + bar], R2[(bzr + 1) * NAZ + bar], fzr);
                float axs = AZSTEP * clamp(0.027 / max(rlz, 0.008), 1.0, 1.35);
                az += sgn * axs * (0.55 + 0.90 * rand(seed * 5.71 + float(i) * 7.93));''',
    '''                az += sgn * AZSTEP * (0.55 + 0.90 * rand(seed * 5.71 + float(i) * 7.93));''')
# 5. forks cut only over the front half again
rep('''            if (P0.z > 0.300 && rand(seed * 8.3 + float(k) * 4.1 + 9.7) < 0.75) continue;''',
    '''            float fk = clamp((P0.z - 0.080) / 0.100, 0.0, 1.0);
            if (fk > 0.001 && rand(seed * 8.3 + float(k) * 4.1 + 9.7) < fk) continue;''')
io.open(p, "w", encoding="utf-8").write(s)
print("patched", n, "spots")
