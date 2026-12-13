// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterWeapon.h"
#include "Kismet/KismetMathLibrary.h"
#include "Engine/World.h"
#include "ShooterProjectile.h"
#include "ShooterWeaponHolder.h"
#include "Components/SceneComponent.h"
#include "TimerManager.h"
#include "Animation/AnimInstance.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Pawn.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "UObject/ConstructorHelpers.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PostProcessComponent.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Engine/TextureRenderTarget2D.h"
#include "ProceduralMeshComponent.h"
#include "LightningArcComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Kismet/GameplayStatics.h"
#include "Camera/PlayerCameraManager.h"
#include "ShooterHUD.h"
#include "ShooterCharacter.h"
#include "Camera/CameraComponent.h"
#include "Sound/SoundBase.h"
#include "InputCoreTypes.h"
#include "GameFramework/PlayerController.h"
#include "Engine/StaticMesh.h"
#include "CollisionQueryParams.h"
#include "Engine/World.h"

AShooterWeapon::AShooterWeapon()
{
	PrimaryActorTick.bCanEverTick = true;

	// create the root
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	// create the first person mesh
	FirstPersonMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("First Person Mesh"));
	FirstPersonMesh->SetupAttachment(RootComponent);

	FirstPersonMesh->SetCollisionProfileName(FName("NoCollision"));
	FirstPersonMesh->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::FirstPerson);
	FirstPersonMesh->bOnlyOwnerSee = true;

	// create the third person mesh
	ThirdPersonMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Third Person Mesh"));
	ThirdPersonMesh->SetupAttachment(RootComponent);

	ThirdPersonMesh->SetCollisionProfileName(FName("NoCollision"));
	// First person rendering: the world mesh is drawn for other players and for shadows, but the
	// owner sees the weapon through FirstPersonMesh instead.
	ThirdPersonMesh->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::WorldSpaceRepresentation);
	ThirdPersonMesh->bOwnerNoSee = true;

	// default muzzle spark burst - derived from the Mechanical Damage FX spark emitter
	// (sphere emission + radial/cone velocity + curl noise + collision + a light renderer)
	static ConstructorHelpers::FObjectFinder<UNiagaraSystem> MuzzleFXFinder(
		TEXT("/Game/Effect/Laser/Spark/Nia_MuzzleSpark.Nia_MuzzleSpark"));
	if (MuzzleFXFinder.Succeeded())
	{
		MuzzleFXSystem = MuzzleFXFinder.Object;
	}

	// laser beam: a unit cylinder stretched along its local Z from muzzle to hit point
	// the beam is two crossed quads: a capped cylinder put a ring of texture on its
	// end caps, which read as a second "lightning" bolt across the base of the beam
	LaserBeam = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LaserBeam"));
	LaserBeam->SetupAttachment(RootComponent);
	LaserBeam->SetCollisionProfileName(FName("NoCollision"));
	LaserBeam->SetCastShadow(false);
	LaserBeam->SetVisibility(false);
	LaserBeam->bOnlyOwnerSee = true;

	LaserBeamCross = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LaserBeamCross"));
	LaserBeamCross->SetupAttachment(RootComponent);
	LaserBeamCross->SetCollisionProfileName(FName("NoCollision"));
	LaserBeamCross->SetCastShadow(false);
	LaserBeamCross->SetVisibility(false);
	LaserBeamCross->bOnlyOwnerSee = true;

	// several sheets over the beam, each rolled to its own angle around it: one flat card reads as a
	// stripe, a handful of them wrapped around the beam read as a ring of current
	for (int32 ArcIndex = 0; ArcIndex < ArcPlaneCount; ++ArcIndex)
	{
		const FName ArcName(*FString::Printf(TEXT("LaserBeamArc%d"), ArcIndex));
		UStaticMeshComponent* Arc = CreateDefaultSubobject<UStaticMeshComponent>(ArcName);
		Arc->SetupAttachment(RootComponent);
		Arc->SetCollisionProfileName(FName("NoCollision"));
		Arc->SetCastShadow(false);
		Arc->SetVisibility(false);
		Arc->bOnlyOwnerSee = true;
		LaserBeamArcs.Add(Arc);
	}

	// the bolt: a procedural tube built at BeginPlay and bent into a zigzag by its material. It is
	// one mesh rather than a textured card, so it keeps a real silhouette from every angle and its
	// bend is a vertex displacement instead of a picture of a bend
	LaserBoltMesh = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("LaserBoltMesh"));
	LaserBoltMesh->SetupAttachment(RootComponent);
	LaserBoltMesh->SetCollisionProfileName(FName("NoCollision"));
	LaserBoltMesh->SetCastShadow(false);
	LaserBoltMesh->SetVisibility(false);
	LaserBoltMesh->bOnlyOwnerSee = true;

	// the position the bolt had one jump ago: same geometry, its own material instance, so it can be
	// drawn at half brightness while the bolt itself is already somewhere else
	LaserBoltTrail = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("LaserBoltTrail"));
	LaserBoltTrail->SetupAttachment(RootComponent);
	LaserBoltTrail->SetCollisionProfileName(FName("NoCollision"));
	LaserBoltTrail->SetCastShadow(false);
	LaserBoltTrail->SetVisibility(false);
	LaserBoltTrail->bOnlyOwnerSee = true;

	// the flash_some arcs are spawned per trigger pull instead of being fixed subobjects, because how
	// many of them there are changes every time

	// the systems themselves have to be found here: an FObjectFinder is only allowed inside a
	// constructor, and asking for one from BeginPlay is a fatal error, not a warning
	static ConstructorHelpers::FObjectFinder<UNiagaraSystem> FlashImpactFinder(
		TEXT("/Game/texiao/flash_ground.flash_ground"));
	if (FlashImpactFinder.Succeeded())
	{
		FlashImpactSystem = FlashImpactFinder.Object;
	}

	static ConstructorHelpers::FObjectFinder<UNiagaraSystem> FlashGroundFinder(
		TEXT("/Game/texiao/flash_ground1.flash_ground1"));
	if (FlashGroundFinder.Succeeded())
	{
		FlashGroundSystem = FlashGroundFinder.Object;
	}

	static ConstructorHelpers::FObjectFinder<UNiagaraSystem> FlashBodyFinder(
		TEXT("/Game/texiao/flash_body.flash_body"));
	if (FlashBodyFinder.Succeeded())
	{
		FlashBodySystem = FlashBodyFinder.Object;
	}

	// the electric discharge. It arrives with no geometry at all: every frame of the bake
	// is a differently shaped set of tubes, with its own point count and its own wiring,
	// so there is nothing to interpolate between and the frame that is playing is built
	// when it plays. See ULightningArcComponent.
	MuzzleLightning = CreateDefaultSubobject<ULightningArcComponent>(TEXT("MuzzleLightning"));
	MuzzleLightning->SetupAttachment(FirstPersonMesh);
	MuzzleLightning->SetVisibility(false);

	// the beam is additive, so it lights nothing by itself: one dynamic light rides the point
	// where the beam lands and takes the beam's colour
	BeamLightEnd = CreateDefaultSubobject<UPointLightComponent>(TEXT("BeamLightEnd"));
	BeamLightEnd->SetupAttachment(RootComponent);
	BeamLightEnd->SetMobility(EComponentMobility::Movable);
	// unitless, like every other light in the level, so the numbers below are comparable to them
	BeamLightEnd->SetIntensityUnits(ELightUnits::Unitless);
	BeamLightEnd->SetIntensity(0.0f);
	BeamLightEnd->SetAttenuationRadius(220.0f);
	// inverse squared falloff divides by the square of the distance, and the light sits a few
	// centimetres off the wall: every pixel of the pool ends up far above white, so it renders as
	// a flat, hard edged disc. The radial falloff below instead keeps the peak at the impact and
	// dims with the square of the distance:
	//   brightness = pow(1 - (distance / radius)^2, exponent)
	// with exponent above 1 the curve also lands on zero with no slope left, so the pool has no
	// visible rim where it stops
	BeamLightEnd->SetUseInverseSquaredFalloff(false);
	BeamLightEnd->SetLightFalloffExponent(2.0f);
	BeamLightEnd->SetCastShadows(false);
	BeamLightEnd->SetLightColor(FLinearColor(0.42f, 0.72f, 1.0f), false);
	BeamLightEnd->SetVolumetricScatteringIntensity(1.5f);

	// the beam again, but as a volume this time: a post process pass that rebuilds the world
	// position of every pixel, measures how far that point is from the beam's axis, and adds the
	// beam's colour by that distance. That is what makes a wall or a floor beside the beam catch
	// its colour along the whole length and not just at the two ends, without adding a single light
	// to the scene and without touching any material in the level.
	BeamVolumePostProcess = CreateDefaultSubobject<UPostProcessComponent>(TEXT("BeamVolumePostProcess"));
	BeamVolumePostProcess->SetupAttachment(RootComponent);
	BeamVolumePostProcess->bUnbound = true;
	BeamVolumePostProcess->Priority = 1.0f;
	BeamVolumePostProcess->BlendWeight = 1.0f;
	BeamVolumePostProcess->bEnabled = true;

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> VolumeFinder(
		TEXT("/Game/Effect/Laser/Spark/M_LaserCylinderVolume.M_LaserCylinderVolume"));
	if (VolumeFinder.Succeeded())
	{
		BeamVolumeMaterial = VolumeFinder.Object;
	}

	// the brush that writes a blue stamp into a mesh's paint mask
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> PaintStampFinder(
		TEXT("/Game/Effect/Laser/Spark/M_PaintStamp.M_PaintStamp"));
	if (PaintStampFinder.Succeeded())
	{
		PaintStampMaterial = PaintStampFinder.Object;
	}

	static ConstructorHelpers::FObjectFinder<UStaticMesh> BeamMeshFinder(
		TEXT("/Engine/BasicShapes/Plane.Plane"));
	if (BeamMeshFinder.Succeeded())
	{
		LaserBeam->SetStaticMesh(BeamMeshFinder.Object);
		LaserBeamCross->SetStaticMesh(BeamMeshFinder.Object);
		LaserBeam->SetRelativeRotation(FRotator(0.0f, 0.0f, 0.0f));
		for (UStaticMeshComponent* Arc : LaserBeamArcs)
		{
			if (Arc)
			{
				Arc->SetStaticMesh(BeamMeshFinder.Object);
			}
		}
	}

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> ArcMatFinder(
		TEXT("/Game/Effect/Laser/Spark/M_LaserBeamStrand5.M_LaserBeamStrand5"));
	if (ArcMatFinder.Succeeded())
	{
		LaserBeamArcMaterial = ArcMatFinder.Object;
		for (UStaticMeshComponent* Arc : LaserBeamArcs)
		{
			if (Arc)
			{
				Arc->SetMaterial(0, LaserBeamArcMaterial);
			}
		}
	}

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> BoltMatFinder(
		TEXT("/Game/Effect/Laser/Spark/M_LaserBoltArc3.M_LaserBoltArc3"));
	if (BoltMatFinder.Succeeded())
	{
		LaserBoltMaterial = BoltMatFinder.Object;
	}

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> BeamMatFinder(
		TEXT("/Game/Effect/Laser/Spark/MI_LaserBeamFinal.MI_LaserBeamFinal"));
	if (BeamMatFinder.Succeeded())
	{
		LaserBeamMaterial = BeamMatFinder.Object;
		LaserBeam->SetMaterial(0, LaserBeamMaterial);
		LaserBeamCross->SetMaterial(0, LaserBeamMaterial);
	}

	// what the beam spits out where it lands
	static ConstructorHelpers::FObjectFinder<USoundBase> LaserSoundFinder(
		TEXT("/Game/Effect/Laser/SFX/S_LaserZap.S_LaserZap"));
	if (LaserSoundFinder.Succeeded())
	{
		LaserFireSound = LaserSoundFinder.Object;
	}

	static ConstructorHelpers::FObjectFinder<UNiagaraSystem> LaserImpactFinder(
		TEXT("/Game/Effect/Laser/Spark/Nia_WallSpark.Nia_WallSpark"));
	if (LaserImpactFinder.Succeeded())
	{
		LaserImpactFXSystem = LaserImpactFinder.Object;
	}

	// the discharge wraps this one rifle, so it is tied to that mesh and to the material
	// the arcs are drawn with
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> LightningMeshFinder(
		TEXT("/Game/Weapons/Rifle/Meshes/SKM_Rifle.SKM_Rifle"));
	if (LightningMeshFinder.Succeeded())
	{
		LightningOwnerMesh = LightningMeshFinder.Object;
	}

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> LightningMatFinder(
		TEXT("/Game/Effect/Lightning/M_LightningArc.M_LightningArc"));
	if (LightningMatFinder.Succeeded() && MuzzleLightning)
	{
		MuzzleLightning->ArcMaterial = LightningMatFinder.Object;
	}
}

