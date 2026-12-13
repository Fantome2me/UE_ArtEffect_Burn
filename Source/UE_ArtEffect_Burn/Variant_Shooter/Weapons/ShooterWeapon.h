// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ShooterWeaponHolder.h"
#include "Animation/AnimInstance.h"
#include "ShooterWeapon.generated.h"

class IShooterWeaponHolder;
class AShooterProjectile;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UProceduralMeshComponent;
class UPointLightComponent;
class UPostProcessComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UAnimMontage;
class UAnimInstance;
class UNiagaraSystem;
class UNiagaraComponent;
class USoundBase;
class USkeletalMesh;
class ULightningArcComponent;

/**
 *  Base class for a simple first person shooter weapon
 *  Provides both first person and third person perspective meshes
 *  Handles ammo and firing logic
 *  Interacts with the weapon owner through the ShooterWeaponHolder interface
 */
UCLASS(abstract)
class UE_ARTEFFECT_BURN_API AShooterWeapon : public AActor
{
	GENERATED_BODY()
	
	/** First person perspective mesh */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	USkeletalMeshComponent* FirstPersonMesh;

	/** Third person perspective mesh */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	USkeletalMeshComponent* ThirdPersonMesh;

	/** The laser beam mesh, stretched from the muzzle to whatever it hits */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	UStaticMeshComponent* LaserBeam;

	/** Second quad of the beam, rotated 90 degrees so the beam never disappears edge-on */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	UStaticMeshComponent* LaserBeamCross;

	/** Several sheets fanned around the beam, each with its own roll and its own small side offset,
	 *  so the lightning wraps the beam like a ring of current instead of sitting on one flat card */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	TArray<TObjectPtr<UStaticMeshComponent>> LaserBeamArcs;

	/** The bolt itself: a thin procedural tube whose vertices the material pushes sideways, which is
	 *  what turns a straight line into the angular zigzag a lightning bolt is made of */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	UProceduralMeshComponent* LaserBoltMesh;

	/** The position the bolt had before it re-rolled its angle. Real lightning jumps: it holds one
	 *  shape for a moment, snaps to another, and the old one is still half visible behind it for a
	 *  single step before it goes. This component is that half-visible old position. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	UProceduralMeshComponent* LaserBoltTrail;

	/** The reference lightning from the flash_some project: a beam that starts where it is placed and
	 *  clings to whatever point it is told to end on. Three of them run at once: one to the beam's
	 *  impact, one down to the floor, and one drawn out of the shooter's own body. */
	UPROPERTY()
	TArray<TObjectPtr<UNiagaraComponent>> FlashArcs;

	/** The electric discharge, baked in Houdini: 160 frames of arcs wrapping this rifle.
	 *  It has no mesh of its own until it plays, so it is neither visible nor ticking
	 *  for as long as the trigger is up. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<ULightningArcComponent> MuzzleLightning;

	/** Dynamic light sitting on whatever the beam burns, so the surface and its surroundings light up */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	UPointLightComponent* BeamLightEnd;

	/** The beam as a volume light: a post process pass that turns every pixel back into a world
	 *  position, measures how far that point is from the beam's axis, and adds the beam's colour by
	 *  that distance. It is not a light, so nothing here counts against the light limits, and the
	 *  shaft tints whatever it passes - floor, wall, crate - along its whole length. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	UPostProcessComponent* BeamVolumePostProcess;

	/** The material that draws that volume, and the instance that feeds it the beam for this frame */
	UPROPERTY(EditAnywhere, Category="Laser|Volume")
	TObjectPtr<UMaterialInterface> BeamVolumeMaterial;

	UPROPERTY()
	UMaterialInstanceDynamic* BeamVolumeMID;

protected:

	/** Cast pointer to the weapon owner */
	IShooterWeaponHolder* WeaponOwner;

	/** Type of projectiles this weapon will shoot */
	UPROPERTY(EditAnywhere, Category="Ammo")
	TSubclassOf<AShooterProjectile> ProjectileClass;

	/** Number of bullets in a magazine */
	UPROPERTY(EditAnywhere, Category="Ammo", meta = (ClampMin = 0, ClampMax = 100))
	int32 MagazineSize = 10;

	/** Number of bullets in the current magazine */
	int32 CurrentBullets = 0;
	
