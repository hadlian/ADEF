<#
.SYNOPSIS
  Ad hoc read-only probe: dumps the distinct UI Automation ControlTypes
  present under the NSP window right now, with counts and a sample Name
  for each - used to find what control type NSP's Datalog page ListBoxes
  actually expose (E2.5 priority 4 investigation). No click, no state change.
#>
param(
    [Parameter(Mandatory = $true)][int]$ProcessId
)

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

$proc = Get-Process -Id $ProcessId
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]$proc.MainWindowHandle)

$all = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, [System.Windows.Automation.Condition]::TrueCondition)

$byType = @{}
foreach ($el in $all) {
    $ct = $el.Current.ControlType.ProgrammaticName
    if (-not $byType.ContainsKey($ct)) { $byType[$ct] = New-Object System.Collections.Generic.List[string] }
    $n = $el.Current.Name
    if (-not [string]::IsNullOrWhiteSpace($n) -and $byType[$ct].Count -lt 5) { $byType[$ct].Add($n) }
}

foreach ($k in ($byType.Keys | Sort-Object)) {
    Write-Host "$k : samples = $($byType[$k] -join ' | ')"
}
