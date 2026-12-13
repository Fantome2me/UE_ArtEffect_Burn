import json
import math

import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)

AX, AY = 0.0024, 0.0650
frame = 40
hou.setFrame(frame)

nodes = []
for n in hou.node("/obj").children():
    if n.type().name() == "geo":
        nodes.append(n.name())
print("GEO " + json.dumps(nodes))

geo = hou.node("/obj/UE_Lightning")
out = geo.node("OUT_Lightning")
g = out.geometry()
pts = g.points()
print("POINTS %d" % len(pts))

buckets = {}
far = []
for p in pts:
    x, y, z = p.position()
    r = math.hypot(x - AX, y - AY)
    az = math.degrees(math.atan2(y - AY, x - AX))
    key = round(z, 1)
    b = buckets.setdefault(key, [0, 0.0])
    b[0] += 1
    b[1] = max(b[1], r)
    if r > 0.075:
        far.append((round(z, 3), round(az, 1), round(r, 4)))

print("ZBUCKET " + json.dumps({str(k): [buckets[k][0], round(buckets[k][1], 4)] for k in sorted(buckets)}))
print("FARCOUNT %d of %d" % (len(far), len(pts)))
far.sort()
print("FAR sample " + json.dumps(far[:20]))
azs = {}
for z, az, r in far:
    k = int(az // 15) * 15
    azs[k] = azs.get(k, 0) + 1
print("FAR az histogram " + json.dumps({str(k): azs[k] for k in sorted(azs)}))
