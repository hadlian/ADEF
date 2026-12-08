<#
.SYNOPSIS
  Ad hoc, read-only probe: enumerate every Edit control in the NSP window and
  report its Name, AutomationId, ClassName and BoundingRectangle, to find a
  reliable, non-pixel-guessed way to locate the nav tree's search/filter box
  (item 7: automated navigation).

.PARAMETER ProcessId
  NSP's process id.
#>
param(
    [Parameter(Mandatory = $true)][int]$ProcessId
)

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

$root = [System.Windows.Automation.AutomationElement]::RootElement
$cond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ProcessIdProperty, $ProcessId)
$win = $root.FindFirst([System.Windows.Automation.TreeScope]::Children, $cond)
if (-not $win) { Write-Error "No top-level window found for process $ProcessId"; exit 1 }

$editCond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
    [System.Windows.Automation.ControlType]::Edit)
$edits = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants, $editCond)

Write-Output "Found $($edits.Count) Edit control(s)."
foreach ($e in $edits) {
    $rect = $e.Current.BoundingRectangle
    Write-Output "Name='$($e.Current.Name)' AutomationId='$($e.Current.AutomationId)' ClassName='$($e.Current.ClassName)' Rect=$rect"
}
