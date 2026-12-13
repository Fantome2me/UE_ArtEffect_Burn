// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "ShooterHUD.generated.h"

/**
 * Minimal crosshair HUD.
 *
 * The crosshair sits dead centre while idle and slides to the midpoint between the
 * screen centre and the screen position of the laser impact point while firing, so the
 * reticle follows what the beam is actually burning.
 */
UCLASS()
class UE_ARTEFFECT_BURN_API AShooterHUD : public AHUD
{
	GENERATED_BODY()

public:

	/** Called every frame by the weapon that owns the beam. When bPinCentre is set the
	 *  reticle centre stays on the middle of the screen and only the ticks animate.
	 *  ReticleDip pushes the whole reticle down, ReticleRoll turns it, both in screen space. */
	static void SetCrosshairTarget(const FVector2D& Target, bool bFiring, float ShakeSign, float ShakeAmount, float SpreadScale, bool bPinCentre = false, float ReticleDip = 0.0f, float ReticleRoll = 0.0f);

	/** Draws the reticle */
	virtual void DrawHUD() override;

protected:

	/** Where the reticle wants to be this frame (screen space) */
	static FVector2D TargetPos;

	/** Smoothed position actually drawn */
	static FVector2D CurrentPos;

	/** True while the trigger is held */
	static bool bIsFiringNow;

	/** False until the first target arrives */
	static bool bHasTarget;

	/** True while aiming: the centre dot stays on the middle of the screen */
	static bool bPinCentreNow;

	/** How far down the screen the reticle is pushed, as a fraction of the screen height */
	static float ReticleDipAmount;

	/** How far the reticle is turned, in degrees. Positive reads as clockwise on screen */
	static float ReticleRollAmount;

	/** How quickly the reticle follows the target */
	static constexpr float FollowSpeed = 12.0f;

	/** +1 when the last kick went up, -1 when it went down */
	static float ShakeSign;

	/** 0..1 recoil magnitude; drives both the rotation and the outward spread */
	static float ShakeAmount;

	/** 1 while hip firing, 0.5 while aiming down sights */
	static float SpreadScale;
};
