"""Runs inside the Houdini GUI: make the viewport show the arcs the way they are
meant to look - shaded WITH materials, with viewport bloom on - and frame them.

Everything is wrapped because a wrong signature on one of these must not abort
the rest.
"""
import json
import traceback

import hou

rep = {"ok": [], "fail": []}


def try_set(label, fn):
    try:
        fn()
        rep["ok"].append(label)
    except Exception as exc:
        rep["fail"].append("%s: %s" % (label, exc))


d = hou.ui.curDesktop()
view = None
for t in d.paneTabs():
    if t.type() == hou.paneTabType.SceneViewer:
        view = t
        break

if view is None:
    rep["fail"].append("no SceneViewer tab")
else:
    vp = view.curViewport()
    s = vp.settings()

    try_set("showMaterials", lambda: s.showMaterials(True))
    try_set("setAmbientOcclusion", lambda: s.setAmbientOcclusion(True))
    try_set("setBloom", lambda: s.setBloom(True))
    try_set("setBloomIntensity", lambda: s.setBloomIntensity(0.85))
    try_set("setBloomThreshold", lambda: s.setBloomThreshold(0.55))
    try_set("setBloomScale", lambda: s.setBloomScale(1.8))
    try_set("setHdrRendering", lambda: s.setHdrRendering(True))
    try_set("setShadowQuality", lambda: s.setShadowQuality(1))
    try_set("setTransparencyQuality", lambda: s.setTransparencyQuality(2))
    try_set("setMaterialUpdate", lambda: s.setMaterialUpdate(True))
    try_set("setDisplayTextures", lambda: s.setDisplayTextures(True))

    # show the effect node and frame everything that is visible
    try_set("display UE_Lightning", lambda: hou.node("/obj/UE_Lightning").setDisplayFlag(True))
    try_set("display UE_AR_Rifle", lambda: hou.node("/obj/UE_AR_Rifle").setDisplayFlag(True))
    try_set("current node", lambda: view.setCurrentNode(hou.node("/obj/UE_Lightning/OUT_Lightning")))
    try_set("frame all", lambda: vp.frameAll())
    try_set("redraw", lambda: hou.ui.triggerUpdate() if hasattr(hou.ui, "triggerUpdate") else None)

    try:
        rep["after"] = {
            "showingMaterials": s.showingMaterials(),
            "getBloom": s.getBloom(),
            "bloomIntensity": s.getBloomIntensity(),
        }
    except Exception:
        rep["fail"].append("read back: " + traceback.format_exc())

with open(r"E:\UE_ArtEffect_Burn\houdini_flash_tools\vp_look.json", "w", encoding="utf-8") as fh:
    fh.write(json.dumps(rep, ensure_ascii=False, indent=1, default=str))
print("VP LOOK " + json.dumps(rep, ensure_ascii=False, default=str)[:400])
