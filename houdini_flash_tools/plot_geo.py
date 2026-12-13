"""Geometry-only wireframe plot: project the cooked polylines through the look-dev
camera and draw them with Pillow.

Karma costs ~60 s per frame and gives no attribution; this costs ~3 s and draws
each layer in its own colour, so "which chain draws the long straight line" stops
being a guess.  Nothing touches the GUI.

DSH_FRAMES   comma separated
DSH_TAG      filename tag
DSH_VIEW     full | mid | close | q34
"""
import json
import math
import os

import hou
from PIL import Image, ImageDraw

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
DIRP = r"C:\Users\BH20250611\Desktop\Houdini_flash_files"
TAG = os.environ.get("DSH_TAG", "plot")
FRAMES = [int(x) for x in os.environ.get("DSH_FRAMES", "80").split(",")]
VIEW = os.environ.get("DSH_VIEW", "full")

W, H = 1200, 620
APERTURE = 41.4214          # Houdini default cam aperture (diagonal, mm)

VIEWS = {
    "full":  ((0.62, 0.09, 0.26), (0.00, 0.075, 0.235), 50.0),
    "mid":   ((0.30, 0.09, 0.26), (0.00, 0.080, 0.240), 50.0),
    "close": ((0.16, 0.10, 0.27), (0.03, 0.085, 0.250), 50.0),
    "q34":   ((0.38, 0.28, 0.30), (0.00, 0.070, 0.240), 50.0),
    # first-person, looking down the barrel from behind the stock: this is the UE
    # viewpoint, and it is where a planar zigzag collapses into a blob
    "fps":   ((0.075, 0.165, -0.330), (0.002, 0.072, 0.250), 30.0),
}

rep = {"frames": {}}


def camera(pos, target, focal):
    p = hou.Vector3(*pos)
    f = (hou.Vector3(*target) - p).normalized()
    zax = -f
    up = hou.Vector3(0, 1, 0)
    if abs(zax.dot(up)) > 0.99:
        up = hou.Vector3(1, 0, 0)
    xax = up.cross(zax).normalized()
    yax = zax.cross(xax).normalized()
    return p, xax, yax, zax, focal


class Cam(object):
    def __init__(self, pos, xax, yax, zax, focal):
        self.p = pos
        self.axes = (xax, yax, zax)
        diag = math.sqrt(W * W + H * H)
        self.aper_x = APERTURE * (W / diag)
        self.f_px = (W * 0.5) / math.tan(math.atan(self.aper_x * 0.5 / focal))
        self.cx = W * 0.5
        self.cy = H * 0.5

    def project(self, P):
        d = P - self.p
        cx = d.dot(self.axes[0])
        cy = d.dot(self.axes[1])
        cz = d.dot(self.axes[2])
        depth = -cz
        if depth <= 1e-4:
            return None
        s = self.f_px / depth
        # PIL image rows grow downward, camera Y grows upward
        return (self.cx + cx * s, self.cy - cy * s, depth, s)


def add_chain(img, cam, pts, col, wmul=1.0):
    d = ImageDraw.Draw(img, "RGBA")
    prev = None
    for P, w in pts:
        pr = cam.project(P)
        if pr is None:
            prev = None
            continue
        x, y, dep, s = pr
        if prev is None:
            prev = (x, y, dep)
            continue
        px = max(1.0, w * s * wmul)
        a = 255 if px >= 1.6 else int(150 + 100 * px)
        d.line([prev[0], prev[1], x, y], fill=(col[0], col[1], col[2], a),
               width=int(round(min(px, 46.0))))
        prev = (x, y, dep)


def load_layers(geo, frame):
    out = {}
    for name in ("gen_fractal", "gen_sparks"):
        n = geo.node(name)
        if n is None:
            continue
        try:
            n.cook(force=True)
        except Exception as exc:
            out[name] = {"error": str(exc)[:200]}
            continue
        g = n.geometry()
        P = [p.position() for p in g.points()]
        chains = []
        for pr in g.prims():
            pts = pr.points()
            if len(pts) < 2:
                continue
            chains.append([(P[p.number()], p.floatAttribValue("width")) for p in pts])
        out[name] = {"chains": chains, "npts": len(P)}
    return out


def main():
    hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
    geo = hou.node("/obj/UE_Lightning")
    rifle = hou.node("/obj/UE_Lightning/rifle_geo_file")
    pos, target, focal = VIEWS.get(VIEW, VIEWS["full"])
    cam = Cam(*camera(pos, target, focal))

    rifle_pts = []
    if rifle is not None:
        try:
            rifle.cook(force=True)
            rifle_pts = [p.position() for p in rifle.geometry().points()]
        except Exception:
            pass

    for f in FRAMES:
        hou.setFrame(f)
        layers = load_layers(geo, f)
        panels = [("trunk", ["gen_fractal"]), ("spark", ["gen_sparks"]),
                  ("both", ["gen_fractal", "gen_sparks"])]
        img = Image.new("RGB", (W, H * len(panels)), (10, 11, 14))
        info = {}
        for pi, (label, names) in enumerate(panels):
            sub = Image.new("RGB", (W, H), (10, 11, 14))
            sd = ImageDraw.Draw(sub, "RGBA")
            for P in rifle_pts:
                pr = cam.project(P)
                if pr is not None:
                    x, y = pr[0], pr[1]
                    sd.rectangle([x - 0.5, y - 0.5, x + 0.5, y + 0.5],
                                 fill=(96, 100, 116, 255))
            for nm in names:
                lay = layers.get(nm, {})
                col = (150, 235, 255) if nm == "gen_fractal" else (255, 170, 90)
                for ch in lay.get("chains", []):
                    add_chain(sub, cam, ch, col)
                info["%s_%s" % (label, nm)] = len(lay.get("chains", []))
            ImageDraw.Draw(sub).text((10, 8), "%s  f%d  %s" % (label, f, VIEW),
                                     fill=(200, 205, 215))
            img.paste(sub, (0, H * pi))
            del sub
        path = os.path.join(DIRP, "plot_%s_%s_f%03d.png" % (VIEW, TAG, f))
        img.save(path)
        rep["frames"][f] = {"path": path, "counts": info}
        print("PLOT f%d -> %s %s" % (f, path, json.dumps(info)), flush=True)
    rep["ok"] = True


try:
    main()
except Exception:
    import traceback
    rep["error"] = traceback.format_exc()
    print("PLOT_FAIL " + rep["error"])
print("PLOT " + json.dumps(rep, ensure_ascii=False)[:1200])
