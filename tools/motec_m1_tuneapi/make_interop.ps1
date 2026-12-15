# M1-A investigation tool: build a .NET interop assembly for the M1 Tune
# type library (what Visual Studio's COMReference does for MoTeC's own
# TuneAPI sample), using the .NET Framework's TypeLibConverter. Reads the
# typelib embedded in M1Tune.exe; registers nothing; writes only -OutDir.
param(
    [string]$Exe = "D:\Program Files\MoTeC\M1\Tune\1.5\M1Tune.exe",
    [Parameter(Mandatory = $true)][string]$OutDir
)
$ErrorActionPreference = 'Stop'
Add-Type -TypeDefinition @'
using System;
using System.Reflection;
using System.Runtime.InteropServices;
public class SinkM1 : ITypeLibImporterNotifySink {
    public void ReportEvent(ImporterEventKind k, int c, string m) { Console.WriteLine("import: " + m); }
    public Assembly ResolveRef(object t) { return null; }
}
public static class InteropM1 {
    [DllImport("oleaut32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
    static extern void LoadTypeLibEx(string f, int k, [MarshalAs(UnmanagedType.Interface)] out object lib);
    public static string Build(string exe, string dir) {
        object lib; LoadTypeLibEx(exe, 2, out lib);
        var conv = new TypeLibConverter();
        var ab = conv.ConvertTypeLibToAssembly(lib, "M1TuneInterop.dll", TypeLibImporterFlags.SafeArrayAsSystemArray, new SinkM1(), null, null, "M1Tune", null);
        ab.Save("M1TuneInterop.dll");
        return System.IO.Path.Combine(dir, "M1TuneInterop.dll");
    }
}
'@
New-Item -ItemType Directory -Force $OutDir | Out-Null
Push-Location $OutDir
try { [Environment]::CurrentDirectory = $OutDir; [InteropM1]::Build($Exe, $OutDir) } finally { Pop-Location }
