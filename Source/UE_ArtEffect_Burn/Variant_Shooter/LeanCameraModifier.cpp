// Copyright Epic Games, Inc. All Rights Reserved.

#include "LeanCameraModifier.h"
#include "ShooterCharacter.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"

bool ULeanCameraModifier::ModifyCamera(float DeltaTime, FMinimalViewInfo& InOutPOV)
{
	Super::ModifyCamera(DeltaTime, InOutPOV);

	const AShooterCharacter* Shooter = Cast<AShooterCharacter>(GetViewTarget());
	if (!Shooter)
	{
		return false;
	}

	const float Roll = Shooter->GetLeanRollDegrees();
	if (FMath::IsNearlyZero(Roll, 0.01f))
	{
		return false;
	}

	// the whole view turns with the lean, so aiming down the sights cants with it
	InOutPOV.Rotation.Roll += Roll;
	return false;
}
