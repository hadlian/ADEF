<#
.SYNOPSIS
  Ad hoc read-only probe: finds every Text element whose Name mentions
  "Channel" and reports its BoundingRectangle, to find out whether NSP's
  Datalog list-group headers ("Available Channels", "Channels in Group")
  are reachable as UI Automation Text elements usable for labelling each
  list Table found by Capture-NspListBoxes.ps1 (E2.5 priority 1
  investigation, 2026-12-08 instruction). No click, no state change.
#>
param(
    [Parameter(Mandatory = $true)][int]$ProcessId
)

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

$proc = Get-Process -Id $ProcessId
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]$proc.MainWindowHandle)

$textCond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
    [System.Windows.Automation.ControlType]::Text)
$texts = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $textCond)

foreach ($t in $texts) {
    $n = $t.Current.Name
    if ($n -like "*Channel*") {
        $r = $t.Current.BoundingRectangle
        Write-Host "'$n' at ($([int]$r.X),$([int]$r.Y)) size $([int]$r.Width)x$([int]$r.Height)"
    }
}
