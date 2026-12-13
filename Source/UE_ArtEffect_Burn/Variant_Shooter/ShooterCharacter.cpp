// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterCharacter.h"
#include "InputCoreTypes.h"
#include "ShooterWeapon.h"
#include "EnhancedInputComponent.h"
#include "Components/InputComponent.h"
#include "Components/PawnNoiseEmitterComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "Camera/CameraComponent.h"
#include "TimerManager.h"
#include "ShooterGameMode.h"
#include "LeanCameraModifier.h"
#include "Camera/PlayerCameraManager.h"
#include "Camera/CameraModifier.h"

AShooterCharacter::AShooterCharacter()
{
	// create the noise emitter component
	PawnNoiseEmitter = CreateDefaultSubobject<UPawnNoiseEmitterComponent>(TEXT("Pawn Noise Emitter"));

	// the slide and the double tap jump are driven from Tick
	PrimaryActorTick.bCanEverTick = true;

	// configure movement
	GetCharacterMovement()->RotationRate = FRotator(0.0f, 600.0f, 0.0f);
}

void AShooterCharacter::BeginPlay()
{
	Super::BeginPlay();

	// reset HP to max
	CurrentHP = MaxHP;

	// The character blueprints keep their own copy of these numbers, which would win over the
	// class defaults. They are pinned here so a rebuild is all it takes to change the movement.
	WalkSpeedScale = 0.8f;
	SprintSpeedScale = 1.5f;
	SlideDistance = 500.0f;
	SlideSprintDistance = 500.0f;
	SlidePhaseTime = 0.15f;
	SlidePoseTime = 0.25f;
	SlidePhaseSpeedScale = 0.6f;
	SlideHeightFraction = 0.1f;
	DoubleTapTime = 0.3f;
	SuperJumpHeight = 400.0f;
	SuperJumpRiseGravity = 3.0f;
	AirDashDistance = 500.0f;
	AirDashSpeed = 900.0f;
	SlideCameraDipAmount = 6.0f;
	SlideReticleDipAmount = 0.028f;
	EyeHeightOffset = 6.0f;
	LeanOffset = 22.0f;
	LeanRoll = 15.0f;
	LeanCameraRoll = 20.0f;
	LeanSpeed = 9.0f;

	// the first person rig turns around the waist when leaning, so remember where that is
	if (const USkeletalMeshComponent* BodyMesh = GetMesh())
	{
		LeanWaistLocal = BodyMesh->GetBoneLocation(LeanWaistBone, EBoneSpaces::ComponentSpace);
	}

	// the camera modifier that rolls the view while leaning
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		if (PC->IsLocalController() && PC->PlayerCameraManager)
		{
			LeanModifier = PC->PlayerCameraManager->AddNewCameraModifier(ULeanCameraModifier::StaticClass());
		}
	}

	// the view sits a little higher than the template puts it, which is what keeps the gun
	// low on screen and leaves the sights visible above it
	if (UCameraComponent* Camera = GetFirstPersonCameraComponent())
	{
		if (!FMath::IsNearlyZero(EyeHeightOffset))
		{
			Camera->AddWorldOffset(FVector(0.0f, 0.0f, EyeHeightOffset));
		}
	}

	// remember the standing capsule, the slide scales it down from here
	if (const UCapsuleComponent* Capsule = GetCapsuleComponent())
	{
		SlideStandHalfHeight = Capsule->GetUnscaledCapsuleHalfHeight();
		SlideStandRadius = Capsule->GetUnscaledCapsuleRadius();
	}

	if (const UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		BaseGravityScale = Move->GravityScale;
	}

	// Hand over the starting weapons here rather than from the game mode: AShooterWeapon binds its
	// owner in its own BeginPlay, so the weapon must be spawned once the world has begun play or
	// its owner pointer is still null when ActivateWeapon runs.
	for (const TSubclassOf<AShooterWeapon>& WeaponClass : StartingWeapons)
	{
		if (WeaponClass)
		{
			AddWeaponClass(WeaponClass);
		}
	}
}

