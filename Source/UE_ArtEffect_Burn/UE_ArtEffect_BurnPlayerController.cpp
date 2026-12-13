// Copyright Epic Games, Inc. All Rights Reserved.


#include "UE_ArtEffect_BurnPlayerController.h"
#include "EnhancedInputSubsystems.h"
#include "Engine/LocalPlayer.h"
#include "InputMappingContext.h"
#include "UE_ArtEffect_BurnCameraManager.h"
#include "Blueprint/UserWidget.h"
#include "UE_ArtEffect_Burn.h"
#include "Widgets/Input/SVirtualJoystick.h"

AUE_ArtEffect_BurnPlayerController::AUE_ArtEffect_BurnPlayerController()
{
	// set the player camera manager class
	PlayerCameraManagerClass = AUE_ArtEffect_BurnCameraManager::StaticClass();
}

void AUE_ArtEffect_BurnPlayerController::BeginPlay()
{
	Super::BeginPlay();

	
	// only spawn touch controls on local player controllers
	if (IsLocalPlayerController() && ShouldUseTouchControls())
	{
		// spawn the mobile controls widget
		MobileControlsWidget = CreateWidget<UUserWidget>(this, MobileControlsWidgetClass);

		if (MobileControlsWidget)
		{
			// add the controls to the player screen
			MobileControlsWidget->AddToPlayerScreen(0);

		} else {

			UE_LOG(LogUE_ArtEffect_Burn, Error, TEXT("Could not spawn mobile controls widget."));

		}

	}
}

void AUE_ArtEffect_BurnPlayerController::SetupInputComponent()
{
	Super::SetupInputComponent();

	// only add IMCs for local player controllers
	if (IsLocalPlayerController())
	{
		// Add Input Mapping Context
		if (UEnhancedInputLocalPlayerSubsystem* Subsystem = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer()))
		{
			for (UInputMappingContext* CurrentContext : DefaultMappingContexts)
			{
				Subsystem->AddMappingContext(CurrentContext, 0);
			}

			// only add these IMCs if we're not using mobile touch input
			if (!ShouldUseTouchControls())
			{
				for (UInputMappingContext* CurrentContext : MobileExcludedMappingContexts)
				{
					Subsystem->AddMappingContext(CurrentContext, 0);
				}
			}
		}
	}
	
}

bool AUE_ArtEffect_BurnPlayerController::ShouldUseTouchControls() const
{
	// are we on a mobile platform? Should we force touch?
	return SVirtualJoystick::ShouldDisplayTouchInterface() || bForceTouchControls;
}