void AShooterWeapon::PostInitializeComponents()
{
	Super::PostInitializeComponents();

	// the arcs are measured from one mesh's own origin, in that mesh's own axes: on any
	// other gun they would hang in the wrong place. Take the component off here, before
	// BeginPlay, so a pistol never reads a sequence it could never play.
	if (MuzzleLightning)
	{
		const bool bMeshMatches = (LightningOwnerMesh == nullptr)
			|| (FirstPersonMesh && FirstPersonMesh->GetSkeletalMeshAsset() == LightningOwnerMesh);
		if (!bUseMuzzleLightning || !bMeshMatches)
		{
			MuzzleLightning->DestroyComponent();
			MuzzleLightning = nullptr;
		}
	}
}

void AShooterWeapon::BeginPlay()
{
	Super::BeginPlay();

	// subscribe to the owner's destroyed delegate
	GetOwner()->OnDestroyed.AddDynamic(this, &AShooterWeapon::OnOwnerDestroyed);

	// cast the weapon owner
	WeaponOwner = Cast<IShooterWeaponHolder>(GetOwner());
	PawnOwner = Cast<APawn>(GetOwner());

	// The blueprints of the weapons keep their own copy of these numbers, which would win over
	// the class defaults. The aim picture is decided here instead, so a rebuild is all it takes
	// to change it.
	AimSightHeight = 6.4f;
	AimEyeRelief = 12.0f;
	AimBlendSpeed = 12.0f;
	AimFOV = 70.0f;
	HipFOV = 90.0f;
	HipRecoilScale = 1.2f;
	AimRecoilScale = 0.48f;
	HipSpreadScale = 1.2f;
	AimSpreadScale = 0.4f;
	HipReticleDrift = 0.6f;
	AimReticleDrift = 0.75f;

	// the beam and the sparks it throws start further down the barrel now
	LaserStartOffset = -20.0f;
	MuzzleFXNearScale = 0.92f;
	MuzzleFXAimScale = 0.75f;
	MuzzleFXAimPitch = 18.0f;
	MuzzleFXAimDrop = 3.0f;

	// the second burst is what throws sparks up across the sights, so down the sights it is cut
	// back hard: a third of the chances, and smaller when it does happen
	MuzzleFXExtraBurstChance = 0.5f;
	MuzzleFXAimExtraBurstChanceScale = 0.3f;
	MuzzleFXAimExtraBurstScale = 0.7f;

	// the light the beam throws on the world. The peak sits on the landing point and the pool
	// dims with the square of the distance from it. Keep the peak close to the brightness the
	// rest of the level sits at: a light far above white clips the whole pool flat and the only
	// thing left to see is the contour where the clipping ends, which is the hard rim. This peak
	// stays inside the visible range, and the falloff is drawn out over 220 cm so the outer half
	// is a long, low tail rather than a band.
	// the laser's colour, on the beam, the landing light and the volume light alike: the midpoint of
	// the two colours the muzzle sparks are drawn between, (2.40, 0.70, 6.50) and (0.85, 1.90, 8.00)
	LaserLightColor = FLinearColor(0.224f, 0.179f, 1.0f, 1.0f);
	BeamLightEndIntensity = 150.0f;
	BeamLightEndRadius = 220.0f;
	BeamLightEndFalloffExponent = 2.0f;
	BeamLightFlicker = 0.22f;
	// fog scattering draws its own ball around the light, and that one does stop on a sphere edge,
	// so it is kept faint: the pool on the surface should do the work
	BeamLightVolumetric = 0.5f;

	if (BeamLightEnd)
	{
		BeamLightEnd->SetLightColor(LaserLightColor, false);
		BeamLightEnd->SetAttenuationRadius(BeamLightEndRadius);
		BeamLightEnd->SetUseInverseSquaredFalloff(false);
		BeamLightEnd->SetLightFalloffExponent(BeamLightEndFalloffExponent);
	}

	// the bolt sheet is its own blue, wider and brighter than the beam, so the two read apart. It is
	// a procedural line down the middle of the quad, so widening the quad makes the lightning thicker
	// without ever pushing it out to the sheet's edges.
	// every sheet gets the same settings but its own phase offset, so the ring never looks striped
	if (LaserBeamArcs.Num() > 0 && LaserBeamArcMaterial)
	{
		ArcColor = FLinearColor(0.08f, 0.30f, 3.2f, 1.0f);
		ArcWidthScale = 4.0f;
		ArcIntensity = 4.5f;

		for (int32 ArcIndex = 0; ArcIndex < LaserBeamArcs.Num(); ++ArcIndex)
		{
			UStaticMeshComponent* Arc = LaserBeamArcs[ArcIndex];
			if (!Arc)
			{
				continue;
			}
			UMaterialInstanceDynamic* ArcMID = UMaterialInstanceDynamic::Create(LaserBeamArcMaterial, this);
			if (!ArcMID)
			{
				continue;
			}
			const float Phase = ArcIndex * 1.7f;
			ArcMID->SetVectorParameterValue(TEXT("BeamColor"), ArcColor);
			ArcMID->SetScalarParameterValue(TEXT("Intensity"), ArcIntensity);
			// three filaments come off the same lightning strip, each on its own sine, so they weave
			// in and out of each other instead of running as one clean line
			ArcMID->SetScalarParameterValue(TEXT("Amplitude"), 0.95f);
			ArcMID->SetScalarParameterValue(TEXT("Wavelength"), 320.0f + ArcIndex * 90.0f);
			ArcMID->SetScalarParameterValue(TEXT("WaveSpeed"), 450.0f + ArcIndex * 120.0f);
			ArcMID->SetScalarParameterValue(TEXT("StripLength"), 220.0f + ArcIndex * 60.0f);
			// only the narrow band of the strip that holds the bolt is sampled, so its jagged shape
			// is magnified instead of being squeezed into a hairline
			ArcMID->SetScalarParameterValue(TEXT("CrossScale"), 0.12f);
			ArcMID->SetScalarParameterValue(TEXT("StrandContrast"), 0.9f);
			ArcMID->SetScalarParameterValue(TEXT("DetailGain"), 1.3f);
			ArcMID->SetScalarParameterValue(TEXT("Flicker"), 0.45f);
			Arc->SetMaterial(0, ArcMID);
			LaserBeamArcMIDs.Add(ArcMID);
		}
	}

	// the bolt the whole effect is built around: a mesh bent by its own material
	if (LaserBoltMesh && LaserBoltMaterial)
	{
		// both meshes carry the same settings; only the brightness each frame tells them apart
		auto ConfigureBoltMID = [this](UMaterialInstanceDynamic* MID)
		{
			if (!MID)
			{
				return;
			}
			MID->SetVectorParameterValue(TEXT("BeamColor"), FLinearColor(0.08f, 0.30f, 3.2f, 1.0f));
			MID->SetScalarParameterValue(TEXT("Intensity"), BoltIntensity);
			MID->SetScalarParameterValue(TEXT("Amplitude"), BoltAmplitude);
			MID->SetScalarParameterValue(TEXT("Waves"), BoltWaves);
			MID->SetScalarParameterValue(TEXT("WaveSpeed"), BoltWaveSpeed);
			MID->SetScalarParameterValue(TEXT("TaperScale"), BoltTaperScale);
			// the noise warp and the extra harmonics are what keep the bolt from reading as a sine
			MID->SetScalarParameterValue(TEXT("WarpAmount"), 5.0f);
			MID->SetScalarParameterValue(TEXT("WarpFreq"), 2.2f);
			// one strand, so it never fades on its own: the trail component does the ghosting
			MID->SetScalarParameterValue(TEXT("FadeRate"), 0.0f);
			MID->SetScalarParameterValue(TEXT("DetailFreq"), 9.0f);
			MID->SetScalarParameterValue(TEXT("DetailSpeed"), 7.0f);
			MID->SetScalarParameterValue(TEXT("DetailGain"), 1.0f);
			MID->SetScalarParameterValue(TEXT("RimPower"), 1.4f);
		};

		LaserBoltMID = UMaterialInstanceDynamic::Create(LaserBoltMaterial, this);
		ConfigureBoltMID(LaserBoltMID);
		LaserBoltMesh->SetMaterial(0, LaserBoltMID);

		if (LaserBoltTrail)
		{
			LaserBoltTrailMID = UMaterialInstanceDynamic::Create(LaserBoltMaterial, this);
			ConfigureBoltMID(LaserBoltTrailMID);
			LaserBoltTrail->SetMaterial(0, LaserBoltTrailMID);
		}

		// the two bolts must not jump on the same frame, so the second clock starts half a step in
		BoltStepTimers[0] = 0.0f;
		BoltStepTimers[1] = BoltStepInterval * 0.5f;

		BuildBoltMesh();
	}

	// the flash_some systems are found in the constructor; the arcs themselves are built per trigger
	// pull, because how many of them there are is random

	// the volume light that carries the beam's colour into the world along its whole length. The
	// radius sits on the same order as the light at the landing point, and the intensity is what
	// makes the glow actually fill that radius, instead of only a thin band around the beam.
	BeamVolumeRadius = 240.0f;
	BeamVolumeIntensity = 1.5f;
	BeamVolumeExponent = 2.0f;

	if (BeamVolumePostProcess && BeamVolumeMaterial)
	{
		BeamVolumeMID = UMaterialInstanceDynamic::Create(BeamVolumeMaterial, this);
		if (BeamVolumeMID)
		{
			BeamVolumeMID->SetVectorParameterValue(TEXT("TintColor"),
				FLinearColor(LaserLightColor.R, LaserLightColor.G, LaserLightColor.B, 1.0f));
			BeamVolumeMID->SetScalarParameterValue(TEXT("Radius"), BeamVolumeRadius);
			BeamVolumeMID->SetScalarParameterValue(TEXT("Exponent"), BeamVolumeExponent);
			BeamVolumeMID->SetScalarParameterValue(TEXT("Intensity"), 0.0f);

			// dropped into the camera's post process as a blendable, weighted fully in
			BeamVolumePostProcess->Settings.WeightedBlendables.Array.Add(
				FWeightedBlendable(1.0f, BeamVolumeMID));
		}
	}

	// the discharge is drawn in the rifle's own space: the bake is measured from that
	// mesh's origin, in that mesh's axes, so the component has to sit exactly there.
	// It is attached to the muzzle socket and then pulled back by that same socket's
	// transform, so the two cancel out and the arcs end up in mesh space, while still
	// riding everything the weapon animation does to the gun.
	if (MuzzleLightning && FirstPersonMesh)
	{
		const FName LightningSocket = MuzzleSocketName.IsNone() ? FName(TEXT("Muzzle")) : MuzzleSocketName;
		if (FirstPersonMesh->DoesSocketExist(LightningSocket))
		{
			const FTransform SocketInMesh = FirstPersonMesh->GetSocketTransform(LightningSocket, RTS_Component);
			MuzzleLightning->AttachToComponent(FirstPersonMesh,
				FAttachmentTransformRules::KeepRelativeTransform, LightningSocket);
			MuzzleLightning->SetRelativeTransform(SocketInMesh.Inverse() * LightningAdjust);

			UE_LOG(LogTemp, Log, TEXT("[Lightning] socket '%s' in mesh space: loc %s rot %s scale %s -> component rel loc %s scale %s"),
				*LightningSocket.ToString(),
				*SocketInMesh.GetLocation().ToString(),
				*SocketInMesh.GetRotation().Rotator().ToString(),
				*SocketInMesh.GetScale3D().ToString(),
				*MuzzleLightning->GetRelativeLocation().ToString(),
				*MuzzleLightning->GetRelativeScale3D().ToString());
		}
		else
		{
			MuzzleLightning->AttachToComponent(FirstPersonMesh,
				FAttachmentTransformRules::KeepRelativeTransform);
			MuzzleLightning->SetRelativeTransform(LightningAdjust);
		}
	}

	// fill the first ammo clip
	CurrentBullets = MagazineSize;

	// attach the meshes to the owner
	WeaponOwner->AttachWeaponMeshes(this);

	// swap in the reticle HUD (the template ships no crosshair widget)
	if (APlayerController* PC = PawnOwner ? Cast<APlayerController>(PawnOwner->GetController()) : nullptr)
	{
		if (PC->IsLocalController())
		{
			PC->ClientSetHUD(AShooterHUD::StaticClass());
		}
	}
}