void AShooterCharacter::EndPlay(EEndPlayReason::Type EndPlayReason)
{
	Super::EndPlay(EndPlayReason);

	// clear the respawn timer
	GetWorld()->GetTimerManager().ClearTimer(RespawnTimer);

	// take the lean modifier back off the camera so a respawn does not stack them up
	if (LeanModifier)
	{
		if (APlayerController* PC = Cast<APlayerController>(GetController()))
		{
			if (PC->PlayerCameraManager)
			{
				PC->PlayerCameraManager->RemoveCameraModifier(LeanModifier);
			}
		}
		LeanModifier = nullptr;
	}
}

void AShooterCharacter::UpdateLean(float DeltaSeconds)
{
	// hold Q to peek right, R to peek left: holding both cancels out
	float LeanTarget = 0.0f;
	if (const APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		const bool bLeansRight = PC->IsInputKeyDown(EKeys::Q);
		const bool bLeansLeft = PC->IsInputKeyDown(EKeys::R);
		if (bLeansRight != bLeansLeft)
		{
			LeanTarget = bLeansRight ? 1.0f : -1.0f;
		}
	}

	if (IsDead())
	{
		LeanTarget = 0.0f;
	}


	LeanAlpha = FMath::FInterpTo(LeanAlpha, LeanTarget, DeltaSeconds, LeanSpeed);
	if (FMath::Abs(LeanAlpha) < 0.002f)
	{
		LeanAlpha = 0.0f;
	}

	// the whole first person rig turns around the waist, so the gun, the hands and the eye all
	// lean together and the sight stays lined up with the middle of the screen
	USkeletalMeshComponent* Arms = GetFirstPersonMesh();
	if (!Arms)
	{
		return;
	}

	if (!bLeanBaseCaptured)
	{
		LeanBaseRelative = Arms->GetRelativeTransform();
		bLeanBaseCaptured = true;
	}

	// turning about the body's forward axis: a right lean is a clockwise tilt of the model
	const float LeanAngle = FMath::DegreesToRadians(-GetLeanModelRollDegrees());
	const FQuat LeanQuat(FVector::ForwardVector, LeanAngle);

	const FVector Pivot = LeanWaistLocal;
	FVector NewLocation = Pivot + LeanQuat.RotateVector(LeanBaseRelative.GetLocation() - Pivot);

	// and the shoulder width of sideways movement on top
	NewLocation += LeanQuat.RotateVector(FVector(0.0f, LeanOffset * LeanAlpha, 0.0f));

	const FQuat NewRotation = LeanQuat * LeanBaseRelative.GetRotation();
	Arms->SetRelativeLocationAndRotation(NewLocation, NewRotation, false, nullptr, ETeleportType::TeleportPhysics);
}

void AShooterCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	// base class handles move, aim and jump inputs
	Super::SetupPlayerInputComponent(PlayerInputComponent);

	// Set up action bindings
	if (UEnhancedInputComponent* EnhancedInputComponent = Cast<UEnhancedInputComponent>(PlayerInputComponent))
	{
		// Firing
		EnhancedInputComponent->BindAction(FireAction, ETriggerEvent::Started, this, &AShooterCharacter::DoStartFiring);
		EnhancedInputComponent->BindAction(FireAction, ETriggerEvent::Completed, this, &AShooterCharacter::DoStopFiring);

		// Switch weapon
		EnhancedInputComponent->BindAction(SwitchWeaponAction, ETriggerEvent::Triggered, this, &AShooterCharacter::DoSwitchWeapon);
	}

}

float AShooterCharacter::TakeDamage(float Damage, struct FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
	// ignore if already dead
	if (CurrentHP <= 0.0f)
	{
		return 0.0f;
	}

	// Reduce HP
	CurrentHP -= Damage;

	// Have we depleted HP?
	if (CurrentHP <= 0.0f)
	{
		Die();
	}

	return Damage;
}

void AShooterCharacter::DoAim(float Yaw, float Pitch)
{
	// only route inputs if the character is not dead
	if (!IsDead())
	{
		Super::DoAim(Yaw, Pitch);
	}
}

void AShooterCharacter::DoMove(float Right, float Forward)
{
	// only route inputs if the character is not dead
	if (IsDead())
	{
		return;
	}

	// while sliding, the input is ignored: the direction was locked in when it started
	if (bIsSliding)
	{
		return;
	}

	Super::DoMove(Right, Forward);

	// speed: a slower default pace, faster while shift is held
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		if (BaseWalkSpeed < 0.0f)
		{
			BaseWalkSpeed = Move->MaxWalkSpeed;
		}

		bool bSprinting = false;
		if (const APlayerController* PC = Cast<APlayerController>(GetController()))
		{
			bSprinting = PC->IsInputKeyDown(EKeys::LeftShift) || PC->IsInputKeyDown(EKeys::RightShift);
		}

		Move->MaxWalkSpeed = BaseWalkSpeed * (bSprinting ? SprintSpeedScale : WalkSpeedScale);
	}
}

void AShooterCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (IsDead())
	{
		return;
	}

	// leaning in and out of cover
	UpdateLean(DeltaSeconds);

	// jumping moved off the space bar onto a quick double tap of the forward key
	const APlayerController* PC = Cast<APlayerController>(GetController());

	const bool bForwardDown = PC && PC->IsInputKeyDown(EKeys::W);
	if (bForwardDown && !bForwardWasDown)
	{
		const float Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0f;
		if (!bIsSliding && !bSlideLowProfile && (Now - LastForwardTapTime) <= DoubleTapTime)
		{
			LastForwardTapTime = -100.0f;
			Jump();
		}
		else
		{
			LastForwardTapTime = Now;
		}
	}
	bForwardWasDown = bForwardDown;

	// E throws the character up on the super jump
	if (PC && PC->WasInputKeyJustPressed(EKeys::E))
	{
		DoSuperJump();
	}

	// the super jump only climbs with the heavy gravity; once it tips over it falls normally
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		if (bSuperJumpActive)
		{
			// the launch velocity only lands on the next movement update, so the jump is not
			// over until the character has really been in the air and come back down
			if (Move->IsFalling())
			{
				bSuperJumpAirborne = true;
			}

			if (bSuperJumpRising && Move->Velocity.Z <= 0.0f
				&& (bSuperJumpAirborne || GetWorld()->GetTimeSeconds() - SuperJumpStartTime > 0.5f))
			{
				bSuperJumpRising = false;
				Move->GravityScale = BaseGravityScale;
			}

			if (bSuperJumpAirborne && !Move->IsFalling() && Move->IsMovingOnGround())
			{
				bSuperJumpActive = false;
				bSuperJumpAirborne = false;
				bSuperJumpRising = false;
				bAirDashing = false;
				bAirDashUsed = false;
				Move->GravityScale = BaseGravityScale;
			}
		}
	}

	// aiming during a slide or an air dash drops that move's swing on the spot: the view and the
	// reticle jump straight back to their normal places, and it does not come back afterwards
	const bool bAimingNow = (PC && PC->IsInputKeyDown(EKeys::RightMouseButton))
		|| (CurrentWeapon && CurrentWeapon->IsAiming());
	if (!bDipCancelled && (bIsSliding || bAirDashing) && bAimingNow)
	{
		bDipCancelled = true;
	}

	bool bDipDriven = false;

	if (bAirDashing)
	{
		UpdateAirDash(DeltaSeconds);
		bDipDriven = true;
	}

	if (bIsSliding)
	{
		UpdateSlide(DeltaSeconds);
		bDipDriven = true;
	}
	else
	{
		if (bWantsToStand)
		{
			// wait until there is room above the character, then stand back up
			TryStand();
		}

		// after the slide the body climbs back up out of the low pose, never in one step. It
		// uses the same slow-then-quick shape as the climb inside the slide
		if (!bSlideLowProfile && SlidePoseAlpha > 0.001f)
		{
			if (SlideStandElapsed <= 0.0f)
			{
				SlideStandAlpha = SlidePoseAlpha;
			}
			SlideStandElapsed += DeltaSeconds;

			const float RiseX = FMath::Clamp(SlideStandElapsed / FMath::Max(SlidePoseTime, 0.01f), 0.0f, 1.0f);
			SlidePoseAlpha = SlideStandAlpha * (1.0f - FMath::Square(RiseX));
			ApplySlidePose(SlidePoseAlpha);
		}
		else
		{
			SlideStandElapsed = 0.0f;
			SlideStandAlpha = 0.0f;
		}
	}

	// a swing that was still running when its move stopped fades away instead of snapping
	if (!bDipDriven)
	{
		DipAlpha = FMath::FInterpTo(DipAlpha, 0.0f, DeltaSeconds, 30.0f);
		DipScale = 1.0f;
	}
}

