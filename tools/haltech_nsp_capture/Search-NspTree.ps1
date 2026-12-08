<#
.SYNOPSIS
  Automates the one navigation sub-step that IS UI-Automation-addressable:
  typing into the nav tree's search/filter box. Item 7 of the 2026-12-07
  instruction ("continue improving automated page navigation and batch
  capture").

.DESCRIPTION
  REPORT.md sec15.3/sec16.4 and ENGINEERING_BACKLOG.md establish that the left
  nav tree itself has no Tree/TreeItem control, at either the UI Automation or
  the raw Win32 HWND level - so a filtered result still cannot be selected
  without a real mouse click guided by looking at the screen (confirmed again
  this round: Tab/Down inside the search box does not move any tree
  selection, and no UI Automation element anywhere in the window is named
  after a tree leaf such as "Flow Rate" - the tree is entirely custom-drawn,
  not just its chrome).

  What CAN be automated, and is here: finding the search box itself without a
  guessed pixel coordinate (by UI Automation ControlType=Edit - there is
  exactly one such control in the whole window whenever no scalar/table page
  with its own Edit fields is open), clicking it at its own reported
  BoundingRectangle (a real OS-level mouse click, not SendKeys focus),
  selecting any previous text with Ctrl+A, typing the query, and reading the
  resulting value back via ValuePattern to confirm the box actually contains
  what was typed. This removes the manual "find the search box, clear it,
  type the right substring" portion of every capture; the operator/agent
  still has to look at the filtered results and click the one leaf page
  wanted.

.PARAMETER ProcessId
  The Windows process id of the running NSP instance.

.PARAMETER Query
  The substring to type into the tree search box (e.g. "Flow Rate").

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Search-NspTree.ps1 -ProcessId 33996 -Query "Generic 1"
#>
param(
    [Parameter(Mandatory = $true)][int]$ProcessId,
    [Parameter(Mandatory = $true)][string]$Query
)

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -AssemblyName System.Windows.Forms
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class NspSearch {
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int X, int Y);
    [DllImport("user32.dll")] public static extern void mouse_event(uint dwFlags, uint dx, uint dy, uint dwData, UIntPtr dwExtraInfo);
}
"@ -Language CSharp

$MOUSEEVENTF_LEFTDOWN = 0x0002
$MOUSEEVENTF_LEFTUP = 0x0004

$proc = Get-Process -Id $ProcessId
$hwnd = [IntPtr]$proc.MainWindowHandle
if ($hwnd -eq [IntPtr]::Zero) { Write-Error "Process $ProcessId has no main window handle."; exit 1 }
if ([NspSearch]::IsIconic($hwnd)) { [NspSearch]::ShowWindow($hwnd, 9) | Out-Null }
[NspSearch]::SetForegroundWindow($hwnd) | Out-Null
Start-Sleep -Milliseconds 300

$root = [System.Windows.Automation.AutomationElement]::FromHandle($hwnd)

$editCond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
    [System.Windows.Automation.ControlType]::Edit)
$edits = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $editCond)

if ($edits.Count -eq 0) {
    Write-Error "No Edit control found at all - cannot locate the search box this way."
    exit 2
}
if ($edits.Count -gt 1) {
    Write-Error "$($edits.Count) Edit controls found - ambiguous (a scalar/table page with its own Edit field(s) may be open). Navigate to a page with no open Edit fields first, or disambiguate by position."
    exit 3
}

$searchBox = $edits.Item(0)
$rect = $searchBox.Current.BoundingRectangle
$cx = [int]($rect.X + $rect.Width / 2)
$cy = [int]($rect.Y + $rect.Height / 2)

[NspSearch]::SetCursorPos($cx, $cy) | Out-Null
Start-Sleep -Milliseconds 150
[NspSearch]::mouse_event($MOUSEEVENTF_LEFTDOWN, 0, 0, 0, [UIntPtr]::Zero)
[NspSearch]::mouse_event($MOUSEEVENTF_LEFTUP, 0, 0, 0, [UIntPtr]::Zero)
Start-Sleep -Milliseconds 200

[System.Windows.Forms.SendKeys]::SendWait("^a")
Start-Sleep -Milliseconds 100
[System.Windows.Forms.SendKeys]::SendWait($Query)
Start-Sleep -Milliseconds 300

$valuePattern = $null
$readBack = $null
if ($searchBox.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern, [ref]$valuePattern)) {
    $readBack = $valuePattern.Current.Value
}

if ($readBack -ne $Query) {
    Write-Error "SEARCH BOX MISMATCH: typed '$Query' but box now reads '$readBack' - typing may have landed elsewhere."
    exit 4
}

Write-Host "OK: search box now reads '$readBack' at screen ($cx,$cy). Tree results are filtered; select the desired leaf by clicking it (no UI-Automation-addressable way to do this step exists - the tree has no Tree/TreeItem control and its items are not named UI Automation elements)."
