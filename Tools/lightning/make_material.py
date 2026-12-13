import unreal, traceback

OUT = r"E:\UE_ArtEffect_Burn\Tools\lightning\mat_out.txt"
_lines = []
def log(*a):
    _lines.append(" ".join(str(x) for x in a))

MAT_DIR = "/Game/Effect/Lightning"
MAT_NAME = "M_LightningArc"
MAT_PATH = MAT_DIR + "/" + MAT_NAME

try:
    log("substrate", unreal.SystemLibrary.get_console_variable_value("r.Substrate"))
except Exception as ex:
    log("substrate cvar ERR", ex)

try:
    if not unreal.EditorAssetLibrary.does_directory_exist(MAT_DIR):
        unreal.EditorAssetLibrary.make_directory(MAT_DIR)
        log("made dir", MAT_DIR)

    if unreal.EditorAssetLibrary.does_asset_exist(MAT_PATH):
        unreal.EditorAssetLibrary.delete_asset(MAT_PATH)
        log("deleted old", MAT_PATH)

    tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = tools.create_asset(MAT_NAME, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    log("created", mat.get_path_name() if mat else None)

    log("--- which Material props exist ---")
    props = [p for p in dir(mat) if any(k in p for k in ('blend', 'shading', 'two_sided', 'usage', 'transluc', 'domain', 'opacity'))]
    log("  ", sorted(props))

    def sp(prop, value):
        try:
            mat.set_editor_property(prop, value)
            log("  set", prop, "=", value)
        except Exception as ex:
            log("  FAIL", prop, "->", ex)

    sp('blend_mode', unreal.BlendMode.BLEND_ADDITIVE)
    sp('shading_model', unreal.MaterialShadingModel.MSM_UNLIT)
    sp('two_sided', True)

    mel = unreal.MaterialEditingLibrary

    tint = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -620, 0)
    tint.set_editor_property('constant', unreal.LinearColor(0.32, 0.66, 1.0, 1.0))
    log("tint ok", tint.get_class().get_name())

    inten = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -620, 210)
    inten.set_editor_property('parameter_name', 'Intensity')
    inten.set_editor_property('default_value', 9.0)
    log("intensity ok")

    mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -340, 90)
    log("connect A", mel.connect_material_expressions(tint, '', mul, 'A'))
    log("connect B", mel.connect_material_expressions(inten, '', mul, 'B'))
    log("connect emissive", mel.connect_material_property(mul, '', unreal.MaterialProperty.MP_EMISSIVE_COLOR))

    mel.layout_material_expressions(mat)
    log("recompile", mel.recompile_material(mat))

    saved = unreal.EditorAssetLibrary.save_asset(MAT_PATH, only_if_is_dirty=False)
    log("saved", saved, MAT_PATH)

    # read back the settings that matter
    log("readback blend_mode", mat.get_editor_property('blend_mode'))
    log("readback shading_model", mat.get_editor_property('shading_model'))
    log("readback two_sided", mat.get_editor_property('two_sided'))
except Exception:
    log("FATAL", traceback.format_exc())

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(_lines))
