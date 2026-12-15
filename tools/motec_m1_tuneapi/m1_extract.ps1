# M1-A investigation tool: run M1Extract.cs (offline TuneAPI extraction
# provider) on one working-copy package.
param(
    [string]$Package,
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet('extract', 'info', 'installed')][string]$Mode = 'extract',
    [switch]$NoCells,
    [string]$Interop = (Join-Path $PSScriptRoot '..\..\local\motec-m1\interop\M1TuneInterop.dll')
)
$ErrorActionPreference = 'Stop'
$Interop = (Resolve-Path $Interop).Path
Add-Type -Path $Interop
Add-Type -Path (Join-Path $PSScriptRoot 'M1Extract.cs') -ReferencedAssemblies $Interop, 'System.Windows.Forms'
if ($Mode -eq 'installed') { exit [M1Extract]::Installed($Out) }
exit [M1Extract]::Run($Mode, (Resolve-Path $Package).Path, $Out, -not $NoCells)
