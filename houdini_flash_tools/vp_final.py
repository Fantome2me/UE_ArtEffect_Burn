"""Runs inside the Houdini GUI: finish the viewport setup, park on a frame that
shows a full bolt, and SAVE the hip so the user gets all of it back on reopen."""
import json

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

try_set("frame 50", lambda: hou.setFrame(50))
try_set("play range", lambda: hou.playbar.setPlaybackRange(1, 160))
try_set("frame range", lambda: hou.playbar.setFrameRange(1, 160))

if view is not None:
    vp = view.curViewport()
    s = vp.settings()
    try_set("materials", lambda: s.showMaterials(True))
    try_set("bloom", lambda: s.setBloom(True))
    try_set("bloom intensity", lambda: s.setBloomIntensity(0.9))
    try_set("bloom threshold", lambda: s.setBloomThreshold(0.5))
    try_set("bloom scale", lambda: s.setBloomScale(2.0))
    # headlight full blast washes the rifle out to white, which then competes with
    # the arcs for attention
    try_set("headlight", lambda: s.setHeadlightIntensity(0.35))
    try_set("ambient occlusion", lambda: s.setAmbientOcclusion(True))
    try_set("hdr", lambda: s.setHdrRendering(True))
    try_set("current node", lambda: view.setCurrentNode(hou.node("/obj/UE_Lightning/OUT_Lightning")))
    try_set("frame all", lambda: vp.frameAll())

    # leave the network editor on the effect so the node chain is visible
    for p in d.paneTabs():
        if p.type() == hou.paneTabType.NetworkEditor:
            try_set("network pwd", lambda p=p: p.setPwd(hou.node("/obj/UE_Lightning")))
            break

try_set("save", lambda: hou.hipFile.save(file_name=r"C:\Users\BH20250611\Desktop\Houdini_flash.hip",
                                         save_to_recent_files=True))
rep["saved"] = hou.hipFile.path()

with open(r"E:\UE_ArtEffect_Burn\houdini_flash_tools\vp_final.json", "w", encoding="utf-8") as fh:
    fh.write(json.dumps(rep, ensure_ascii=False, indent=1, default=str))
print("VP FINAL " + json.dumps(rep, ensure_ascii=False, default=str)[:400])
