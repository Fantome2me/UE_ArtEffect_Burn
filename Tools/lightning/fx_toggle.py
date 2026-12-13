"""Turn every muzzle FX layer OFF except the lightning arcs, for look-dev.

The gun's muzzle carries four other systems (Niagara straight sparks, the laser
beam, its volumetric light, and two beam-lightning planes).  They are brighter
than the arcs and hide them, so while tuning the arc geometry they are switched
off.  Everything this touches is recorded to fx_state.json, and `--restore`
puts it back exactly as it was.

Run from a commandlet:
    UnrealEditor-Cmd.exe <project>.uproject -run=pythonscript -script=<this> -NullRHI ...
or with `--restore` appended to the script path via the FX_RESTORE env var.
"""
import io
import json
import os

import unreal

REPORT = r"E:\UE_ArtEffect_Burn\Tools\lightning\fx_off.txt"
STATE = r"E:\UE_ArtEffect_Burn\Tools\lightning\fx_state.json"
RESTORE = os.environ.get("FX_RESTORE", "") == "1"

# an arc component must never be switched off by this script
KEEP_CLASSES = ("LightningArcComponent",)
KEEP_WORDS = ("lightning",)

# Properties that are not visible through dir() on a Blueprint CDO, because the
# CDO only stores what the Blueprint overrides.  These are set by name.
#   spawn_muzzle_fx - master switch in AShooterWeapon::SpawnMuzzleFX for the
#                       Niagara spark burst, which is spawned at runtime and so
#                       is not a component this script could hide.  (UE Python
#                       drops the leading `b` of a bool property name.)
EXPLICIT = {"spawn_muzzle_fx": False}

# ...and the value to put each of those back to on restore.  EXPLICIT holds the
# value that TURNS THE FX OFF, so it cannot be reused for the restore: doing that
# wrote `False` to all four weapon Blueprints and left the muzzle sparks off.
RESTORE_DEFAULTS = {"spawn_muzzle_fx": True}

# anything whose property name carries one of these is part of the other FX
FX_WORDS = ("laser", "beam", "spark", "flash", "muzzlefx", "muzzle_fx",
            "smoke", "trail", "glow", "muzzlelight", "muzzlelightning_vol")

lines = []


def log(*parts):
    lines.append(" ".join(str(p) for p in parts))


def flush():
    io.open(REPORT, "w", encoding="utf-8").write("\n".join(lines) + "\n")


def blueprint_paths():
    """Every Blueprint under /Game that could own a muzzle FX reference."""
    out = []
    for path in unreal.EditorAssetLibrary.list_assets("/Game", True, False):
        name = path.rsplit("/", 1)[-1].lower()
        if not name.startswith("bp_"):
            continue
        if any(k in name for k in ("weapon", "rifle", "character", "shooter")):
            out.append(path.split(".")[0])
    return sorted(set(out))


def object_refs(cdo):
    """name -> (python type name, inner object path or None) for every object ref."""
    found = {}
    for name in dir(cdo):
        if name.startswith("_"):
            continue
        try:
            value = getattr(cdo, name)
        except Exception:
            continue
        if isinstance(value, unreal.Object):
            found[name] = (value.get_class().get_name(), value.get_path_name(), value)
        elif isinstance(value, (bool, int, float)):
            found[name] = (type(value).__name__, None, value)
    return found


