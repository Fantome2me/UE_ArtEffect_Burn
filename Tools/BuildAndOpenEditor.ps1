# Build the editor target, then open the editor when - and only when - the build succeeded.
# Usage:  pwsh -File Tools\BuildAndOpenEditor.ps1
$ErrorActionPreference = "Stop"

$Project  = "E:\UE_ArtEffect_Burn\UE_ArtEffect_Burn.uproject"
$BuildBat = "D:\ue\UE_5.8\Engine\Build\BatchFiles\Build.bat"
$EditorExe = "D:\ue\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"

$already = Get-Process UnrealEditor -ErrorAction SilentlyContinue
if ($already) {
    Write-Host "Editor is already running (pid $($already.Id -join ',')), not opening another one."
    exit 1
}

Write-Host "Building UE_ArtEffect_BurnEditor ..."
& $BuildBat UE_ArtEffect_BurnEditor Win64 Development -Project="$Project" -WaitMutex -FromMsBuild
$code = $LASTEXITCODE

if ($code -ne 0) {
    Write-Host "Build failed (exit $code). The editor was not opened."
    exit $code
}

Write-Host "Build succeeded. Opening the editor ..."
Start-Process -FilePath $EditorExe -ArgumentList "`"$Project`""
Write-Host "Editor launched."
exit 0
