import numpy as np
from PIL import Image
Z_MUZ, ZC, D, WC = 0.389, 0.245, 1.035, 640.0
def probe(path, label):
    im = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    g = im.mean(axis=2)
    w = g.shape[1]
    band = g[240:300]                      # above the gun silhouette only
    mask = band > 235
    cols = np.where(mask.any(axis=0))[0]
    gun = g[300:400]
    dark = np.where((gun < 70).any(axis=0))[0]
    tanh = (Z_MUZ - ZC) / ((dark.max()/WC - 1.0) * D)
    z = lambda x: ZC + (x/WC - 1.0) * tanh * D
    print("%-14s gun x<=%d  tan_half %.4f  arc x %d..%d  -> z %+.4f .. %+.4f"
          % (label, dark.max(), tanh, cols.min(), cols.max(), z(cols.min()), z(cols.max())))
    return z(cols.min())
base = r"C:\Users\BH20250611\Desktop\Houdini_flash_files\\"
old = probe(base + "look_topwide_band40top_f080.png", "40mm")
new = probe(base + "look_topwide_long1_f080.png", "long1")
print("extension  %.4f m" % (old - new))
print("user red line -> x1280 229.7 -> z %+.4f" % (ZC + (229.7/WC - 1.0) * ((Z_MUZ-ZC)/((838/WC-1.0)*D)) * D))
