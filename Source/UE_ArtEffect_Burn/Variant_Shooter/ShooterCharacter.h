// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "UE_ArtEffect_BurnCharacter.h"
#include "ShooterWeaponHolder.h"
#include "Components/SceneComponent.h"
#include "ShooterCharacter.generated.h"

class AShooterWeapon;
class UInputAction;
class UInputComponent;
class UPawnNoiseEmitterComponent;
class UCameraModifier;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FBulletCountUpdatedDelegate, int32, MagazineSize, int32, Bullets);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FDamagedDelegate, float, LifePercent);

/**
 *  A player controllable first person shooter character
 *  Manages a weapon inventory through the IShooterWeaponHolder interface
 *  Manages health and death
 */
UCLASS(abstract)
class UE_ARTEFFECT_BURN_API AShooterCharacter : public AUE_ArtEffect_BurnCharacter, public IShooterWeaponHolder
{
	GENERATED_BODY()
	
	/** AI Noise emitter component */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	UPawnNoiseEmitterComponent* PawnNoiseEmitter;

protected:

	/** Fire weapon input action */
	UPROPERTY(EditAnywhere, Category ="Input")
	UInputAction* FireAction;

	/** Switch weapon input action */
	UPROPERTY(EditAnywhere, Category ="Input")
	UInputAction* SwitchWeaponAction;

	/** Name of the first person mesh weapon socket */
	UPROPERTY(EditAnywhere, Category ="Weapons")
	FName FirstPersonWeaponSocket = FName("HandGrip_R");

	/** Name of the third person mesh weapon socket */
	UPROPERTY(EditAnywhere, Category ="Weapons")
	FName ThirdPersonWeaponSocket = FName("HandGrip_R");

	/** Max distance to use for aim traces */
	UPROPERTY(EditAnywhere, Category ="Aim", meta = (ClampMin = 0, ClampMax = 100000, Units = "cm"))
	float MaxAimDistance = 10000.0f;

	/** Max HP this character can have */
	UPROPERTY(EditAnywhere, Category="Health")
	float MaxHP = 500.0f;

	/** Current HP remaining to this character */
	float CurrentHP = 0.0f;

	/** Team ID for this character*/
	UPROPERTY(EditAnywhere, Category="Team")
	uint8 TeamByte = 0;

	/** Actor tag to grant this character when it dies */
	UPROPERTY(EditAnywhere, Category="Team")
	FName DeathTag = FName("Dead");

	/** Tag to pass to weapons and projectiles to identify their AI perception noise as player-generated */
	UPROPERTY(EditAnywhere, Category="Tags")
	FName PlayerTag = FName("Player");

	/** List of weapons picked up by the character */
	TArray<AShooterWeapon*> OwnedWeapons;

	/** Weapons this character starts with. Empty by default: the template expects
	 *  weapons to be picked up in the level. */
	UPROPERTY(EditAnywhere, Category ="Weapons")
	TArray<TSubclassOf<AShooterWeapon>> StartingWeapons;

	/** Weapon currently equipped and ready to shoot with */
	TObjectPtr<AShooterWeapon> CurrentWeapon;

	UPROPERTY(EditAnywhere, Category ="Destruction", meta = (ClampMin = 0, ClampMax = 10, Units = "s"))
	float RespawnTime = 5.0f;

	FTimerHandle RespawnTimer;

public:

	/** Bullet count updated delegate */
	FBulletCountUpdatedDelegate OnBulletCountUpdated;

	/** Damaged delegate */
	FDamagedDelegate OnDamaged;

public:

	/** Constructor */
	AShooterCharacter();

protected:

	/** Gameplay initialization */
	virtual void BeginPlay() override;

	/** Gameplay cleanup */
	virtual void EndPlay(EEndPlayReason::Type EndPlayReason) override;

	/** Moves the first person rig sideways with the lean, carrying the gun and the eye */
	void UpdateLean(float DeltaSeconds);

	/** Resting transform of the first person rig, captured once, and the waist it turns around */
	FTransform LeanBaseRelative = FTransform::Identity;
	FVector LeanWaistLocal = FVector::ZeroVector;
	bool bLeanBaseCaptured = false;

	/** The camera modifier that rolls the view with the lean */
	TObjectPtr<UCameraModifier> LeanModifier;

	/** Set up input action bindings */
	virtual void SetupPlayerInputComponent(UInputComponent* InputComponent) override;

public:

