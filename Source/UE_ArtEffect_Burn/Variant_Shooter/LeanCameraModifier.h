// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraModifier.h"
#include "LeanCameraModifier.generated.h"

/**
 *  Rolls the view with the character's lean, so peeking right or left also cants the
 *  aiming picture. The lean offset itself rides on the first person rig, which carries the
 *  gun and the eye together, leaving the sight lined up with the middle of the screen.
 */
UCLASS()
class UE_ARTEFFECT_BURN_API ULeanCameraModifier : public UCameraModifier
{
	GENERATED_BODY()

public:

	/** Adds the lean roll to the final view */
	virtual bool ModifyCamera(float DeltaTime, struct FMinimalViewInfo& InOutPOV) override;
};
