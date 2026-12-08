<#
.SYNOPSIS
  Captures one already-selected Haltech NSP table via "Copy Entire Table
  (Including Axis Setup)", with the checks together that ADEF E2.3's
  continuation and E2.5's 2026-12-08 instruction (priority 2: "Integrate
  focus verification into the actual navigation and capture scripts. Do
  not rely solely on a separate diagnostic script") asked for: OS-level
  foreground focus, active-page identity, the composite-overview-page
  click-toggles-state risk, clipboard freshness, and the captured shape
  against an expected signature - not just a clipboard dump taken on faith
  (REPORT.md sec15, sec25.15/25.19-25.20, ENGINEERING_BACKLOG.md).

.DESCRIPTION
  This script does NOT navigate the NSP tree (it has no automatable
  Tree/TreeItem control at either the UI Automation or the raw Win32 level
  - REPORT.md sec15.3 - so the operator/agent must already have selected
  the target table on screen, e.g. via NSP's own search box and a click,
  before calling this). Given that, it automates everything else without
  any further mouse clicks sent by a human or by computer-use:

    1. Foreground the NSP window by PID (never spawns a new instance), then
       INDEPENDENTLY VERIFY via GetForegroundWindow/GetWindowThreadProcessId
       that it actually is the OS foreground window now - SetForegroundWindow
       can silently fail (Windows' focus-stealing prevention) and this
       project has already hit a real incident from assuming it worked
       (REPORT.md sec25.15: a second NSP instance spawned because the first
       wasn't actually focused). This check was previously a SEPARATE
       diagnostic (Confirm-NspFocus.ps1, kept as a standalone tool an
       operator can still run by hand) - it is now inlined here too, so a
       capture cannot proceed on a focus assumption nobody checked.
    2. Read the active-page description panel via UI Automation and
       require it to contain -ExpectedPageSubstring BEFORE doing anything -
       refuses to copy the wrong table.
    2b. Reject a COMPOSITE OVERVIEW PAGE (active-page text ending in
       "- Corrections" with nothing after it, or exactly "Lambda
       Corrections") before any click is sent - on these pages a row's
       enable-radio and its label text share one clickable CheckBox, so a
       click meant to "select" a row actually TOGGLES whether it's enabled
       (REPORT.md sec25.13). Same pattern Confirm-NspFocus.ps1 already
       checked separately; inlined here for the same reason as the focus
       check above.
    3. Record the clipboard's current sequence number (Win32
       GetClipboardSequenceNumber), find the open table's (0,0) DATA cell
       via GridPattern (not a guessed pixel coordinate - the grid's own
       reported BoundingRectangle), and right-click it with a real OS-level
       mouse event at that exact point.
    4. Send the table's standard context-menu sequence (Down x4, Enter) -
       the same "Copy Entire Table (Including Axis Setup)" item this
       project's manual workflow has used throughout (its position in the
       menu is structural, confirmed unchanged across every table/shape
       captured so far, single-row included).
    5. Read the active-page panel AGAIN and require the same substring -
       proves the copy was taken from the page NSP itself still reports as
       active, not a stale or switched one.
    6. Require the clipboard's sequence number to have actually changed -
       proves a fresh copy happened, not a silently-failed right-click
       returning old clipboard content.
    7. Optionally check the clipboard text's own AxisValues1/AxisValues2
       breakpoint COUNTS against -ExpectedAxis1Count/-ExpectedAxis2Count
       (e.g. from map-ids.json's rows/cols for this table) - a signature
       check independent of, and before, the Python adapter's own shape
       check.
    8. Write the clipboard text to -OutFile as UTF-8 without a BOM (the
       adapter's own parser expects none - ADEF found a stray BOM from a
       naive `Out-File -Encoding utf8` once this session and had to strip
       it; this script writes correctly from the start).

  Any failed check exits non-zero with a specific message instead of
  silently writing a wrong or empty file.

.PARAMETER ProcessId
  The Windows process id of the running NSP instance.

.PARAMETER ExpectedPageSubstring
  Text that must appear in NSP's own active-page description both before
  and after the copy (e.g. "Fuel Tuning - Cranking").

.PARAMETER OutFile
  Where to write the captured clipboard text.

.PARAMETER ExpectedAxis1Count
  Expected number of AxisValues1 breakpoints. -1 (default) skips this
  check - use it for a table with no row axis (see ADEF's "single-row
  tables omit AxisChannel1 entirely" finding): pass 0 for that case.

.PARAMETER ExpectedAxis2Count
  Expected number of AxisValues2 breakpoints. -1 (default) skips this check.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Capture-NspTable.ps1 `
      -ProcessId 21944 -ExpectedPageSubstring "Fuel Tuning - Cranking" `
      -OutFile "local\haltech-nsp\maserati\fuel-cranking.copytable.txt" `
      -ExpectedAxis1Count 0 -ExpectedAxis2Count 14
#>
param(
    [Parameter(Mandatory = $true)][int]$ProcessId,
    [Parameter(Mandatory = $true)][string]$ExpectedPageSubstring,
    [Parameter(Mandatory = $true)][string]$OutFile,
    [int]$ExpectedAxis1Count = -1,
    [int]$ExpectedAxis2Count = -1
)

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -AssemblyName System.Windows.Forms
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class NspCapture {
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int X, int Y);
    [DllImport("user32.dll")] public static extern void mouse_event(uint dwFlags, uint dx, uint dy, uint dwData, UIntPtr dwExtraInfo);
    [DllImport("user32.dll")] public static extern int GetClipboardSequenceNumber();
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
}
"@ -Language CSharp

$MOUSEEVENTF_RIGHTDOWN = 0x0008
$MOUSEEVENTF_RIGHTUP = 0x0010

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

function Get-TabValueCount {
    param([string]$Text, [string]$Prefix)
    $line = ($Text -split "`n") | Where-Object { $_.StartsWith($Prefix) } | Select-Object -First 1
    if ($null -eq $line) { return 0 }
    $rest = $line.Substring($Prefix.Length)
    return (@($rest -split "`t" | Where-Object { $_.Trim() -ne "" })).Count
}

$proc = Get-Process -Id $ProcessId
$hwnd = [IntPtr]$proc.MainWindowHandle
if ($hwnd -eq [IntPtr]::Zero) { Write-Error "Process $ProcessId has no main window handle."; exit 1 }
if ([NspCapture]::IsIconic($hwnd)) { [NspCapture]::ShowWindow($hwnd, 9) | Out-Null }
[NspCapture]::SetForegroundWindow($hwnd) | Out-Null
Start-Sleep -Milliseconds 300

$fgHwnd = [NspCapture]::GetForegroundWindow()
$fgPid = 0
[void][NspCapture]::GetWindowThreadProcessId($fgHwnd, [ref]$fgPid)
if ($fgPid -ne $ProcessId) {
    Write-Error "FOCUS MISMATCH: requested process $ProcessId does not have OS focus after SetForegroundWindow (foreground pid is $fgPid). Refusing to send any click/key - SetForegroundWindow can silently fail (Windows focus-stealing prevention); see REPORT.md sec25.15 for the incident this guards against."
    exit 9
}

$root = [System.Windows.Automation.AutomationElement]::FromHandle($hwnd)

$pageBefore = Get-NspActivePageText -Root $root
if ($null -eq $pageBefore -or $pageBefore -notlike "*$ExpectedPageSubstring*") {
    Write-Error "ACTIVE PAGE MISMATCH before copy: expected to contain '$ExpectedPageSubstring', got '$pageBefore'"
    exit 2
}

$trimmedPageBefore = $pageBefore.Trim()
if ($trimmedPageBefore -match '- Corrections\s*$' -or $trimmedPageBefore -match '^Lambda Corrections\s*$') {
    Write-Error "OVERVIEW-PAGE RISK: active page '$pageBefore' looks like a composite overview page where a row's enable-radio and label share one clickable CheckBox - a click here can TOGGLE enabled state rather than navigate (REPORT.md sec25.13). Refusing to proceed; navigate to the specific leaf page instead (e.g. via Search-NspTree.ps1)."
    exit 10
}

$gridCond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
    [System.Windows.Automation.ControlType]::DataGrid)
$grid = $root.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $gridCond)
if ($null -eq $grid) { Write-Error "No DataGrid found on the active page."; exit 3 }
$gridPattern = $grid.GetCurrentPattern([System.Windows.Automation.GridPattern]::Pattern)
$cell = $gridPattern.GetItem(0, 0)
$rect = $cell.Current.BoundingRectangle
$cx = [int]($rect.X + $rect.Width / 2)
$cy = [int]($rect.Y + $rect.Height / 2)

