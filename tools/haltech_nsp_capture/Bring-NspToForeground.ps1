<#
.SYNOPSIS
  Brings an already-running Haltech NSP window to the foreground, by PID.

.DESCRIPTION
  mcp__computer-use__open_application("Haltech NSP") was found (ADEF E2.3)
  to spawn a NEW process rather than focus an existing one. This script is
  the corrected, repository-controlled replacement: it never launches NSP,
  it only focuses a window that is already open, named by its process id
  (never hardcoded - pass -ProcessId explicitly, e.g. from
  (Get-Process NSP).Id for a single running instance).

.PARAMETER ProcessId
  The Windows process id of the already-running NSP instance to foreground.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Bring-NspToForeground.ps1 -ProcessId 21944
#>
param(
    [Parameter(Mandatory = $true)][int]$ProcessId
)

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class NspForeground {
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
}
"@ -Language CSharp

$proc = Get-Process -Id $ProcessId
$hwnd = [IntPtr]$proc.MainWindowHandle
if ($hwnd -eq [IntPtr]::Zero) {
    Write-Error "Process $ProcessId has no main window handle."
    exit 1
}
if ([NspForeground]::IsIconic($hwnd)) {
    [NspForeground]::ShowWindow($hwnd, 9) | Out-Null  # SW_RESTORE
}
[NspForeground]::SetForegroundWindow($hwnd) | Out-Null
Start-Sleep -Milliseconds 300
Write-Host "Brought hwnd=$hwnd (pid $ProcessId) to foreground."
