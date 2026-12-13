# GUI helper for the Houdini window (user allowed GUI control).
#   -Action state | focus | shot | keys | click | clip
#   -Arg is the key string / "x,y" / clipboard text; -Out the png path.
param(
    [string]$Action = "state",
    [string]$Arg = "",
    [string]$Out = "C:\Users\BH20250611\Desktop\Houdini_flash_files\gui.png"
)

Add-Type -AssemblyName System.Windows.Forms, System.Drawing, Microsoft.VisualBasic

if (-not ("G" -as [type])) {
    Add-Type @"
using System;
using System.Runtime.InteropServices;
public class G {
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, IntPtr e);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowTextW(IntPtr h, System.Text.StringBuilder s, int n);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
    public static string Title(IntPtr h) {
        var sb = new System.Text.StringBuilder(512);
        GetWindowTextW(h, sb, 512);
        return sb.ToString();
    }
    public static uint PidOf(IntPtr h) { uint p; GetWindowThreadProcessId(h, out p); return p; }
}
"@
}

function HoudiniProc {
    Get-Process houdini -ErrorAction SilentlyContinue | Sort-Object StartTime | Select-Object -First 1
}

function Activate-Houdini {
    param($hp)
    try { [Microsoft.VisualBasic.Interaction]::AppActivate($hp.Id) } catch { }
    Start-Sleep -Milliseconds 450
}

function Save-Shot([string]$path) {
    $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($b.X, $b.Y, 0, 0, $bmp.Size)
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
    return $path
}

switch ($Action) {
    "state" {
        $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
        $fg = [G]::GetForegroundWindow()
        $r = New-Object G+RECT
        [void][G]::GetWindowRect($fg, [ref]$r)
        "screen $($b.Width)x$($b.Height)"
        "foreground pid=$([G]::PidOf($fg)) rect=$($r.L),$($r.T),$($r.R),$($r.B) title=[$([G]::Title($fg))]"
        $hp = HoudiniProc
        if ($hp) { "houdini pid=$($hp.Id)" }
    }
    "focus" {
        $hp = HoudiniProc
        Activate-Houdini $hp
        $fg = [G]::GetForegroundWindow()
        "foreground now pid=$([G]::PidOf($fg)) title=[$([G]::Title($fg))]"
    }
    "shot" { Save-Shot $Out }
    "keys" {
        $hp = HoudiniProc
        Activate-Houdini $hp
        $fg = [G]::GetForegroundWindow()
        if ([G]::PidOf($fg) -ne [uint32]$hp.Id) { throw "Houdini does not own the foreground window" }
        [System.Windows.Forms.SendKeys]::SendWait($Arg)
        Start-Sleep -Milliseconds 700
        "sent [$Arg] -> [$([G]::Title([G]::GetForegroundWindow()))]"
    }
    "click" {
        $hp = HoudiniProc
        Activate-Houdini $hp
        $xy = $Arg.Split(",")
        [void][G]::SetCursorPos([int]$xy[0], [int]$xy[1])
        Start-Sleep -Milliseconds 150
        [G]::mouse_event(0x0002, 0, 0, 0, [IntPtr]::Zero)
        Start-Sleep -Milliseconds 70
        [G]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero)
        Start-Sleep -Milliseconds 500
        "clicked $($Arg) -> [$([G]::Title([G]::GetForegroundWindow()))]"
    }
    "wheel" {
        $hp = HoudiniProc
        Activate-Houdini $hp
        $xy = $Arg.Split(",")
        [void][G]::SetCursorPos([int]$xy[0], [int]$xy[1])
        Start-Sleep -Milliseconds 200
        for ($i = 0; $i -lt [int]$xy[2]; $i++) {
            [G]::mouse_event(0x0800, 0, 0, 120, [IntPtr]::Zero)
            Start-Sleep -Milliseconds 90
        }
        "wheel x$($xy[2]) at $($xy[0]),$($xy[1])"
    }
    "clip" { Set-Clipboard -Value $Arg; "clipboard set" }
    default { throw "unknown action $Action" }
}
