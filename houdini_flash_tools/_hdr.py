import struct
p = r"E:\UE_ArtEffect_Burn\Content\Lightning\UE_Lightning_160.lgtn"
with open(p, "rb") as f:
    magic = f.read(4)
    ver, nframes = struct.unpack("<II", f.read(8))
    fps, res = struct.unpack("<fI", f.read(8))
    tot_v = tot_t = 0
    for i in range(nframes):
        vc, tc, vo, to = struct.unpack("<IIII", f.read(16))
        tot_v += vc; tot_t += tc
print(magic, ver, nframes, fps)
print("total verts", tot_v, "tris", tot_t)
