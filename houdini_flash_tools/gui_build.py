"""Injected into the live Houdini GUI: rebuild in the open scene (no reload, so
the Python Shell pane survives) and save the hip."""
import os

os.environ["DSH_NOLOAD"] = "1"
os.environ.pop("DSH_NOSAVE", None)

p = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\build_lightning_bolt.py"
src = open(p, "r", encoding="utf-8-sig").read()
g = {"__name__": "__main__", "__file__": p}
exec(compile(src, p, "exec"), g)