void AShooterCharacter::DoSuperJump()
{
	UCharacterMovementComponent* Move = GetCharacterMovement();
	if (IsDead() || !Move || bIsSliding || bSuperJumpRising)
	{
		return;
	}

	// only from the floor, and not while already climbing
	if (Move->IsFalling())
	{
		return;
	}

	// reach the wanted height with the heavier rise gravity: the launch speed has to be
	// worked out from the height itself, a fixed speed would only climb a third as far
	const float RiseGravity = FMath::Max(SuperJumpRiseGravity, 1.0f);
	const float Gravity = FMath::Abs(BaseGravityScale) * FMath::Abs(GetWorld()->GetGravityZ()) * RiseGravity;
	const float LaunchSpeed = SuperJumpLaunchSpeed > 0.0f
		? SuperJumpLaunchSpeed
		: FMath::Sqrt(2.0f * Gravity * FMath::Max(SuperJumpHeight, 10.0f));

	Move->GravityScale = BaseGravityScale * RiseGravity;
	bSuperJumpRising = true;
	bSuperJumpActive = true;
	bSuperJumpAirborne = false;
	bAirDashUsed = false;
	bAirDashing = false;
	SuperJumpStartTime = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0f;

	LaunchCharacter(FVector(0.0f, 0.0f, LaunchSpeed), false, true);
}

void AShooterCharacter::StartSlide()
{
	if (IsDead() || bIsSliding || bSlideLowProfile)
	{
		return;
	}

	UCharacterMovementComponent* Move = GetCharacterMovement();
	UCapsuleComponent* Capsule = GetCapsuleComponent();
	if (!Move || !Capsule)
	{
		return;
	}

	// a slide needs both feet on the floor
	if (Move->IsFalling())
	{
		return;
	}

	// lock the direction the character is already travelling in, or where it looks
	FVector Dir = Move->Velocity;
	Dir.Z = 0.0f;
	if (Dir.SizeSquared() < 25.0f)
	{
		Dir = GetActorForwardVector();
	}
	SlideDirection = Dir.GetSafeNormal();
	if (SlideDirection.IsNearlyZero())
	{
		return;
	}

	// the sprinting slide travels a little further
	bool bSprinting = false;
	if (const APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		bSprinting = PC->IsInputKeyDown(EKeys::LeftShift) || PC->IsInputKeyDown(EKeys::RightShift);
	}
	SlideRemaining = bSprinting ? SlideSprintDistance : SlideDistance;

	// sprint pace: the whole slide has to take the same time a sprint over the same distance does
	const float BaseSpeed = BaseWalkSpeed > 0.0f ? BaseWalkSpeed : Move->MaxWalkSpeed;
	SlideSpeed = FMath::Max(BaseSpeed * SprintSpeedScale, 100.0f);

	// split that time into a quick drop, the flat part, and a quick climb out. The drop and the
	// climb run slower than the sprint, so the flat part has to be faster to keep the total
	const float TotalTime = SlideRemaining / SlideSpeed;
	SlideDownTime = FMath::Clamp(SlidePhaseTime, 0.02f, TotalTime * 0.35f);
	SlideRiseTime = SlideDownTime;
	SlideDownSpeed = SlideSpeed * FMath::Clamp(SlidePhaseSpeedScale, 0.1f, 1.0f);

	const float SideDistance = SlideDownSpeed * SlideDownTime;
	const float LowDistance = FMath::Max(SlideRemaining - 2.0f * SideDistance, 1.0f);
	SlideLowTime = FMath::Max(TotalTime - 2.0f * SlideDownTime, 0.02f);
	SlideLowSpeed = LowDistance / SlideLowTime;
	SlideTotalTime = SlideDownTime + SlideLowTime + SlideRiseTime;

	// the collapsed pose is a tenth of the standing height. The capsule is never allowed to be
	// shorter than it is wide, so the radius comes down with it
	const float LowHalfHeight = FMath::Max(4.0f, SlideStandHalfHeight * FMath::Clamp(SlideHeightFraction, 0.05f, 0.9f));
	SlideLowHalfHeight = LowHalfHeight;
	SlideLowRadius = FMath::Min(SlideStandRadius, LowHalfHeight);

	// the body sinks into the low pose over SlideDownTime, it never snaps there
	bSlideLowProfile = true;
	bWantsToStand = false;
	SlidePhase = ESlidePhase::Down;
	SlidePhaseElapsed = 0.0f;
	SlideElapsed = 0.0f;
	SlideStandElapsed = 0.0f;
	SlideStandAlpha = 0.0f;
	bDipCancelled = false;

	// from here the slide alone moves the character
	Move->StopMovementImmediately();
	Move->DisableMovement();

	bIsSliding = true;
}

