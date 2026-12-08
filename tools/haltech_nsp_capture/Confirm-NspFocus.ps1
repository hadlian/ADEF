<#
.SYNOPSIS
  Read-only pre-click safety check (E2.5 priority 6, 2026-12-08 instruction
  item 6: "Strengthen capture safety so navigation cannot inadvertently
  modify configuration settings. Verify that the intended NSP window has
  focus before issuing input.").

.DESCRIPTION
  Does nothing but read state - no click, no key, no clipboard touch. Meant
  to be called by the operator/agent immediately before any computer-use
  click into the NSP window, and again after, as a guard against two
  concrete incidents already seen in this project:

    1. mcp__computer-use__open_application spawning a SECOND NSP instance
       when a map was already loaded but NSP wasn't OS-focused (REPORT.md
       sec25.15) - a click can land on the wrong window entirely if the
       intended one isn't actually foreground.
    2. The "Ignition Tuning - Corrections" (and, from E2.3, "Lambda
       Corrections") OVERVIEW pages, where each row's enable-radio AND its
       label text share one clickable CheckBox control - clicking the row
       to "navigate" to a correction actually toggles whether it's enabled
       (REPORT.md sec25.13). These overview pages are identifiable by the
       active-page text ending in "- Corrections" with nothing after it
       (a specific leaf, e.g. "Fuel Tuning - Corrections - Post Start
       Correction", has more after "Corrections" and is safe).

  Reports: whether the NSP window (by -ProcessId) is actually the OS
  foreground window right now, the active-page text NSP itself reports,
  and whether that text matches the known overview-page risk pattern. Exit
  code is non-zero if focus is wrong, so a script-driven capture sequence
  can abort before sending any input rather than clicking blind.

.PARAMETER ProcessId
  The Windows process id of the NSP instance that should have focus.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Confirm-NspFocus.ps1 -ProcessId 21944
#>
param(
    [Parameter(Mandatory = $true)][int]$ProcessId
)

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class NspFocusCheck {
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
}
"@ -Language CSharp

function Get-NspActivePageText {
    param([System.Windows.Automation.AutomationElement]$Root)
    $cond = New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
        [System.Windows.Automation.ControlType]::Document)
    $doc = $Root.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $cond)
    if ($null -eq $doc) { return $null }
    $vp = $doc.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
    return $vp.Current.Value
}

$proc = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
if ($null -eq $proc) {
    Write-Error "No process with id $ProcessId is running."
    exit 1
}
$hwnd = [IntPtr]$proc.MainWindowHandle
if ($hwnd -eq [IntPtr]::Zero) {
    Write-Error "Process $ProcessId has no main window handle."
    exit 1
}

$fgHwnd = [NspFocusCheck]::GetForegroundWindow()
$fgPid = 0
[void][NspFocusCheck]::GetWindowThreadProcessId($fgHwnd, [ref]$fgPid)
$hasFocus = ($fgPid -eq $ProcessId)

$root = [System.Windows.Automation.AutomationElement]::FromHandle($hwnd)
$pageText = Get-NspActivePageText -Root $root

$isOverviewPage = $false
if ($null -ne $pageText) {
    $trimmed = $pageText.Trim()
    if ($trimmed -match '- Corrections\s*$' -or $trimmed -match '^Lambda Corrections\s*$') {
        $isOverviewPage = $true
    }
}

$result = [ordered]@{
    requestedProcessId  = $ProcessId
    foregroundProcessId = $fgPid
    hasFocus            = $hasFocus
    activePage          = $pageText
    isOverviewPage      = $isOverviewPage
}
$result | ConvertTo-Json -Compress | Write-Host

if (-not $hasFocus) {
    Write-Error "FOCUS MISMATCH: requested process $ProcessId does not have OS focus (foreground pid is $fgPid). Do not send clicks/keys until this is fixed, e.g. via Bring-NspToForeground.ps1."
    exit 2
}
if ($isOverviewPage) {
    Write-Error "OVERVIEW-PAGE RISK: active page '$pageText' looks like a composite overview page where a row click toggles enabled state rather than navigating (REPORT.md sec25.13/25.15). Use Search-NspTree.ps1 to reach the specific leaf page instead of clicking a row here."
    exit 3
}
exit 0
