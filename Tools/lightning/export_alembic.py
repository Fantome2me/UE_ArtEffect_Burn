"""Bake the approved Houdini lightning into an Alembic whose coordinates are
already in Unreal's SKM_Rifle mesh space (centimetres, X/Y/Z as UE expects).

Relationship measured by matching bounding boxes:
    H_raw = P_centered + (-0.0025320, +0.0338088, +0.1193528)     [metres]
    UE_cm = ( H_raw.x, H_raw.z, H_raw.y ) * 100

Verification (Houdini raw box vs UE SKM_Rifle bounds, both in cm):
    X  [-3.197,  2.690]   vs  origin -0.2532 +- 2.9436
    Y  [-26.963, 50.834]  vs  origin 11.9353 +- 38.8988
    Z  [-10.834, 17.596]  vs  origin  3.3809 +- 14.2149
"""

import hou, sys

HIP = r'C:\Users\BH20250611\Desktop\Houdini_flash.hip'
ABC = r'E:\UE_ArtEffect_Burn\Tools\lightning\UE_Lightning_160.abc'
F1, F2 = 1, 160

hou.hipFile.load(HIP, suppress_save_prompt=True)

src = hou.node('/obj/UE_Lightning/OUT_Lightning')
print('source node:', src.path())
print('inputs of OUT_Lightning:', [i.path() if i else None for i in src.inputs()])

# --- fresh export container, does not touch the deliverable network -------------
old = hou.node('/obj/UE_Lightning_EXPORT')
if old:
    old.destroy()
obj = hou.node('/obj').createNode('geo', 'UE_Lightning_EXPORT')
obj.moveToGoodPosition()

merge = obj.createNode('object_merge', 'src')
merge.parm('objpath1').set('/obj/UE_Lightning/OUT_Lightning')
merge.parm('xformtype').set(0)      # no transform: source coords come through as they are

bake = obj.createNode('attribwrangle', 'bake_ue_space')
bake.setInput(0, merge)
bake.parm('class').set(0)          # run over points
bake.parm('snippet').set(
    "vector pc = @P;\n"
    "@P = set(pc.x * 100.0 - 0.25320,\n"
    "         pc.z * 100.0 + 11.93528,\n"
    "         pc.y * 100.0 +  3.38088);\n"
)

out = obj.createNode('null', 'OUT')
out.setInput(0, bake)
out.setDisplayFlag(True)
out.setRenderFlag(True)

# --- alembic -------------------------------------------------------------------
for n in list(hou.node('/out').children()):
    if n.name().startswith('alembic_ue'):
        n.destroy()
rop = hou.node('/out').createNode('alembic', 'alembic_ue')
rop.parm('use_sop_path').set(1)
rop.parm('sop_path').set(out.path())
rop.parm('filename').set(ABC)
rop.parm('mkpath').set(1)
rop.parm('render_full_range').set(0)
rop.parm('trange').set(1)
rop.parm('f1').set(F1)
rop.parm('f2').set(F2)
rop.parm('f3').set(1)
# positions only: the arcs are drawn unlit, so attributes would just be dead weight
rop.parm('pointAttributes').set('')
rop.parm('vertexAttributes').set('')
rop.parm('primitiveAttributes').set('')
rop.parm('detailAttributes').set('')
rop.parm('save_attributes').set(0)
rop.parm('save_hidden').set(1)
rop.parm('collapse').set(0)

print('exporting', ABC, 'frames', F1, '-', F2, 'fps', hou.fps())
rop.parm('execute').pressButton()
print('done')