void AShooterCharacter::ApplySlidePose(float Alpha)
{
	UCapsuleComponent* Capsule = GetCapsuleComponent();
	if (!Capsule)
	{
		return;
	}

	const float HalfHeight = FMath::Lerp(SlideStandHalfHeight, SlideLowHalfHeight, Alpha);
	const float Radius = FMath::Lerp(SlideStandRadius, SlideLowRadius, Alpha);
	Capsule->SetCapsuleSize(Radius, HalfHeight, true);

	// keep the feet on the floor: whatever the capsule lost in height, the body drops by
	const float Drop = SlideStandHalfHeight - Capsule->GetUnscaledCapsuleHalfHeight();
	const float Delta = Drop - SlideAppliedDrop;
	if (!FMath::IsNearlyZero(Delta, 0.01f))
	{
		AddActorWorldOffset(FVector(0.0f, 0.0f, -Delta), true);
		SlideAppliedDrop = Drop;
	}
}

void AShooterCharacter::UpdateSlide(float DeltaSeconds)
{
	if (IsDead())
	{
		EndSlide();
		return;
	}

	SlidePhaseElapsed += DeltaSeconds;
	SlideElapsed += DeltaSeconds;

	// three phases: a quick drop into the low pose, a long flat part that runs faster than a
	// sprint, then a quick climb back out. The drop and the climb being slower than the sprint
	// is what pays for the flat part, so the whole slide still costs a sprint's time
	float Speed = 0.0f;

	if (SlidePhase == ESlidePhase::Down)
	{
		Speed = SlideDownSpeed;
		if (SlidePhaseElapsed >= SlideDownTime)
		{
			SlidePhase = ESlidePhase::Low;
			SlidePhaseElapsed -= SlideDownTime;
		}
	}
	else if (SlidePhase == ESlidePhase::Low)
	{
		Speed = SlideLowSpeed;
		if (SlidePhaseElapsed >= SlideLowTime)
		{
			SlidePhase = ESlidePhase::Rise;
			SlidePhaseElapsed -= SlideLowTime;
		}
	}
	else if (SlidePhase == ESlidePhase::Rise)
	{
		Speed = SlideDownSpeed;
		if (SlidePhaseElapsed >= SlideRiseTime)
		{
			SlidePhase = ESlidePhase::None;
		}
	}

	// the body sinks and climbs on its own, slower blend: the dash keeps its shape while the
	// pose eases in and out over SlidePoseTime. The drop is fast first and then settles, and the
	// climb out is its mirror image: slow to break away, then quick to finish standing
	const float PoseTime = FMath::Clamp(SlidePoseTime, 0.02f, FMath::Max(SlideTotalTime * 0.45f, 0.02f));
	const float PoseRiseStart = FMath::Max(SlideTotalTime - PoseTime, PoseTime);

	// the view and the reticle swing down and back up once over the whole slide
	DipAlpha = FMath::Sin(PI * FMath::Clamp(SlideElapsed / FMath::Max(SlideTotalTime, 0.01f), 0.0f, 1.0f));
	DipScale = 1.0f;

	float WantedAlpha = 1.0f;
	if (SlideElapsed < PoseTime)
	{
		const float DownX = FMath::Clamp(SlideElapsed / PoseTime, 0.0f, 1.0f);
		WantedAlpha = 1.0f - FMath::Square(1.0f - DownX);
	}
	else if (SlideElapsed > PoseRiseStart)
	{
		const float RiseX = FMath::Clamp((SlideElapsed - PoseRiseStart) / PoseTime, 0.0f, 1.0f);
		WantedAlpha = 1.0f - FMath::Square(RiseX);
	}

	// standing back up only happens while there is room above the character
	if (WantedAlpha < SlidePoseAlpha && !CanStandUp())
	{
		WantedAlpha = SlidePoseAlpha;
		bWantsToStand = true;
	}

	if (!FMath::IsNearlyEqual(WantedAlpha, SlidePoseAlpha, 0.001f))
	{
		SlidePoseAlpha = WantedAlpha;
		ApplySlidePose(SlidePoseAlpha);
	}

	// a plain sweep along the locked direction: neither the keys nor the view can steer it,
	// but the camera, the weapon and aiming all keep working normally
	const float Step = FMath::Min(Speed * DeltaSeconds, SlideRemaining);
	if (Step > 0.0f)
	{
		const FVector Before = GetActorLocation();
		AddActorWorldOffset(SlideDirection * Step, true);

		// count what was really travelled, so a wall ends the slide instead of holding it open
		const float Moved = FVector::Dist2D(Before, GetActorLocation());
		SlideRemaining -= Moved;

		if (Moved < Step * 0.25f)
		{
			EndSlide();
			return;
		}
	}

	if (SlideRemaining <= 1.0f || SlidePhase == ESlidePhase::None)
	{
		EndSlide();
	}
}