def main():
    state = {}
    if RESTORE and os.path.exists(STATE):
        state = json.load(io.open(STATE, encoding="utf-8"))

    for bp_path in blueprint_paths():
        try:
            bp_class = unreal.EditorAssetLibrary.load_blueprint_class(bp_path)
        except Exception as exc:
            log("SKIP", bp_path, exc)
            continue
        if bp_class is None:
            continue
        cdo = unreal.get_default_object(bp_class)
        if cdo is None:
            continue

        log("")
        log("=== %s" % bp_path)
        refs = object_refs(cdo)
        for name in sorted(refs):
            kind, path, value = refs[name]
            log("   %-34s %-22s %s" % (name, kind, path or value))

        if RESTORE:
            changed = state.get(bp_path, {})
            # the by-name switches are put back to their C++ default on every
            # matching Blueprint, child ones included, so no stale override of
            # theirs survives the restore
            for name, default in RESTORE_DEFAULTS.items():
                try:
                    if cdo.get_editor_property(name) != default:
                        cdo.set_editor_property(name, default)
                        log("   RESTORED", name, "=", default)
                        changed.setdefault(name, default)
                except Exception:
                    pass
            for name, old in changed.items():
                # the by-name switches are owned by the EXPLICIT loop above; the
                # state file can hold a stale value for them (a child Blueprint
                # recorded `False` because its parent had already been flipped
                # earlier in the same run), and re-applying that would put the
                # muzzle sparks straight back to off after the restore fixed it.
                if name in EXPLICIT:
                    continue
                try:
                    if old == ["hidden"]:
                        # a component: put its visibility back where it was
                        value = cdo.get_editor_property(name)
                        value.set_editor_property("visible", True)
                        try:
                            value.set_hidden_in_game(False)
                        except Exception:
                            pass
                    elif isinstance(old, list):
                        cdo.set_editor_property(name, unreal.load_asset(old[0]))
                    else:
                        cdo.set_editor_property(name, old)
                    log("   RESTORED", name, "=", old)
                except Exception as exc:
                    log("   RESTORE FAILED", name, exc)
            if changed:
                # compile_blueprint wants the Blueprint ASSET, not the generated
                # class: passing bp_class raises TypeError and used to abort the
                # whole restore half way through, leaving the later weapons hidden.
                try:
                    bp_asset = unreal.EditorAssetLibrary.load_asset(bp_path)
                    if isinstance(bp_asset, unreal.Blueprint):
                        unreal.BlueprintEditorLibrary.compile_blueprint(bp_asset)
                except Exception as exc:
                    log("   compile skipped", exc)
                unreal.EditorAssetLibrary.save_asset(bp_path, False)
                log("   saved", bp_path, len(changed), "restores")
            continue

        changed = {}
        for name in sorted(refs):
            kind, path, value = refs[name]
            low = name.lower()
            if not any(w in low for w in FX_WORDS):
                continue
            try:
                if isinstance(value, unreal.ActorComponent):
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
                    log("   OFF", name, "was", value.get_path_name())
                elif isinstance(value, bool) and value:
                    changed[name] = value
                    cdo.set_editor_property(name, False)
                    log("   OFF", name, "was True")
            except Exception as exc:
                log("   FAILED", name, exc)

        # the properties dir() cannot see, set by name
        for name, off in EXPLICIT.items():
            try:
                was = cdo.get_editor_property(name)
            except Exception:
                log("   no such property", name)
                continue
            if was == off:
                # inherited from a parent Blueprint this same run already changed
                log("   already", name, "=", was)
                continue
            try:
                cdo.set_editor_property(name, off)
                changed[name] = was
                log("   OFF", name, "was", was)
            except Exception as exc:
                log("   FAILED", name, exc)

        if changed:
            state[bp_path] = changed
            try:
                bp_asset = unreal.EditorAssetLibrary.load_asset(bp_path)
                if isinstance(bp_asset, unreal.Blueprint):
                    unreal.BlueprintEditorLibrary.compile_blueprint(bp_asset)
            except Exception as exc:
                log('   compile skipped', exc)
            unreal.EditorAssetLibrary.save_asset(bp_path, False)
            log("   saved", bp_path, len(changed), "changes")

    if not RESTORE:
        io.open(STATE, "w", encoding="utf-8").write(json.dumps(state, indent=2))
    log("")
    log("done, restore with FX_RESTORE=1")
    flush()


try:
    main()
except Exception:
    import traceback
    lines.append("TRACEBACK:")
    lines.append(traceback.format_exc())
    flush()
    raise
