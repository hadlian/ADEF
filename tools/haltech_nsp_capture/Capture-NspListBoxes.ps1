<#
.SYNOPSIS
  Captures every channel-list Table's contents on the current NSP page into
  a canonical JSON snapshot, via Windows UI Automation - no click, no
  clipboard (E2.5 priority 1/4, 2026-12-08 instruction: "Integrate the new
  ListBox extraction capability into the production capture workflow and
  canonical output, with regression tests" plus "reliable field-label
  attribution").

.DESCRIPTION
  Investigated first (Probe-NspControlTypes.ps1, Probe-NspListItemParents.ps1,
  Probe-NspListLabels.ps1, all still kept as read-only diagnostics, not
  removed): NSP's Datalog page channel lists are NOT exposed as
  ControlType.List (none exists anywhere in the window's automation tree) -
  each ListItem's actual immediate parent is an UNNAMED ControlType.Table,
  and no UI Automation Text element names "Available Channels" or "Channels
  in Group N" directly (the per-group "N / 20 Channels" count label is the
  only nearby Text this page exposes). This script turns that finding into
  a production capture, like Capture-NspTable.ps1 and
  Capture-NspScalarPage.ps1 before it:

    1. Foreground the NSP window by PID (never spawns a new instance, same
       as the other two capture scripts).
    2. Read the active-page panel and require it to contain
       -ExpectedPageSubstring BEFORE reading anything - refuses to capture
       the wrong page silently.
    3. Find every ListItem under the window, walk each to its real parent
       (Table), and group items by parent identity - exactly
       Capture-NspListBoxes.ps1's prior (diagnostic-only) logic.
    4. Label each group by position, left-to-right (NSP's own layout
       convention on every multi-list page seen so far): the LEFTMOST
       group is "Available Channels" (always the source list, always far
       larger than any target group); each remaining group, in left-to-
       right order, is "Channels in Group N" (N = 1, 2, 3...). This is a
       documented heuristic, not a discovered UI Automation Name, and is
       recorded as such in the output ("labelMethod": "position") rather
       than presented as if NSP itself provided it.
    5. Attach each group's nearest-by-X "N / M Channels" Text label, where
       one exists, as an independent cross-check ("countLabel") - a group
       whose item count disagrees with its own on-screen counter is a
       capture bug, not a silent mismatch; this script does not currently
       hard-fail on a mismatch (counters were not observed on every page
       this control type might appear on) but records both numbers so a
       caller can compare them.
    6. Read the active-page panel AGAIN and require the same substring -
       same page-identity discipline as the other two capture scripts.
    7. Write a canonical "haltech_nsp_listbox_snapshot" JSON file.

  A list group with zero items (an empty "Channels in Group" list, e.g. an
  unused log group) has no ListItem at all and so cannot appear in the
  output - documented, not silently absorbed: `groups` only lists what has
  at least one item, and a caller comparing against NSP's own on-screen
  "0 / 20 Channels" text should expect that group's absence here to mean
  exactly zero, not a missed read.

.PARAMETER ProcessId
  The Windows process id of the running NSP instance.

.PARAMETER ExpectedPageSubstring
  Text that must appear in NSP's own active-page description both before
  and after the read (e.g. "Datalog").

.PARAMETER OutFile
  Where to write the captured snapshot, as JSON
  (format: haltech_nsp_listbox_snapshot).

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Capture-NspListBoxes.ps1 `
      -ProcessId 44076 -ExpectedPageSubstring "Datalog" `
      -OutFile "local\haltech-nsp\fp-miata\datalog-channel-lists.listbox.json"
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
public static class NspListboxForeground {
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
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
if ([NspListboxForeground]::IsIconic($hwnd)) { [NspListboxForeground]::ShowWindow($hwnd, 9) | Out-Null }
[NspListboxForeground]::SetForegroundWindow($hwnd) | Out-Null
Start-Sleep -Milliseconds 300

$root = [System.Windows.Automation.AutomationElement]::FromHandle($hwnd)

$pageBefore = Get-NspActivePageText -Root $root
if ($null -eq $pageBefore -or $pageBefore -notlike "*$ExpectedPageSubstring*") {
    Write-Error "ACTIVE PAGE MISMATCH before read: expected to contain '$ExpectedPageSubstring', got '$pageBefore'"
    exit 2
}

$itemCond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
    [System.Windows.Automation.ControlType]::ListItem)
$items = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $itemCond)

