// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterHUD.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "GameFramework/PlayerController.h"

FVector2D AShooterHUD::TargetPos = FVector2D::ZeroVector;
FVector2D AShooterHUD::CurrentPos = FVector2D::ZeroVector;
bool AShooterHUD::bIsFiringNow = false;
bool AShooterHUD::bHasTarget = false;
bool AShooterHUD::bPinCentreNow = false;
float AShooterHUD::ReticleDipAmount = 0.0f;
float AShooterHUD::ReticleRollAmount = 0.0f;
float AShooterHUD::ShakeSign = 1.0f;
float AShooterHUD::ShakeAmount = 0.0f;
float AShooterHUD::SpreadScale = 1.0f;

void AShooterHUD::SetCrosshairTarget(const FVector2D& Target, bool bFiring, float InSign, float InShake, float InSpread, bool bPinCentre, float ReticleDip, float ReticleRoll)
{
	TargetPos = Target;
	bIsFiringNow = bFiring;
	bPinCentreNow = bPinCentre;
	ReticleDipAmount = ReticleDip;
	ReticleRollAmount = ReticleRoll;
	ShakeSign = InSign;
	ShakeAmount = FMath::Clamp(InShake, 0.0f, 1.0f);
	SpreadScale = FMath::Clamp(InSpread, 0.1f, 2.2f);
	bHasTarget = true;
}

void AShooterHUD::DrawHUD()
{
	Super::DrawHUD();

	if (!Canvas)
	{
		return;
	}

	const float Width = Canvas->SizeX;
	const float Height = Canvas->SizeY;
	if (Width <= 0.0f || Height <= 0.0f)
	{
		return;
	}

	// first frame: snap to the centre
	if (!bHasTarget)
	{
		CurrentPos = FVector2D(Width * 0.5f, Height * 0.5f);
	}

	// frame-rate independent smoothing towards the target
	const float DeltaTime = GetWorld() ? GetWorld()->GetDeltaSeconds() : 0.016f;
	const float Alpha = FMath::Clamp(DeltaTime * FollowSpeed, 0.0f, 1.0f);

	// the four ticks always travel towards what the beam is burning. The centre dot does the
	// same at the hip, but stays nailed to the middle of the screen down the sights
	CurrentPos = FMath::Lerp(CurrentPos, TargetPos, Alpha);
	FVector2D DotPos = bPinCentreNow
		? FVector2D(Width * 0.5f, Height * 0.5f)
		: CurrentPos;

	// a slide pushes the whole reticle down for a moment as the body drops in and climbs out
	const float DipPixels = ReticleDipAmount * Height;
	DotPos.Y += DipPixels;

	// COD-style reticle: four ticks around a dot. Recoil rotates the whole cross
	// (clockwise when the kick went up, counter-clockwise when it went down) and
	// pushes the ticks outward, both proportional to the shake magnitude.
	const float Shake = ShakeAmount;
	const float Angle = FMath::DegreesToRadians(Shake * 26.0f) * (ShakeSign >= 0.0f ? 1.0f : -1.0f)
		+ FMath::DegreesToRadians(ReticleRollAmount);
	const float Gap = (bIsFiringNow ? 5.0f : 7.0f) + Shake * 44.0f * SpreadScale;
	const float Length = (bIsFiringNow ? 9.0f : 7.0f) + Shake * 5.0f;
	const float Thickness = FMath::Max(1.0f, 2.0f - Shake * 0.8f);

	const FLinearColor Colour = bIsFiringNow
		? FLinearColor(0.55f, 0.80f, 2.2f, 1.0f)
		: FLinearColor(0.9f, 0.95f, 1.0f, 0.85f);

	const float X = CurrentPos.X;
	const float Y = CurrentPos.Y + DipPixels;
	const float CosA = FMath::Cos(Angle);
	const float SinA = FMath::Sin(Angle);

	// centre dot: on the middle of the screen while aiming, on the beam otherwise
	DrawRect(Colour, DotPos.X - Thickness * 0.5f, DotPos.Y - Thickness * 0.5f, Thickness, Thickness);

	// four ticks, rotated about their own centre, which keeps drifting towards the impact
	const float Ticks[4][2] = { { 1.0f, 0.0f }, { -1.0f, 0.0f }, { 0.0f, 1.0f }, { 0.0f, -1.0f } };
	for (int32 i = 0; i < 4; ++i)
	{
		const float DX = Ticks[i][0];
		const float DY = Ticks[i][1];
		const float SX = DX * Gap;
		const float SY = DY * Gap;
		const float EX = DX * (Gap + Length);
		const float EY = DY * (Gap + Length);

		const FVector2D Start(X + SX * CosA - SY * SinA, Y + SX * SinA + SY * CosA);
		const FVector2D End(X + EX * CosA - EY * SinA, Y + EX * SinA + EY * CosA);

		DrawLine(Start.X, Start.Y, End.X, End.Y, Colour, Thickness);
	}
}
