# Launch the game, hold the fire button, screenshot the result, then close it.
#   pwsh -File Tools\lightning\game.ps1 [-HoldSeconds 2] [-Tag run1]
param(
    [double]$HoldSeconds = 2.0,
    [string]$Tag = "run",
    [int]$WarmupSeconds = 25,
    [int]$BootTimeoutSeconds = 420
)

$ErrorActionPreference = "Stop"

$Project = "E:\UE_ArtEffect_Burn\UE_ArtEffect_Burn.uproject"
$Exe     = "D:\ue\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
$OutDir  = "E:\UE_ArtEffect_Burn\Tools\lightning\shots"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms

$sig = @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public class Win32L {
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT r);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, IntPtr e);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr p);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassNameW(IntPtr h, StringBuilder s, int n);

    public delegate bool EnumProc(IntPtr h, IntPtr p);

    public static List<string> ListWindows(uint wantPid) {
        var found = new List<string>();
        EnumWindows(delegate(IntPtr h, IntPtr p) {
            uint pid;
            GetWindowThreadProcessId(h, out pid);
            if (pid != wantPid) return true;
            if (!IsWindowVisible(h)) return true;
            var t = new StringBuilder(300);
            GetWindowTextW(h, t, 300);
            var c = new StringBuilder(300);
            GetClassNameW(h, c, 300);
            RECT r;
            GetWindowRect(h, out r);
            found.Add(((long)h).ToString() + "|" + c.ToString() + "|" + (r.Right - r.Left) + "x" + (r.Bottom - r.Top) + "|" + t.ToString());
            return true;
        }, IntPtr.Zero);
        return found;
    }
}
'@
if (-not ("Win32L" -as [type])) { Add-Type -TypeDefinition $sig }

$already = Get-Process -Name "UnrealEditor" -ErrorAction SilentlyContinue
if ($already) {
    Write-Host "An UnrealEditor is already running (pid $($already.Id -join ',')). Aborting so nothing is disturbed."
    exit 1
}

Write-Host "launching $Exe ..."
$proc = Start-Process -FilePath $Exe -ArgumentList @(
    "`"$Project`"", "-game", "-windowed", "-ResX=1600", "-ResY=900", "-nosplash", "-log"
) -PassThru
Write-Host "pid $($proc.Id)"

function Get-GameWindow([int]$procId, [int]$timeoutSec) {
    $deadline = (Get-Date).AddSeconds($timeoutSec)
    while ((Get-Date) -lt $deadline) {
        $p = Get-Process -Id $procId -ErrorAction SilentlyContinue
        if (-not $p) { Write-Host "process exited"; return $null }
        $list = [Win32L]::ListWindows([uint32]$procId)
        $best = $null
        $bestArea = 0
        foreach ($entry in $list) {
            $parts = $entry.Split('|')
            if ($parts[1] -eq "ConsoleWindowClass") { continue }
            $size = $parts[2].Split('x')
            $area = [int]$size[0] * [int]$size[1]
            if ($area -gt $bestArea) { $bestArea = $area; $best = $parts }
        }
        if ($best -and $bestArea -gt 640 * 360) {
            Write-Host "windows:"
            foreach ($entry in $list) { Write-Host "   $entry" }
            return [IntPtr][int64]$best[0]
        }
        Start-Sleep -Milliseconds 500
    }
    return $null
}

$hwnd = Get-GameWindow $proc.Id $BootTimeoutSeconds
if (-not $hwnd) { Write-Host "no window appeared"; try { $proc.Kill() } catch {}; exit 1 }

$sb = New-Object System.Text.StringBuilder 256
[void][Win32L]::GetWindowTextW($hwnd, $sb, 256)
Write-Host "window title: $($sb.ToString())  handle $hwnd"

Write-Host "warming up ${WarmupSeconds}s (map load + shader compile) ..."
Start-Sleep -Seconds $WarmupSeconds

function Save-Shot([string]$name) {
    $r = New-Object Win32L+RECT
    [void][Win32L]::GetWindowRect($hwnd, [ref]$r)
    $w = $r.Right - $r.Left
    $h = $r.Bottom - $r.Top
    if ($w -le 0 -or $h -le 0) { Write-Host "bad window rect"; return }
    $bmp = New-Object System.Drawing.Bitmap $w, $h
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($r.Left, $r.Top, 0, 0, (New-Object System.Drawing.Size $w, $h))
    $path = Join-Path $OutDir "$name.png"
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
    Write-Host "saved $path"
}

[void][Win32L]::ShowWindow($hwnd, 9)     # SW_RESTORE
[void][Win32L]::SetForegroundWindow($hwnd)
Start-Sleep -Milliseconds 700

function PressFire  { [Win32L]::mouse_event(0x0002, 0, 0, 0, [IntPtr]::Zero) }
function ReleaseFire { [Win32L]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero) }
function PressAim   { [Win32L]::mouse_event(0x0008, 0, 0, 0, [IntPtr]::Zero) }
function ReleaseAim { [Win32L]::mouse_event(0x0010, 0, 0, 0, [IntPtr]::Zero) }

[void][Win32L]::SetCursorPos(800, 450)
Start-Sleep -Milliseconds 300
Save-Shot "${Tag}_idle"

# two separate trigger pulls: each one should open on a different frame
foreach ($pull in 1..2) {
    [void][Win32L]::SetForegroundWindow($hwnd)
    PressFire
    Start-Sleep -Milliseconds 400
    Save-Shot "${Tag}_pull${pull}"
    Start-Sleep -Milliseconds 350
    ReleaseFire
    Save-Shot "${Tag}_off${pull}"
    Start-Sleep -Milliseconds 500
}

# one long hold, longer than the 6.67 s sequence, so it has to wrap while held
[void][Win32L]::SetForegroundWindow($hwnd)
PressFire
for ($i = 1; $i -le 7; $i++) {
    Start-Sleep -Milliseconds 1400
    Save-Shot "${Tag}_hold${i}"
}
ReleaseFire
Start-Sleep -Milliseconds 600
Save-Shot "${Tag}_released"

# aim down the sights with the trigger held: this is the second lightning bake
[void][Win32L]::SetForegroundWindow($hwnd)
PressAim
Start-Sleep -Milliseconds 900
Save-Shot "${Tag}_ads_idle"
PressFire
for ($i = 1; $i -le 4; $i++) {
    Start-Sleep -Milliseconds 1400
    Save-Shot "${Tag}_ads${i}"
}
ReleaseFire
Start-Sleep -Milliseconds 400
Save-Shot "${Tag}_ads_off"
ReleaseAim
Start-Sleep -Milliseconds 400

Write-Host "closing"
try { $proc.CloseMainWindow() | Out-Null } catch {}
Start-Sleep -Seconds 3
try { if (-not $proc.HasExited) { $proc.Kill() } } catch {}
Write-Host "done"
