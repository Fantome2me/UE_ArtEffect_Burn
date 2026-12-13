import unreal, traceback

OUT = r"E:\UE_ArtEffect_Burn\Tools\lightning\dump.txt"
_lines = []
def log(*a):
    _lines.append(" ".join(str(x) for x in a))

def vec(v):
    return (round(v.x, 4), round(v.y, 4), round(v.z, 4))

try:
    log("ENGINE", unreal.SystemLibrary.get_engine_version())

    for path in ["/Game/Weapons/Rifle/Meshes/SKM_Rifle",
                 "/Game/Weapons/Rifle/Meshes/SK_Rifle",
                 "/Game/Weapons/Rifle/Meshes/SM_Rifle"]:
        try:
            a = unreal.load_asset(path)
            if not a:
                log("MESH MISSING", path)
                continue
            b = a.get_bounds()
            log("MESH", path, a.get_class().get_name(),
                "origin", vec(b.origin), "extent", vec(b.box_extent),
                "sphere_r", round(b.sphere_radius, 4))
            try:
                skel = a.get_editor_property('skeleton')
                if skel:
                    socks = skel.get_editor_property('sockets')
                    names = []
                    for s in socks:
                        try:
                            nm = str(s.get_editor_property('socket_name'))
                            loc = s.get_editor_property('relative_location')
                            names.append("%s %s" % (nm, vec(loc)))
                        except Exception:
                            names.append('<err>')
                    log("   skeleton", skel.get_name(), "sockets:", names)
            except Exception as ex:
                log("   sockets ERR", ex)
        except Exception as ex:
            log("MESH", path, "ERR", ex)

    def dump_bp(path, props):
        try:
            bp = unreal.load_asset(path)
            if not bp:
                log("BP MISSING", path)
                return
            cls = bp.generated_class()
            try:
                parent = cls.get_super_class().get_name()
            except Exception:
                parent = '?'
            log("BP", path, "{", cls.get_name(), "} parent =", parent)
            cdo = unreal.get_default_object(cls)
            for p in props:
                try:
                    log("     ", p, "=", cdo.get_editor_property(p))
                except Exception as ex:
                    log("     ", p, "ERR")
            for comp in ["FirstPersonMesh", "ThirdPersonMesh"]:
                try:
                    c = cdo.get_editor_property(comp)
                    if c:
                        m = c.get_editor_property('skeletal_mesh_asset')
                        log("     ", comp, "->", m.get_path_name() if m else None)
                except Exception as ex:
                    log("     ", comp, "ERR", ex)
            try:
                interesting = [n for n in dir(cdo) if any(k in n.lower() for k in ('weapon', 'muzzle', 'fx'))]
                log("      dir(weapon/muzzle/fx):", sorted(set(interesting)))
            except Exception as ex:
                log("      dir ERR", ex)
        except Exception as ex:
            log("BP", path, "ERR", ex)

    WP = ["MuzzleSocketName", "bFullAuto", "RefireRate", "MagazineSize", "bUseLaser",
          "MuzzleFXScale", "MuzzleFXOffset", "LaserStartOffset", "ArcPlaneCount",
          "BoltAmplitude", "LaserRadius", "LaserRange", "AimFOV", "HipFOV"]

    dump_bp("/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Rifle", WP)
    dump_bp("/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Pistol", WP)
    dump_bp("/Game/FirstPerson/Blueprints/BP_FirstPersonRifleCharacter", [])
    dump_bp("/Game/Variant_Shooter/Blueprints/BP_ShooterCharacter", [])

    # list a few classes we care about
    log("CLASSES", [c.get_name() for c in (unreal.load_asset("/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Rifle").generated_class().get_super_class().get_super_class(),) ])
    log("DONE")
except Exception:
    log("FATAL", traceback.format_exc())

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(_lines))
