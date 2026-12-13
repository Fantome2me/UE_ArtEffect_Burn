// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "ProceduralMeshComponent.h"
#include "LightningArcComponent.generated.h"

class UMaterialInterface;

/**
 *  Plays a baked lightning discharge: a 160 frame sequence where every frame is a
 *  complete, differently shaped set of tubes, authored in Houdini.
 *
 *  A normal animated mesh cannot carry this, because the arcs are rebuilt from
 *  scratch every frame: the point count and the wiring both change, so there is no
 *  fixed vertex index to interpolate. What is stored is one full position + triangle
 *  block per frame, and playing the effect means building the mesh section of
 *  whichever frame is current.
 *
 *  Playback is wrapped here rather than by the engine, which is what makes a random
 *  start frame and a seamless loop of the same 160 frames both work: the clock is
 *  offset by a random amount when the trigger goes down and wrapped by hand, so the
 *  sequence always runs frame 0 -> 159 -> 0 in order, whatever frame it opened on.
 *
 *  The sequence itself is shared by every component playing it, so several rifles on
 *  the map cost one copy of the data, not one each.
 */
UCLASS(ClassGroup = (FX), meta = (BlueprintSpawnableComponent))
class UE_ARTEFFECT_BURN_API ULightningArcComponent : public UProceduralMeshComponent
{
	GENERATED_BODY()

public:

	ULightningArcComponent(const FObjectInitializer& ObjectInitializer);

	/** Sequence file to play, relative to the Content folder */
	UPROPERTY(EditAnywhere, Category = "Lightning")
	FString SequenceFile = TEXT("Lightning/UE_Lightning_160.lgtn");

	/** Sequence used while aiming down the sights. Same 160 frames and the same clock
	 *  as the hip-fire one, but the geometry is authored for a camera that looks
	 *  straight down the barrel, where a skin-hugging zigzag reads as a scribble. */
	UPROPERTY(EditAnywhere, Category = "Lightning")
	FString AimSequenceFile = TEXT("Lightning/UE_Lightning_Aim_160.lgtn");

	/** Swap between the hip-fire and the aim sequence WITHOUT restarting the clock, so
	 *  raising the sights mid-burst does not restart the discharge. */
	UFUNCTION(BlueprintCallable, Category = "Lightning")
	void SetAimVariant(bool bAim);

	UFUNCTION(BlueprintPure, Category = "Lightning")
	bool IsAimVariant() const { return bAimVariant; }

	/** Playback rate against the authored 24 fps. The Houdini bake now carries the
	 *  fast crackle in its own 160 frames, so this runs at the authored speed. */
	UPROPERTY(EditAnywhere, Category = "Lightning", meta = (ClampMin = 0.05, ClampMax = 20))
	float PlaybackScale = 1.0f;

	/** Start somewhere random in the sequence instead of on its first frame */
	UPROPERTY(EditAnywhere, Category = "Lightning")
	bool bRandomStart = true;

	/** Material drawn on the arcs. Additive and unlit is what the effect is authored for. */
	UPROPERTY(EditAnywhere, Category = "Lightning")
	TObjectPtr<UMaterialInterface> ArcMaterial;

	/** Build collision for the arcs. Off by default: this is light, not an object. */
	UPROPERTY(EditAnywhere, Category = "Lightning")
	bool bBuildCollision = false;

	/** Start the discharge, from a random frame of the sequence. Restarts the clock. */
	UFUNCTION(BlueprintCallable, Category = "Lightning")
	void StartSequence();

	/** Stop the discharge and hide the arcs */
	UFUNCTION(BlueprintCallable, Category = "Lightning")
	void StopSequence();

	UFUNCTION(BlueprintPure, Category = "Lightning")
	bool IsSequencePlaying() const { return bPlaying; }

	UFUNCTION(BlueprintPure, Category = "Lightning")
	int32 GetSequenceFrameCount() const;

	UFUNCTION(BlueprintPure, Category = "Lightning")
	int32 GetCurrentFrame() const { return CurrentFrame; }

	/** Seconds one pass of the whole sequence takes, before PlaybackScale is applied */
	UFUNCTION(BlueprintPure, Category = "Lightning")
	float GetSequenceDuration() const;

protected:

	virtual void BeginPlay() override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

private:

	/** One frame's slice of the shared vertex and index blocks */
	struct FFrameSlice
	{
		int32 VertexCount = 0;
		int32 TriangleCount = 0;
		int32 VertexOffset = 0;
		int32 TriangleOffset = 0;
	};

	/** Reads one sequence file into the shared block that is currently ACTIVE.
	 *  Returns false when the file is missing or malformed. */
	static bool LoadSharedSequence();

	/** A whole bake: its frame table, the file bytes and where the two blocks start.
	 *  Two of these live in memory at once (hip-fire and aim), so switching between
	 *  them is a pointer swap instead of a 26 MB re-read on the right mouse button. */
	struct FLgtnSet
	{
		TArray<FFrameSlice> Frames;
		TArray<uint8> Bytes;
		int32 VertexStart = 0;
		int32 TriangleStart = 0;
		float FrameRate = 24.0f;
		bool bLoaded = false;
		FString Path;
	};

	/** Move the ACTIVE static block into a set, and back. The arrays are handed over,
	 *  not copied, so this is a few pointer swaps however big the bake is. */
	static void MoveActiveTo(FLgtnSet& Set);
	static void MoveSetToActive(FLgtnSet& Set);

	/** Read `RelPath` into `Set` without disturbing whichever set is active now */
	static bool LoadIntoSet(FLgtnSet& Set, const FString& RelPath);

	/** Make `Slot` the active one, at the same point in the loop */
	void ActivateSlot(int32 Slot);

	/** Builds one frame into the mesh section that is on screen */
	void ShowFrame(int32 FrameIndex);

	/** Every frame's layout. Static: the same file gives the same table to everybody. */
	static TArray<FFrameSlice> SharedFrames;

	/** The file exactly as written, kept whole so a frame is only ever a slice of it */
	static TArray<uint8> SharedBytes;

	/** Byte offsets of the first vertex and of the first index inside SharedBytes */
	static int32 SharedVertexStart;
	static int32 SharedTriangleStart;

	/** Authored frame rate of the sequence */
	static float SharedFrameRate;

	/** True once an attempt to read the file has been made, successfully or not */
	static bool bSharedLoadAttempted;

	/** Which bake the shared data currently holds; empty means the hip-fire one */
	static FString SharedLoadPath;

	/** The two resident bakes. Index 0 is hip fire, 1 is aim down sights. */
	static FLgtnSet Slots[2];

	/** Index of the slot whose data is currently in the ACTIVE block above */
	static int32 ActiveSlot;

	/** Scratch buffers handed to CreateMeshSection, kept so a play does not reallocate */
	TArray<FVector> DrawVertices;
	TArray<int32> DrawTriangles;

	/** Position inside the sequence, wrapped into [0, Duration) */
	float PlayTime = 0.0f;

	/** True between StartSequence and StopSequence */
	bool bPlaying = false;

	/** Frame currently built into the mesh section, or INDEX_NONE */
	int32 CurrentFrame = INDEX_NONE;

	/** The hip-fire path, remembered so switching back does not need the blueprint */
	FString HipSequenceFile;

	/** True while the aim sequence is the one installed */
	bool bAimVariant = false;
};