void AShooterWeapon::EndPlay(EEndPlayReason::Type EndPlayReason)
{
	Super::EndPlay(EndPlayReason);

	// clear the refire timer
	GetWorld()->GetTimerManager().ClearTimer(RefireTimer);
}

void AShooterWeapon::OnOwnerDestroyed(AActor* DestroyedActor)
{
	// ensure this weapon is destroyed when the owner is destroyed
	Destroy();
}

void AShooterWeapon::ActivateWeapon(const FName& OwnerTag)
{
	// save the owner tag for perception noise detection
	NoiseOwnerTag = OwnerTag;

	// unhide this weapon
	SetActorHiddenInGame(false);

	// notify the owner
	WeaponOwner->OnWeaponActivated(this);
}

void AShooterWeapon::DeactivateWeapon()
{
	// ensure we're no longer firing this weapon while deactivated
	StopFiring();

	// put the eye back where it belongs: the weapon that is coming out owns the view now
	ResetAimPose();

	// hide the weapon
	SetActorHiddenInGame(true);

	// notify the owner
	WeaponOwner->OnWeaponDeactivated(this);
}

void AShooterWeapon::StartFiring()
{
	// raise the firing flag
	bIsFiring = true;

	// the discharge starts the instant the trigger goes down, and starts on a random
	// frame of the sequence, so no two trigger pulls open on the same shape
	StartMuzzleLightning();

	// a new set of arcs with a new random count, so no two pulls look the same
	SpawnFlashArcs();

	// check how much time has passed since we last shot
	// this may be under the refire rate if the weapon shoots slow enough and the player is spamming the trigger
	const float TimeSinceLastShot = GetWorld()->GetTimeSeconds() - TimeOfLastShot;

	if (TimeSinceLastShot > RefireRate)
	{
		// fire the weapon right away
		Fire();

	} else {

		// if we're full auto, schedule the next shot
		if (bFullAuto)
		{
			GetWorld()->GetTimerManager().SetTimer(RefireTimer, this, &AShooterWeapon::Fire, TimeSinceLastShot, false);
		}

	}
}

void AShooterWeapon::StopFiring()
{
	// trigger released: every mark the beam swept is thrown away at once, so the blue lasts exactly
	// as long as the beam does
	ClearHitMarks();
	// lower the firing flag
	bIsFiring = false;

	// let go of the trigger and the discharge stops with it
	StopMuzzleLightning();

	// and the set of arcs built for this pull goes with it
	StopFlashArcs();

	// clear the refire timer
	GetWorld()->GetTimerManager().ClearTimer(RefireTimer);

	// the beam only exists while the trigger is held
	if (LaserBeam)
	{
		LaserBeam->SetVisibility(false);
	}
	if (LaserBeamCross)
	{
		LaserBeamCross->SetVisibility(false);
	}
	for (UStaticMeshComponent* Arc : LaserBeamArcs)
	{
		if (Arc)
		{
			Arc->SetVisibility(false);
		}
	}

	// and so does the light it throws on the world
	if (BeamLightEnd)
	{
		BeamLightEnd->SetIntensity(0.0f);
	}
	if (BeamVolumeMID)
	{
		BeamVolumeMID->SetScalarParameterValue(TEXT("Intensity"), 0.0f);
	}
}

