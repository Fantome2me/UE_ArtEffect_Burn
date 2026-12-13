"""Composite the arcs over a gun plate the way they will actually look.

Why not Karma: this effect is UNLIT.  In Unreal it is an emissive material and the
scene lighting is irrelevant, but in Karma the arcs sit in the key light's shadow
inside a closed studio box, so a physically lit render shows them as dark shapes
(measured: albedo 2.1 renders dark, point-colour emission does not render at all).
Rendering an unlit element through a lit renderer is the wrong measurement.

What this does instead: projects the real tube geometry (quads with their real
widths and their real Cd) through the look-dev camera and shades each quad with
its own Cd, in three passes -- a wide dim halo, a mid, and a thin hot core -- then
adds that over a Karma plate of the gun alone.  The result is the geometry and the
colour that are in the .hip, with the bloom the Karma renderer cannot provide.

DSH_FRAMES   comma separated frame numbers
DSH_PLATE    plate png (default: the gun-only look render)
"""
import json
import math
import os

import hou
from PIL import Image, ImageChops, ImageDraw

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
DIRP = r"C:\Users\BH20250611\Desktop\Houdini_flash_files"
FRAMES = [int(x) for x in os.environ.get("DSH_FRAMES", "80").split(",")]
TAG = os.environ.get("DSH_TAG", "em")
PLATE = os.environ.get("DSH_PLATE", os.path.join(DIRP, "look_full_hideall_f080.png"))

W, H = 1280, 720
APERTURE = 41.4214
VIEWS = {
    "full": ((0.62, 0.09, 0.26), (0.00, 0.075, 0.235), 50.0),
    "mid": ((0.30, 0.09, 0.26), (0.00, 0.080, 0.240), 50.0),
    "q34": ((0.38, 0.28, 0.30), (0.00, 0.070, 0.240), 50.0),
}
VIEW = os.environ.get("DSH_VIEW", "full")
EXPOSURE = float(os.environ.get("DSH_EXPOSURE", "1.25"))

rep = {"plate": PLATE, "view": VIEW}


class Cam(object):
    def __init__(self, pos, target, focal):
        p = hou.Vector3(*pos)
        f = (hou.Vector3(*target) - p).normalized()
        zax = -f
        up = hou.Vector3(0, 1, 0)
        if abs(zax.dot(up)) > 0.99:
            up = hou.Vector3(1, 0, 0)
        self.p = p
        self.ax = (up.cross(zax).normalized(), zax.cross(up.cross(zax).normalized()),
                   zax)
        diag = math.sqrt(W * W + H * H)
        aper_x = APERTURE * (W / diag)
        self.f_px = (W * 0.5) / math.tan(math.atan(aper_x * 0.5 / focal))

    def project(self, P):
        d = P - self.p
        x = d.dot(self.ax[0])
        y = d.dot(self.ax[1])
        z = d.dot(self.ax[2])
        depth = -z
        if depth <= 1e-4:
            return None
        s = self.f_px / depth
        return (W * 0.5 + x * s, H * 0.5 - y * s, depth)


def tonemap(c):
    out = []
    for v in c:
        v = max(v, 0.0) * EXPOSURE
        v = 1.0 - math.exp(-v)
        out.append(int(max(0.0, min(1.0, v)) * 255))
    return tuple(out)


def quads(geo):
    """Tube quads with the Cd of their first point, back to front."""
    out = []
    for pr in geo.prims():
        pts = pr.points()
        if len(pts) < 3:
            continue
        out.append(([p.position() for p in pts], pts[0].attribValue("Cd")))
    return out


def draw_pass(layer, cam, items, scale, gain, alpha):
    d = ImageDraw.Draw(layer, "RGBA")
    for P, cd in items:
        if len(P) != 4:
            continue
        pr = [cam.project(p) for p in P]
        if any(q is None for q in pr):
            continue
        xs = [q[0] for q in pr]
        ys = [q[1] for q in pr]
        # A tube quad is at most a few tens of pixels across.  Anything spanning
        # more than 90 px is a ring face seen edge-on or a degenerate polygon, and
        # filling it drew a straight beam across the whole frame plus white
        # asterisks at the muzzle -- that was the "laser" in earlier composites.
        if max(xs) - min(xs) > 90.0 or max(ys) - min(ys) > 90.0:
            continue
        if (max(xs) - min(xs)) < 0.7 and (max(ys) - min(ys)) < 0.7:
            continue
        cx = sum(xs) / 4.0
        cy = sum(ys) / 4.0
        poly = [(cx + (q[0] - cx) * scale, cy + (q[1] - cy) * scale) for q in pr]
        col = tonemap([c * gain for c in cd])
        d.polygon(poly, fill=(col[0], col[1], col[2], alpha))


def main():
    hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
    geo = hou.node("/obj/UE_Lightning")
    tubes = geo.node("arc_tubes")
    pos, target, focal = VIEWS.get(VIEW, VIEWS["full"])
    cam = Cam(pos, target, focal)
    plate = Image.open(PLATE).convert("RGB").resize((W, H))

    for f in FRAMES:
        hou.setFrame(f)
        try:
            tubes.cook(force=True)
        except Exception as exc:
            rep.setdefault("errors", []).append("f%d: %s" % (f, str(exc)[:200]))
            continue
        g = tubes.geometry()
        items = quads(g)
        # painter order: farthest first
        items.sort(key=lambda it: -cam.project(it[0][0])[2])
        arc = Image.new("RGB", (W, H), (0, 0, 0))
        # halo -> mid -> core.  Scale is about each quad's own centroid, so the
        # halo is a fattened copy of the same tube and cannot drift off it.
        draw_pass(arc, cam, items, 3.6, 0.22, 210)
        draw_pass(arc, cam, items, 1.9, 0.55, 235)
        draw_pass(arc, cam, items, 1.0, 1.00, 255)
        if os.environ.get("DSH_DEBUG") == "1":
            arc.save(os.path.join(DIRP, "emit_dbg_arc_f%03d.png" % f))
            sizes = []
            for P, cd in items:
                if len(P) != 4:
                    continue
                pr = [cam.project(p) for p in P]
                if any(q is None for q in pr):
                    continue
                xs = [q[0] for q in pr]
                ys = [q[1] for q in pr]
                sizes.append((round(max(xs) - min(xs), 1), round(max(ys) - min(ys), 1)))
            sizes.sort(key=lambda s: -(s[0] + s[1]))
            rep[str(f) + "_sizes"] = {"n": len(sizes), "biggest": sizes[:8],
                                 "median": sizes[len(sizes) // 2] if sizes else None}
        out = ImageChops.add(plate, arc)
        path = os.path.join(DIRP, "emit_%s_f%03d.png" % (TAG, f))
        out.save(path)
        rep[f] = {"path": path, "quads": len(items),
                  "size": os.path.getsize(path)}
        print("EMIT f%d -> %s  quads=%d" % (f, path, len(items)), flush=True)
    rep["ok"] = True


try:
    main()
except Exception:
    import traceback
    rep["fatal"] = traceback.format_exc()
print("EMIT " + json.dumps(rep, ensure_ascii=False)[:900])
