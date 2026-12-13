"""Make the arcs bright blue and clear the scaffolding out of the way, in the FILE.

Why in the file and not in the viewport: the viewport route needs GeometryViewport
settings that only exist in the GUI, and the GUI has no reachable Python shell at
the moment.  Everything below is saved, so it survives Control-O / Control-S.

The arcs were dark navy: the material is a principled shader with a dark blue
albedo, and the viewport shows the shaded result, so emission barely registered.
Raising the albedo and the emission makes the tube read as electric blue.
"""
import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
HIPNC = r"C:\Users\BH20250611\Desktop\Houdini_flash.hipnc"

hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)

m = hou.node("/mat/ElectricArc")
SET = {
    "basecolorr": 0.30, "basecolorg": 0.62, "basecolorb": 1.00,
    "basecolor_usePointColor": 0,
    "rough": 0.50, "reflect": 0.10, "metallic": 0.0,
    "emitint": 4.0,
    "emitcolorr": 0.72, "emitcolorg": 0.86, "emitcolorb": 1.00,
    "emitcolor_usePointColor": 0,
    "emitillum": 1,
    "opac": 1.0, "opacpointalpha": 0, "alphacutoff": 0.0,
}
for k, v in SET.items():
    p = m.parm(k)
    if p is None:
        print("MISSING", k)
        continue
    p.set(v)
print("material -> bright blue, emitint 4.0")

HIDE = ("/obj/zz_studio", "/obj/cam_arcs", "/obj/cam_muzzle", "/obj/cam_look",
        "/obj/cam_emit", "/obj/env_arcs", "/obj/key_arcs",
        "/obj/UE_ElectricArcs", "/obj/UE_ArcPOP",
        "/obj/zz_emit_test", "/obj/zz_sdfbake")
hid = []
for path in HIDE:
    n = hou.node(path)
    if n is None:
        continue
    for flag in (hou.nodeFlag.Display, hou.nodeFlag.Render):
        try:
            n.setGenericFlag(flag, False)
        except Exception:
            pass
    hid.append(path.split("/")[-1])
print("hidden:", hid)

for path in ("/obj/UE_AR_Rifle", "/obj/UE_Lightning"):
    n = hou.node(path)
    if n is not None:
        for flag in (hou.nodeFlag.Display, hou.nodeFlag.Render):
            try:
                n.setGenericFlag(flag, True)
            except Exception:
                pass

hou.setFrame(80)
hou.playbar.setFrameRange(1, 160)
hou.playbar.setPlaybackRange(1, 160)

for dest in (HIP, HIPNC):
    try:
        hou.hipFile.save(file_name=dest, save_to_recent_files=True)
        print("saved", dest)
    except Exception as exc:
        print("save failed", dest, exc)
