<#
.SYNOPSIS
  Reads every channel-list Table's contents on the current NSP page via
  Windows UI Automation - no click, no clipboard (E2.5 priority 4, 2026-12-08
  instruction: "Implement ListBox extraction and test it against Datalog
  channel selections").

.DESCRIPTION
  Investigated first (Probe-NspControlTypes.ps1, Probe-NspListItemParents.ps1):
  NSP's Datalog page channel lists are NOT exposed as ControlType.List (none
  exists anywhere in the window's automation tree) - each ListItem's actual
  immediate parent is an UNNAMED ControlType.Table. This script finds every
  ListItem under the window, walks each one up to its real parent (Table,
  not List), groups items by parent identity, and reports each group's
  items and on-screen position - the corrected, working approach after the
  first attempt (assuming ControlType.List, as a standard WinForms/WPF
  ListBox would expose) returned zero results against this app.

  A group with 0 items (an empty "Channels in Group" list, e.g. an unused
  log group) has no ListItem at all and so cannot appear here - this is an
  inherent limitation of reading via ListItem-up-to-parent rather than
  enumerating named List containers directly: an empty list is invisible to
  this method. Where NSP shows "0 / 20 Channels" on screen, this script's
  silence on that column is the expected/correct result, not a missed read.

.PARAMETER ProcessId
  The Windows process id of the running NSP instance.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Capture-NspListBoxes.ps1 -ProcessId 44076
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

if ($items.Count -eq 0) {
    Write-Error "No ListItem elements found on the current page."
    exit 1
}

$walker = [System.Windows.Automation.TreeWalker]::RawViewWalker
$groups = New-Object System.Collections.Generic.Dictionary"[String,Object]"
$order = New-Object System.Collections.Generic.List[string]

foreach ($it in $items) {
    $parent = $walker.GetParent($it)
    if ($null -eq $parent) { continue }
    $rect = $parent.Current.BoundingRectangle
    $key = "$([int]$rect.X),$([int]$rect.Y),$([int]$rect.Width),$([int]$rect.Height)"
    if (-not $groups.ContainsKey($key)) {
        $groups[$key] = [ordered]@{
            parentX = [int]$rect.X
            parentY = [int]$rect.Y
            items   = New-Object System.Collections.Generic.List[string]
        }
        $order.Add($key)
    }
    $groups[$key]["items"].Add($it.Current.Name)
}

$result = foreach ($key in ($order | Sort-Object { $groups[$_]["parentX"] })) {
    [ordered]@{
        parentX = $groups[$key]["parentX"]
        parentY = $groups[$key]["parentY"]
        count   = $groups[$key]["items"].Count
        items   = $groups[$key]["items"]
    }
}
$result | ConvertTo-Json -Depth 4