void AShooterWeapon::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (!bUseLaser || !LaserBeam)
	{
		return;
	}

	// right mouse = aim down sights: tighten recoil, tighten the reticle, zoom in,
	// and line the eye up behind the gun's sights
	if (APlayerController* PC = PawnOwner ? Cast<APlayerController>(PawnOwner->GetController()) : nullptr)
	{
		const bool bWantsAim = PC->IsInputKeyDown(EKeys::RightMouseButton);
		const float TargetFOV = bWantsAim ? AimFOV : HipFOV;
		if (PC->PlayerCameraManager)
		{
			const float NewFOV = FMath::FInterpTo(PC->PlayerCameraManager->GetFOVAngle(), TargetFOV, DeltaSeconds, 12.0f);
			PC->PlayerCameraManager->SetFOV(NewFOV);
		}
		bIsAiming = bWantsAim;

		// the two lightning bakes are authored for two different cameras: the hip-fire
		// one hugs the skin, the aim one lifts off it so it still reads down the barrel
		if (MuzzleLightning)
		{
			MuzzleLightning->SetAimVariant(bIsAiming);
		}

		UpdateAimPose(DeltaSeconds);
	}

	// the reticle shake dies away fast, which is what reads as a higher recoil frequency
	LaserShake = FMath::FInterpTo(LaserShake, 0.0f, DeltaSeconds, LaserShakeDecay);

	if (bIsFiring)
	{
		UpdateLaserBeam();
	}
	else
	{
		LaserBeam->SetVisibility(false);
		if (LaserBeamCross)
		{
			LaserBeamCross->SetVisibility(false);
		}
		for (UStaticMeshComponent* Arc : LaserBeamArcs)
		{
			if (Arc)
			{
				Arc->SetVisibility(false);
			}
		}
		if (LaserBoltMesh)
		{
			LaserBoltMesh->SetVisibility(false);
		}
		if (LaserBoltTrail)
		{
			LaserBoltTrail->SetVisibility(false);
		}
		// the flash_some arcs live exactly as long as the beam does
		for (UNiagaraComponent* FlashArc : FlashArcs)
		{
			if (FlashArc && FlashArc->IsActive())
			{
				FlashArc->Deactivate();
			}
		}
		if (BeamLightEnd)
		{
			BeamLightEnd->SetIntensity(0.0f);
		}
		if (BeamVolumeMID)
		{
			BeamVolumeMID->SetScalarParameterValue(TEXT("Intensity"), 0.0f);
		}
		if (APlayerController* PC = Cast<APlayerController>(PawnOwner ? PawnOwner->GetController() : nullptr))
		{
			int32 ViewX = 0;
			int32 ViewY = 0;
			PC->GetViewportSize(ViewX, ViewY);
			const AShooterCharacter* Shooter = Cast<AShooterCharacter>(PawnOwner);
			AShooterHUD::SetCrosshairTarget(FVector2D(ViewX * 0.5f, ViewY * 0.5f), false, LaserShakeSign,
				LaserShake, bIsAiming ? AimSpreadScale : HipSpreadScale, bIsAiming,
				Shooter ? Shooter->GetReticleDip() : 0.0f,
				Shooter ? Shooter->GetLeanReticleRollDegrees() : 0.0f);
		}
	}
}


void AShooterWeapon::UpdateAimPose(float DeltaSeconds)
{
	AShooterCharacter* ShooterOwner = Cast<AShooterCharacter>(PawnOwner);
	APlayerController* PC = ShooterOwner ? Cast<APlayerController>(ShooterOwner->GetController()) : nullptr;
	UCameraComponent* Camera = ShooterOwner ? ShooterOwner->GetFirstPersonCameraComponent() : nullptr;
	if (!PC || !Camera || !FirstPersonMesh)
	{
		return;
	}

	// remember where the eye sits in the head socket's own space, so it can always be put back
	USceneComponent* CameraParent = Camera->GetAttachParent();
	const FTransform SocketWorld = CameraParent
		? CameraParent->GetSocketTransform(Camera->GetAttachSocketName(), RTS_World)
		: FTransform::Identity;

	if (!bHipCameraCaptured)
	{
		HipCameraOffsetInSocket = SocketWorld.InverseTransformVectorNoScale(
			Camera->GetComponentLocation() - SocketWorld.GetLocation());
		bHipCameraCaptured = true;
	}

	const float TargetAlpha = bIsAiming ? 1.0f : 0.0f;
	AimAlpha = FMath::FInterpTo(AimAlpha, TargetAlpha, DeltaSeconds, AimBlendSpeed);

	// where the camera sits without us: the socket it rides plus that offset
	FVector FinalCameraLoc = SocketWorld.GetLocation()
		+ SocketWorld.TransformVectorNoScale(HipCameraOffsetInSocket);

	if (AimAlpha > KINDA_SMALL_NUMBER)
	{
		// the bore: out of the muzzle socket, straight down the barrel
		const FTransform Muzzle = FirstPersonMesh->GetSocketTransform(MuzzleSocketName, RTS_World);
		FVector BoreDir = Muzzle.GetUnitAxis(EAxis::X).GetSafeNormal();
		if (!BoreDir.IsNearlyZero())
		{
			// the sights sit above the bore, so the eye rides that much above it as well
			FVector SightUp = Muzzle.GetUnitAxis(EAxis::Z);
			SightUp = (SightUp - BoreDir * FVector::DotProduct(SightUp, BoreDir)).GetSafeNormal();
			if (SightUp.IsNearlyZero())
			{
				SightUp = FVector::UpVector;
			}
			// how much gun sits behind the muzzle, so the eye ends up behind the whole weapon.
			// measured in the gun's own space, where the box lines up with the barrel itself
			const FTransform MuzzleLocal = FirstPersonMesh->GetSocketTransform(MuzzleSocketName, RTS_Component);
			const FVector LocalBore = MuzzleLocal.GetUnitAxis(EAxis::X).GetSafeNormal();
			const FBox GunBox = FirstPersonMesh->GetLocalBounds().GetBox();
			const FVector LocalMuzzle = MuzzleLocal.GetLocation();

			float RearMost = 0.0f;
			for (int32 Corner = 0; Corner < 8; ++Corner)
			{
				const FVector Point(
					(Corner & 1) ? GunBox.Max.X : GunBox.Min.X,
					(Corner & 2) ? GunBox.Max.Y : GunBox.Min.Y,
					(Corner & 4) ? GunBox.Max.Z : GunBox.Min.Z);
				RearMost = FMath::Min(RearMost, FVector::DotProduct(Point - LocalMuzzle, LocalBore));
			}
			const float GunLength = FMath::Clamp(-RearMost, 5.0f, 120.0f);

			const FVector MuzzleLoc = Muzzle.GetLocation();
			const FVector RearPoint = MuzzleLoc - BoreDir * GunLength;

			// the point the player has to look through: the sight, sitting above the back of the gun
			const FVector SightPoint = RearPoint + SightUp * AimSightHeight;

			// slide the eye straight onto the sight along the view axis: the sight then lands in the
			// middle of the screen, and the camera stays as close to where it was as the gun allows
			const FVector ViewDir = PC->PlayerCameraManager
				? PC->PlayerCameraManager->GetCameraRotation().Vector()
				: Camera->GetForwardVector();
			const float Behind = FMath::Max(-FVector::DotProduct(FinalCameraLoc - SightPoint, ViewDir),
				FMath::Max(AimEyeRelief, 0.0f));
			const FVector SightLoc = SightPoint - ViewDir * Behind;

			FinalCameraLoc = FMath::Lerp(FinalCameraLoc, SightLoc, AimAlpha);
		}
	}

	// a slide, or an air dash, swings the view down and back up once while it runs
	FinalCameraLoc.Z -= ShooterOwner->GetCameraDip();

	Camera->SetWorldLocation(FinalCameraLoc);
}


void AShooterWeapon::ResetAimPose()
{
	AimAlpha = 0.0f;

	AShooterCharacter* ShooterOwner = Cast<AShooterCharacter>(PawnOwner);
	UCameraComponent* Camera = ShooterOwner ? ShooterOwner->GetFirstPersonCameraComponent() : nullptr;
	if (!Camera || !bHipCameraCaptured)
	{
		return;
	}

	const USceneComponent* CameraParent = Camera->GetAttachParent();
	const FTransform SocketWorld = CameraParent
		? CameraParent->GetSocketTransform(Camera->GetAttachSocketName(), RTS_World)
		: FTransform::Identity;

	Camera->SetWorldLocation(SocketWorld.GetLocation()
		+ SocketWorld.TransformVectorNoScale(HipCameraOffsetInSocket));
}


bool AShooterWeapon::TraceLaser(FVector& OutMuzzleLoc, FVector& OutDir, float& OutLength, FHitResult& OutHit) const
{
	OutMuzzleLoc = MuzzleSocketName.IsNone()
		? FirstPersonMesh->GetComponentLocation()
		: FirstPersonMesh->GetSocketLocation(MuzzleSocketName);

	// follow the barrel itself, not the crosshair: the laser is a straight line down the gun
	if (!MuzzleSocketName.IsNone())
	{
		OutDir = FirstPersonMesh->GetSocketRotation(MuzzleSocketName).Vector();
	}
	else
	{
		OutDir = FirstPersonMesh->GetForwardVector();
	}
	OutDir = OutDir.GetSafeNormal();

	if (OutDir.IsNearlyZero())
	{
		OutLength = 0.0f;
		return false;
	}

	FCollisionQueryParams Params(SCENE_QUERY_STAT(LaserBeam), false, this);
	Params.AddIgnoredActor(GetOwner());

	const FVector TraceEnd = OutMuzzleLoc + OutDir * LaserRange;
	const bool bHit = GetWorld()->LineTraceSingleByChannel(OutHit, OutMuzzleLoc, TraceEnd,
		ECC_Visibility, Params);
	OutLength = bHit ? FVector::Dist(OutMuzzleLoc, OutHit.ImpactPoint) : LaserRange;
	return bHit;
}

