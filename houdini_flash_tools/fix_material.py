"""Final consolidation of the arc material.

Everything measured about COLOUR and LIGHT in this scene, so it is not re-broken:

  albedo from Cd (basecolor_usePointColor=1) -- the arcs then render as a dark
  surface, because they sit on the camera side of a back-lit gun inside a closed
  studio box, so there is no light for an albedo to reflect.

  emission from Cd (emitcolor_usePointColor=1) -- renders nothing at all.

  emission from a flat colour (emitcolor_usePointColor=0) -- works; this is what
  made the bolt white.

  opacity from a point attribute that does not exist (opacpointalpha=1) -- alpha
  cuts the surface, so a real tube draws as a thin line.

Final: flat emission carries the light, a little blue albedo keeps the tube
readable in the viewport if the emission path differs there, and no attribute
drives either one.
"""
import hou

HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"

hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
mat = hou.node("/mat")
old = mat.node("ElectricArc")
if old is not None:
    old.destroy()
m = mat.createNode("principledshader::2.0", "ElectricArc")
m.setColor(hou.Color((0.55, 0.75, 1.0)))
SET = {
    # a small blue albedo: readable even if a renderer ignores emission
    "basecolorr": 0.12, "basecolorg": 0.22, "basecolorb": 0.45,
    "basecolor_usePointColor": 0,
    "rough": 0.6, "reflect": 0.0, "metallic": 0.0,
    # the light itself
    "emitint": 3.0,
    "emitcolorr": 0.90, "emitcolorg": 0.96, "emitcolorb": 1.00,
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
print("material finalised:", m.path())
hou.hipFile.save(file_name=HIP, save_to_recent_files=True)
print("saved")