$seqBefore = [NspCapture]::GetClipboardSequenceNumber()

[NspCapture]::SetCursorPos($cx, $cy) | Out-Null
Start-Sleep -Milliseconds 150
[NspCapture]::mouse_event($MOUSEEVENTF_RIGHTDOWN, 0, 0, 0, [UIntPtr]::Zero)
[NspCapture]::mouse_event($MOUSEEVENTF_RIGHTUP, 0, 0, 0, [UIntPtr]::Zero)
Start-Sleep -Milliseconds 400

[System.Windows.Forms.SendKeys]::SendWait("{DOWN 4}")
Start-Sleep -Milliseconds 200
[System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
Start-Sleep -Milliseconds 400

$pageAfter = Get-NspActivePageText -Root $root
if ($null -eq $pageAfter -or $pageAfter -notlike "*$ExpectedPageSubstring*") {
    Write-Error "ACTIVE PAGE MISMATCH after copy: expected to contain '$ExpectedPageSubstring', got '$pageAfter'"
    exit 4
}

$seqAfter = [NspCapture]::GetClipboardSequenceNumber()
if ($seqAfter -eq $seqBefore) {
    Write-Error "CLIPBOARD DID NOT CHANGE (sequence number still $seqBefore) - the right-click or menu selection likely missed."
    exit 5
}

$text = [System.Windows.Forms.Clipboard]::GetText()
if ([string]::IsNullOrWhiteSpace($text)) { Write-Error "Clipboard is empty after copy."; exit 6 }

$axis1Count = Get-TabValueCount -Text $text -Prefix "AxisValues1:"
$axis2Count = Get-TabValueCount -Text $text -Prefix "AxisValues2:"
if ($ExpectedAxis1Count -ge 0 -and $axis1Count -ne $ExpectedAxis1Count) {
    Write-Error "AXIS1 COUNT MISMATCH: expected $ExpectedAxis1Count breakpoint(s), clipboard has $axis1Count."
    exit 7
}
if ($ExpectedAxis2Count -ge 0 -and $axis2Count -ne $ExpectedAxis2Count) {
    Write-Error "AXIS2 COUNT MISMATCH: expected $ExpectedAxis2Count breakpoint(s), clipboard has $axis2Count."
    exit 8
}

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($OutFile, $text, $utf8NoBom)
Write-Host "OK: '$ExpectedPageSubstring' -> $OutFile (axis1=$axis1Count axis2=$axis2Count; clipboard seq $seqBefore -> $seqAfter; active page confirmed before and after)"
