param(
    [string]$TitleMatch = "Houdini Apprentice",
    [string]$Out = "E:\UE_ArtEffect_Burn\houdini_flash_tools\houdini_shot.png",
    [int]$MaxWidth = 1500
)
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class HW {
    public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr lParam);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
    [DllImport("user32.dll", CharSet=CharSet.Unicode, EntryPoint="GetWindowTextW")] public static extern int GetWindowTextW(IntPtr hWnd, StringBuilder s, int n);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int n);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT r);
    public struct RECT { public int Left, Top, Right, Bottom; }
    public static IntPtr Found = IntPtr.Zero;
    public static int Find(uint pid, string match) {
        Found = IntPtr.Zero;
        EnumWindows(delegate(IntPtr h, IntPtr lp) {
            uint p; GetWindowThreadProcessId(h, out p);
            if (p != pid) return true;
            if (!IsWindowVisible(h)) return true;
            StringBuilder sb = new StringBuilder(512);
            GetWindowTextW(h, sb, sb.Capacity);
            if (sb.ToString().IndexOf(match, StringComparison.OrdinalIgnoreCase) >= 0) { Found = h; return false; }
            return true;
        }, IntPtr.Zero);
        return Found == IntPtr.Zero ? 0 : 1;
    }
    public static string TitleOf(IntPtr h) {
        StringBuilder sb = new StringBuilder(512);
        GetWindowTextW(h, sb, sb.Capacity);
        return sb.ToString();
    }
}
"@

$proc = Get-Process houdini -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $proc) { Write-Output "ABORT: houdini not running"; exit 1 }
$pidH = [uint32]$proc.Id
if ([HW]::Find($pidH, $TitleMatch) -ne 1) { Write-Output "ABORT: main window not found"; exit 2 }

$hwnd = [HW]::Found
Write-Output ("window: " + [HW]::TitleOf($hwnd))
[HW]::ShowWindow($hwnd, 3) | Out-Null   # maximize
Start-Sleep -Milliseconds 300
[HW]::SetForegroundWindow($hwnd) | Out-Null
Start-Sleep -Milliseconds 900
$fg = [HW]::GetForegroundWindow()
Write-Output ("foreground now: " + [HW]::TitleOf($fg))

$r = New-Object HW+RECT
[HW]::GetWindowRect($hwnd, [ref]$r) | Out-Null
$w = $r.Right - $r.Left
$h = $r.Bottom - $r.Top
$bmp = New-Object System.Drawing.Bitmap($w, $h)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($r.Left, $r.Top, 0, 0, $bmp.Size)
$g.Dispose()
if ($bmp.Width -gt $MaxWidth) {
    $nh = [int]([double]$bmp.Height * $MaxWidth / $bmp.Width)
    $small = New-Object System.Drawing.Bitmap($MaxWidth, $nh)
    $gg = [System.Drawing.Graphics]::FromImage($small)
    $gg.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $gg.DrawImage($bmp, 0, 0, $MaxWidth, $nh)
    $gg.Dispose()
    $bmp.Dispose()
    $bmp = $small
}
$bmp.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png)
Write-Output ("saved " + $Out + " " + $bmp.Width + "x" + $bmp.Height)
$bmp.Dispose()