void AShooterCharacter::EndSlide()
{
	bIsSliding = false;
	SlideRemaining = 0.0f;
	SlidePhase = ESlidePhase::None;

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->Velocity = FVector::ZeroVector;
		Move->SetMovementMode(MOVE_Walking);
	}

	// the slide ends with the body on its way up: finish standing, or keep the low profile
	// until there is room for it
	if (SlidePoseAlpha > 0.01f)
	{
		bWantsToStand = true;
		TryStand();
	}
	else
	{
		bSlideLowProfile = false;
		bWantsToStand = false;
	}
}

bool AShooterCharacter::TryStand()
{
	if (!CanStandUp())
	{
		bWantsToStand = true;
		return false;
	}

	// the pose blends back to standing over SlidePhaseTime, ApplySlidePose lifts the body
	bSlideLowProfile = false;
	bWantsToStand = false;
	return true;
}

bool AShooterCharacter::CanStandUp() const
{
	const UCapsuleComponent* Capsule = GetCapsuleComponent();
	if (!Capsule)
	{
		return true;
	}

	const float StandHalfHeight = SlideStandHalfHeight > 0.0f
		? SlideStandHalfHeight
		: Capsule->GetUnscaledCapsuleHalfHeight();
	const float StandRadius = SlideStandRadius > 0.0f
		? SlideStandRadius
		: Capsule->GetUnscaledCapsuleRadius();

	// is the room the standing capsule needs already free? the test shape is shrunk a touch
	// so the floor the character stands on is not reported as an obstruction
	const FVector TestLocation = GetActorLocation() + FVector(0.0f, 0.0f, SlideAppliedDrop + 1.0f);
	const FCollisionShape StandingShape = FCollisionShape::MakeCapsule(
		FMath::Max(StandRadius - 2.0f, 1.0f),
		FMath::Max(StandHalfHeight - 2.0f, 1.0f));

	FCollisionQueryParams Params(SCENE_QUERY_STAT(SlideStand), false, this);
	Params.AddIgnoredActor(this);

	const bool bBlocked = GetWorld() &&
		GetWorld()->OverlapBlockingTestByChannel(TestLocation, FQuat::Identity, ECC_Pawn, StandingShape, Params);

	return !bBlocked;
}

void AShooterCharacter::DoJumpStart()
{
	if (IsDead())
	{
		return;
	}

	// in the air after a super jump the space bar spends the air dash instead of a slide
	if (bSuperJumpActive && !bAirDashUsed && !bAirDashing)
	{
		if (const UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			if (Move->IsFalling())
			{
				StartAirDash();
				return;
			}
		}
	}

	// on the ground the space bar drops the character into a slide
	StartSlide();
}

void AShooterCharacter::StartAirDash()
{
	// towards where the player is looking at the instant the key goes down, flattened so the
	// dash is a horizontal slide whatever the view is doing
	const FRotator ViewRot = GetControlRotation();
	const FVector Dir = FRotationMatrix(FRotator(0.0f, ViewRot.Yaw, 0.0f)).GetUnitAxis(EAxis::X).GetSafeNormal();
	if (Dir.IsNearlyZero())
	{
		return;
	}

	AirDashDirection = Dir;
	AirDashRemaining = AirDashDistance;
	AirDashElapsed = 0.0f;
	AirDashTotalTime = FMath::Max(AirDashDistance / FMath::Max(AirDashSpeed, 1.0f), 0.05f);
	bAirDashing = true;
	bAirDashUsed = true;
	bDipCancelled = false;
}

