"""Rebuild arc_tubes with an explicit ring counter.

Symptom: the display geometry contained a quad whose two vertices were 202.9 mm
apart, and that number did NOT change when the tube radius changed from 4 mm to
8 mm.  A quad in a 6-sided tube can only span one ring step (<= 26 mm here), so
rings from different points were being written to the same place.

Cause: `int base = npoints(0);` inside the detail wrangle.  In a detail wrangle
`npoints(0)` reports the INPUT geometry, not the growing output, so every prim
computed the same `base` and the rings overwrote each other -- the mesh came out
as a pile of slivers that read as coloured speckle in both the viewport and a
render (and why a 4 mm tube and a 16 mm tube looked alike).

Fix: count rings explicitly.
    base = orig_pts + nrings * sides
where nrings is our own counter, so the index math cannot depend on how
npoints() behaves.  Also stops writing the N attribute (it is dropped anyway).
"""
import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"

VEX = r"""
int sides = max(chi("sides"), 3);
int npr = nprimitives(0);
int orig_pts = npoints(0);
int nrings = 0;
for (int p = npr - 1; p >= 0; p--) {
    int pts[] = primpoints(0, p);
    int n = len(pts);
    if (n < 2) {
        removeprim(0, p, 0);
        continue;
    }
    int base = orig_pts + nrings * sides;
    vector prevN = set(0.0, 0.0, 0.0);
    for (int i = 0; i < n; i++) {
        vector P  = point(0, "P", pts[i]);
        float  w  = point(0, "width", pts[i]);
        vector Cd = point(0, "Cd", pts[i]);
        if (w <= 0.0) w = 0.0003;
        vector T;
        if (i == 0)          T = point(0, "P", pts[1]) - P;
        else if (i == n - 1) T = P - point(0, "P", pts[n - 2]);
        else                 T = point(0, "P", pts[i + 1]) - point(0, "P", pts[i - 1]);
        float tl = length(T);
        T = tl > 1.0e-8 ? T / tl : set(0.0, 0.0, 1.0);
        vector N;
        if (i == 0) {
            vector ref = abs(T.y) > 0.9 ? set(1.0, 0.0, 0.0) : set(0.0, 1.0, 0.0);
            N = ref - T * dot(ref, T);
        } else {
            N = prevN - T * dot(prevN, T);
        }
        float nl = length(N);
        N = nl > 1.0e-8 ? N / nl : set(0.0, 1.0, 0.0);
        vector B = cross(T, N);
        prevN = N;
        int cur_first = base + i * sides;
        for (int k = 0; k < sides; k++) {
            float aa = 6.2831853 * (float(k) + 0.5) / float(sides);
            vector off = (cos(aa) * N + sin(aa) * B) * w;
            int rp = addpoint(0, P + off);
            setpointattrib(0, "Cd", rp, Cd);
        }
        if (i > 0) {
            int prev_first = base + (i - 1) * sides;
            for (int k = 0; k < sides; k++) {
                int k2 = (k + 1) % sides;
                int quad = addprim(0, "poly");
                addvertex(0, quad, prev_first + k);
                addvertex(0, quad, cur_first + k);
                addvertex(0, quad, cur_first + k2);
                addvertex(0, quad, prev_first + k2);
            }
        }
    }
    nrings += n;
    removeprim(0, p, 0);
}
for (int i = orig_pts - 1; i >= 0; i--) removepoint(0, i);
"""

hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
geo = hou.node("/obj/UE_Lightning")
tubes = geo.node("arc_tubes")
if tubes is None:
    raise RuntimeError("arc_tubes missing")
tubes.parm("snippet").set(VEX)
print("snippet replaced, sides =", tubes.parm("sides").eval())

gen = geo.node("gen_fractal")
for k, v in (("standoff", 0.015), ("trunk_lift", 0.020), ("root_width", 0.004)):
    if gen.parm(k) is not None:
        gen.parm(k).set(v)
        print("  %s = %.4f" % (k, v))

hou.setFrame(80)
tubes.cook(force=True)
g = tubes.geometry()
spans = []
for pr in g.prims():
    P = [p.position() for p in pr.points()]
    n = len(P)
    if n < 3:
        continue
    spans.append(max((P[i] - P[j]).length() for i in range(n) for j in range(i + 1, n)))
spans.sort()
print("tubes pts=%d prims=%d  quad span max %.4f m  median %.4f  >30mm: %d"
      % (len(g.points()), len(g.prims()), spans[-1], spans[len(spans) // 2],
         len([s for s in spans if s > 0.030])))
bb = g.boundingBox()
print("bbox", [round(v, 3) for v in list(bb.minvec()) + list(bb.maxvec())])

hou.hipFile.save(file_name=HIP, save_to_recent_files=True)
print("saved", hou.hipFile.path())
