import io
p = r"E:\UE_ArtEffect_Burn\Tools\lightning\fx_toggle.py"
s = io.open(p, encoding="utf-8").read()

# 1. keep the arc component/material untouched
s = s.replace('KEEP_CLASSES = ("LightningArcComponent",)',
              'KEEP_CLASSES = ("LightningArcComponent",)\nKEEP_WORDS = ("lightning",)', 1)

# 2. components cannot be nulled on a CDO: hide them instead
old_obj = """                if isinstance(value, unreal.Object):
                    if any(k in value.get_class().get_name() for k in KEEP_CLASSES):
                        log("   KEPT (arc)", name)
                        continue
                    if value.get_path_name().startswith("/Game/Effect/Lightning/M_LightningArc"):
                        log("   KEPT (arc material)", name)
                        continue
                    changed[name] = [value.get_path_name()]
                    cdo.set_editor_property(name, None)
                    log("   OFF", name, "was", value.get_path_name())"""
new_obj = """                if isinstance(value, unreal.ActorComponent):
                    if any(k in value.get_class().get_name() for k in KEEP_CLASSES):
                        log("   KEPT (arc)", name)
                        continue
                    value.set_editor_property("visible", False)
                    try:
                        value.set_hidden_in_game(True)
                    except Exception:
                        pass
                    changed[name] = ["hidden"]
                    log("   HIDE", name, value.get_class().get_name())
                    continue
                if isinstance(value, unreal.Object):
                    if any(k in value.get_class().get_name() for k in KEEP_CLASSES):
                        log("   KEPT (arc)", name)
                        continue
                    if "M_LightningArc" in value.get_path_name():
                        log("   KEPT (arc material)", name)
                        continue
                    if any(w in name.lower() for w in KEEP_WORDS):
                        log("   KEPT (lightning)", name)
                        continue
                    changed[name] = [value.get_path_name()]
                    cdo.set_editor_property(name, None)
                    log("   OFF", name, "was", value.get_path_name())"""
if old_obj not in s: raise SystemExit("MISS obj")
s = s.replace(old_obj, new_obj, 1)

# 3. compile_blueprint wants the Blueprint asset, not the generated class
s = s.replace("            unreal.BlueprintEditorLibrary.compile_blueprint(bp_class)\n            unreal.EditorAssetLibrary.save_asset(bp_path, False)",
              "            try:\n                bp_asset = unreal.EditorAssetLibrary.load_asset(bp_path)\n                if isinstance(bp_asset, unreal.Blueprint):\n                    unreal.BlueprintEditorLibrary.compile_blueprint(bp_asset)\n            except Exception as exc:\n                log('   compile skipped', exc)\n            unreal.EditorAssetLibrary.save_asset(bp_path, False)", 1)
io.open(p, "w", encoding="utf-8").write(s)
print("patched")