void AShooterWeapon::UpdateLaserBeam()
{
	if (!LaserBeam)
	{
		return;
	}

	// the beam is a straight line down the barrel axis
	FVector MuzzleLoc = FVector::ZeroVector;
	FVector Dir = FVector::ForwardVector;
	float BeamLength = LaserRange;
	FHitResult Hit;
	TraceLaser(MuzzleLoc, Dir, BeamLength, Hit);

	// start a little way down the barrel: a quad whose near edge sits on the camera
	// covers the whole screen, which is what made it look like a cross
	const float Offset = FMath::Min(LaserStartOffset, BeamLength * 0.5f);
	const FVector BeamStart = MuzzleLoc + Dir * Offset;
	const float DrawLength = FMath::Max(BeamLength - Offset, 1.0f);
	const FVector BeamCenter = BeamStart + Dir * (DrawLength * 0.5f);

	// the main quad faces the camera so it always reads as a line, not a tunnel wall;
	// the second quad is perpendicular to it and gives the beam volume from the side
	FVector ToCam = FVector::ZeroVector;
	if (const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr)
	{
		if (PC->PlayerCameraManager)
		{
			ToCam = (PC->PlayerCameraManager->GetCameraLocation() - BeamCenter).GetSafeNormal();
		}
	}
	FVector Facing = ToCam - Dir * FVector::DotProduct(ToCam, Dir);
	Facing = Facing.GetSafeNormal();
	if (Facing.IsNearlyZero())
	{
		Facing = FVector::CrossProduct(Dir, FVector::UpVector).GetSafeNormal();
		if (Facing.IsNearlyZero())
		{
			Facing = FVector::RightVector;
		}
	}
	const FVector FacingB = FVector::CrossProduct(Dir, Facing).GetSafeNormal();

	// plane: local X = width, local Y = length, local Z = normal
	const FVector BeamScale((LaserRadius * 2.0f) / 100.0f, DrawLength / 100.0f, 1.0f);

	LaserBeam->SetWorldLocationAndRotation(BeamCenter, FRotationMatrix::MakeFromZY(Facing, Dir).Rotator());
	LaserBeam->SetWorldScale3D(BeamScale);
	LaserBeam->SetVisibility(true);

	// reticle: centre while idle, midway to the impact point while the beam is on
	if (APlayerController* PC = Cast<APlayerController>(PawnOwner ? PawnOwner->GetController() : nullptr))
	{
		int32 ViewX = 0;
		int32 ViewY = 0;
		PC->GetViewportSize(ViewX, ViewY);
		const FVector2D Centre(ViewX * 0.5f, ViewY * 0.5f);

		const FVector BeamEnd = MuzzleLoc + Dir * BeamLength;
		FVector2D EndScreen = Centre;
		const bool bProjected = UGameplayStatics::ProjectWorldToScreen(PC, BeamEnd, EndScreen);

		// the ticks drift towards what the beam burns; down the sights they lean in further,
		// while the HUD keeps the centre dot on the middle of the screen
		const float Drift = bIsAiming ? AimReticleDrift : HipReticleDrift;
		const FVector2D Drifted = Centre + (EndScreen - Centre) * Drift;

		const AShooterCharacter* Shooter = Cast<AShooterCharacter>(PawnOwner);
		AShooterHUD::SetCrosshairTarget(bProjected ? Drifted : Centre, true, LaserShakeSign,
			LaserShake, bIsAiming ? AimSpreadScale : HipSpreadScale, bIsAiming,
			Shooter ? Shooter->GetReticleDip() : 0.0f,
				Shooter ? Shooter->GetLeanReticleRollDegrees() : 0.0f);
	}

	if (LaserBeamCross)
	{
		LaserBeamCross->SetWorldLocationAndRotation(BeamCenter, FRotationMatrix::MakeFromZY(FacingB, Dir).Rotator());
		LaserBeamCross->SetWorldScale3D(BeamScale);
		LaserBeamCross->SetVisibility(true);
	}

	// the sheets wrap around the beam: each one is rolled to its own angle and slides a few
	// centimetres sideways, and both of those wander over time, so the bolts sit at slightly
	// different places along the beam and their ends never land on the exact same point
	const float Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0f;
	const int32 ArcCount = FMath::Max(LaserBeamArcs.Num(), 1);
	for (int32 ArcIndex = 0; ArcIndex < LaserBeamArcs.Num(); ++ArcIndex)
	{
		UStaticMeshComponent* Arc = LaserBeamArcs[ArcIndex];
		if (!Arc)
		{
			continue;
		}

		const float Phase = ArcIndex * (360.0f / ArcCount) + ArcIndex * 1.7f;
		const float Roll = Phase + ArcRollJitter * FMath::Sin(Now * ArcRollSpeed + ArcIndex * 2.3f);
		const FVector ArcNormal = Facing.RotateAngleAxis(Roll, Dir);

		const float Sideways = ArcOffsetJitter
			* FMath::Sin(Now * (ArcRollSpeed * 1.37f) + ArcIndex * 2.1f);
		const FVector ArcCentre = BeamCenter + ArcNormal * Sideways;

		const float WidthJitter = 1.0f + 0.18f * FMath::Sin(Now * 2.1f + ArcIndex * 1.3f);
		const FVector ArcScale(
			(LaserRadius * 2.0f * ArcWidthScale * WidthJitter) / 100.0f,
			DrawLength / 100.0f,
			1.0f);

		Arc->SetWorldLocationAndRotation(ArcCentre, FRotationMatrix::MakeFromZY(ArcNormal, Dir).Rotator());
		Arc->SetWorldScale3D(ArcScale);
		Arc->SetVisibility(true);

		if (LaserBeamArcMIDs.IsValidIndex(ArcIndex) && LaserBeamArcMIDs[ArcIndex])
		{
			LaserBeamArcMIDs[ArcIndex]->SetScalarParameterValue(TEXT("BeamLength"), DrawLength);
		}
	}

	// two bolts on the beam at once. Each holds its own angle for a moment and then jumps to a new one
	// somewhere in the 0..90 range, and nothing of the old position is kept: the moment it moves, the
	// shape it left is gone. Their clocks are offset by half a step so they never jump together.
	if (LaserBoltMesh)
	{
		const float DeltaSeconds = GetWorld() ? GetWorld()->GetDeltaSeconds() : 0.0f;
		const int32 Count = FMath::Clamp(BoltCount, 1, 2);

		for (int32 Index = 0; Index < Count; ++Index)
		{
			BoltStepTimers[Index] += DeltaSeconds;
			if (BoltStepTimers[Index] >= BoltStepInterval)
			{
				BoltStepTimers[Index] = 0.0f;
				// a fresh angle from the whole band every step: the bolt is meant to jump, not drift
				BoltAngles[Index] = FMath::FRandRange(BoltAngleMin, BoltAngleMax);
			}
		}

		// one fixed amplitude for every distance: it is the swing the bolt had at roughly 30 metres,
		// which is where it read best, and it is no longer scaled by how far the beam reaches
		const float BoltSlide = ArcOffsetJitter * FMath::Sin(Now * (ArcRollSpeed * 0.83f) + 1.1f);
		const float Amplitude = BoltAmplitude;

		auto PlaceBolt = [&](UProceduralMeshComponent* Mesh, UMaterialInstanceDynamic* MID, float RollDegrees)
		{
			if (!Mesh)
			{
				return;
			}

			const FVector Side = Facing.RotateAngleAxis(RollDegrees, Dir);
			const FVector Centre = BeamStart + Dir * (DrawLength * 0.5f) + Side * BoltSlide;

			Mesh->SetWorldLocationAndRotation(Centre, FRotationMatrix::MakeFromZY(Side, Dir).Rotator());
			// local Y is the beam direction, so only that axis is stretched
			Mesh->SetWorldScale3D(FVector(1.0f, DrawLength / 100.0f, 1.0f));
			Mesh->SetVisibility(true);

			if (MID)
			{
				// the sideways direction the wave swings along, in world space: the material cannot
				// know which way is "across" a beam that points anywhere
				MID->SetVectorParameterValue(TEXT("BoltSide"), Side);
				MID->SetScalarParameterValue(TEXT("Amplitude"), Amplitude);
				MID->SetScalarParameterValue(TEXT("Intensity"), BoltIntensity);
			}
		};

		PlaceBolt(LaserBoltMesh, LaserBoltMID, BoltAngles[0]);
		if (Count > 1)
		{
			PlaceBolt(LaserBoltTrail, LaserBoltTrailMID, BoltAngles[1]);
		}
		else if (LaserBoltTrail)
		{
			LaserBoltTrail->SetVisibility(false);
		}
	}

	// the flash_some arcs: muzzle to the impact, muzzle to the floor, and the shooter's body to the
	// muzzle. They are the part that reads as lightning being drawn to and held onto a target
	UpdateFlashArcs(MuzzleLoc, Dir, BeamLength, Hit.bBlockingHit, Hit);

	// the light that makes the world catch the beam's colour, at the point it lands
	UpdateBeamLights(Hit.bBlockingHit, Hit);

	// a blue mark on every spot the beam has swept while the trigger is held
	UpdateHitMarks(Hit.bBlockingHit, Hit);

	// and the cylinder of light around the beam, which does the same along its whole length
	UpdateBeamVolume(BeamStart, Dir, DrawLength);
}

