// Copyright Epic Games, Inc. All Rights Reserved.

#include "LightningArcComponent.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

namespace LightningSequence
{
	/** File magic, so an unrelated file is rejected instead of being read as geometry */
	static const uint8 Magic[4] = { 'L', 'G', 'T', 'N' };

	/** Only version 1 exists so far */
	static const int32 Version = 1;

	/** Bytes of the fixed header: magic, version, frame count, frame rate, reserved */
	static const int32 HeaderBytes = 20;

	/** Bytes of one frame table entry */
	static const int32 FrameEntryBytes = 16;

	/** Bytes of one position and of one index */
	static const int32 VertexBytes = 12;
	static const int32 IndexBytes = 4;
}

TArray<ULightningArcComponent::FFrameSlice> ULightningArcComponent::SharedFrames;
TArray<uint8> ULightningArcComponent::SharedBytes;
int32 ULightningArcComponent::SharedVertexStart = 0;
int32 ULightningArcComponent::SharedTriangleStart = 0;
float ULightningArcComponent::SharedFrameRate = 24.0f;
FString ULightningArcComponent::SharedLoadPath;
ULightningArcComponent::FLgtnSet ULightningArcComponent::Slots[2];
int32 ULightningArcComponent::ActiveSlot = 0;
bool ULightningArcComponent::bSharedLoadAttempted = false;

void ULightningArcComponent::MoveActiveTo(FLgtnSet& Set)
{
	Set.Frames = MoveTemp(SharedFrames);
	Set.Bytes = MoveTemp(SharedBytes);
	Set.VertexStart = SharedVertexStart;
	Set.TriangleStart = SharedTriangleStart;
	Set.FrameRate = SharedFrameRate;
	Set.bLoaded = Set.Frames.Num() > 0 && Set.Bytes.Num() > 0;

	SharedFrames.Reset();
	SharedBytes.Reset();
	SharedVertexStart = 0;
	SharedTriangleStart = 0;
	SharedFrameRate = 24.0f;
}

void ULightningArcComponent::MoveSetToActive(FLgtnSet& Set)
{
	SharedFrames = MoveTemp(Set.Frames);
	SharedBytes = MoveTemp(Set.Bytes);
	SharedVertexStart = Set.VertexStart;
	SharedTriangleStart = Set.TriangleStart;
	SharedFrameRate = Set.FrameRate;

	Set.Frames.Reset();
	Set.Bytes.Reset();
}

bool ULightningArcComponent::LoadIntoSet(FLgtnSet& Set, const FString& RelPath)
{
	// park the active block so the loader can use it as scratch, then put it back
	FLgtnSet Scratch;
	MoveActiveTo(Scratch);

	bSharedLoadAttempted = false;
	SharedLoadPath = RelPath;
	const bool bOk = LoadSharedSequence();
	MoveActiveTo(Set);
	Set.Path = RelPath;

	MoveSetToActive(Scratch);
	return bOk;
}

ULightningArcComponent::ULightningArcComponent(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = true;

	SetCollisionProfileName(TEXT("NoCollision"));
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetGenerateOverlapEvents(false);
	SetCastShadow(false);
	SetVisibility(false);

	// the arcs ride on a gun that swings about: borrow the mesh they hang off rather
	// than recomputing their own bounds every frame, so they never cull out
	bUseAttachParentBound = true;

	// first person effect: it belongs to the player holding the weapon, not to the world
	bOnlyOwnerSee = true;
}

