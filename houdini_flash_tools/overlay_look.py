"""Overlay the arcs-only render on the rifle-only render with a lighten blend,
so the two silhouettes can be compared pixel for pixel from the same camera.
"""
import sys

from PIL import Image, ImageChops

BASE = r"C:\Users\BH20250611\Desktop\Houdini_flash_files"
rifle = Image.open(BASE + r"\look_hip_rifleonly_f040.png").convert("RGB")
arcs = Image.open(BASE + r"\look_hip_arcsonly_f040.png").convert("RGB")

# the arc render sits on a mid grey studio backdrop; everything below the fade is
# backdrop, so subtract it out before blending or it paints over the gun
px = arcs.load()
w, h = arcs.size
for y in range(h):
    for x in range(w):
        r, g, b = px[x, y]
        if r < 120 and g < 125 and b < 135:
            px[x, y] = (0, 0, 0)

out = ImageChops.lighter(rifle, arcs)
dst = BASE + r"\hip_overlay.png"
out.save(dst)
print("saved", dst)