	/** Animation montage to play when firing this weapon */
	UPROPERTY(EditAnywhere, Category="Animation")
	UAnimMontage* FiringMontage;

	/** AnimInstance class to set for the first person character mesh when this weapon is active */
	UPROPERTY(EditAnywhere, Category="Animation")
	TSubclassOf<UAnimInstance> FirstPersonAnimInstanceClass;

	/** AnimInstance class to set for the third person character mesh when this weapon is active */
	UPROPERTY(EditAnywhere, Category="Animation")
	TSubclassOf<UAnimInstance> ThirdPersonAnimInstanceClass;

	/** Cone half-angle for variance while aiming */
	UPROPERTY(EditAnywhere, Category="Aim", meta = (ClampMin = 0, ClampMax = 90, Units = "Degrees"))
	float AimVariance = 0.0f;

	/** Amount of firing recoil to apply to the owner */
	UPROPERTY(EditAnywhere, Category="Aim", meta = (ClampMin = 0, ClampMax = 100))
	float FiringRecoil = 0.0f;

	/** Name of the first person muzzle socket where projectiles will spawn */
	UPROPERTY(EditAnywhere, Category="Aim")
	FName MuzzleSocketName;

	/** Distance ahead of the muzzle that bullets will spawn at */
	UPROPERTY(EditAnywhere, Category="Aim", meta = (ClampMin = -100, ClampMax = 1000, Units = "cm"))
	float MuzzleOffset = 10.0f;

	/** If true, this weapon will automatically fire at the refire rate */
	UPROPERTY(EditAnywhere, Category="Refire")
	bool bFullAuto = false;

	/** Time between shots for this weapon. Affects both full auto and semi auto modes */
	UPROPERTY(EditAnywhere, Category="Refire", meta = (ClampMin = 0, ClampMax = 5, Units = "s"))
	float RefireRate = 0.5f;

	/** Game time of last shot fired, used to enforce refire rate on semi auto */
	float TimeOfLastShot = 0.0f;

	/** If true, the weapon is currently firing */
	bool bIsFiring = false;

	/** Timer to handle full auto refiring */
	FTimerHandle RefireTimer;

	/** Cast pawn pointer to the owner for AI perception system interactions */
	TObjectPtr<APawn> PawnOwner;

	/** Loudness of the shot for AI perception system interactions */
	UPROPERTY(EditAnywhere, Category="Perception", meta = (ClampMin = 0, ClampMax = 100))
	float ShotLoudness = 1.0f;

	/** Max range of shot AI perception noise */
	UPROPERTY(EditAnywhere, Category="Perception", meta = (ClampMin = 0, ClampMax = 100000, Units = "cm"))
	float ShotNoiseRange = 300.0f;

	/** Tag to apply to noise generated by shooting this weapon */
	UPROPERTY(EditAnywhere, Category="Perception")
	FName NoiseOwnerTag = FName("Shot");

	/** Master switch for the muzzle spark burst. Turned off while judging the arcs alone, because
	 *  the sparks spawn across the muzzle and hide what the arcs are doing there. */
	UPROPERTY(EditAnywhere, Category="Effects")
	bool bSpawnMuzzleFX = true;

	/** Niagara system for the muzzle spark burst. Authored with emitter-local +Z along the barrel. */
	UPROPERTY(EditAnywhere, Category="Effects")
	TObjectPtr<UNiagaraSystem> MuzzleFXSystem;

	/** Multiplier applied to the muzzle effect scale */
	UPROPERTY(EditAnywhere, Category="Effects", meta = (ClampMin = 0.01, ClampMax = 10))
	float MuzzleFXScale = 1.0f;

	/** How far down the barrel the muzzle effect is spawned, so it clears the weapon mesh */
	UPROPERTY(EditAnywhere, Category="Effects", meta = (ClampMin = 0, ClampMax = 200, Units = "cm"))
	float MuzzleFXOffset = 25.0f;

	/** Random roll range (degrees) applied per shot, so each burst sprays a different set of directions */
	UPROPERTY(EditAnywhere, Category="Effects", meta = (ClampMin = 0, ClampMax = 180))
	float MuzzleFXAngleJitter = 180.0f;

	/** Per-shot random scale range for the spark burst (fraction of MuzzleFXScale) */
	UPROPERTY(EditAnywhere, Category="Effects", meta = (ClampMin = 0, ClampMax = 1))
	float MuzzleFXScaleJitter = 0.25f;

