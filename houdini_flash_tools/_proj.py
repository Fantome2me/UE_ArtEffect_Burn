import numpy as np
from PIL import Image
im = np.asarray(Image.open(r"C:\Users\BH20250611\Desktop\Houdini_flash_files\look_topwide_band40top_f080.png").convert("RGB")).astype(np.float32)
g = im.mean(axis=2)
rows = slice(250, 430)
band = g[rows]
dark = (band < 70).any(axis=0)
bright = (band > 190).any(axis=0)
cd = np.where(dark)[0]; cb = np.where(bright)[0]
print("gun  x", cd.min(), cd.max())
print("arc  x", cb.min(), cb.max())
h, w = g.shape
Z_MUZ, ZC, D = 0.389, 0.245, 1.035
tanh = ((cd.max() / (w/2.0)) - 1.0) * D / (Z_MUZ - ZC)
print("tan_half", round(tanh, 5))
def z_of(x): return ZC + (x/(w/2.0) - 1.0) * tanh * D
print("z(arc left) %.4f   z(arc right) %.4f" % (z_of(cb.min()), z_of(cb.max())))
for xr in (150, 160, 175, 200, 230, 260, 300):
    x1280 = xr * w / 836.0
    print("user-x %4d -> x1280 %6.1f -> z %+.4f" % (xr, x1280, z_of(x1280)))
