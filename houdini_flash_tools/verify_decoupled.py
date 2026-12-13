import json
import hou
HIP = r"C:\Users\BH20250611\Desktop\Houdini_flash.hip"
hou.hipFile.load(HIP, suppress_save_prompt=True, ignore_load_warnings=True)
obj = hou.node("/obj")
geo = obj.node("UE_Lightning")
out = geo.node("OUT_Lightning")
rifle = obj.node("UE_AR_Rifle")
rep = {"inputs": [c.path() if c else None for c in (out.input(0),)],
       "gen_inputs": []}
gen = geo.node("gen_fractal")
for i in range(3):
    rep["gen_inputs"].append(gen.input(i).path() if gen.input(i) else None)

def sample(f):
    hou.setFrame(f)
    out.cook(force=True)
    g = out.geometry()
    bb = g.boundingBox()
    return {"pts": g.intrinsicValue("pointcount"),
            "bbox": [round(v, 4) for v in list(bb.minvec()) + list(bb.maxvec())]}

rifle.setDisplayFlag(True)
rep["rifle_on"] = {str(f): sample(f) for f in (50, 110)}
rifle.setDisplayFlag(False)
rep["rifle_off"] = {str(f): sample(f) for f in (50, 110)}
rep["identical"] = rep["rifle_on"] == rep["rifle_off"]
print("DECOUPLED " + json.dumps(rep, ensure_ascii=False, indent=1, default=str))
