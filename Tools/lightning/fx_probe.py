"""Print the live CDO value of the FX switches on every weapon Blueprint."""
import io

import unreal

REPORT = r"E:\UE_ArtEffect_Burn\Tools\lightning\fx_probe.txt"
NAMES = [
    "/Game/Variant_Shooter/Blueprints/Pickups/BP_ShooterWeaponBase",
    "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Rifle",
    "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Pistol",
    "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_GrenadeLauncher",
]
PROPS = ["spawn_muzzle_fx", "muzzle_fx_system", "muzzle_fx_scale", "use_laser",
         "use_muzzle_lightning"]

lines = []
try:
    for path in NAMES:
        lines.append("=== " + path)
        try:
            cls = unreal.EditorAssetLibrary.load_blueprint_class(path)
            cdo = unreal.get_default_object(cls)
        except Exception as exc:
            lines.append("   LOAD FAILED %s" % exc)
            continue
        for name in PROPS:
            try:
                value = cdo.get_editor_property(name)
            except Exception as exc:
                lines.append("   %-22s <no such property> %s" % (name, str(exc)[:60]))
                continue
            extra = ""
            if isinstance(value, unreal.Object):
                extra = value.get_path_name()
            lines.append("   %-22s %s" % (name, extra or value))
        # the components the toggle hides
        for comp in ("laser_beam", "laser_beam_cross", "laser_bolt_mesh",
                     "laser_bolt_trail", "beam_light_end", "beam_volume_post_process"):
            try:
                c = cdo.get_editor_property(comp)
                lines.append("   %-22s visible=%s hiddenInGame=%s"
                             % (comp, c.get_editor_property("visible"),
                                c.get_hidden_in_game()))
            except Exception as exc:
                lines.append("   %-22s <%s>" % (comp, str(exc)[:50]))
except Exception:
    import traceback
    lines.append("TRACEBACK:")
    lines.append(traceback.format_exc())

io.open(REPORT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("\n".join(lines))