if ($items.Count -eq 0) {
    Write-Error "No ListItem elements found on this page - nothing to capture."
    exit 3
}

$walker = [System.Windows.Automation.TreeWalker]::RawViewWalker
$groups = New-Object System.Collections.Generic.Dictionary"[String,Object]"
$order = New-Object System.Collections.Generic.List[string]

foreach ($it in $items) {
    $parent = $walker.GetParent($it)
    if ($null -eq $parent) { continue }
    $rect = $parent.Current.BoundingRectangle
    $key = "$([int]$rect.X),$([int]$rect.Y)"
    if (-not $groups.ContainsKey($key)) {
        $groups[$key] = [ordered]@{
            x     = [int]$rect.X
            y     = [int]$rect.Y
            items = New-Object System.Collections.Generic.List[string]
        }
        $order.Add($key)
    }
    $groups[$key]["items"].Add($it.Current.Name)
}

# Nearest-by-X "N / M Channels" count labels, for cross-checking group counts.
$textCond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
    [System.Windows.Automation.ControlType]::Text)
$counters = @()
foreach ($t in $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $textCond)) {
    if ($t.Current.Name -match '^\d+\s*/\s*\d+\s+Channels$') {
        $counters += [pscustomobject]@{ x = [int]$t.Current.BoundingRectangle.X; text = $t.Current.Name }
    }
}

$sortedKeys = $order | Sort-Object { $groups[$_]["x"] }
$groupsOut = New-Object System.Collections.Generic.List[object]
$groupIndex = 0
foreach ($key in $sortedKeys) {
    $g = $groups[$key]
    if ($groupIndex -eq 0) {
        $label = "Available Channels"
    } else {
        $label = "Channels in Group $groupIndex"
    }
    # A genuine per-group counter sits directly under its own Table (observed
    # offset 0px on every group that has one). "Available Channels" (the
    # leftmost, source list) has NO counter of its own - without a distance
    # cutoff, the nearest OTHER group's counter would be picked up and
    # falsely presented as if it belonged here. 50px is generous slack for
    # layout jitter while still rejecting a neighboring group's counter.
    $nearestCounter = $null
    $bestDist = [int]::MaxValue
    foreach ($c in $counters) {
        $dist = [Math]::Abs($c.x - $g["x"])
        if ($dist -lt $bestDist) { $bestDist = $dist; $nearestCounter = $c.text }
    }
    if ($bestDist -gt 50) { $nearestCounter = $null }
    $groupsOut.Add([ordered]@{
        label        = $label
        labelMethod  = "position"
        x            = $g["x"]
        y            = $g["y"]
        count        = $g["items"].Count
        countLabel   = $nearestCounter
        items        = $g["items"]
    })
    $groupIndex++
}

$pageAfter = Get-NspActivePageText -Root $root
if ($null -eq $pageAfter -or $pageAfter -notlike "*$ExpectedPageSubstring*") {
    Write-Error "ACTIVE PAGE MISMATCH after read: expected to contain '$ExpectedPageSubstring', got '$pageAfter'"
    exit 4
}

$snapshot = [ordered]@{
    format = "haltech_nsp_listbox_snapshot"
    page   = $pageBefore
    groups = $groupsOut
}
$json = $snapshot | ConvertTo-Json -Depth 6
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($OutFile, $json, $utf8NoBom)
Write-Host "OK: '$ExpectedPageSubstring' -> $OutFile ($($groupsOut.Count) list group(s), active page confirmed before and after)"