	/** Chance (0-1) of throwing a second, differently-aimed burst on the same shot */
	UPROPERTY(EditAnywhere, Category="Effects", meta = (ClampMin = 0, ClampMax = 1))
	float MuzzleFXExtraBurstChance = 0.5f;

	/** The second burst is the one that throws sparks up over the sight picture, so while aiming its
	 *  chance is multiplied by this. 0.3 leaves about a third as many of them. */
	UPROPERTY(EditAnywhere, Category="Effects", meta = (ClampMin = 0, ClampMax = 1))
	float MuzzleFXAimExtraBurstChanceScale = 0.3f;

	/** And when it does fire while aiming, the second burst is this much smaller */
	UPROPERTY(EditAnywhere, Category="Effects", meta = (ClampMin = 0.1, ClampMax = 1))
	float MuzzleFXAimExtraBurstScale = 0.7f;

	/** The burst sits closer to the eye than it used to, so it is scaled by this much to look the same */
	UPROPERTY(EditAnywhere, Category="Effects", meta = (ClampMin = 0.1, ClampMax = 2))
	float MuzzleFXNearScale = 0.92f;

	/** Scale multiplier for the burst while aiming down the sights */
	UPROPERTY(EditAnywhere, Category="Effects", meta = (ClampMin = 0.1, ClampMax = 1))
	float MuzzleFXAimScale = 0.75f;

	/** While aiming, the burst is thrown this many degrees below the barrel so it clears the sight */
	UPROPERTY(EditAnywhere, Category="Effects", meta = (ClampMin = 0, ClampMax = 60, Units = "Degrees"))
	float MuzzleFXAimPitch = 18.0f;

	/** While aiming, the burst starts this far below the barrel, in cm */
	UPROPERTY(EditAnywhere, Category="Effects", meta = (ClampMin = 0, ClampMax = 30, Units = "cm"))
	float MuzzleFXAimDrop = 3.0f;

public:	

	/** Constructor */
	AShooterWeapon();

protected:
	
	/** Gameplay initialization */
	virtual void BeginPlay() override;

	/** Runs before BeginPlay, which is where a weapon the arcs do not fit drops the
	 *  component, so it never loads the sequence it will never play */
	virtual void PostInitializeComponents() override;

	/** Gameplay Cleanup */
	virtual void EndPlay(EEndPlayReason::Type EndPlayReason) override;

	/** Keeps the laser beam glued to the muzzle and stretched to the hit point while firing */
	virtual void Tick(float DeltaSeconds) override;

protected:

	/** Called when the weapon's owner is destroyed */
	UFUNCTION()
	void OnOwnerDestroyed(AActor* DestroyedActor);

public:

	/** Activates this weapon and gets it ready to fire */
	void ActivateWeapon(const FName& OwnerTag);

	/** Deactivates this weapon */
	void DeactivateWeapon();

	/** Start firing this weapon */
	UFUNCTION(BlueprintCallable, Category="Weapon")
	void StartFiring();

	/** Stop firing this weapon */
	UFUNCTION(BlueprintCallable, Category="Weapon")
	void StopFiring();

protected:

	/** Fire the weapon */
	virtual void Fire();

	/** Called when the refire rate time has passed while shooting semi auto weapons */
	void FireCooldownExpired();

	/** Fire a projectile towards the target location */
	virtual void FireProjectile(const FVector& TargetLocation);

	/** Spawn the muzzle spark burst, oriented down the barrel towards the target */
	void SpawnMuzzleFX(const FVector& TargetLocation);

	/** Laser emitter behaviour: trace from the muzzle and stretch the beam to the hit point */
	void UpdateLaserBeam();

	/** Straight-line trace down the BARREL axis (not the crosshair aim point).
	 *  Fills the muzzle position, the barrel direction, the distance to the first hit
	 *  and the hit itself. Returns false when nothing was hit (beam runs to max range). */
	bool TraceLaser(FVector& OutMuzzleLoc, FVector& OutDir, float& OutLength, FHitResult& OutHit) const;

	/** Material for the laser beam (additive, noise+energy driven) */
	UPROPERTY(EditAnywhere, Category="Laser")
	TObjectPtr<UMaterialInterface> LaserBeamMaterial;

