<#
.SYNOPSIS
  Reads Haltech NSP's own description of which page is currently active,
  via Windows UI Automation - no screenshot, no pixels (ADEF E2.3, REPORT.md
  sec15.1/15.2).

.DESCRIPTION
  NSP's bottom-left description panel is a real Document/RichEdit control
  whose ValuePattern.Value names the active page (e.g. "Fuel Tuning -
  Cranking..."). Reading it before and after an action (a tree-navigation
  click, a clipboard copy) is this project's standing method for proving
  page-selection/clipboard synchronization rather than assuming it -
  Capture-NspTable.ps1 uses the same function this script exposes.

.PARAMETER ProcessId
  The Windows process id of the running NSP instance to read.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Get-NspActivePage.ps1 -ProcessId 21944
#>
param(
    [Parameter(Mandatory = $true)][int]$ProcessId
)

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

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
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]$proc.MainWindowHandle)
$text = Get-NspActivePageText -Root $root
Write-Host $text
