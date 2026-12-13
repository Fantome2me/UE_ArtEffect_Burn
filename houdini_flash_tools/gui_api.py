"""Ask the live viewport API what it can actually do, so the next step is not a guess."""
import hou

lines = []
try:
    tabs = [t for t in hou.ui.curDesktop().paneTabs() if t.type().name() == "SceneViewer"]
    lines.append("sceneviewers=%d" % len(tabs))
    if tabs:
        vp = tabs[0].curViewport()
        lines.append("VP: " + ",".join(sorted(
            m for m in dir(vp) if m.startswith(("set", "frame", "home", "view", "cam", "use")))))
        st = vp.settings()
        lines.append("ST: " + ",".join(sorted(
            m for m in dir(st) if m.startswith(("set", "show", "display", "hdr")))))
except Exception as exc:
    lines.append("ERR %r" % (exc,))

for ln in lines:
    print("API " + ln)
