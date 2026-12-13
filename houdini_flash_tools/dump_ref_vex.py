"""Dump the real VEX code out of the reference network.

The previous node/parm dump joined every parm value with spaces, which destroyed
multi-line snippets.  This walks the lightning network and writes each snippet to
its own block so the actual maths can be read.
"""
import os

import hou

HIP = os.environ["DSH_HIP"]
OUT = os.environ["DSH_OUT"]
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)

blocks = []


def walk(node):
    for ch in node.children():
        for p in ch.parms():
            if p.parmTemplate().type() != hou.parmTemplateType.String:
                continue
            name = p.name().lower()
            if not any(k in name for k in ("snippet", "vex", "code")):
                continue
            try:
                code = p.eval()
            except Exception:
                continue
            if not code or not code.strip():
                continue
            blocks.append("=" * 78)
            blocks.append("### %s  [%s]  parm=%s" % (ch.path(), ch.type().name(), p.name()))
            blocks.append("=" * 78)
            blocks.append(code.rstrip())
            blocks.append("")
        walk(ch)


root = hou.node("/obj/fxLightning_setup")
if root is None:
    raise SystemExit("no fxLightning_setup")
walk(root)

with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(blocks))
print("WROTE %s  (%d blocks, %d chars)" % (OUT, len(blocks) // 5, len("\n".join(blocks))))