void ULightningArcComponent::BeginPlay()
{
	Super::BeginPlay();

	if (ArcMaterial)
	{
		SetMaterial(0, ArcMaterial);
	}

	// read the hip-fire bake before it is first needed, so the first shot does not hitch
	// the two bakes are addressed by fixed paths: driving the variant off the editable
	// SequenceFile property let a blueprint override decide which one was "hip"
	HipSequenceFile = TEXT("Lightning/UE_Lightning_160.lgtn");
	SequenceFile = HipSequenceFile;
	SharedLoadPath = HipSequenceFile;
	bSharedLoadAttempted = false;
	LoadSharedSequence();
	ActiveSlot = 0;
	Slots[0].bLoaded = false;
	Slots[1].bLoaded = false;

	SetVisibility(false);

	// nothing to advance until the trigger goes down
	SetComponentTickEnabled(false);

	// ALIGNMENT DIAGNOSTIC.  Where the arcs sit relative to the weapon has two inputs:
	// the numbers in the .lgtn (Houdini space) and this component's transform back to
	// the mesh.  Guessing either one has cost several passes, so both boxes are printed
	// in MESH space and the difference can be read off in one line.
	if (LoadSharedSequence() && SharedFrames.Num() > 0)
	{
		const FFrameSlice& Slice = SharedFrames[0];
		const uint8* Positions = SharedBytes.GetData() + SharedVertexStart
			+ Slice.VertexOffset * LightningSequence::VertexBytes;
		const FTransform Rel = GetRelativeTransform();
		FBox ArcBox(ForceInit);
		for (int32 Index = 0; Index < Slice.VertexCount; ++Index)
		{
			FVector3f Vertex;
			FMemory::Memcpy(&Vertex, Positions + Index * LightningSequence::VertexBytes, sizeof(FVector3f));
			ArcBox += Rel.TransformPosition(FVector(Vertex));
		}
		const FVector ArcMid = ArcBox.GetCenter();
		const FVector ArcExt = ArcBox.GetExtent();
		UE_LOG(LogTemp, Log,
			TEXT("[Lightning] rel transform loc=(%.2f %.2f %.2f) rot=(P %.2f Y %.2f R %.2f) scale=(%.3f %.3f %.3f)"),
			Rel.GetLocation().X, Rel.GetLocation().Y, Rel.GetLocation().Z,
			Rel.Rotator().Pitch, Rel.Rotator().Yaw, Rel.Rotator().Roll,
			Rel.GetScale3D().X, Rel.GetScale3D().Y, Rel.GetScale3D().Z);
		UE_LOG(LogTemp, Log,
			TEXT("[Lightning] frame0 in MESH space: mid=(%.2f %.2f %.2f) ext=(%.2f %.2f %.2f)"),
			ArcMid.X, ArcMid.Y, ArcMid.Z, ArcExt.X, ArcExt.Y, ArcExt.Z);
		if (const USkeletalMeshComponent* MeshComp = Cast<USkeletalMeshComponent>(GetAttachParent()))
		{
			if (const USkeletalMesh* MeshAsset = MeshComp->GetSkeletalMeshAsset())
			{
				const FBoxSphereBounds B = MeshAsset->GetBounds();
				UE_LOG(LogTemp, Log,
					TEXT("[Lightning] rifle mesh bounds: mid=(%.2f %.2f %.2f) ext=(%.2f %.2f %.2f)"),
					B.Origin.X, B.Origin.Y, B.Origin.Z, B.BoxExtent.X, B.BoxExtent.Y, B.BoxExtent.Z);
			}
		}
	}
}

void ULightningArcComponent::SetAimVariant(bool bAim)
{
	if (bAim == bAimVariant)
	{
		return;
	}

	if (HipSequenceFile.IsEmpty())
	{
		HipSequenceFile = TEXT("Lightning/UE_Lightning_160.lgtn");
	}

	bAimVariant = bAim;

	const int32 Want = bAim ? 1 : 0;
	const FString WantPath = bAim ? AimSequenceFile : HipSequenceFile;

	if (!Slots[Want].bLoaded)
	{
		// first time this variant is needed: the active block is parked inside
		// LoadIntoSet, so the other variant is left untouched
		if (!LoadIntoSet(Slots[Want], WantPath))
		{
			UE_LOG(LogTemp, Warning, TEXT("[Lightning] %s bake not available: %s"),
				bAim ? TEXT("aim") : TEXT("hip"), *WantPath);
			bAimVariant = !bAim;
			return;
		}
	}

	ActivateSlot(Want);
}

