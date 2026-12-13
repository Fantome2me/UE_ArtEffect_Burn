import struct, statistics
p = r"E:\UE_ArtEffect_Burn\Content\Lightning\UE_Lightning_160.lgtn"
with open(p, "rb") as f:
    f.read(4); ver, n = struct.unpack("<II", f.read(8)); fps, res = struct.unpack("<fI", f.read(8))
    v = []
    for i in range(n):
        vc, tc, vo, to = struct.unpack("<IIII", f.read(16))
        v.append(vc)
m, s = statistics.mean(v), statistics.pstdev(v)
print("frames", n, "mean %.0f  sd %.0f  cv %.3f" % (m, s, s/m))
print("min %d (f%d)  max %d (f%d)" % (min(v), v.index(min(v))+1, max(v), v.index(max(v))+1))
print("p05 %.0f  p50 %.0f  p95 %.0f" % (sorted(v)[int(n*0.05)], sorted(v)[n//2], sorted(v)[int(n*0.95)]))
worst = sorted(range(n), key=lambda i: -v[i])[:8]
print("densest frames:", [(i+1, v[i]) for i in worst])
spark = sum(1 for x in v if x > m*1.15)
print("frames > mean+15%%: %d of %d" % (spark, n))
