param([Parameter(Mandatory=$true)][int]$ProcessId)
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr](Get-Process -Id $ProcessId).MainWindowHandle)
$cond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
    [System.Windows.Automation.ControlType]::Document)
$docs = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
Write-Output "Found $($docs.Count) Document control(s)."
foreach ($d in $docs) {
    $vp = $null
    $val = "(no ValuePattern)"
    if ($d.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern, [ref]$vp)) { $val = $vp.Current.Value }
    Write-Output "Rect=$($d.Current.BoundingRectangle) Value='$val'"
}
