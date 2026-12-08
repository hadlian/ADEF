<#
.SYNOPSIS
  Ad hoc, read-only probe: after the nav tree's search box has been used to filter
  results, enumerate every UI Automation element on the left-hand panel and report
  its ControlType, Name and BoundingRectangle. Used to investigate item 7 (automated
  navigation) -- specifically whether a filtered tree result can be located and
  clicked via UI Automation coordinates instead of a human reading the screen.

.PARAMETER ProcessId
  NSP's process id.

.PARAMETER NameContains
  Only print elements whose Name contains this substring (case-insensitive).
  Omit to dump everything in the left panel region.
#>
param(
    [Parameter(Mandatory = $true)][int]$ProcessId,
    [string]$NameContains = ""
)

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

$root = [System.Windows.Automation.AutomationElement]::RootElement
$cond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ProcessIdProperty, $ProcessId)
$win = $root.FindFirst([System.Windows.Automation.TreeScope]::Children, $cond)
if (-not $win) {
    Write-Error "No top-level window found for process $ProcessId"
    exit 1
}

$all = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants,
    [System.Windows.Automation.Condition]::TrueCondition)

Write-Output "Total descendant elements: $($all.Count)"

foreach ($el in $all) {
    $name = $el.Current.Name
    if ([string]::IsNullOrWhiteSpace($name)) { continue }
    if ($NameContains -and ($name.ToLower().IndexOf($NameContains.ToLower()) -lt 0)) { continue }
    $rect = $el.Current.BoundingRectangle
    # Only left-panel-ish items (rough x filter) unless a name filter narrows it anyway
    if (-not $NameContains -and ($rect.X -gt 400 -or $rect.X -lt 0)) { continue }
    Write-Output "ControlType=$($el.Current.ControlType.ProgrammaticName) Name='$name' Rect=$rect ClassName=$($el.Current.ClassName) AutomationId=$($el.Current.AutomationId)"
}
