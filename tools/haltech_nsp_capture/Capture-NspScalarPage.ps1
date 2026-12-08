<#
.SYNOPSIS
  Captures a non-table NSP settings page's scalar fields, enumerations and
  checkboxes via Windows UI Automation - no clipboard copy at all, since
  (ADEF E2.3 continuation, REPORT.md sec15.2) these controls are directly
  UI-Automation-readable: an Edit's ValuePattern.Value is its current text,
  a ComboBox's ValuePattern.Value is already the resolved DISPLAY STRING
  (not a numeric code), and a CheckBox exposes its state via TogglePattern.

.DESCRIPTION
  Unlike Capture-NspTable.ps1, this never touches the clipboard or sends a
  mouse click - every value comes from reading automation properties on
  controls already on screen. Only controls with a non-empty Name are
  captured (NSP's own labelled fields); an anonymous control (e.g. the nav
  tree's own search box, which is a sibling Edit elsewhere in the window,
  or the Engine Geometry per-cylinder grid's unlabelled cells, whose
  meaning comes from a separate adjacent Text element instead of its own
  Name - not yet handled by this script) is left out rather than guessed
  at, keeping this reader honest about its own scope.

  E2.5's 2026-12-08 instruction (priority 2) asks to "integrate focus
  verification into the actual navigation and capture scripts" rather than
  relying only on a separate diagnostic (Confirm-NspFocus.ps1, still kept
  as a standalone tool). This script never clicks, but it is always called
  right after a navigation click done elsewhere (computer-use or an
  operator) - a stale or wrong-window read is exactly as misleading here as
  a wrong-window click would be elsewhere, so it independently verifies via
  GetForegroundWindow/GetWindowThreadProcessId that the requested NSP
  window actually is the OS foreground window before reading anything, not
  only after SetForegroundWindow is called.

.PARAMETER ProcessId
  The Windows process id of the running NSP instance.

.PARAMETER ExpectedPageSubstring
  Text that must appear in NSP's own active-page description.

.PARAMETER OutFile
  Where to write the captured snapshot, as JSON
  (format: haltech_nsp_scalar_page_snapshot).

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Capture-NspScalarPage.ps1 `
      -ProcessId 21944 -ExpectedPageSubstring "Transient Throttle - Overall Correction" `
      -OutFile "local\haltech-nsp\maserati\transient-overall-correction.scalarpage.json"
#>
param(
    [Parameter(Mandatory = $true)][int]$ProcessId,
    [Parameter(Mandatory = $true)][string]$ExpectedPageSubstring,
    [Parameter(Mandatory = $true)][string]$OutFile
)

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class NspScalarForeground {
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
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

$proc = Get-Process -Id $ProcessId
$hwnd = [IntPtr]$proc.MainWindowHandle
if ($hwnd -eq [IntPtr]::Zero) { Write-Error "Process $ProcessId has no main window handle."; exit 1 }
if ([NspScalarForeground]::IsIconic($hwnd)) { [NspScalarForeground]::ShowWindow($hwnd, 9) | Out-Null }
[NspScalarForeground]::SetForegroundWindow($hwnd) | Out-Null
Start-Sleep -Milliseconds 300

$fgHwnd = [NspScalarForeground]::GetForegroundWindow()
$fgPid = 0
[void][NspScalarForeground]::GetWindowThreadProcessId($fgHwnd, [ref]$fgPid)
if ($fgPid -ne $ProcessId) {
    Write-Error "FOCUS MISMATCH: requested process $ProcessId does not have OS focus after SetForegroundWindow (foreground pid is $fgPid). Refusing to read field values from a window that is not actually focused - SetForegroundWindow can silently fail (Windows focus-stealing prevention); see REPORT.md sec25.15 for the incident this guards against."
    exit 4
}

$root = [System.Windows.Automation.AutomationElement]::FromHandle($hwnd)

$pageText = Get-NspActivePageText -Root $root
if ($null -eq $pageText -or $pageText -notlike "*$ExpectedPageSubstring*") {
    Write-Error "ACTIVE PAGE MISMATCH: expected to contain '$ExpectedPageSubstring', got '$pageText'"
    exit 2
}

$fields = New-Object System.Collections.Generic.List[object]

$editCond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Edit)
foreach ($el in $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $editCond)) {
    $name = $el.Current.Name
    if ([string]::IsNullOrWhiteSpace($name)) { continue }
    $vp = $el.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
    $fields.Add([ordered]@{ label = $name; controlType = "Edit"; value = $vp.Current.Value })
}

$comboCond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::ComboBox)
foreach ($el in $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $comboCond)) {
    $name = $el.Current.Name
    if ([string]::IsNullOrWhiteSpace($name)) { continue }
    $vp = $el.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
    $fields.Add([ordered]@{ label = $name; controlType = "ComboBox"; value = $vp.Current.Value })
}

$checkCond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::CheckBox)
foreach ($el in $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $checkCond)) {
    $name = $el.Current.Name
    if ([string]::IsNullOrWhiteSpace($name)) { continue }
    $tp = $el.GetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern)
    $fields.Add([ordered]@{ label = $name; controlType = "CheckBox"; toggleState = $tp.Current.ToggleState.ToString() })
}

if ($fields.Count -eq 0) {
    Write-Error "No labelled Edit/ComboBox/CheckBox controls found on this page."
    exit 3
}

$snapshot = [ordered]@{
    format = "haltech_nsp_scalar_page_snapshot"
    page = $pageText
    fields = $fields
}
$json = $snapshot | ConvertTo-Json -Depth 6
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($OutFile, $json, $utf8NoBom)
Write-Host "OK: '$ExpectedPageSubstring' -> $OutFile ($($fields.Count) labelled field(s))"
