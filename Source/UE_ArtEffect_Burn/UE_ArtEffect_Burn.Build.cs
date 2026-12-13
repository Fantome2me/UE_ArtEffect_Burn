// Copyright Epic Games, Inc. All Rights Reserved.

using UnrealBuildTool;

public class UE_ArtEffect_Burn : ModuleRules
{
	public UE_ArtEffect_Burn(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicDependencyModuleNames.AddRange(new string[] {
			"Core",
			"CoreUObject",
			"Engine",
			"InputCore",
			"EnhancedInput",
			"AIModule",
			"StateTreeModule",
			"GameplayStateTreeModule",
			"UMG",
			"Slate",
			"Niagara",
			"ProceduralMeshComponent"
		});

		PrivateDependencyModuleNames.AddRange(new string[] { });

		PublicIncludePaths.AddRange(new string[] {
			"UE_ArtEffect_Burn",
			"UE_ArtEffect_Burn/Variant_Horror",
			"UE_ArtEffect_Burn/Variant_Horror/UI",
			"UE_ArtEffect_Burn/Variant_Shooter",
			"UE_ArtEffect_Burn/Variant_Shooter/AI",
			"UE_ArtEffect_Burn/Variant_Shooter/UI",
			"UE_ArtEffect_Burn/Variant_Shooter/Weapons"
		});

		// Uncomment if you are using Slate UI
		// PrivateDependencyModuleNames.AddRange(new string[] { "Slate", "SlateCore" });

		// Uncomment if you are using online features
		// PrivateDependencyModuleNames.Add("OnlineSubsystem");

		// To include OnlineSubsystemSteam, add it to the plugins section in your uproject file with the Enabled attribute set to true
	}
}