	/** Material for the arc sheet: a single quad of scrolling lightning drawn over the beam */
	UPROPERTY(EditAnywhere, Category="Laser")
	TObjectPtr<UMaterialInterface> LaserBeamArcMaterial;

	UPROPERTY()
	TArray<TObjectPtr<UMaterialInstanceDynamic>> LaserBeamArcMIDs;

	/** How many sheets are fanned around the beam. Two is enough: more of them read as several
	 *  separate bolts at once instead of one stroke wrapping the beam. */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0, ClampMax = 8))
	int32 ArcPlaneCount = 0;

	/** How much wider each sheet is than the beam itself */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 1, ClampMax = 8))
	float ArcWidthScale = 4.5f;

	/** Each sheet rolls around the beam by this many degrees either way, so the ring never settles */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0, ClampMax = 90, Units = "Degrees"))
	float ArcRollJitter = 12.0f;

	/** How fast that roll wanders, in radians per second */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0, ClampMax = 30))
	float ArcRollSpeed = 3.5f;

	/** And each sheet slides sideways by up to this much, which is what makes the ends of the bolts
	 *  sit a few centimetres off the beam and wander */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0, ClampMax = 30, Units = "cm"))
	float ArcOffsetJitter = 2.0f;

	/** Colour of the lightning sheet. Deliberately a different blue from the beam, so the two read
	 *  as separate things instead of one thick stroke */
	UPROPERTY(EditAnywhere, Category="Laser")
	FLinearColor ArcColor = FLinearColor(0.08f, 0.30f, 3.2f, 1.0f);

	/** Brightness of the arc sheet */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0, ClampMax = 100))
	float ArcIntensity = 14.0f;

	/** Material of the bolt mesh: it pushes the tube's vertices sideways out of a sine wave */
	UPROPERTY(EditAnywhere, Category="Laser")
	TObjectPtr<UMaterialInterface> LaserBoltMaterial;

	UPROPERTY()
	UMaterialInstanceDynamic* LaserBoltMID;

	UPROPERTY()
	UMaterialInstanceDynamic* LaserBoltTrailMID;

	/** How far the bolt swings off the beam's axis, in centimetres */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0.5, ClampMax = 40, Units = "cm"))
	float BoltAmplitude = 3.3f;

	/** The bolt re-rolls the angle it swings at every this many seconds */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0.02, ClampMax = 1.0, Units = "s"))
	float BoltStepInterval = 0.06f;

	/** Those angles are picked from this range, measured around the beam away from the camera */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0, ClampMax = 180, Units = "Degrees"))
	float BoltAngleMin = 0.0f;

	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0, ClampMax = 180, Units = "Degrees"))
	float BoltAngleMax = 90.0f;

	/** How many bolts are on the beam at once. Each one holds its own angle and re-rolls it on its
	 *  own clock, so it disappears from the old position the moment it moves: nothing is kept. */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 1, ClampMax = 2))
	int32 BoltCount = 2;

	/** Time since each bolt last re-rolled its angle, and the angles they are at right now */
	float BoltStepTimers[2] = { 0.0f, 0.0f };
	float BoltAngles[2] = { 30.0f, 60.0f };

	/** The plane the bolt swings in, rolled this far around the beam and away from the beam's own
	 *  cards. At 0 the wave hides inside the beam's plane; at 60 it sits beside the beam on screen */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0, ClampMax = 180, Units = "Degrees"))
	float BoltPlaneAngle = 60.0f;

	/** And that plane wanders this many degrees either way, so the bolt never settles on one line */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0, ClampMax = 90, Units = "Degrees"))
	float BoltPlaneWander = 14.0f;

	/** How many full waves run along the beam */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0.5, ClampMax = 40))
	float BoltWaves = 2.25f;

	/** How fast the waves crawl towards the impact point */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0, ClampMax = 20))
	float BoltWaveSpeed = 2.0f;

	/** Brightness of the bolt */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0, ClampMax = 40))
	float BoltIntensity = 6.0f;

	/** The bolt is faded in and out over this fraction of the beam, so both ends land on the beam */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0.5, ClampMax = 30))
	float BoltTaperScale = 8.0f;

	/** Builds the bolt geometry: three strands of a thin hexagonal tube running along the beam */
	void BuildBoltMesh();

	/** Drives the three flash_some arcs: places each one, feeds it the point it must cling to, and
	 *  turns them on only while the beam is on. */
	void UpdateFlashArcs(const FVector& MuzzleLoc, const FVector& Dir, float BeamLength, bool bHit, const FHitResult& Hit);

	/** Builds a fresh set of arcs for one trigger pull: a random count between the two limits, each
	 *  one given its own job (the shooter's body, the floor, or a point around the impact). */
	void SpawnFlashArcs();

	/** Drops the whole set, so the next pull builds a new one with a new count */
	void StopFlashArcs();

	/** How many arcs a pull starts with, chosen at random between these two */
	UPROPERTY(EditAnywhere, Category="Laser|Flash", meta = (ClampMin = 1, ClampMax = 8))
	int32 FlashArcMin = 1;

	UPROPERTY(EditAnywhere, Category="Laser|Flash", meta = (ClampMin = 1, ClampMax = 8))
	int32 FlashArcMax = 1;

	/** Radius of the circle the second arc reaches into, around the player's feet */
	UPROPERTY(EditAnywhere, Category="Laser|Flash", meta = (ClampMin = 0, ClampMax = 600, Units = "cm"))
	float FlashPlayerCircleRadius = 150.0f;

	/** Radius of the circle the third arc reaches into, around where the beam lands */
	UPROPERTY(EditAnywhere, Category="Laser|Flash", meta = (ClampMin = 0, ClampMax = 1200, Units = "cm"))
	float FlashImpactCircleRadius = 10.0f;

	/** Both circles pick a new point on themselves every this many seconds */
	UPROPERTY(EditAnywhere, Category="Laser|Flash", meta = (ClampMin = 0.2, ClampMax = 20, Units = "s"))
	float FlashCircleUpdateInterval = 2.0f;

	/** Countdown and the two points currently picked on the circles */
	float FlashCircleTimer = 0.0f;
	FVector FlashPlayerCirclePoint = FVector::ZeroVector;
	FVector FlashImpactCirclePoint = FVector::ZeroVector;
	bool bFlashCirclesPicked = false;

	/** The systems copied over from the flash_some project */
	UPROPERTY(EditAnywhere, Category="Laser|Flash")
	TObjectPtr<UNiagaraSystem> FlashImpactSystem;

	UPROPERTY(EditAnywhere, Category="Laser|Flash")
	TObjectPtr<UNiagaraSystem> FlashGroundSystem;

	UPROPERTY(EditAnywhere, Category="Laser|Flash")
	TObjectPtr<UNiagaraSystem> FlashBodySystem;

	/** How far in front of the muzzle the body arc is pulled, in centimetres */
	UPROPERTY(EditAnywhere, Category="Laser|Flash", meta = (ClampMin = 0, ClampMax = 400, Units = "cm"))
	float FlashBodyReach = 120.0f;

	/** The three arcs are only on while this says so, so they can be switched off without touching
	 *  the beam itself */
	UPROPERTY(EditAnywhere, Category="Laser|Flash")
	bool bUseFlashArcs = false;

	/** Niagara system spawned where the laser hits */
	UPROPERTY(EditAnywhere, Category="Laser")
	TObjectPtr<UNiagaraSystem> LaserImpactFXSystem;

	/** Final damage applied to whatever the laser hits, per shot */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0, ClampMax = 1000))
	float LaserDamage = 20.0f;

	/** Radius of the laser beam, in cm */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 0.1, ClampMax = 100, Units = "cm"))
	float LaserRadius = 2.0f;

	/** Maximum laser range, in cm */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = 100, ClampMax = 100000, Units = "cm"))
	float LaserRange = 8000.0f;

	/** The beam mesh starts this far along the barrel so it does not fill the screen
	 *  with its own near edge. Purely a rendering offset: the origin is still the muzzle. */
	UPROPERTY(EditAnywhere, Category="Laser", meta = (ClampMin = -100, ClampMax = 1000, Units = "cm"))
	float LaserStartOffset = -20.0f;

	/** Colour the beam throws on the world. Keep it close to the beam material's BeamColor */
	UPROPERTY(EditAnywhere, Category="Laser|Light")
	FLinearColor LaserLightColor = FLinearColor(0.42f, 0.72f, 1.0f, 1.0f);

	/** Brightness at the landing point, in the level's unitless light units (the lamp props in the
	 *  level sit around 300 for reference) */
	UPROPERTY(EditAnywhere, Category="Laser|Light", meta = (ClampMin = 0, ClampMax = 100000))
	float BeamLightEndIntensity = 150.0f;

	/** Distance at which the falloff has died out completely, in cm. The light is over well inside
	 *  this range and lands on zero smoothly, so there is no visible edge at it. */
	UPROPERTY(EditAnywhere, Category="Laser|Light", meta = (ClampMin = 10, ClampMax = 5000, Units = "cm"))
	float BeamLightEndRadius = 220.0f;

	/** Shape of the falloff inside that radius: brightness = pow(1 - (distance/radius)^2, exponent).
	 *  1 is the plain square falloff; higher values darken the outer half faster, which reads as a
	 *  tighter hot spot with a long faint tail. */
	UPROPERTY(EditAnywhere, Category="Laser|Light", meta = (ClampMin = 0.1, ClampMax = 8))
	float BeamLightEndFalloffExponent = 2.0f;

	/** How much the landing light flickers with the discharge, as a fraction of its brightness */
	UPROPERTY(EditAnywhere, Category="Laser|Light", meta = (ClampMin = 0, ClampMax = 1))
	float BeamLightFlicker = 0.22f;

	/** Glow the light adds to any fog between it and the world */
	UPROPERTY(EditAnywhere, Category="Laser|Light", meta = (ClampMin = 0, ClampMax = 10))
	float BeamLightVolumetric = 1.5f;

	/** Places the landing light for this frame, or switches it off */
	void UpdateBeamLights(bool bHit, const FHitResult& Hit);

	/** How far off the beam's axis a surface still picks up the colour, in cm. This is the radius of
	 *  the volume light, so it is what makes a wall standing a metre from the beam glow. */
	UPROPERTY(EditAnywhere, Category="Laser|Volume", meta = (ClampMin = 10, ClampMax = 2000, Units = "cm"))
	float BeamVolumeRadius = 240.0f;

	/** Strength of that tint. It is added on top of the surface, so it adds up with the beam. */
	UPROPERTY(EditAnywhere, Category="Laser|Volume", meta = (ClampMin = 0, ClampMax = 20))
	float BeamVolumeIntensity = 1.5f;

	/** Falloff shape inside the volume: weight = pow(1 - (distance / radius)^2, exponent). Higher
	 *  values hug the axis and leave a thin halo, lower values fill more of the volume. */
	UPROPERTY(EditAnywhere, Category="Laser|Volume", meta = (ClampMin = 0.1, ClampMax = 8))
	float BeamVolumeExponent = 2.0f;

	/** Radius around the beam's axis that the air shimmers in, in cm. Inside it the scene colour is
	 *  pushed outward from the shaft, so the air looks heated instead of the beam looking wider. */
	UPROPERTY(EditAnywhere, Category="Laser|Heat", meta = (ClampMin = 0, ClampMax = 2000, Units = "cm"))
	float BeamHeatRadius = 260.0f;

	/** Peak refraction in pixels: how far a pixel right on the beam is pushed out of place. 0 leaves
	 *  the volume light exactly as it was, with no refraction at all. */
	UPROPERTY(EditAnywhere, Category="Laser|Heat", meta = (ClampMin = 0, ClampMax = 80))
	float BeamHeatStrength = 0.0f;

	/** How fast the heat pattern boils along the beam, in noise cells per second. */
	UPROPERTY(EditAnywhere, Category="Laser|Heat", meta = (ClampMin = 0, ClampMax = 30))
	float BeamHeatSpeed = 2.5f;

	/** Shape of the shell: 1 fills the radius evenly, higher hugs the beam and leaves a thin rim. */
	UPROPERTY(EditAnywhere, Category="Laser|Heat", meta = (ClampMin = 0.1, ClampMax = 8))
	float BeamHeatFalloff = 1.0f;

	/** Size of one cell of the heat noise, in cm. Smaller values boil more finely. */
	UPROPERTY(EditAnywhere, Category="Laser|Heat", meta = (ClampMin = 5, ClampMax = 400, Units = "cm"))
	float BeamHeatNoiseScale = 45.0f;

	/** Stretches the beam's volume light over the beam for this frame, or switches it off */
	void UpdateBeamVolume(const FVector& BeamStart, const FVector& Dir, float BeamLength);

	/** The blue mark the beam paints onto whatever it lands on. Each mesh it hits gets its own mask
	 *  texture in that mesh's own UV space, and the mark is written into it for as long as the beam
	 *  stays on that spot - so the blue survives the trigger being released. */
	UPROPERTY(EditAnywhere, Category="Laser|Paint")
	TObjectPtr<UMaterialInterface> PaintStampMaterial;

	/** Pixels per side of one mesh's paint mask. 512 is a few millimetres per texel on a wall */
	UPROPERTY(EditAnywhere, Category="Laser|Paint", meta = (ClampMin = 64, ClampMax = 2048))
	int32 PaintMaskSize = 512;

	/** How far the beam has to sweep before the next stamp, in cm. Smaller draws a continuous line */
	UPROPERTY(EditAnywhere, Category="Laser|Paint", meta = (ClampMin = 1, ClampMax = 200, Units = "cm"))
	float PaintSpacing = 6.0f;

	/** Size of one stamp in the world, in cm */
	UPROPERTY(EditAnywhere, Category="Laser|Paint", meta = (ClampMin = 1, ClampMax = 200, Units = "cm"))
	float PaintMarkSize = 14.0f;

	/** One mask per mesh that has been hit, kept for the whole session */
	UPROPERTY()
	TMap<TObjectPtr<UPrimitiveComponent>, TObjectPtr<UTextureRenderTarget2D>> PaintMasks;

	/** The material instance of that mesh, which is what reads its mask */
	UPROPERTY()
	TMap<TObjectPtr<UPrimitiveComponent>, TObjectPtr<UMaterialInstanceDynamic>> PaintMIDs;

	/** The little brush that draws one stamp into a mask */
	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> PaintStampMID;

	FVector LastPaintPoint = FVector::ZeroVector;

	void UpdateHitMarks(bool bHit, const FHitResult& Hit);
	void PaintOntoSurface(UPrimitiveComponent* Target, const FHitResult& Hit);
	void ClearHitMarks();

	/** Peak kick per laser shot. The sign is random every shot, so it kicks up and down. */
	UPROPERTY(EditAnywhere, Category="Laser|Recoil", meta = (ClampMin = 0, ClampMax = 5))
	float LaserRecoilImpulse = 0.26f;

	/** How fast the reticle shake decays. Higher = faster oscillation. */
	UPROPERTY(EditAnywhere, Category="Laser|Recoil", meta = (ClampMin = 1, ClampMax = 60))
	float LaserShakeDecay = 24.0f;

	/** Played at the muzzle every time the laser fires */
	UPROPERTY(EditAnywhere, Category="Laser")
	TObjectPtr<USoundBase> LaserFireSound;

	/** Current shake magnitude 0..1, decayed every frame */
	float LaserShake = 0.0f;

	/** +1 when the last kick went up/right, -1 when it went down/left */
	float LaserShakeSign = 1.0f;

	/** Left/right kick per laser shot */
	UPROPERTY(EditAnywhere, Category="Laser|Recoil", meta = (ClampMin = 0, ClampMax = 5))
	float LaserRecoilYaw = 0.20f;

	/** Recoil, shake and reticle travel multiplier when hip firing */
	UPROPERTY(EditAnywhere, Category="Laser|Recoil", meta = (ClampMin = 0, ClampMax = 3))
	float HipRecoilScale = 1.2f;

	/** Recoil, shake and reticle travel multiplier while aiming down sights */
	UPROPERTY(EditAnywhere, Category="Laser|Recoil", meta = (ClampMin = 0, ClampMax = 3))
	float AimRecoilScale = 0.48f;

	/** Reticle spread multiplier while hip firing */
	UPROPERTY(EditAnywhere, Category="Laser|Aim", meta = (ClampMin = 0, ClampMax = 3))
	float HipSpreadScale = 1.2f;

	/** Reticle spread multiplier while aiming down sights */
	UPROPERTY(EditAnywhere, Category="Laser|Aim", meta = (ClampMin = 0, ClampMax = 2))
	float AimSpreadScale = 0.4f;

	/** How much of the way to the impact point the reticle drifts while hip firing */
	UPROPERTY(EditAnywhere, Category="Laser|Aim", meta = (ClampMin = 0, ClampMax = 1))
	float HipReticleDrift = 0.6f;

	/** How much of the way to the impact point the four ticks drift while aiming down the sights */
	UPROPERTY(EditAnywhere, Category="Laser|Aim", meta = (ClampMin = 0, ClampMax = 1))
	float AimReticleDrift = 0.75f;

	/** Field of view while aiming / while hip firing */
	UPROPERTY(EditAnywhere, Category="Laser|Aim", meta = (ClampMin = 20, ClampMax = 120))
	float AimFOV = 70.0f;

	UPROPERTY(EditAnywhere, Category="Laser|Aim", meta = (ClampMin = 20, ClampMax = 120))
	float HipFOV = 90.0f;

	/** True while the right mouse button is held */
	bool bIsAiming = false;

	/** How far behind the back of the gun the eye sits while aiming, in cm */
	UPROPERTY(EditAnywhere, Category="Laser|Aim", meta = (ClampMin = 0, ClampMax = 100, Units = "cm"))
	float AimEyeRelief = 12.0f;

	/** Height of the sights above the bore. The eye rides this high, so the sight lands on the crosshair */
	UPROPERTY(EditAnywhere, Category="Laser|Aim", meta = (ClampMin = -20, ClampMax = 40, Units = "cm"))
	float AimSightHeight = 6.4f;

	/** How fast the view blends between hip fire and the sights */
	UPROPERTY(EditAnywhere, Category="Laser|Aim", meta = (ClampMin = 1, ClampMax = 40))
	float AimBlendSpeed = 12.0f;

	/** 0 = gun at the hip, 1 = the eye is lined up behind the gun's sights */
	float AimAlpha = 0.0f;

	/** Where the eye sits inside the head socket, captured at spawn and put back when not aiming */
	FVector HipCameraOffsetInSocket = FVector::ZeroVector;

	/** True once the hip camera offset has been captured */
	bool bHipCameraCaptured = false;

	/** Puts the eye behind the gun's sights while aiming, so the gun sits on the middle of the screen */
	void UpdateAimPose(float DeltaSeconds);

	/** Drops the aiming pose and puts the camera back where it was, e.g. when the weapon is put away */
	void ResetAimPose();

	/** If true this weapon fires a laser beam instead of a projectile */
	UPROPERTY(EditAnywhere, Category="Laser")
	bool bUseLaser = true;

	/** If true, holding the trigger also plays the baked electrical discharge */
	UPROPERTY(EditAnywhere, Category="Lightning")
	bool bUseMuzzleLightning = true;

	/** The mesh the discharge was authored against. The arcs wrap this exact gun and
	 *  are measured from its own origin, so a weapon built on any other mesh would
	 *  show them floating in the wrong place: only this mesh gets them. */
	UPROPERTY(EditAnywhere, Category="Lightning")
	TObjectPtr<USkeletalMesh> LightningOwnerMesh;

	/** Correction applied after the arcs are put back into the gun's own space. Identity
	 *  is what the bake already produces; this exists so a nudge does not need a rebuild. */
	UPROPERTY(EditAnywhere, Category="Lightning")
	FTransform LightningAdjust;

	/** Starts the discharge, from a random frame of the sequence */
	void StartMuzzleLightning();

	/** Stops the discharge and hides the arcs */
	void StopMuzzleLightning();

	/** Dynamic instance driving the beam material */
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> LaserBeamMID;

	/** Calculates the spawn transform for projectiles shot by this weapon */
	FTransform CalculateProjectileSpawnTransform(const FVector& TargetLocation) const;

public:

	/** Returns the first person mesh */
	UFUNCTION(BlueprintPure, Category="Weapon")
	USkeletalMeshComponent* GetFirstPersonMesh() const { return FirstPersonMesh; };

	/** Returns the third person mesh */
	UFUNCTION(BlueprintPure, Category="Weapon")
	USkeletalMeshComponent* GetThirdPersonMesh() const { return ThirdPersonMesh; };

	/** Returns the first person anim instance class */
	const TSubclassOf<UAnimInstance>& GetFirstPersonAnimInstanceClass() const;

	/** Returns the third person anim instance class */
	const TSubclassOf<UAnimInstance>& GetThirdPersonAnimInstanceClass() const;

	/** Returns the magazine size */
	int32 GetMagazineSize() const { return MagazineSize; };

	/** Returns the current bullet count */
	int32 GetBulletCount() const { return CurrentBullets; }

	/** True while the player is holding the aim button */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool IsAiming() const { return bIsAiming; }
};