void ULightningArcComponent::ActivateSlot(int32 Slot)
{
	if (Slot == ActiveSlot || !Slots[Slot].bLoaded)
	{
		return;
	}

	// hand the active block back to its own slot, then bring the wanted one in
	MoveActiveTo(Slots[ActiveSlot]);
	MoveSetToActive(Slots[Slot]);
	ActiveSlot = Slot;

	// same point in the loop, different geometry: the discharge does not restart
	CurrentFrame = INDEX_NONE;
	if (bPlaying && SharedFrames.Num() > 0)
	{
		ShowFrame(FMath::Clamp(FMath::FloorToInt(PlayTime * SharedFrameRate), 0, SharedFrames.Num() - 1));
	}

	UE_LOG(LogTemp, Log, TEXT("[Lightning] slot %d (%s): %d frames, %.0f frames/s"),
		Slot, Slot == 0 ? TEXT("hip") : TEXT("aim"), SharedFrames.Num(), SharedFrameRate);
}

float ULightningArcComponent::GetSequenceDuration() const
{
	return SharedFrames.Num() / FMath::Max(SharedFrameRate, 1.0f);
}

int32 ULightningArcComponent::GetSequenceFrameCount() const
{
	return SharedFrames.Num();
}

bool ULightningArcComponent::LoadSharedSequence()
{
	if (bSharedLoadAttempted)
	{
		return SharedFrames.Num() > 0;
	}
	bSharedLoadAttempted = true;

	// the component that happens to ask first decides which file is loaded; every
	// weapon in the game plays the same discharge, so one path is all there is.
	// SetAimVariant() points this at the aim bake and reloads.
	const FString Request = SharedLoadPath.IsEmpty() ? FString(TEXT("Lightning/UE_Lightning_160.lgtn")) : SharedLoadPath;
	const FString FullPath = FPaths::ProjectContentDir() / Request;

	if (!FFileHelper::LoadFileToArray(SharedBytes, *FullPath))
	{
		UE_LOG(LogTemp, Warning, TEXT("[Lightning] sequence file not found: %s"), *FullPath);
		SharedBytes.Reset();
		return false;
	}

	const int32 Total = SharedBytes.Num();
	if (Total < LightningSequence::HeaderBytes || FMemory::Memcmp(SharedBytes.GetData(), LightningSequence::Magic, 4) != 0)
	{
		UE_LOG(LogTemp, Warning, TEXT("[Lightning] %s is not a lightning sequence"), *FullPath);
		SharedBytes.Reset();
		return false;
	}

	const uint8* Data = SharedBytes.GetData();
	int32 Cursor = 4;

	auto ReadUInt32 = [&](uint32& Out) -> bool
	{
		if (Cursor + 4 > Total)
		{
			return false;
		}
		FMemory::Memcpy(&Out, Data + Cursor, 4);
		Cursor += 4;
		return true;
	};

	// header: version, frame count, frame rate, reserved. All four words have to be
	// stepped over, or the frame table below is read four bytes out of place
	uint32 FileVersion = 0;
	uint32 FrameCount = 0;
	uint32 FrameRateBits = 0;
	uint32 Reserved = 0;
	if (!ReadUInt32(FileVersion) || !ReadUInt32(FrameCount) || !ReadUInt32(FrameRateBits) || !ReadUInt32(Reserved))
	{
		UE_LOG(LogTemp, Warning, TEXT("[Lightning] truncated header in %s"), *FullPath);
		SharedBytes.Reset();
		return false;
	}

	if (FileVersion != LightningSequence::Version || FrameCount == 0)
	{
		UE_LOG(LogTemp, Warning, TEXT("[Lightning] unsupported sequence version %u in %s"), FileVersion, *FullPath);
		SharedBytes.Reset();
		return false;
	}

	float FileFrameRate = 24.0f;
	FMemory::Memcpy(&FileFrameRate, &FrameRateBits, 4);
	check(Cursor == LightningSequence::HeaderBytes);

	if (Cursor + static_cast<int32>(FrameCount) * LightningSequence::FrameEntryBytes > Total)
	{
		UE_LOG(LogTemp, Warning, TEXT("[Lightning] truncated frame table in %s"), *FullPath);
		SharedBytes.Reset();
		return false;
	}

	SharedFrames.Reset(FrameCount);
	int32 TotalVertices = 0;
	int32 TotalTriangles = 0;
	for (uint32 Index = 0; Index < FrameCount; ++Index)
	{
		uint32 Values[4] = { 0, 0, 0, 0 };
		for (int32 Field = 0; Field < 4; ++Field)
		{
			if (!ReadUInt32(Values[Field]))
			{
				UE_LOG(LogTemp, Warning, TEXT("[Lightning] truncated frame entry in %s"), *FullPath);
				SharedFrames.Reset();
				SharedBytes.Reset();
				return false;
			}
		}

		FFrameSlice Slice;
		Slice.VertexCount = static_cast<int32>(Values[0]);
		Slice.TriangleCount = static_cast<int32>(Values[1]);
		Slice.VertexOffset = static_cast<int32>(Values[2]);
		Slice.TriangleOffset = static_cast<int32>(Values[3]);
		SharedFrames.Add(Slice);

		TotalVertices = FMath::Max(TotalVertices, Slice.VertexOffset + Slice.VertexCount);
		TotalTriangles = FMath::Max(TotalTriangles, Slice.TriangleOffset + Slice.TriangleCount);
	}

	SharedVertexStart = Cursor;
	SharedTriangleStart = Cursor + TotalVertices * LightningSequence::VertexBytes;

	const int64 Needed = static_cast<int64>(SharedTriangleStart)
		+ static_cast<int64>(TotalTriangles) * 3 * LightningSequence::IndexBytes;
	if (Needed > static_cast<int64>(Total))
	{
		UE_LOG(LogTemp, Warning, TEXT("[Lightning] %s holds %d bytes but the table needs %lld"),
			*FullPath, Total, Needed);
		SharedFrames.Reset();
		SharedBytes.Reset();
		return false;
	}

	// every index has to land inside its own frame: a table read one word out of place
	// still parses, and then draws triangles that span the whole effect as one flat sheet
	for (int32 Index = 0; Index < SharedFrames.Num(); ++Index)
	{
		const FFrameSlice& Slice = SharedFrames[Index];
		const uint8* Indices = Data + SharedTriangleStart + Slice.TriangleOffset * 3 * LightningSequence::IndexBytes;
		for (int32 Element = 0; Element < Slice.TriangleCount * 3; ++Element)
		{
			int32 VertexIndex = 0;
			FMemory::Memcpy(&VertexIndex, Indices + Element * LightningSequence::IndexBytes, sizeof(int32));
			if (VertexIndex < 0 || VertexIndex >= Slice.VertexCount)
			{
				UE_LOG(LogTemp, Warning,
					TEXT("[Lightning] frame %d index %d points at vertex %d of %d: sequence rejected"),
					Index, Element, VertexIndex, Slice.VertexCount);
				SharedFrames.Reset();
				SharedBytes.Reset();
				return false;
			}
		}
	}

	SharedFrameRate = (FileFrameRate > 0.5f) ? FileFrameRate : 24.0f;

	UE_LOG(LogTemp, Log, TEXT("[Lightning] %d frames, %d vertices, %d triangles, %.1f fps (%.2fs), %.1f MB"),
		SharedFrames.Num(), TotalVertices, TotalTriangles, SharedFrameRate,
		SharedFrames.Num() / SharedFrameRate, SharedBytes.Num() / (1024.0f * 1024.0f));

	return true;
}

