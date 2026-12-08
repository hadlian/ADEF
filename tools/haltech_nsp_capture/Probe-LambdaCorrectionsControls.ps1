<#
.SYNOPSIS
  Ad hoc, read-only UI Automation probe for the two "Lambda Corrections" radio-style
  controls (Generic Correction / Fuel Comp Correction), going beyond ToggleState to
  check whether any other UIA property (focus, selection, bounding rect) distinguishes
  them. Investigates item 6 of the 2026-12-07 instruction ("other UI Automation
  properties"). Read-only: no clicks, no state changes.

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
if (-not $win) {
    Write-Error "No top-level window found for process $ProcessId"
    exit 1
}

$allCond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
    [System.Windows.Automation.ControlType]::CheckBox)
$checkboxes = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants, $allCond)

Write-Output "Found $($checkboxes.Count) CheckBox control(s) under the NSP window."

foreach ($cb in $checkboxes) {
    $name = $cb.Current.Name
    $rect = $cb.Current.BoundingRectangle
    $hasFocus = $cb.Current.HasKeyboardFocus
    $isFocusable = $cb.Current.IsKeyboardFocusable
    $isEnabled = $cb.Current.IsEnabled
    $isOffscreen = $cb.Current.IsOffscreen

    $toggleState = "N/A"
    $togglePattern = $null
    if ($cb.TryGetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern, [ref]$togglePattern)) {
        $toggleState = $togglePattern.Current.ToggleState
    }

    $isSelected = "N/A (SelectionItemPattern not supported)"
    $selPattern = $null
    if ($cb.TryGetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern, [ref]$selPattern)) {
        $isSelected = $selPattern.Current.IsSelected
    }

    Write-Output "---"
    Write-Output "Name: '$name'"
    Write-Output "  BoundingRectangle: $rect"
    Write-Output "  ToggleState: $toggleState"
    Write-Output "  SelectionItemPattern.IsSelected: $isSelected"
    Write-Output "  HasKeyboardFocus: $hasFocus"
    Write-Output "  IsKeyboardFocusable: $isFocusable"
    Write-Output "  IsEnabled: $isEnabled"
    Write-Output "  IsOffscreen: $isOffscreen"

    # Enumerate every pattern this element actually supports, to see if anything
    # beyond Toggle/SelectionItem is available.
    $supported = $cb.GetSupportedPatterns() | ForEach-Object { $_.ProgrammaticName }
    Write-Output "  SupportedPatterns: $($supported -join ', ')"
}