void AShooterWeapon::BuildBoltMesh()
{
	if (!LaserBoltMesh)
	{
		return;
	}

	// a single thin tube, built once: the material does all the bending, so the geometry only has to
	// be long enough, thin enough and have enough rings for the bend to look like a bend. One strand
	// is deliberate: several of them read as several separate bolts instead of one arc
	const int32 NumSegments = 48;
	const int32 RingVerts = 6;
	constexpr float HalfLength = 50.0f;

	constexpr float StrandRadius = 0.45f;
	// phase 0.25 keeps the material's own strand fade at full brightness for this single strand
	constexpr float StrandPhase = 0.25f;
	constexpr float StrandAmp = 1.0f;

	TArray<FVector> Vertices;
	TArray<int32> Triangles;
	TArray<FVector> Normals;
	TArray<FVector2D> UV0;
	TArray<FVector2D> UV1;
	TArray<FColor> Colors;
	TArray<FProcMeshTangent> Tangents;

	{
		for (int32 Seg = 0; Seg <= NumSegments; ++Seg)
		{
			const float T = static_cast<float>(Seg) / static_cast<float>(NumSegments);
			// the tube runs along the mesh's local Y, which is the axis MakeFromZY turns into the
			// beam direction: building along X instead would lay the bolt across the beam
			const float Y = -HalfLength + T * 2.0f * HalfLength;

			for (int32 Ring = 0; Ring < RingVerts; ++Ring)
			{
				const float Angle = (static_cast<float>(Ring) / static_cast<float>(RingVerts)) * 2.0f * PI;

				Vertices.Add(FVector(FMath::Cos(Angle) * StrandRadius, Y, FMath::Sin(Angle) * StrandRadius));
				Normals.Add(FVector(FMath::Cos(Angle), 0.0f, FMath::Sin(Angle)));
				// U runs along the tube, V around it
				UV0.Add(FVector2D(T, static_cast<float>(Ring) / static_cast<float>(RingVerts)));
				UV1.Add(FVector2D(StrandPhase, StrandAmp));
				Colors.Add(FColor::White);
				Tangents.Add(FProcMeshTangent(0.0f, 1.0f, 0.0f));
			}
		}

		for (int32 Seg = 0; Seg < NumSegments; ++Seg)
		{
			for (int32 Ring = 0; Ring < RingVerts; ++Ring)
			{
				const int32 NextRing = (Ring + 1) % RingVerts;
				const int32 A = Seg * RingVerts + Ring;
				const int32 B = Seg * RingVerts + NextRing;
				const int32 C = (Seg + 1) * RingVerts + Ring;
				const int32 D = (Seg + 1) * RingVerts + NextRing;

				Triangles.Add(A);
				Triangles.Add(C);
				Triangles.Add(B);
				Triangles.Add(B);
				Triangles.Add(C);
				Triangles.Add(D);
			}
		}
	}

	TArray<FVector2D> EmptyUV;
	LaserBoltMesh->CreateMeshSection(0, Vertices, Triangles, Normals, UV0, UV1,
		EmptyUV, EmptyUV, Colors, Tangents, false);
	LaserBoltMesh->SetVisibility(false);

	if (LaserBoltTrail)
	{
		LaserBoltTrail->CreateMeshSection(0, Vertices, Triangles, Normals, UV0, UV1,
			EmptyUV, EmptyUV, Colors, Tangents, false);
		LaserBoltTrail->SetVisibility(false);
	}
}

void AShooterWeapon::UpdateBeamVolume(const FVector& BeamStart, const FVector& Dir, float BeamLength)
{
	if (!BeamVolumeMID || BeamLength <= 1.0f)
	{
		return;
	}

	// the pass needs to know where the camera is looking from: it turns each pixel back into a
	// world position with that, then measures the distance to the beam
	APlayerController* PC = Cast<APlayerController>(PawnOwner ? PawnOwner->GetController() : nullptr);
	if (!PC || !PC->PlayerCameraManager)
	{
		return;
	}

	int32 ViewX = 0;
	int32 ViewY = 0;
	PC->GetViewportSize(ViewX, ViewY);
	const float ViewAspect = (ViewY > 0) ? (float)ViewX / (float)ViewY : 1.0f;

	const FRotationMatrix CameraBasis(PC->PlayerCameraManager->GetCameraRotation());
	const float HalfFov = FMath::DegreesToRadians(PC->PlayerCameraManager->GetFOVAngle() * 0.5f);

	BeamVolumeMID->SetVectorParameterValue(TEXT("CamPos"), PC->PlayerCameraManager->GetCameraLocation());
	BeamVolumeMID->SetVectorParameterValue(TEXT("CamForward"), CameraBasis.GetScaledAxis(EAxis::X));
	BeamVolumeMID->SetVectorParameterValue(TEXT("CamRight"), CameraBasis.GetScaledAxis(EAxis::Y));
	BeamVolumeMID->SetVectorParameterValue(TEXT("CamUp"), CameraBasis.GetScaledAxis(EAxis::Z));
	BeamVolumeMID->SetScalarParameterValue(TEXT("TanHalfFov"), FMath::Tan(HalfFov));
	BeamVolumeMID->SetScalarParameterValue(TEXT("Aspect"), ViewAspect);

	BeamVolumeMID->SetVectorParameterValue(TEXT("BeamStart"), BeamStart);
	BeamVolumeMID->SetVectorParameterValue(TEXT("BeamDir"), Dir);
	BeamVolumeMID->SetScalarParameterValue(TEXT("BeamLength"), BeamLength);
	BeamVolumeMID->SetScalarParameterValue(TEXT("Radius"), BeamVolumeRadius);
	BeamVolumeMID->SetScalarParameterValue(TEXT("Exponent"), BeamVolumeExponent);
	BeamVolumeMID->SetScalarParameterValue(TEXT("Intensity"), BeamVolumeIntensity);

	// the heat haze: the same pass refracts the picture by pushing every pixel inside a shell around
	// the shaft away from it, so the air looks heated. The patterns scroll toward the impact point,
	// which is where the air is hottest, and the strength is 0 when the feature is switched off.
	BeamVolumeMID->SetScalarParameterValue(TEXT("HeatRadius"), BeamHeatRadius);
	BeamVolumeMID->SetScalarParameterValue(TEXT("HeatStrength"), BeamHeatStrength);
	BeamVolumeMID->SetScalarParameterValue(TEXT("HeatSpeed"), BeamHeatSpeed);
	BeamVolumeMID->SetScalarParameterValue(TEXT("HeatFalloff"), BeamHeatFalloff);
	BeamVolumeMID->SetScalarParameterValue(TEXT("HeatNoiseScale"), BeamHeatNoiseScale);
	BeamVolumeMID->SetScalarParameterValue(TEXT("Time"),
		GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0f);
}

void AShooterWeapon::UpdateHitMarks(bool bHit, const FHitResult& Hit)
{
	if (!PaintStampMaterial)
	{
		return;
	}

	if (!bHit)
	{
		LastPaintPoint = FVector::ZeroVector;
		return;
	}

	UPrimitiveComponent* Target = Hit.GetComponent();
	if (!Target)
	{
		return;
	}

	// the gun and the shooter are not surfaces to paint on
	AActor* HitOwner = Target->GetOwner();
	if (HitOwner == this || (PawnOwner && HitOwner == PawnOwner))
	{
		return;
	}

	const FVector Point = FVector(Hit.ImpactPoint);

	// one stamp per PaintSpacing of sweep: holding the beam still must not stamp the same texels
	// thousands of times
	if (!LastPaintPoint.IsNearlyZero() && FVector::Dist(Point, LastPaintPoint) < PaintSpacing)
	{
		return;
	}

	PaintOntoSurface(Target, Hit);
	LastPaintPoint = Point;
}

void AShooterWeapon::PaintOntoSurface(UPrimitiveComponent* Target, const FHitResult& Hit)
{
	// the uv of the point that was actually hit, on the mesh's own first uv channel
	FVector2D UV;
	if (!UGameplayStatics::FindCollisionUV(Hit, 0, UV))
	{
		return;
	}

	UTextureRenderTarget2D* Mask = nullptr;
	if (TObjectPtr<UTextureRenderTarget2D>* Found = PaintMasks.Find(Target))
	{
		Mask = *Found;
	}

	if (!Mask)
	{
		Mask = NewObject<UTextureRenderTarget2D>(this);
		Mask->RenderTargetFormat = RTF_RGBA8;
		Mask->ClearColor = FLinearColor(0.0f, 0.0f, 0.0f, 1.0f);
		Mask->bAutoGenerateMips = false;
		Mask->InitAutoFormat(PaintMaskSize, PaintMaskSize);
		Mask->UpdateResourceImmediate(true);
		PaintMasks.Add(Target, Mask);

		// the mesh's own material instance is what reads that mask, so give it one
		UMaterialInstanceDynamic* MID = Target->CreateDynamicMaterialInstance(0);
		if (MID)
		{
			MID->SetTextureParameterValue(TEXT("PaintMask"), Mask);
			PaintMIDs.Add(Target, MID);
		}
	}

	if (!PaintStampMID)
	{
		PaintStampMID = UMaterialInstanceDynamic::Create(PaintStampMaterial, this);
	}

	if (!PaintStampMID || !Mask)
	{
		return;
	}

	// the stamp is drawn in uv space, so its radius is the mark's world size over the mesh's size
	const float Extent = FMath::Max(Target->Bounds.BoxExtent.GetMax() * 2.0f, 1.0f);
	const float RadiusUV = FMath::Clamp(PaintMarkSize / Extent, 0.01f, 0.5f);

	PaintStampMID->SetVectorParameterValue(TEXT("StampCenter"),
		FLinearColor((float)UV.X, (float)UV.Y, 0.0f, 0.0f));
	PaintStampMID->SetScalarParameterValue(TEXT("StampRadius"), RadiusUV);

	// translucent, so every draw adds to what is already in the mask instead of replacing it
	UKismetRenderingLibrary::DrawMaterialToRenderTarget(this, Mask, PaintStampMID);
}