void ULightningArcComponent::ShowFrame(int32 FrameIndex)
{
	if (!SharedFrames.IsValidIndex(FrameIndex) || SharedBytes.Num() == 0)
	{
		return;
	}

	const FFrameSlice& Slice = SharedFrames[FrameIndex];
	CurrentFrame = FrameIndex;

	const uint8* Positions = SharedBytes.GetData() + SharedVertexStart
		+ Slice.VertexOffset * LightningSequence::VertexBytes;

	DrawVertices.Reset(Slice.VertexCount);
	for (int32 Index = 0; Index < Slice.VertexCount; ++Index)
	{
		FVector3f Vertex;
		FMemory::Memcpy(&Vertex, Positions + Index * LightningSequence::VertexBytes, sizeof(FVector3f));
		DrawVertices.Add(FVector(Vertex.X, Vertex.Y, Vertex.Z));
	}

	const uint8* Indices = SharedBytes.GetData() + SharedTriangleStart
		+ Slice.TriangleOffset * 3 * LightningSequence::IndexBytes;

	DrawTriangles.Reset(Slice.TriangleCount * 3);
	for (int32 Index = 0; Index < Slice.TriangleCount * 3; ++Index)
	{
		int32 VertexIndex = 0;
		FMemory::Memcpy(&VertexIndex, Indices + Index * LightningSequence::IndexBytes, sizeof(int32));
		DrawTriangles.Add(VertexIndex);
	}

	// the material is unlit and samples no texture, so only positions and triangles are
	// sent: normals, UVs, colours and tangents stay empty and those vertex streams are
	// skipped entirely by the procedural mesh path
	CreateMeshSection(0, DrawVertices, DrawTriangles,
		TArray<FVector>(), TArray<FVector2D>(), TArray<FColor>(), TArray<FProcMeshTangent>(),
		bBuildCollision);

	SetVisibility(true);
}

