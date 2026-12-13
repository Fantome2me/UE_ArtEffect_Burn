import struct, os
for f in ("UE_Lightning_160.lgtn", "UE_Lightning_Aim_160.lgtn"):
    p = r"E:\UE_ArtEffect_Burn\Content\Lightning" + "\\" + f
    with open(p, "rb") as h:
        h.read(4); ver, n = struct.unpack("<II", h.read(8)); fps, r = struct.unpack("<fI", h.read(8))
        v = t = 0
        for i in range(n):
            vc, tc, vo, to = struct.unpack("<IIII", h.read(16)); v += vc; t += tc
    print("%-28s %5.1f MB  frames %d  verts %7d  tris %8d  fps %.0f" % (f, os.path.getsize(p)/1048576.0, n, v, t, fps))