void AShooterWeapon::ClearHitMarks()
{
	// the painted blue is meant to stay: only the sweep anchor is reset, the masks keep their texels
	LastPaintPoint = FVector::ZeroVector;
}

void AShooterWeapon::UpdateBeamLights(bool bHit, const FHitResult& Hit)
{
	if (!BeamLightEnd)
	{
		return;
	}

	if (!bHit)
	{
		// the beam runs off into nothing: there is no landing spot to light
		BeamLightEnd->SetIntensity(0.0f);
		return;
	}

	// the discharge is never perfectly steady: two slow sines read as an electric flicker
	const float Time = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0f;
	const float Flicker = 1.0f + BeamLightFlicker
		* (0.6f * FMath::Sin(Time * 47.0f) + 0.4f * FMath::Sin(Time * 23.0f));

	// sit the light a few centimetres off the surface it hit, so it lights the wall instead
	// of being swallowed by it
	const FVector EndPos = Hit.ImpactPoint + Hit.ImpactNormal * 6.0f;
	BeamLightEnd->SetWorldLocation(EndPos);
	BeamLightEnd->SetAttenuationRadius(BeamLightEndRadius);
	BeamLightEnd->SetVolumetricScatteringIntensity(BeamLightVolumetric);
	BeamLightEnd->SetLightColor(FLinearColor(LaserLightColor.R, LaserLightColor.G, LaserLightColor.B, 1.0f), false);

	// bright, and it pulses with the beam instead of burning flat
	BeamLightEnd->SetIntensity(BeamLightEndIntensity * Flicker * (1.0f + 0.35f * LaserShake));
}

void AShooterWeapon::Fire()
{
	// ensure the player still wants to fire. They may have let go of the trigger
	if (!bIsFiring)
	{
		return;
	}
	
	// fire a projectile at the target, or burn a laser into it
	const FVector TargetLocation = WeaponOwner->GetWeaponTargetLocation();

	if (bUseLaser)
	{
		// no projectiles: the damage lands exactly where the barrel line ends
		FVector MuzzleLoc = FVector::ZeroVector;
		FVector Dir = FVector::ForwardVector;
		float Length = LaserRange;
		FHitResult Hit;
		if (TraceLaser(MuzzleLoc, Dir, Length, Hit))
		{
			// damage
			AController* InstigatorController = PawnOwner ? PawnOwner->GetController() : nullptr;
			if (Hit.GetActor() && LaserDamage > 0.0f)
			{
				UGameplayStatics::ApplyPointDamage(Hit.GetActor(), LaserDamage, Dir, Hit,
					InstigatorController, this, nullptr);
			}

			// burn marks
			if (LaserImpactFXSystem)
			{
				const FRotator ImpactRot =
					FRotationMatrix::MakeFromZY(Hit.ImpactNormal, FVector::UpVector).Rotator();
				UNiagaraFunctionLibrary::SpawnSystemAtLocation(this, LaserImpactFXSystem,
					Hit.ImpactPoint, ImpactRot, FVector(1.0f), true, true, ENCPoolMethod::AutoRelease);
			}
		}

		// recoil: random up OR down every shot. Closer impacts shake harder.
		if (WeaponOwner)
		{
			WeaponOwner->AddWeaponRecoil(FiringRecoil);
		}
		const float DistanceScale = FMath::Clamp(1.0f - Length / FMath::Max(LaserRange, 1.0f), 0.15f, 1.0f);

		// hip fire kicks and shakes harder than firing down the sights
		const float KickScale = (bIsAiming ? AimRecoilScale : HipRecoilScale) * DistanceScale;
		const float PitchRand = FMath::FRandRange(-1.0f, 1.0f);
		const float YawRand = FMath::FRandRange(-1.0f, 1.0f);

		// up and right are clockwise, down and left are counter-clockwise
		const float Signed = PitchRand * 0.5f + YawRand;
		LaserShakeSign = Signed >= 0.0f ? 1.0f : -1.0f;
		LaserShake = FMath::Clamp((FMath::Abs(PitchRand) + FMath::Abs(YawRand)) * 0.5f * KickScale, 0.0f, 1.0f);

		if (APlayerController* PC = PawnOwner ? Cast<APlayerController>(PawnOwner->GetController()) : nullptr)
		{
			PC->AddPitchInput(PitchRand * LaserRecoilImpulse * KickScale);
			PC->AddYawInput(YawRand * LaserRecoilYaw * KickScale);
		}

		// electric laser zap at the muzzle
		if (LaserFireSound)
		{
			UGameplayStatics::PlaySoundAtLocation(this, LaserFireSound, MuzzleLoc,
				1.0f, FMath::FRandRange(0.94f, 1.08f));
		}

		// keep the beam itself alive this frame
		UpdateLaserBeam();
	}
	else
	{
		FireProjectile(TargetLocation);
	}

	// muzzle sparks stay for every weapon, laser included
	SpawnMuzzleFX(TargetLocation);

	// update the time of our last shot
	TimeOfLastShot = GetWorld()->GetTimeSeconds();

	// make noise so the AI perception system can hear us
	MakeNoise(ShotLoudness, PawnOwner, PawnOwner->GetActorLocation(), ShotNoiseRange, NoiseOwnerTag);

	// are we full auto?
	if (bFullAuto)
	{
		// schedule the next shot
		GetWorld()->GetTimerManager().SetTimer(RefireTimer, this, &AShooterWeapon::Fire, RefireRate, false);
	} else {

		// for semi-auto weapons, schedule the cooldown notification
		GetWorld()->GetTimerManager().SetTimer(RefireTimer, this, &AShooterWeapon::FireCooldownExpired, RefireRate, false);

	}
}

void AShooterWeapon::FireCooldownExpired()
{
	// notify the owner
	WeaponOwner->OnSemiWeaponRefire();
}

void AShooterWeapon::FireProjectile(const FVector& TargetLocation)
{
	// get the projectile transform
	FTransform ProjectileTransform = CalculateProjectileSpawnTransform(TargetLocation);
	
	// spawn the projectile
	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	SpawnParams.TransformScaleMethod = ESpawnActorScaleMethod::OverrideRootScale;
	SpawnParams.Owner = GetOwner();
	SpawnParams.Instigator = PawnOwner;

	AShooterProjectile* Projectile = GetWorld()->SpawnActor<AShooterProjectile>(ProjectileClass, ProjectileTransform, SpawnParams);

	// set the noise tag on the projectile
	if (Projectile)
	{
		Projectile->SetNoiseTag(NoiseOwnerTag);
	}

	// play the firing montage
	WeaponOwner->PlayFiringMontage(FiringMontage);

	// add recoil
	WeaponOwner->AddWeaponRecoil(FiringRecoil);

	// consume bullets
	--CurrentBullets;

	// if the clip is depleted, reload it
	if (CurrentBullets <= 0)
	{
		CurrentBullets = MagazineSize;
	}

	// update the weapon HUD
	WeaponOwner->UpdateWeaponHUD(CurrentBullets, MagazineSize);
}

