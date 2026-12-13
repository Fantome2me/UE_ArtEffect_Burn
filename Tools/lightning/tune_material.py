"""Retune the arc material without rebuilding anything.

    python tune_material.py      (via -run=pythonscript)

Values live in the PARAMS block below so a round of feedback is one edit and
one run of the commandlet, not a C++ rebuild.
"""

import unreal, traceback

OUT = r"E:\UE_ArtEffect_Burn\Tools\lightning\mat_out.txt"

# ---------------------------------------------------------------- parameters
INTENSITY = 2.2
COLOR = (0.08, 0.32, 1.00)
TWO_SIDED = True
# ---------------------------------------------------------------------------

MAT_PATH = "/Game/Effect/Lighting_TMP"
MAT_PATH = "/Game/Effect/Lightning/M_LightningArc"

_lines = []
def log(*a):
    _lines.append(" ".join(str(x) for x in a))

try:
    mat = unreal.load_asset(MAT_PATH)
    log("loaded", mat)

    mel = unreal.MaterialEditingLibrary
    exprs = mel.get_material_expressions(mat)
    log("expressions:", [e.get_class().get_name() + ":" + e.get_name() for e in exprs])

    for e in exprs:
        cls = e.get_class().get_name()
        if cls == "MaterialExpressionScalarParameter":
            name = e.get_editor_property('parameter_name')
            log("  scalar param", name, "old", e.get_editor_property('default_value'))
            if name == "Intensity":
                e.set_editor_property('default_value', INTENSITY)
                log("    -> ", INTENSITY)
        elif cls == "MaterialExpressionConstant3Vector":
            old = e.get_editor_property('constant')
            log("  colour", old)
            e.set_editor_property('constant', unreal.LinearColor(COLOR[0], COLOR[1], COLOR[2], 1.0))
            log("    -> ", COLOR)

    mat.set_editor_property('two_sided', TWO_SIDED)
    log("recompile", mel.recompile_material(mat))
    log("saved", unreal.EditorAssetLibrary.save_asset(MAT_PATH, only_if_is_dirty=False))

    # make sure the shader actually compiled rather than silently staying on the default
    stats = mel.get_statistics(mat)
    log("statistics", stats)
except Exception:
    log("FATAL", traceback.format_exc())

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(_lines))