void ULightningArcComponent::StartSequence()
{
	if (!LoadSharedSequence() || SharedFrames.Num() == 0)
	{
		return;
	}

	const float Duration = SharedFrames.Num() / FMath::Max(SharedFrameRate, 1.0f);

	// a random point in the same 160 frames, so no two trigger pulls open on the same shape
	PlayTime = bRandomStart ? FMath::FRand() * Duration : 0.0f;
	bPlaying = true;

	// Look-dev diagnostic: the arcs are baked around the weapon in the weapon mesh's
	// own axes, so which side of the barrel the player can actually see depends on
	// where the eye sits in that space.  Guessing it from screenshots cost several
	// passes; print it once per trigger pull instead.  Houdini axes are
	// (H_x, H_y, H_z) = (-X, Z, Y) of these numbers, in metres.
	if (const UWorld* World = GetWorld())
	{
		if (const APlayerController* PC = World->GetFirstPlayerController())
		{
			if (PC->PlayerCameraManager)
			{
				const USceneComponent* Parent = GetAttachParent();
				const FVector EyeLocal = Parent
					? Parent->GetComponentTransform().InverseTransformPosition(
						PC->PlayerCameraManager->GetCameraLocation())
					: FVector::ZeroVector;
				UE_LOG(LogTemp, Log,
					TEXT("[Lightning] eye in mesh space: X=%.2f Y=%.2f Z=%.2f cm (parent %s)"),
					EyeLocal.X, EyeLocal.Y, EyeLocal.Z,
					Parent ? *Parent->GetName() : TEXT("none"));
			}
		}
	}

	CurrentFrame = INDEX_NONE;
	ShowFrame(FMath::Clamp(FMath::FloorToInt(PlayTime * SharedFrameRate), 0, SharedFrames.Num() - 1));

	UE_LOG(LogTemp, Log, TEXT("[Lightning] discharge starts on frame %d of %d (t = %.2fs of %.2fs, %.0f frames/s)"),
		CurrentFrame, SharedFrames.Num(), PlayTime, Duration, SharedFrameRate * PlaybackScale);

	SetComponentTickEnabled(true);
}

void ULightningArcComponent::StopSequence()
{
	bPlaying = false;
	SetVisibility(false);
	SetComponentTickEnabled(false);
}

void ULightningArcComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	if (!bPlaying || SharedFrames.Num() == 0)
	{
		return;
	}

	const float Rate = FMath::Max(SharedFrameRate, 1.0f);
	const float Duration = SharedFrames.Num() / Rate;

	// wrapped here rather than by the engine, which is what keeps the loop seamless
	// whichever frame the discharge started on. Wrapping is detected on the time rather
	// than on the frame index, because above 1x a single tick can step over the end
	float Unwrapped = PlayTime + DeltaTime * FMath::Max(PlaybackScale, 0.05f);
	if (Unwrapped >= Duration)
	{
		Unwrapped = FMath::Fmod(Unwrapped, Duration);

		// one full pass of the 160 frames finished with the trigger still down
		UE_LOG(LogTemp, Log, TEXT("[Lightning] sequence wrapped, one pass takes %.2fs (%.0f frames/s)"),
			Duration / FMath::Max(PlaybackScale, 0.05f), Rate * PlaybackScale);
	}
	PlayTime = Unwrapped;

	const int32 FrameIndex = FMath::Clamp(FMath::FloorToInt(PlayTime * Rate), 0, SharedFrames.Num() - 1);

	// the game ticks faster than the sequence at 1x and slower at 10x: only rebuild the
	// mesh section when the frame actually changed
	if (FrameIndex != CurrentFrame)
	{
		ShowFrame(FrameIndex);
	}
}