void AShooterCharacter::UpdateAirDash(float DeltaSeconds)
{
	if (IsDead())
	{
		bAirDashing = false;
		return;
	}

	// the character keeps falling: only the horizontal leg is ours
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->Velocity.X = 0.0f;
		Move->Velocity.Y = 0.0f;
	}

	// the same swing as the slide, at half strength because the dash happens in the air
	AirDashElapsed += DeltaSeconds;
	DipAlpha = FMath::Sin(PI * FMath::Clamp(AirDashElapsed / FMath::Max(AirDashTotalTime, 0.01f), 0.0f, 1.0f));
	DipScale = 0.5f;

	const float Step = FMath::Min(AirDashSpeed * DeltaSeconds, AirDashRemaining);
	if (Step <= 0.0f)
	{
		bAirDashing = false;
		return;
	}

	const FVector Before = GetActorLocation();
	AddActorWorldOffset(AirDashDirection * Step, true);

	// count what was really travelled, so a wall ends the dash instead of holding it open
	const float Moved = FVector::Dist2D(Before, GetActorLocation());
	AirDashRemaining -= Moved;

	if (AirDashRemaining <= 1.0f || Moved < Step * 0.25f)
	{
		bAirDashing = false;
	}
}

void AShooterCharacter::DoJumpEnd()
{
	// nothing to release: the slide runs for a fixed distance
}

void AShooterCharacter::DoStartFiring()
{
	// fire the current weapon
	if (CurrentWeapon && !IsDead())
	{
		CurrentWeapon->StartFiring();
	}
}

void AShooterCharacter::DoStopFiring()
{
	// stop firing the current weapon
	if (CurrentWeapon && !IsDead())
	{
		CurrentWeapon->StopFiring();
	}
}

void AShooterCharacter::DoSwitchWeapon()
{
	// ensure we have at least two weapons two switch between
	if (OwnedWeapons.Num() > 1 && !IsDead())
	{
		// deactivate the old weapon
		CurrentWeapon->DeactivateWeapon();

		// find the index of the current weapon in the owned list
		int32 WeaponIndex = OwnedWeapons.Find(CurrentWeapon);

		// is this the last weapon?
		if (WeaponIndex == OwnedWeapons.Num() - 1)
		{
			// loop back to the beginning of the array
			WeaponIndex = 0;
		}
		else {
			// select the next weapon index
			++WeaponIndex;
		}

		// set the new weapon as current
		CurrentWeapon = OwnedWeapons[WeaponIndex];

		// activate the new weapon
		CurrentWeapon->ActivateWeapon(PlayerTag);
	}
}

void AShooterCharacter::AttachWeaponMeshes(AShooterWeapon* Weapon)
{
	const FAttachmentTransformRules AttachmentRule(EAttachmentRule::SnapToTarget, false);

	// attach the weapon actor
	Weapon->AttachToActor(this, AttachmentRule);

	// the weapon rides the body mesh at the hand socket
	Weapon->GetThirdPersonMesh()->AttachToComponent(GetMesh(), AttachmentRule, ThirdPersonWeaponSocket);

	// the first person arms mesh only carries the weapon when it is actually drawn,
	// which is not the case behind a third person boom camera
	if (USkeletalMeshComponent* FPMesh = GetFirstPersonMesh())
	{
		if (FPMesh->IsVisible())
		{
			Weapon->GetFirstPersonMesh()->AttachToComponent(FPMesh, AttachmentRule, FirstPersonWeaponSocket);
		}
		else
		{
			Weapon->GetFirstPersonMesh()->SetVisibility(false, true);
		}
	}
}

void AShooterCharacter::PlayFiringMontage(UAnimMontage* Montage)
{
	// stub
}

void AShooterCharacter::AddWeaponRecoil(float Recoil)
{
	// apply the recoil as pitch input
	AddControllerPitchInput(Recoil);
}

void AShooterCharacter::UpdateWeaponHUD(int32 CurrentAmmo, int32 MagazineSize)
{
	// no ammo UI: nothing to update
}

