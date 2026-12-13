"""Dump the node tree of an extracted reference .hip, so the technique can be read
off the actual networks instead of inferred from tutorial subtitles."""
import json
import os

import hou

path = os.environ["DSH_HIP"]
hou.hipFile.load(path, suppress_save_prompt=True, ignore_load_warnings=True)

lines = []


def walk(node, depth, maxdepth, prefix=""):
    if depth > maxdepth:
        return
    for ch in node.children():
        lines.append("%s%s  [%s]" % ("  " * depth, ch.name(), ch.type().name()))
        walk(ch, depth + 1, maxdepth, prefix)


lines.append("APP " + hou.applicationVersionString())
lines.append("ROOT networks:")
for net in ("/obj", "/mat", "/out", "/img", "/stage"):
    n = hou.node(net)
    if n is not None:
        lines.append("  %s: %s" % (net, ", ".join(c.name() for c in n.children())))

for target in ("/obj/fxLightning_setup", "/obj/RENDER_Lightning", "/mat/lightning"):
    n = hou.node(target)
    if n is None:
        lines.append("MISSING %s" % target)
        continue
    lines.append("")
    lines.append("=== %s [%s] ===" % (target, n.type().name()))
    walk(n, 1, 3)

# parameters on the main lightning SOP network's nodes are what actually define
# the look, so record them too
n = hou.node("/obj/fxLightning_setup")
if n is not None:
    lines.append("")
    lines.append("=== fxLightning_setup parameters ===")
    for ch in n.children():
        prms = []
        for p in ch.parms():
            if p.name().startswith(("group", "editor", "sel", "opt", "uiv", "spare_ui")):
                continue
            try:
                v = p.eval()
            except Exception:
                continue
            if isinstance(v, (int, float, str)):
                prms.append("%s=%s" % (p.name(), v))
        if prms:
            lines.append("%s [%s]: %s" % (ch.name(), ch.type().name(), "  ".join(prms[:24])))

text = "\n".join(lines)
print(text)
out = os.environ.get("DSH_OUT")
if out:
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(text)
