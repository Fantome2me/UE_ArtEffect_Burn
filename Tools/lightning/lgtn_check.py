"""Sanity check the .lgtn bake frame by frame: NaN positions, index range,
degenerate bounds, empty frames.  Prints the first frame that breaks and why.
"""
import struct
import sys

import numpy as np

PATH = sys.argv[1] if len(sys.argv) > 1 else r"E:\UE_ArtEffect_Burn\Content\Lightning\UE_Lightning_160.lgtn"

with open(PATH, "rb") as fh:
    data = fh.read()

pos = 0
magic = data[0:4]
frame_count, fps, reserved = struct.unpack_from("<IIf", data, 4)
pos = 16
print("magic %r frames %d fps %.3f size %.2f MB" % (magic, frame_count, fps, len(data) / 1048576.0))

# header word layout is read again below from the loader: magic, version, count, fps
ver, count, fps2, res2 = struct.unpack_from("<IIfI", data, 4)
print("version %d count %d fps %.3f res %d" % (ver, count, fps2, res2))

pos = 20
frames = []
for i in range(count):
    voff, vcnt, toff, tcnt = struct.unpack_from("<IIII", data, pos)
    pos += 16
    frames.append((voff, vcnt, toff, tcnt))

vbase = pos
# vertices first, then triangles: find the triangle block by the max of the offsets
tbase = vbase + max(f[0] + f[1] for f in frames) * 12
print("vbase %d tbase %d file len %d" % (vbase, tbase, len(data)))

bad = 0
for i, (voff, vcnt, toff, tcnt) in enumerate(frames):
    v = np.frombuffer(data, dtype="<f4", count=vcnt * 3, offset=vbase + voff * 12).reshape(-1, 3)
    t = np.frombuffer(data, dtype="<i4", count=tcnt * 3, offset=tbase + toff * 12)
    nan = int(np.count_nonzero(~np.isfinite(v)))
    lo, hi = int(t.min()) if t.size else 0, int(t.max()) if t.size else 0
    span = v.max(axis=0) - v.min(axis=0) if v.size else np.zeros(3)
    problem = []
    if nan:
        problem.append("%d non-finite verts" % nan)
    if lo < 0 or hi >= vcnt:
        problem.append("index %d..%d outside 0..%d" % (lo, hi, vcnt - 1))
    if vcnt == 0 or tcnt == 0:
        problem.append("empty")
    if float(span.max()) > 500.0:
        problem.append("span %.1f cm" % float(span.max()))
    if problem:
        bad += 1
        print("frame %3d verts %5d tris %5d  %s" % (i, vcnt, tcnt, "; ".join(problem)))

print("bad frames: %d of %d" % (bad, count))
