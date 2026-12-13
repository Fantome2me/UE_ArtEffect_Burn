// Copyright Epic Games, Inc. All Rights Reserved.

#include "ArtEffectCrosshairHUD.h"
#include "Engine/Canvas.h"

AArtEffectCrosshairHUD::AArtEffectCrosshairHUD()
{
	// nothing to tick, the crosshair is pure canvas drawing
	PrimaryActorTick.bCanEverTick = false;
}

void AArtEffectCrosshairHUD::DrawHUD()
{
	Super::DrawHUD();

	if (Canvas == nullptr)
	{
		return;
	}

	const float CentreX = Canvas->SizeX * 0.5f;
	const float CentreY = Canvas->SizeY * 0.5f;
	const float Inner = FMath::Max(0.0f, CentreGap);
	const float Outer = Inner + FMath::Max(1.0f, TickLength);

	// draw each tick twice, offset by a pixel, so it stays readable on bright surfaces
	const FLinearColor Colours[2] = { ShadowColor, CrosshairColor };
	for (int32 Pass = 0; Pass < 2; ++Pass)
	{
		const float Offset = (Pass == 0) ? 1.0f : 0.0f;
		const FLinearColor& Colour = Colours[Pass];

		// left, right
		DrawLine(CentreX - Outer + Offset, CentreY + Offset, CentreX - Inner + Offset, CentreY + Offset, Colour, TickThickness);
		DrawLine(CentreX + Inner + Offset, CentreY + Offset, CentreX + Outer + Offset, CentreY + Offset, Colour, TickThickness);

		// top, bottom
		DrawLine(CentreX + Offset, CentreY - Outer + Offset, CentreX + Offset, CentreY - Inner + Offset, Colour, TickThickness);
		DrawLine(CentreX + Offset, CentreY + Inner + Offset, CentreX + Offset, CentreY + Outer + Offset, Colour, TickThickness);
	}
}
