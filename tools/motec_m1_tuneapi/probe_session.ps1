# M1-A investigation tool: first-contact probe of the M1 Tune COM API.
# Offline only: never calls Devices.Connect, Send, RetrieveLogData,
# CheckForUpdates, or AutoLoginManager credential setters; never Save/SaveAs.
# Loads only the working-copy paths it is given.
param(
    [Parameter(Mandatory = $true)][string[]]$Package,
    [Parameter(Mandatory = $true)][string]$Out,
    [int]$SampleParams = 5
)
$ErrorActionPreference = 'Stop'
function Get-Prop($o, [string]$name, [object[]]$a = @()) {
    try { return [System.__ComObject].InvokeMember($name, [System.Reflection.BindingFlags]::GetProperty, $null, $o, $a) }
    catch { return "ERR: " + $_.Exception.InnerException.Message }
}
function Invoke-M($o, [string]$name, [object[]]$a = @()) {
    return [System.__ComObject].InvokeMember($name, [System.Reflection.BindingFlags]::InvokeMethod, $null, $o, $a)
}
$log = [ordered]@{ started = (Get-Date).ToString('o') }
$app = New-Object -ComObject MoTeC.M1TuneApplication
$log.app = [ordered]@{
    Name = Get-Prop $app 'Name'; Version = Get-Prop $app 'Version'; PkgVersion = Get-Prop $app 'PkgVersion'
    Visible = Get-Prop $app 'Visible'; ApiActivated = (Get-Prop $app 'IsActivated' @(0))
    OpenPackagesAtStart = (Get-Prop (Get-Prop $app 'Packages') 'Count')
}
$log.packages = @()
foreach ($p in $Package) {
    $entry = [ordered]@{ requested = $p }
    try {
        $pkgs = Get-Prop $app 'Packages'
        Invoke-M $pkgs 'Load' @($p, $false) | Out-Null
        $entry.openCount = Get-Prop $pkgs 'Count'
        $pk = Get-Prop $pkgs 'Item' @(0)
        foreach ($n in 'Name', 'Connected', 'FirmwareId', 'LocalFileName', 'VehicleId', 'IsMain') { $entry[$n] = Get-Prop $pk $n }
        $info = Get-Prop $pk 'Info'
        if ($info -isnot [string]) {
            $entry.info = [ordered]@{}
            foreach ($n in 'FileName', 'Firmware', 'FirmwareVersion', 'Hardware', 'ModifiedDateTime', 'ImportedDateTime') { $entry.info[$n] = Get-Prop $info $n }
        }
        $entry.hash = [ordered]@{}
        $hn = 'CalRAM', 'DataStore', 'Users', 'LogSetup', 'Kernel', 'FPGA', 'Firmware', 'Bootloader'
        for ($i = 0; $i -lt 8; $i++) { $entry.hash[$hn[$i]] = Get-Prop $pk 'HashValue' @($i) }
        $params = Get-Prop $pk 'Parameters'; $tables = Get-Prop $pk 'Tables'
        $entry.parameterCount = Get-Prop $params 'Count'; $entry.tableCount = Get-Prop $tables 'Count'
        $entry.sampleParams = @()
        for ($i = 0; $i -lt $SampleParams; $i++) {
            $pp = Get-Prop $params 'Index' @($i)
            $site = Get-Prop $pp 'Site'; $dev = Get-Prop $site 'Device'; $dis = Get-Prop $site 'Display'
            $entry.sampleParams += [ordered]@{ name = Get-Prop $pp 'DisplayName'; type = Get-Prop $pp 'DataType'
                device = Get-Prop $dev 'Value'; deviceUnit = Get-Prop $dev 'Unit'; display = Get-Prop $dis 'DisplayValue'; displayUnit = Get-Prop $dis 'DisplayUnit' }
        }
        Invoke-M $pkgs 'CloseAll' | Out-Null
    } catch { $entry.error = $_.Exception.ToString() }
    $log.packages += $entry
}
try { Invoke-M $app 'Exit' | Out-Null } catch { $log.exitError = $_.Exception.Message }
[System.Runtime.InteropServices.Marshal]::ReleaseComObject($app) | Out-Null
$log.finished = (Get-Date).ToString('o')
$log | ConvertTo-Json -Depth 8 | Set-Content -Path $Out -Encoding utf8
"wrote $Out"