void AShooterWeapon::SpawnMuzzleFX(const FVector& TargetLocation)
{
	if (!bSpawnMuzzleFX || !MuzzleFXSystem)
	{
		return;
	}

	// the sparks start exactly where the beam starts, and follow the barrel axis
	const FVector MuzzleLoc = MuzzleSocketName.IsNone()
		? FirstPersonMesh->GetComponentLocation()
		: FirstPersonMesh->GetSocketLocation(MuzzleSocketName);

	const FVector BarrelDir = MuzzleSocketName.IsNone()
		? FirstPersonMesh->GetForwardVector()
		: FirstPersonMesh->GetSocketRotation(MuzzleSocketName).Vector();
	if (BarrelDir.IsNearlyZero())
	{
		return;
	}

	// the systems are authored in emitter-local space with +Z down the barrel and
	// +Y roughly up, so the component rotation has to be built from those two axes
	const FRotator MuzzleRot = FRotationMatrix::MakeFromZY(BarrelDir, FVector::UpVector).Rotator();

	// for a laser the burst shares the beam origin so the two cannot drift apart
	const float FXOffset = bUseLaser ? LaserStartOffset:MuzzleFXOffset;
	FVector SpawnLoc = MuzzleLoc + BarrelDir * FXOffset;

	// the burst is aimed down the barrel, and down the sights it is thrown a little below
	// the bore so the sparks clear the sight picture instead of filling the middle of it
	FVector FXDir = BarrelDir;
	FVector FXUp = FVector::UpVector;
	if (bIsAiming)
	{
		const FVector Lateral = FVector::CrossProduct(BarrelDir, FVector::UpVector).GetSafeNormal();
		if (!Lateral.IsNearlyZero())
		{
			FXDir = BarrelDir.RotateAngleAxis(-MuzzleFXAimPitch, Lateral);
			FXUp = FVector::UpVector.RotateAngleAxis(-MuzzleFXAimPitch, Lateral);
		}
		SpawnLoc -= FVector::UpVector * MuzzleFXAimDrop;
	}

	// roll the burst around the barrel so each shot sprays a different set of directions
	const float RollJitter = FMath::FRandRange(-MuzzleFXAngleJitter, MuzzleFXAngleJitter);
	const FRotator JitteredRot = FRotationMatrix::MakeFromZY(FXDir, FXUp)
		.Rotator() + FRotator(0.0f, 0.0f, RollJitter);

	const float ScaleJitter = 1.0f + FMath::FRandRange(-MuzzleFXScaleJitter, MuzzleFXScaleJitter);

	// the burst sits a little nearer the eye than it did, so it is scaled down by the same
	// amount it gained in apparent size, and made smaller again while aiming
	const float AimScale = bIsAiming ? MuzzleFXAimScale : 1.0f;
	const float BurstScale = FMath::Max(0.01f, MuzzleFXScale * MuzzleFXNearScale * ScaleJitter * AimScale);

	UNiagaraFunctionLibrary::SpawnSystemAtLocation(this, MuzzleFXSystem, SpawnLoc, JitteredRot,
		FVector(BurstScale), /*bAutoDestroy*/ true, /*bAutoActivate*/ true,
		ENCPoolMethod::AutoRelease);

	// sometimes throw a second burst with its own random roll, so the amount of sparks
	// and the directions they cover differ from shot to shot. Down the sights it is mostly
	// dropped: that burst is the one that throws sparks up across the sight picture.
	const float ExtraChance = bIsAiming
		? MuzzleFXExtraBurstChance * MuzzleFXAimExtraBurstChanceScale
		: MuzzleFXExtraBurstChance;
	if (FMath::FRand() < ExtraChance)
	{
		const float ExtraRoll = FMath::FRandRange(-MuzzleFXAngleJitter, MuzzleFXAngleJitter);
		const FRotator ExtraRot = FRotationMatrix::MakeFromZY(FXDir, FXUp)
			.Rotator() + FRotator(0.0f, 0.0f, ExtraRoll);
		const float ExtraScale = BurstScale * FMath::FRandRange(0.55f, 0.9f)
			* (bIsAiming ? MuzzleFXAimExtraBurstScale : 1.0f);
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(this, MuzzleFXSystem, SpawnLoc, ExtraRot,
			FVector(ExtraScale), /*bAutoDestroy*/ true,
			/*bAutoActivate*/ true, ENCPoolMethod::AutoRelease);
	}
}

void AShooterWeapon::StartMuzzleLightning()
{
	if (!MuzzleLightning || !bUseMuzzleLightning)
	{
		return;
	}

	// the arcs are measured from LightningOwnerMesh's own origin, in that mesh's own
	// axes: on any other gun they would hang in the wrong place, so a weapon built on
	// a different mesh does not get any
	if (LightningOwnerMesh && FirstPersonMesh && FirstPersonMesh->GetSkeletalMeshAsset() != LightningOwnerMesh)
	{
		return;
	}

	// starts on a random frame of the 160, and keeps looping them while the trigger is down
	MuzzleLightning->StartSequence();
}

void AShooterWeapon::StopMuzzleLightning()
{
	if (MuzzleLightning)
	{
		MuzzleLightning->StopSequence();
	}
}

FTransform AShooterWeapon::CalculateProjectileSpawnTransform(const FVector& TargetLocation) const
{
	// find the muzzle location
	const FVector MuzzleLoc = FirstPersonMesh->GetSocketLocation(MuzzleSocketName);

	// calculate the spawn location ahead of the muzzle
	const FVector SpawnLoc = MuzzleLoc + ((TargetLocation - MuzzleLoc).GetSafeNormal() * MuzzleOffset);

	// find the aim rotation vector while applying some variance to the target 
	const FRotator AimRot = UKismetMathLibrary::FindLookAtRotation(SpawnLoc, TargetLocation + (UKismetMathLibrary::RandomUnitVector() * AimVariance));

	// return the built transform
	return FTransform(AimRot, SpawnLoc, FVector::OneVector);
}

const TSubclassOf<UAnimInstance>& AShooterWeapon::GetFirstPersonAnimInstanceClass() const
{
	return FirstPersonAnimInstanceClass;
}

const TSubclassOf<UAnimInstance>& AShooterWeapon::GetThirdPersonAnimInstanceClass() const
{
	return ThirdPersonAnimInstanceClass;
}























void AShooterWeapon::SpawnFlashArcs()
{
	if (!bUseFlashArcs || !GetWorld())
	{
		return;
	}

	StopFlashArcs();

	// exactly three, each with its own job, so the set stays readable instead of turning into noise
	const int32 Count = FMath::Clamp(FlashArcMin, 1, 8);
	for (int32 Index = 0; Index < Count; ++Index)
	{
		UNiagaraSystem* ArcSystem = FlashImpactSystem ? FlashImpactSystem : FlashGroundSystem;
		if (!ArcSystem)
		{
			break;
		}

		UNiagaraComponent* Arc = UNiagaraFunctionLibrary::SpawnSystemAttached(
			ArcSystem, RootComponent, NAME_None, FVector::ZeroVector, FRotator::ZeroRotator,
			EAttachLocation::KeepRelativeOffset, false, false);

		if (Arc)
		{
			Arc->SetAutoDestroy(false);
			FlashArcs.Add(Arc);
		}
	}

	// both circles start somewhere new on the first frame of the pull
	FlashCircleTimer = FlashCircleUpdateInterval;
	bFlashCirclesPicked = false;

	UE_LOG(LogTemp, Warning, TEXT("FLASHARCS spawned=%d system=%s"), FlashArcs.Num(),
		FlashGroundSystem ? *FlashGroundSystem->GetName() : TEXT("NONE"));
}

void AShooterWeapon::StopFlashArcs()
{
	for (UNiagaraComponent* Arc : FlashArcs)
	{
		if (Arc)
		{
			Arc->Deactivate();
			Arc->DestroyComponent();
		}
	}
	FlashArcs.Reset();
}

void AShooterWeapon::UpdateFlashArcs(const FVector& MuzzleLoc, const FVector& Dir, float BeamLength,
	bool bHit, const FHitResult& Hit)
{
	if (!bUseFlashArcs || FlashArcs.Num() == 0)
	{
		return;
	}

	const AShooterCharacter* Shooter = Cast<AShooterCharacter>(PawnOwner);
	USkeletalMeshComponent* ShooterMesh = Shooter ? Shooter->GetMesh() : nullptr;

	const FVector GunPoint = MuzzleLoc;
	const FVector BeamEnd = bHit ? FVector(Hit.ImpactPoint) : MuzzleLoc + Dir * BeamLength;

	static bool bLoggedTargets = false;
	if (!bLoggedTargets)
	{
		bLoggedTargets = true;
		UE_LOG(LogTemp, Warning, TEXT("FLASHARCS update arcs=%d gun=%s end=%s"),
			FlashArcs.Num(), *GunPoint.ToString(), *BeamEnd.ToString());
	}

	// the two circles re-pick their point on a fixed clock, so the arcs jump to a new spot every few
	// seconds instead of sliding around, which is what makes them read as reaching
	if (GetWorld())
	{
		FlashCircleTimer += GetWorld()->GetDeltaSeconds();
		if (!bFlashCirclesPicked || FlashCircleTimer >= FlashCircleUpdateInterval)
		{
			FlashCircleTimer = 0.0f;
			bFlashCirclesPicked = true;

			const FVector FeetCentre = ShooterMesh
				? ShooterMesh->GetComponentLocation()
				: MuzzleLoc - FVector(0.0f, 0.0f, 100.0f);
			const FVector FeetBase = FVector(FeetCentre.X, FeetCentre.Y, FeetCentre.Z - 90.0f);

			FVector Flat = FMath::VRand();
			Flat.Z = 0.0f;
			Flat = Flat.GetSafeNormal();
			FlashPlayerCirclePoint = FeetBase + Flat * FlashPlayerCircleRadius;

			FVector Flat2 = FMath::VRand();
			Flat2.Z = 0.0f;
			Flat2 = Flat2.GetSafeNormal();
			FlashImpactCirclePoint = BeamEnd + Flat2 * FlashImpactCircleRadius;
		}
	}

	for (int32 Index = 0; Index < FlashArcs.Num(); ++Index)
	{
		UNiagaraComponent* Arc = FlashArcs[Index];
		if (!Arc)
		{
			continue;
		}

		FVector Start = GunPoint;
		FVector End = BeamEnd;
		float Brightness = 1.0f;

		// beam start -> a point on a small circle around where the beam lands, re-picked every 2 s
		Start = GunPoint;
		End = FlashImpactCirclePoint;

		Arc->SetWorldLocation(Start);
		Arc->SetVariableVec3(TEXT("结束位置"), End);
		Arc->SetVariableFloat(TEXT("Size"), Brightness);

		if (!Arc->IsActive())
		{
			Arc->Activate(true);
		}
	}
}





