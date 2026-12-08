<#
.SYNOPSIS
  Ad hoc read-only probe: for each ListItem under NSP, walks up to its
  immediate parent and reports the parent's ControlType/Name/BoundingRectangle,
  to find what actually contains the Datalog page's channel lists since no
  ControlType.List element exists in this tree (E2.5 priority 4 investigation).
#>
param(
    [Parameter(Mandatory = $true)][int]$ProcessId
)

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

$proc = Get-Process -Id $ProcessId
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]$proc.MainWindowHandle)

$itemCond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
    [System.Windows.Automation.ControlType]::ListItem)
$items = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $itemCond)

Write-Host "Total ListItem elements: $($items.Count)"

$walker = [System.Windows.Automation.TreeWalker]::RawViewWalker
$parents = @{}
foreach ($it in $items) {
    $parent = $walker.GetParent($it)
    if ($null -eq $parent) { continue }
    $key = "$($parent.Current.ControlType.ProgrammaticName)|$($parent.Current.Name)|$([int]$parent.Current.BoundingRectangle.X)|$([int]$parent.Current.BoundingRectangle.Y)"
    if (-not $parents.ContainsKey($key)) { $parents[$key] = 0 }
    $parents[$key]++
}

foreach ($k in $parents.Keys) {
    Write-Host "$k -> $($parents[$k]) item(s)"
}