	/** Handle incoming damage */
	virtual float TakeDamage(float Damage, struct FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;

public:

	/** Handles aim inputs from either controls or UI interfaces */
	virtual void DoAim(float Yaw, float Pitch) override;

	/** Handles move inputs from either controls or UI interfaces */
	virtual void DoMove(float Right, float Forward)  override;

	/** Walk speed the character had before our multipliers were applied (-1 = not captured yet) */
	float BaseWalkSpeed = -1.0f;

	/** Multipliers: default pace and the sprint pace while shift is held */
	UPROPERTY(EditAnywhere, Category="Movement", meta = (ClampMin = 0.1, ClampMax = 3))
	float WalkSpeedScale = 0.8f;

	UPROPERTY(EditAnywhere, Category="Movement", meta = (ClampMin = 0.1, ClampMax = 5))
	float SprintSpeedScale = 1.5f;

	/** Handles jump start inputs from either controls or UI interfaces */
	virtual void DoJumpStart()  override;

	/** Handles jump end inputs from either controls or UI interfaces */
	virtual void DoJumpEnd()  override;

	/** Watches the forward key for a double tap, and runs the slide */
	virtual void Tick(float DeltaSeconds) override;

	/** Starts a slide along the direction the character is already moving in */
	UFUNCTION(BlueprintCallable, Category="Movement")
	void StartSlide();

	/** Launches the character straight up on the super jump */
	UFUNCTION(BlueprintCallable, Category="Movement")
	void DoSuperJump();

	/** True while the character is sliding along the ground */
	UFUNCTION(BlueprintPure, Category="Movement")
	bool IsSliding() const { return bIsSliding; }

	/** How far the eye is lifted above the template camera position, in cm */
	UPROPERTY(EditAnywhere, Category="Camera", meta = (ClampMin = -50, ClampMax = 80, Units = "cm"))
	float EyeHeightOffset = 6.0f;

	/** How far the first person rig leans to the side at full lean, in cm. Hold Q to peek
	 *  right, R to peek left: the gun and the eye lean together, so aiming stays lined up. */
	UPROPERTY(EditAnywhere, Category="Camera|Lean", meta = (ClampMin = 0, ClampMax = 100, Units = "cm"))
	float LeanOffset = 22.0f;

	/** How far the gun, the arms and the reticle roll at full lean, in degrees */
	UPROPERTY(EditAnywhere, Category="Camera|Lean", meta = (ClampMin = 0, ClampMax = 60, Units = "Degrees"))
	float LeanRoll = 15.0f;

	/** How far the camera itself rolls at full lean, in degrees */
	UPROPERTY(EditAnywhere, Category="Camera|Lean", meta = (ClampMin = 0, ClampMax = 60, Units = "Degrees"))
	float LeanCameraRoll = 20.0f;

	/** How fast the lean comes on and falls back */
	UPROPERTY(EditAnywhere, Category="Camera|Lean", meta = (ClampMin = 0.5, ClampMax = 30))
	float LeanSpeed = 9.0f;

	/** Bone the upper body turns around when leaning: the waist */
	UPROPERTY(EditAnywhere, Category="Camera|Lean")
	FName LeanWaistBone = FName("spine_01");

	/** -1 = leaning left, +1 = leaning right, 0 = centred. Smoothed every frame */
	float LeanAlpha = 0.0f;

	/** Roll the view has to take this frame, in degrees */
	float GetLeanRollDegrees() const { return LeanCameraRoll * LeanAlpha; }

	/** Roll the gun and the arms take this frame, in degrees */
	float GetLeanModelRollDegrees() const { return LeanRoll * LeanAlpha; }

	/** Roll the reticle takes this frame, in degrees. Mirrored against the gun so a right lean
	 *  turns it counter-clockwise on screen */
	float GetLeanReticleRollDegrees() const { return -LeanRoll * LeanAlpha; }

	/** Height of the character while sliding, as a fraction of the standing height */
	UPROPERTY(EditAnywhere, Category="Movement|Slide", meta = (ClampMin = 0.05, ClampMax = 0.9))
	float SlideHeightFraction = 0.1f;

	/** How long the drop into the slide, and the climb out of it, take. The flat part then
	 *  runs for whatever is left of the sprint time for the same distance. */
	UPROPERTY(EditAnywhere, Category="Movement|Slide", meta = (ClampMin = 0.02, ClampMax = 1.0, Units = "s"))
	float SlidePhaseTime = 0.15f;

	/** How long the body itself takes to sink into the low pose, and to climb back out. This is
	 *  the pose blend, which runs slower than the speed phases so the movement keeps its shape. */
	UPROPERTY(EditAnywhere, Category="Movement|Slide", meta = (ClampMin = 0.02, ClampMax = 1.5, Units = "s"))
	float SlidePoseTime = 0.25f;

	/** Speed while dropping into and climbing out of the slide, as a fraction of sprint speed */
	UPROPERTY(EditAnywhere, Category="Movement|Slide", meta = (ClampMin = 0.1, ClampMax = 1.0))
	float SlidePhaseSpeedScale = 0.6f;

	/** Distance a slide covers, in cm */
	UPROPERTY(EditAnywhere, Category="Movement", meta = (ClampMin = 10, ClampMax = 3000, Units = "cm"))
	float SlideDistance = 500.0f;

	/** Distance a slide covers while shift is held, in cm */
	UPROPERTY(EditAnywhere, Category="Movement", meta = (ClampMin = 10, ClampMax = 3000, Units = "cm"))
	float SlideSprintDistance = 500.0f;

	/** Distance a super jump climbs, in cm */
	UPROPERTY(EditAnywhere, Category="Movement|SuperJump", meta = (ClampMin = 50, ClampMax = 2000, Units = "cm"))
	float SuperJumpHeight = 300.0f;

	/** Gravity multiplier while the super jump is still climbing */
	UPROPERTY(EditAnywhere, Category="Movement|SuperJump", meta = (ClampMin = 1, ClampMax = 10))
	float SuperJumpRiseGravity = 3.0f;

	/** Launch speed of the super jump; 0 = worked out from the height and the rise gravity */
	UPROPERTY(EditAnywhere, Category="Movement|SuperJump", meta = (ClampMin = 0, ClampMax = 3000, Units = "cm/s"))
	float SuperJumpLaunchSpeed = 0.0f;

	/** How far the air dash carries the character, and how fast, in cm and cm/s */
	UPROPERTY(EditAnywhere, Category="Movement|SuperJump", meta = (ClampMin = 50, ClampMax = 3000, Units = "cm"))
	float AirDashDistance = 500.0f;

	UPROPERTY(EditAnywhere, Category="Movement|SuperJump", meta = (ClampMin = 100, ClampMax = 5000, Units = "cm/s"))
	float AirDashSpeed = 900.0f;

	/** How far the view drops at the peak of the swing, in cm */
	UPROPERTY(EditAnywhere, Category="Movement|Slide", meta = (ClampMin = 0, ClampMax = 100, Units = "cm"))
	float SlideCameraDipAmount = 6.0f;

	/** How far the reticle drops at the peak of the swing, as a fraction of the screen height */
	UPROPERTY(EditAnywhere, Category="Movement|Slide", meta = (ClampMin = 0, ClampMax = 0.2))
	float SlideReticleDipAmount = 0.028f;

	/** 0..1 strength of the swing, and the scale applied to it: full on the ground, half in the air */
	float DipAlpha = 0.0f;
	float DipScale = 1.0f;

	/** True once the player aimed during a slide or an air dash: the swing is dropped for good */
	bool bDipCancelled = false;

	/** How far the view has to drop this frame, in cm. Aiming snaps it straight to zero */
	float GetCameraDip() const { return bDipCancelled ? 0.0f : SlideCameraDipAmount * DipScale * DipAlpha; }

	/** How far the reticle has to drop this frame, as a fraction of the screen height */
	float GetReticleDip() const { return bDipCancelled ? 0.0f : SlideReticleDipAmount * DipScale * DipAlpha; }

protected:

	/** Moves the character along the locked slide direction */
	void UpdateSlide(float DeltaSeconds);

	/** Ends the slide and stands the character back up */
	void EndSlide();

	/** Tries to stand back up. Returns false if there is no room above the character */
	bool TryStand();

	/** True when the standing capsule would fit where the character is right now */
	bool CanStandUp() const;

	/** Applies the collapsed/standing capsule pose at the given blend (0 = standing, 1 = collapsed) */
	void ApplySlidePose(float Alpha);

	/** The slide runs as a fast drop into the low pose, a long flat part, then a fast climb out */
	enum class ESlidePhase : uint8
	{
		None,
		Down,
		Low,
		Rise
	};

	/** Where the slide is in that shape right now */
	ESlidePhase SlidePhase = ESlidePhase::None;

	/** How long the current phase has been running, in seconds */
	float SlidePhaseElapsed = 0.0f;

	/** How long the whole slide has been running, and how long it should take in total */
	float SlideElapsed = 0.0f;
	float SlideTotalTime = 0.55f;

	/** Progress of the climb back up after the slide has ended, for its eased shape */
	float SlideStandElapsed = 0.0f;
	float SlideStandAlpha = 0.0f;

	/** Phase lengths and speeds, worked out when the slide starts so the total time matches a sprint */
	float SlideDownTime = 0.15f;
	float SlideLowTime = 0.2f;
	float SlideRiseTime = 0.15f;
	float SlideDownSpeed = 540.0f;
	float SlideLowSpeed = 1200.0f;

	/** True while a slide is running */
	bool bIsSliding = false;

	/** True while the capsule should be collapsed, and there is no room to stand up yet */
	bool bWantsToStand = false;

	/** True while the low slide pose is wanted, however the change is blended in */
	bool bSlideLowProfile = false;

	/** 0 = standing capsule, 1 = fully collapsed. Blended with SlideCollapseTime */
	float SlidePoseAlpha = 0.0f;

	/** How far the actor has already been lowered to keep the feet on the floor */
	float SlideAppliedDrop = 0.0f;

	/** Capsule sizes captured while standing, and the collapsed pair */
	float SlideStandHalfHeight = 0.0f;
	float SlideStandRadius = 0.0f;
	float SlideLowHalfHeight = 0.0f;
	float SlideLowRadius = 0.0f;

	/** Direction locked in when the slide started: nothing can steer it afterwards */
	FVector SlideDirection = FVector::ForwardVector;

	/** How much further the slide still has to travel, in cm */
	float SlideRemaining = 0.0f;

	/** True while the super jump is climbing, which is when the heavier gravity applies */
	bool bSuperJumpRising = false;

	/** True once the super jump has actually left the floor */
	bool bSuperJumpAirborne = false;

	/** True from the super jump launch until the character lands again */
	bool bSuperJumpActive = false;

	/** World time the super jump was launched, so a jump that never gets off the ground still ends */
	float SuperJumpStartTime = 0.0f;

	/** The air dash that can be spent once per super jump */
	bool bAirDashing = false;
	bool bAirDashUsed = false;
	FVector AirDashDirection = FVector::ForwardVector;
	float AirDashRemaining = 0.0f;

	/** How long the air dash has been running, and how long it takes in total */
	float AirDashElapsed = 0.0f;
	float AirDashTotalTime = 0.55f;

	/** Runs the air dash, moving the character forward while it keeps falling */
	void UpdateAirDash(float DeltaSeconds);

	/** Starts the air dash towards where the player is looking right now */
	void StartAirDash();

	/** Gravity scale the character normally moves with, restored after every super jump */
	float BaseGravityScale = 1.0f;

	/** Game time of the last tap on the forward key, for the double tap jump */
	float LastForwardTapTime = -100.0f;

	/** True while the forward key was held on the previous frame */
	bool bForwardWasDown = false;

	/** Max time between two taps on the forward key that still counts as a double tap */
	UPROPERTY(EditAnywhere, Category="Movement", meta = (ClampMin = 0.05, ClampMax = 1.0, Units = "s"))
	float DoubleTapTime = 0.3f;

	/** Speed of the slide itself, in cm/s. Matches the sprint pace and is set when it starts */
	UPROPERTY(VisibleAnywhere, Category="Movement", meta = (Units = "cm/s"))
	float SlideSpeed = 900.0f;

	/** Handles start firing input */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoStartFiring();

	/** Handles stop firing input */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoStopFiring();

	/** Handles switch weapon input */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoSwitchWeapon();

public:

	//~Begin IShooterWeaponHolder interface

	/** Attaches a weapon's meshes to the owner */
	virtual void AttachWeaponMeshes(AShooterWeapon* Weapon) override;

	/** Plays the firing montage for the weapon */
	virtual void PlayFiringMontage(UAnimMontage* Montage) override;

	/** Applies weapon recoil to the owner */
	virtual void AddWeaponRecoil(float Recoil) override;

	/** Updates the weapon's HUD with the current ammo count */
	virtual void UpdateWeaponHUD(int32 CurrentAmmo, int32 MagazineSize) override;

	/** Calculates and returns the aim location for the weapon */
	virtual FVector GetWeaponTargetLocation() override;

	/** Gives a weapon of this class to the owner */
	virtual void AddWeaponClass(const TSubclassOf<AShooterWeapon>& WeaponClass) override;

	/** Activates the passed weapon */
	virtual void OnWeaponActivated(AShooterWeapon* Weapon) override;

	/** Deactivates the passed weapon */
	virtual void OnWeaponDeactivated(AShooterWeapon* Weapon) override;

	/** Notifies the owner that the weapon cooldown has expired and it's ready to shoot again */
	virtual void OnSemiWeaponRefire() override;

	//~End IShooterWeaponHolder interface

protected:

	/** Returns true if the character already owns a weapon of the given class */
	AShooterWeapon* FindWeaponOfType(TSubclassOf<AShooterWeapon> WeaponClass) const;

	/** Called when this character's HP is depleted */
	void Die();

	/** Called to allow Blueprint code to react to this character's death */
	UFUNCTION(BlueprintImplementableEvent, Category="Shooter", meta = (DisplayName = "On Death"))
	void BP_OnDeath();

	/** Called from the respawn timer to destroy this character and force the PC to respawn */
	void OnRespawn();

public:

	/** Returns true if the character is dead */
	bool IsDead() const;

	/** Sets the team ID for this character */
	void SetTeam(uint8 Team);
};
