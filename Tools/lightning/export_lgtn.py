"""Bake the approved Houdini lightning into a compact binary frame sequence for UE.

Why not Alembic: this Houdini install is Apprentice, and the Alembic ROP refuses
to run there ("Alembic export is only supported in Houdini Core and FX").
FBX cannot carry a mesh whose topology changes every frame either. So the
sequence is written as positions + triangles, which is all the arcs need.

Coordinate conversion, measured by matching boxes (Houdini raw vs the UE
SKM_Rifle asset bounds), both in centimetres:

    Houdini raw   X [-3.197,  2.690]  Y [-26.963, 50.834]  Z [-10.834, 17.596]
    UE mesh       X [-3.197,  2.690]  Y [-26.963, 50.834]  Z [-10.834, 17.596]
                  (origin -0.2532 +- 2.9436, 11.9353 +- 38.8988, 3.3809 +- 14.2149)

so the axes map H_X -> UE_X, H_Y -> UE_Z, H_Z -> UE_Y.  Emitting that
permutation as-is is a reflection (det -1), which flips the triangle winding;
negating X restores a proper rotation (det +1) and only mirrors the arcs about
the gun's own centre plane, which is symmetric there anyway.

    P_ue = ( -(P_raw.x) ,  P_raw.z ,  P_raw.y ) * 100
    P_raw = P_centered + (-0.002532, +0.033809, +0.119353)      [metres]

File format (little endian):

    char[4]  "LGTN"
    uint32   version    = 1
    uint32   frameCount
    float32  fps
    uint32   reserved   = 0
    frame entry x frameCount:
        uint32 vertCount
        uint32 triCount
        uint32 vertOffset   (in vertices)
        uint32 triOffset    (in triangles)
    float32 x totalVerts*3      positions, centimetres
    uint32  x totalTris*3       triangle indices, local to their own frame
"""

import hou
import os
from array import array

HIP = os.environ.get('DSH_HIP', r'C:\Users\BH20250611\Desktop\Houdini_flash.hip')
DST = os.environ.get('DSH_OUT', r'E:\UE_ArtEffect_Burn\Content\Lightning\UE_Lightning_160.lgtn')
SRC = '/obj/UE_Lightning/OUT_Lightning'
F1, F2 = 1, 160

OFF = (0.2532, 11.93528, 3.38088)   # centimetres, in UE axes after the negation of X

hou.hipFile.load(HIP, suppress_save_prompt=True)
node = hou.node(SRC)
assert node is not None, SRC

frames = []      # (vertCount, triCount, vertOffset, triOffset)
allverts = array('f')
alltris = array('I')
nverts = 0
ntris = 0
stats = []

for frame in range(F1, F2 + 1):
    hou.setFrame(frame)
    geo = node.geometry()
    pts = geo.points()
    prims = geo.prims()

    vcount = len(pts)
    tx, ty, tz = OFF
    for p in pts:
        x, y, z = p.position()
        allverts.append(-x * 100.0 + tx)
        allverts.append(z * 100.0 + ty)
        allverts.append(y * 100.0 + tz)

    tstart = ntris
    for pr in prims:
        ids = [pt.number() for pt in pr.points()]
        if len(ids) < 3:
            continue
        for k in range(1, len(ids) - 1):
            alltris.append(ids[0])
            alltris.append(ids[k])
            alltris.append(ids[k + 1])
            ntris += 1
    tc = ntris - tstart

    frames.append((vcount, tc, nverts, tstart))
    nverts += vcount
    stats.append((frame, vcount, tc))

if not hou.node('/obj').path():
    pass

import os
os.makedirs(os.path.dirname(DST), exist_ok=True)

with open(DST, 'wb') as f:
    f.write(b'LGTN')
    f.write(array('I', [1, len(frames), 0, 0]).tobytes())   # version, count, fps placeholder, reserved
    for (vcount, tc, voff, toff) in frames:
        f.write(array('I', [vcount, tc, voff, toff]).tobytes())
    f.write(allverts.tobytes())
    f.write(alltris.tobytes())

# patch the fps in now that we know it (offset 12)
with open(DST, 'r+b') as f:
    f.seek(12)
    f.write(array('f', [hou.fps()]).tobytes())

print('frames      ', len(frames))
print('total verts ', nverts)
print('total tris  ', ntris)
print('fps         ', hou.fps())
print('size MB     ', round(os.path.getsize(DST) / (1024.0 * 1024.0), 2))
print('per-frame verts min/max', min(s[1] for s in stats), max(s[1] for s in stats))
print('per-frame tris  min/max', min(s[2] for s in stats), max(s[2] for s in stats))
print('f80 sample   ', [s for s in stats if s[0] == 80])
print('bbox of frame 80 (UE cm):')
hou.setFrame(80)
g = node.geometry()
b = g.boundingBox()
vmin, vmax = b.minvec(), b.maxvec()
xa = -vmin[0] * 100.0 + OFF[0]
xb = -vmax[0] * 100.0 + OFF[0]
print('   X', round(min(xa, xb), 3), '..', round(max(xa, xb), 3))
print('   Y', round(vmin[2] * 100 + OFF[1], 3), '..', round(vmax[2] * 100 + OFF[1], 3))
print('   Z', round(vmin[1] * 100 + OFF[2], 3), '..', round(vmax[1] * 100 + OFF[2], 3))