FVector AShooterCharacter::GetWeaponTargetLocation()
{
	// trace ahead from the camera viewpoint
	FHitResult OutHit;

	const UCameraComponent* Camera = GetFirstPersonCameraComponent();
	const FVector CameraLocation = Camera ? Camera->GetComponentLocation() : GetPawnViewLocation();
	const FVector CameraDirection = Camera ? Camera->GetForwardVector() : GetBaseAimRotation().Vector();

	// Aim along the camera ray, but start the trace at the pawn. Behind a third person
	// boom camera the camera half of the trace would otherwise start inside geometry.
	const FVector AimPoint = CameraLocation + (CameraDirection * MaxAimDistance);
	const FVector Start = GetPawnViewLocation();
	const FVector Direction = (AimPoint - Start).GetSafeNormal();
	const FVector End = Start + (Direction * MaxAimDistance);

	FCollisionQueryParams QueryParams;
	QueryParams.AddIgnoredActor(this);

	GetWorld()->LineTraceSingleByChannel(OutHit, Start, End, ECC_Visibility, QueryParams);

	// return either the impact point or the trace end
	return OutHit.bBlockingHit ? OutHit.ImpactPoint : End;
}

void AShooterCharacter::AddWeaponClass(const TSubclassOf<AShooterWeapon>& WeaponClass)
{
	// do we already own this weapon?
	AShooterWeapon* OwnedWeapon = FindWeaponOfType(WeaponClass);

	if (!OwnedWeapon)
	{
		// spawn the new weapon
		FActorSpawnParameters SpawnParams;
		SpawnParams.Owner = this;
		SpawnParams.Instigator = this;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		SpawnParams.TransformScaleMethod = ESpawnActorScaleMethod::MultiplyWithRoot;

		AShooterWeapon* AddedWeapon = GetWorld()->SpawnActor<AShooterWeapon>(WeaponClass, GetActorTransform(), SpawnParams);

		if (AddedWeapon)
		{
			// add the weapon to the owned list
			OwnedWeapons.Add(AddedWeapon);

			// if we have an existing weapon, deactivate it
			if (CurrentWeapon)
			{
				CurrentWeapon->DeactivateWeapon();
			}

			// switch to the new weapon
			CurrentWeapon = AddedWeapon;
			CurrentWeapon->ActivateWeapon(PlayerTag);
		}
	}
}

void AShooterCharacter::OnWeaponActivated(AShooterWeapon* Weapon)
{
	// set the character mesh AnimInstances
	GetFirstPersonMesh()->SetAnimInstanceClass(Weapon->GetFirstPersonAnimInstanceClass());
	GetMesh()->SetAnimInstanceClass(Weapon->GetThirdPersonAnimInstanceClass());
}

void AShooterCharacter::OnWeaponDeactivated(AShooterWeapon* Weapon)
{
	// unused
}

void AShooterCharacter::OnSemiWeaponRefire()
{
	// unused
}

AShooterWeapon* AShooterCharacter::FindWeaponOfType(TSubclassOf<AShooterWeapon> WeaponClass) const
{
	// check each owned weapon
	for (AShooterWeapon* Weapon : OwnedWeapons)
	{
		if (Weapon->IsA(WeaponClass))
		{
			return Weapon;
		}
	}

	// weapon not found
	return nullptr;

}

void AShooterCharacter::Die()
{
	// deactivate the weapon
	if (IsValid(CurrentWeapon))
	{
		CurrentWeapon->DeactivateWeapon();
	}

	// increment the team score
	if (AShooterGameMode* GM = Cast<AShooterGameMode>(GetWorld()->GetAuthGameMode()))
	{
		GM->IncrementTeamScore(TeamByte);
	}

	// grant the death tag to the character
	Tags.Add(DeathTag);
		
	// stop character movement
	GetCharacterMovement()->StopMovementImmediately();
	GetCharacterMovement()->DisableMovement();

	// disable collision
	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	// disable controls
	DisableInput(nullptr);


	// call the BP handler
	BP_OnDeath();

	// schedule character respawn
	GetWorld()->GetTimerManager().SetTimer(RespawnTimer, this, &AShooterCharacter::OnRespawn, RespawnTime, false);
}

void AShooterCharacter::OnRespawn()
{
	// destroy the character to force the PC to respawn
	Destroy();
}

bool AShooterCharacter::IsDead() const
{
	// the character is dead if their current HP drops to zero
	return CurrentHP <= 0.0f;
}

void AShooterCharacter::SetTeam(uint8 Team)
{
	TeamByte = Team;
}

