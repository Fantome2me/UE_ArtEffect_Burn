param(
    [Parameter(Mandatory = $true)][string]$PyFile,
    [string]$ShellMatch = "Python Shell",
    [string]$MainMatch = "Houdini Apprentice"
)
# Guarded injection into the Houdini Python Shell.
# Every keystroke batch is preceded by a check that the foreground window belongs
# to the Houdini process, because an earlier blind paste landed in Unreal's
# Save-As dialog.
Add-Type -AssemblyName System.Windows.Forms
Add-Type -TypeDefinition @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class Inj {
    public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr lParam);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
    [DllImport("user32.dll", CharSet=CharSet.Unicode, EntryPoint="GetWindowTextW")] public static extern int GetWindowTextW(IntPtr hWnd, StringBuilder s, int n);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int cmd);
    [DllImport("user32.dll")] public static extern void SwitchToThisWindow(IntPtr hWnd, bool alt);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
    [DllImport("user32.dll")] public static extern int GetSystemMetrics(int idx);
    // The Python Shell pane can be restored mostly below the bottom of the screen
    // (it was at y 1295..1674 on a 1440-tall desktop), so a click on its client
    // area lands on whatever window happens to be there. Park it on screen first.
    public static void Place(IntPtr h, int x, int y, int w, int ht) {
        if (GetSystemMetrics(1) < y + ht) { y = Math.Max(20, GetSystemMetrics(1) - ht - 40); }
        if (GetSystemMetrics(0) < x + w) { x = Math.Max(20, GetSystemMetrics(0) - w - 40); }
        SetWindowPos(h, IntPtr.Zero, x, y, w, ht, 0x0004u | 0x0040u);
        System.Threading.Thread.Sleep(120);
    }
    public static void Key(byte vk, bool up) { keybd_event(vk, 0, up ? 2u : 0u, IntPtr.Zero); }
    // Windows refuses SetForegroundWindow from a process that is not already in
    // front. A synthetic ALT tap hands the caller foreground rights, which is what
    // every "focus window" utility relies on.
    public static bool Force(IntPtr h, uint pid) {
        ShowWindow(h, 9);
        SwitchToThisWindow(h, true);
        System.Threading.Thread.Sleep(220);
        if (PidOf(GetForegroundWindow()) == pid) { return true; }
        Key(0x12, false); Key(0x12, true);
        System.Threading.Thread.Sleep(60);
        SwitchToThisWindow(h, true);
        SetForegroundWindow(h);
        BringWindowToTop(h);
        System.Threading.Thread.Sleep(260);
        return PidOf(GetForegroundWindow()) == pid;
    }
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr hWnd, out RECT r);
    [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr hWnd, ref POINT p);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, int e);
    [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, IntPtr extra);
    public struct RECT { public int Left, Top, Right, Bottom; }
    public struct POINT { public int X, Y; }
    public static IntPtr Find(uint pid, string match) {
        IntPtr found = IntPtr.Zero;
        EnumWindows(delegate(IntPtr h, IntPtr lp) {
            uint p; GetWindowThreadProcessId(h, out p);
            if (p != pid) return true;
            if (!IsWindowVisible(h)) return true;
            StringBuilder sb = new StringBuilder(512);
            GetWindowTextW(h, sb, sb.Capacity);
            if (sb.ToString().IndexOf(match, StringComparison.OrdinalIgnoreCase) >= 0) { found = h; return false; }
            return true;
        }, IntPtr.Zero);
        return found;
    }
    public static uint PidOf(IntPtr h) { uint p; GetWindowThreadProcessId(h, out p); return p; }
    public static string TitleOf(IntPtr h) { StringBuilder sb = new StringBuilder(512); GetWindowTextW(h, sb, sb.Capacity); return sb.ToString(); }
    public static void AltShiftP() {
        keybd_event(0x12, 0, 0, IntPtr.Zero);      // alt down
        keybd_event(0x10, 0, 0, IntPtr.Zero);      // shift down
        keybd_event(0x50, 0, 0, IntPtr.Zero);      // P down
        System.Threading.Thread.Sleep(60);
        keybd_event(0x50, 0, 2, IntPtr.Zero);
        keybd_event(0x10, 0, 2, IntPtr.Zero);
        keybd_event(0x12, 0, 2, IntPtr.Zero);
    }
}
"@

$proc = Get-Process houdini -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $proc) { Write-Output "ABORT: houdini not running"; exit 1 }
$hpid = [uint32]$proc.Id

$main = [Inj]::Find($hpid, $MainMatch)
if ($main -eq [IntPtr]::Zero) { Write-Output "ABORT: main window not found"; exit 2 }

$shell = [Inj]::Find($hpid, $ShellMatch)
if ($shell -eq [IntPtr]::Zero) {
    Write-Output "Python Shell not open, sending Alt+Shift+P"
    if (-not [Inj]::Force($main, $hpid)) { Write-Output "ABORT: cannot focus houdini"; exit 3 }
    [Inj]::AltShiftP()
    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Milliseconds 1000
        $shell = [Inj]::Find($hpid, $ShellMatch)
        if ($shell -ne [IntPtr]::Zero) { Write-Output ("Python Shell appeared after " + ($i + 1) + "s"); break }
    }
}
if ($shell -eq [IntPtr]::Zero) { Write-Output "ABORT: Python Shell pane unavailable"; exit 4 }

[Inj]::Place($shell, 200, 160, 860, 560)
$shell = [Inj]::Find($hpid, $ShellMatch)
if ($shell -eq [IntPtr]::Zero) { Write-Output "ABORT: Python Shell lost after move"; exit 4 }

$focused = $false
for ($t = 0; $t -lt 6; $t++) {
    if ([Inj]::Force($shell, $hpid)) { $focused = $true; break }
    Start-Sleep -Milliseconds 400
}
if (-not $focused) {
    Write-Output ("ABORT: foreground is '" + [Inj]::TitleOf([Inj]::GetForegroundWindow()) + "'")
    exit 5
}

$r = New-Object Inj+RECT
[Inj]::GetClientRect($shell, [ref]$r) | Out-Null
$p = New-Object Inj+POINT
$p.X = 160
$p.Y = $r.Bottom - 26
[Inj]::ClientToScreen($shell, [ref]$p) | Out-Null
[Inj]::SetCursorPos($p.X, $p.Y) | Out-Null
Start-Sleep -Milliseconds 250
[Inj]::mouse_event(0x0002, 0, 0, 0, 0)
Start-Sleep -Milliseconds 70
[Inj]::mouse_event(0x0004, 0, 0, 0, 0)
Start-Sleep -Milliseconds 500
if ([Inj]::PidOf([Inj]::GetForegroundWindow()) -ne $hpid) {
    Write-Output ("ABORT before paste: foreground is '" + [Inj]::TitleOf([Inj]::GetForegroundWindow()) + "'")
    exit 6
}

$cmd = "exec(open(r'" + $PyFile + "').read())"
Set-Clipboard -Value $cmd
[System.Windows.Forms.SendKeys]::SendWait("^v")
Start-Sleep -Milliseconds 900
[System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
Start-Sleep -Milliseconds 1500
[System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
Write-Output ("OK sent to '" + [Inj]::TitleOf($shell) + "': " + $cmd)
