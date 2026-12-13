// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "ArtEffectCrosshairHUD.generated.h"

/**
 *  Minimal HUD that draws only a crosshair at the centre of the screen.
 *  The shooter template HUD (health bar, ammo counter, score) has been removed,
 *  so this replaces it with the one element the player still needs to aim.
 */
UCLASS()
class UE_ARTEFFECT_BURN_API AArtEffectCrosshairHUD : public AHUD
{
	GENERATED_BODY()

public:

	AArtEffectCrosshairHUD();

	/** Draws the crosshair */
	virtual void DrawHUD() override;

protected:

	/** Length of each of the four crosshair ticks, in pixels */
	UPROPERTY(EditDefaultsOnly, Category="Crosshair", meta=(ClampMin=0, ClampMax=100))
	float TickLength = 9.0f;

	/** Empty space left in the middle of the crosshair, in pixels */
	UPROPERTY(EditDefaultsOnly, Category="Crosshair", meta=(ClampMin=0, ClampMax=100))
	float CentreGap = 5.0f;

	/** Thickness of each tick, in pixels */
	UPROPERTY(EditDefaultsOnly, Category="Crosshair", meta=(ClampMin=1, ClampMax=10))
	float TickThickness = 2.0f;

	/** Crosshair colour */
	UPROPERTY(EditDefaultsOnly, Category="Crosshair")
	FLinearColor CrosshairColor = FLinearColor(1.0f, 1.0f, 1.0f, 0.85f);

	/** Drop shadow colour, keeps the crosshair readable on bright surfaces */
	UPROPERTY(EditDefaultsOnly, Category="Crosshair")
	FLinearColor ShadowColor = FLinearColor(0.0f, 0.0f, 0.0f, 0.5f);
};
