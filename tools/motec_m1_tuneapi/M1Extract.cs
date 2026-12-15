// M1-A investigation tool: offline extraction provider over MoTeC's official
// M1 Tune automation API (TuneAPI), compiled at run time by
// m1_extract.ps1 against the interop assembly from make_interop.ps1.
//
// Offline only. This code never calls Devices.Connect, Package.Send,
// RetrieveLogData, CheckForUpdates or any AutoLoginManager credential
// method. "extract" mode never sets a value and never saves. "modify" mode
// (controlled-change validation, M1-A amendment 3) sets values on a
// package loaded from a disposable working copy and calls Save(); the
// caller is responsible for proving originals unchanged afterwards.
//
// Output: one JSON snapshot. Doubles are written with "R" (round-trip)
// formatting, so a stored value is never rounded by the tool.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using M1Tune;

[ComImport, Guid("00000016-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IOleMessageFilter {
    [PreserveSig] int HandleInComingCall(int t, IntPtr h, int tick, IntPtr info);
    [PreserveSig] int RetryRejectedCall(IntPtr h, int elapsed, int type);
    [PreserveSig] int MessagePending(IntPtr h, int elapsed, int type);
}
class RetryFilter : IOleMessageFilter {
    [DllImport("Ole32.dll")] static extern int CoRegisterMessageFilter(IOleMessageFilter n, out IOleMessageFilter o);
    public static void Register() { IOleMessageFilter o; CoRegisterMessageFilter(new RetryFilter(), out o); }
    public static void Revoke() { IOleMessageFilter o; CoRegisterMessageFilter(null, out o); }
    public int HandleInComingCall(int t, IntPtr h, int tick, IntPtr i) { return 0; }
    // SERVERCALL_RETRYLATER: retry after 250 ms, give up after 120 s
    public int RetryRejectedCall(IntPtr h, int elapsed, int type) { return (type == 2 && elapsed < 120000) ? 250 : -1; }
    public int MessagePending(IntPtr h, int elapsed, int type) { return 2; }
}

public class J {  // minimal deterministic JSON writer
    readonly StringBuilder sb = new StringBuilder();
    public static string Str(string s) {
        if (s == null) return "null";
        var b = new StringBuilder("\"");
        foreach (char c in s) {
            if (c == '"') b.Append("\\\""); else if (c == '\\') b.Append("\\\\");
            else if (c < 0x20) b.AppendFormat("\\u{0:x4}", (int)c); else b.Append(c);
        }
        return b.Append('"').ToString();
    }
    public static string Num(double d) {
        if (double.IsNaN(d) || double.IsInfinity(d)) return Str(d.ToString(CultureInfo.InvariantCulture));
        return d.ToString("R", CultureInfo.InvariantCulture);
    }
}

public static class M1Extract {
    public const string ProviderId = "adef-m1-tuneapi-probe";
    public const string ProviderVersion = "0.1.0";
    static List<string> errors = new List<string>();

    static string Safe(Func<string> f) { try { return f(); } catch (Exception e) { return "!ERR " + e.GetType().Name + ": " + e.Message; } }
    static string Sha(string path) { using (var s = SHA256.Create()) using (var f = File.OpenRead(path)) return BitConverter.ToString(s.ComputeHash(f)).Replace("-", "").ToLowerInvariant(); }

    static string SiteValue(IMtcSiteValue v) {
        if (v == null) return "null";
        return "{\"value\":" + Safe(() => J.Num(v.Value)) + ",\"unit\":" + J.Str(Safe(() => v.Unit))
             + ",\"text\":" + J.Str(Safe(() => v.DisplayValue)) + ",\"textUnit\":" + J.Str(Safe(() => v.DisplayUnit)) + "}";
    }
    static string Site(IMtcSite s) {
        if (s == null) return "null";
        return "{\"device\":" + Safe(() => SiteValue(s.Device)) + ",\"display\":" + Safe(() => SiteValue(s.Display)) + "}";
    }
    static string Enumeration(IMtcEnumeration e) {
        if (e == null) return "null";
        var b = new StringBuilder("{\"name\":" + J.Str(Safe(() => e.Name)) + ",\"members\":[");
        int n = 0; try { n = e.Count; } catch { }
        for (int i = 0; i < n; i++) {
            if (i > 0) b.Append(',');
            int ii = i;
            b.Append(Safe(() => { var m = e[ii]; return "[" + m.Value + "," + J.Str(m.DisplayName) + "]"; }));
        }
        return b.Append("]}").ToString();
    }
    static string Validator(IMtcMinMaxValidator v) {
        if (v == null) return "null";
        return "{\"min\":" + Safe(() => SiteValue(v.Min)) + ",\"max\":" + Safe(() => SiteValue(v.Max)) + "}";
    }
    static string Common(string name, Func<string> type, Func<bool> vis, Func<bool> ro, Func<IMtcEnumeration> en, Func<IMtcMinMaxValidator> mm) {
        return "\"name\":" + J.Str(name) + ",\"dataType\":" + J.Str(Safe(type))
             + ",\"visible\":" + Safe(() => vis() ? "true" : "false") + ",\"readOnly\":" + Safe(() => ro() ? "true" : "false")
             + ",\"enumeration\":" + Safe(() => Enumeration(en())) + ",\"validator\":" + Safe(() => Validator(mm()));
    }
    static string Axis(IMtcTableAxis a) {
        if (a == null) return "null";
        var b = new StringBuilder("{");
        b.Append(Common(Safe(() => a.DisplayName), () => a.DataType, () => a.Visible, () => a.ReadOnly, () => a.Enumeration, () => a.MinMaxValidator));
        int used = -1; try { used = a.UsedSites; } catch { }
        b.Append(",\"enabled\":" + Safe(() => a.Enabled ? "true" : "false") + ",\"maxSites\":" + Safe(() => a.MaxSites.ToString()) + ",\"usedSites\":" + used);
        b.Append(",\"shape\":" + Safe(() => {
            var s = a.Shape; var vals = (double[])s.Values; var sb = new StringBuilder("{\"unit\":" + J.Str(s.Unit) + ",\"enabled\":" + (s.Enabled ? "true" : "false") + ",\"values\":[");
            for (int i = 0; i < vals.Length; i++) { if (i > 0) sb.Append(','); sb.Append(J.Num(vals[i])); }
            return sb.Append("]}").ToString();
        }));
        b.Append(",\"sites\":[");
        for (int i = 0; i < Math.Max(used, 0); i++) { if (i > 0) b.Append(','); uint ii = (uint)i; b.Append(Safe(() => Site(a.Site[ii]))); }
        return b.Append("]}").ToString();
    }
    static int Used(IMtcTableAxis a) { try { if (a == null || !a.Enabled) return 1; int u = a.UsedSites; return u < 1 ? 1 : u; } catch { return 1; } }

    public static string Snapshot(IMtcM1TuneApplication1 app, IMtcPackage3 pkg, string requested, string sourceShaBefore, bool full) {
        var b = new StringBuilder("{\n");
        b.Append("\"snapshot\":\"motec-m1-tuneapi\",\n");
        b.Append("\"provider\":{\"id\":" + J.Str(ProviderId) + ",\"version\":" + J.Str(ProviderVersion) + "},\n");
        b.Append("\"nativeSoftware\":{\"name\":" + J.Str(Safe(() => app.Name)) + ",\"version\":" + J.Str(Safe(() => app.Version)) + ",\"pkgVersion\":" + J.Str(Safe(() => app.PkgVersion)) + "},\n");
        b.Append("\"source\":{\"requestedPath\":" + J.Str(requested) + ",\"sha256Before\":" + J.Str(sourceShaBefore) + ",\"localFileName\":" + J.Str(Safe(() => pkg.LocalFileName)) + "},\n");
        var info = pkg.Info;
        b.Append("\"identity\":{\"name\":" + J.Str(Safe(() => pkg.Name)) + ",\"firmwareId\":" + J.Str(Safe(() => pkg.FirmwareId))
            + ",\"firmware\":" + J.Str(Safe(() => info.Firmware)) + ",\"firmwareVersion\":" + J.Str(Safe(() => info.FirmwareVersion))
            + ",\"firmwareVersionName\":" + J.Str(Safe(() => info.FirmwareVersionName)) + ",\"hardware\":" + J.Str(Safe(() => info.Hardware))
            + ",\"vehicleId\":" + J.Str(Safe(() => info.VehicleId)) + ",\"serial\":" + J.Str(Safe(() => info.SerialNumber))
            + ",\"comment\":" + J.Str(Safe(() => info.Comment)) + ",\"modified\":" + J.Str(Safe(() => info.ModifiedDateTime))
            + ",\"imported\":" + J.Str(Safe(() => info.ImportedDateTime)) + ",\"connected\":" + Safe(() => pkg.Connected ? "true" : "false") + "},\n");
        string[] hn = { "CalRAM", "DataStore", "Users", "LogSetup", "Kernel", "FPGA", "Firmware", "Bootloader" };
        b.Append("\"hashes\":{");
        for (int i = 0; i < 8; i++) { if (i > 0) b.Append(','); int ii = i; b.Append(J.Str(hn[i]) + ":" + J.Str(Safe(() => pkg.HashValue[(PackageHashType)ii]))); }
        b.Append("},\n");

        var ps = pkg.Parameters; int pc = ps.Count;
        b.Append("\"parameterCount\":" + pc + ",\n\"parameters\":[\n");
        for (int i = 0; i < pc; i++) {
            if (i > 0) b.Append(",\n");
            int ii = i;
            b.Append(Safe(() => {
                var p = ps.Index[ii];
                return "{\"index\":" + ii + "," + Common(p.DisplayName, () => p.DataType, () => p.Visible, () => p.ReadOnly, () => p.Enumeration, () => p.MinMaxValidator)
                     + ",\"site\":" + Safe(() => Site(p.Site)) + "}";
            }));
        }
        b.Append("\n],\n");
        var ts = pkg.Tables; int tc = ts.Count;
        b.Append("\"tableCount\":" + tc + ",\n\"tables\":[\n");
        for (int i = 0; i < tc; i++) {
            if (i > 0) b.Append(",\n");
            int ii = i;
            b.Append(Safe(() => {
                var t = ts.Index[ii];
                var sb = new StringBuilder("{\"index\":" + ii + "," + Common(t.DisplayName, () => t.DataType, () => t.Visible, () => t.ReadOnly, () => t.Enumeration, () => t.MinMaxValidator));
                IMtcTableAxis x = null, y = null, z = null;
                try { x = t.XAxis; } catch { } try { y = t.YAxis; } catch { } try { z = t.ZAxis; } catch { }
                sb.Append(",\"x\":" + Safe(() => Axis(x)) + ",\"y\":" + Safe(() => Axis(y)) + ",\"z\":" + Safe(() => Axis(z)));
                if (full) {
                    int nx = Used(x), ny = Used(y), nz = Used(z);
                    sb.Append(",\"cellShape\":[" + nx + "," + ny + "," + nz + "],\"cells\":[");
                    bool first = true;
                    for (int k = 0; k < nz; k++) for (int jj = 0; jj < ny; jj++) for (int q = 0; q < nx; q++) {
                        if (!first) sb.Append(','); first = false;
                        uint qq = (uint)q, jj2 = (uint)jj, kk = (uint)k;
                        sb.Append(Safe(() => { var s = t.Site[qq, jj2, kk]; return "[" + J.Num(s.Device.Value) + "," + J.Num(s.Display.Value) + "]"; }));
                    }
                    sb.Append("],\"cellUnits\":" + Safe(() => { var s = t.Site[0, 0, 0]; return "[" + J.Str(s.Device.Unit) + "," + J.Str(s.Display.Unit) + "]"; }));
                }
                return sb.Append('}').ToString();
            }));
        }
        b.Append("\n]\n}\n");
        return b.ToString();
    }

    // Wait while pumping this STA's messages: a plain Thread.Sleep blocks COM
    // traffic between this client and the out-of-process M1 Tune server.
    public static void Pump(int ms) {
        var end = DateTime.UtcNow.AddMilliseconds(ms);
        while (DateTime.UtcNow < end) { System.Windows.Forms.Application.DoEvents(); System.Threading.Thread.Sleep(20); }
    }

    public static int Installed(string outPath) {
        RetryFilter.Register();
        var app = (IMtcM1TuneApplication1)new Tune();
        try {
            var ip = app.InstalledPackages; int n = ip.Count;
            var b = new StringBuilder("{\"nativeVersion\":" + J.Str(Safe(() => app.Version)) + ",\"installed\":[\n");
            for (int i = 0; i < n; i++) {
                int ii = i; if (i > 0) b.Append(",\n");
                b.Append(Safe(() => { var x = (IMtcPackageInfo1)ip[ii];
                    return "{\"fileName\":" + J.Str(x.FileName) + ",\"firmware\":" + J.Str(x.Firmware) + ",\"firmwareVersion\":" + J.Str(x.FirmwareVersion)
                         + ",\"hardware\":" + J.Str(x.Hardware) + ",\"modified\":" + J.Str(x.ModifiedDateTime) + ",\"imported\":" + J.Str(x.ImportedDateTime) + "}"; }));
            }
            File.WriteAllText(outPath, b.Append("\n]}\n").ToString(), new UTF8Encoding(false));
            return 0;
        } finally { try { app.Exit(); } catch { } Marshal.FinalReleaseComObject(app); RetryFilter.Revoke(); }
    }

    // mode: "extract" | "info"
    public static int Run(string mode, string packagePath, string outPath, bool full) {
        RetryFilter.Register();
        var app = (IMtcM1TuneApplication1)new Tune();
        try {
            string before = Sha(packagePath);
            var pkgs = (IMtcPackages2)app.Packages;
            pkgs.CloseAll();
            // MoTeC's own sample uses Load(path, AutoMigrate=false) then Item(0);
            // the returning Load(path) overload returned null in run-001.
            if (Environment.GetEnvironmentVariable("M1A_VISIBLE") == "1") app.Visible = true;
            pkgs.Load(packagePath, false);
            // Load may complete asynchronously: poll up to 60 s.
            // The collection object is re-fetched on every poll: a reference
            // taken before Load kept reporting 0 while the GUI showed the
            // package open (run-003).
            for (int w = 0; w < 120; w++) {
                pkgs = (IMtcPackages2)app.Packages;
                if (pkgs.Count > 0) break;
                Pump(500);
            }
            Console.WriteLine("open packages after load: " + pkgs.Count);
            if (pkgs.Count < 1) throw new Exception("package did not open");
            var pkg = (IMtcPackage3)pkgs[0];
            string snap = mode == "info"
                ? "{\"localFileName\":" + J.Str(Safe(() => pkg.LocalFileName)) + ",\"params\":" + Safe(() => pkg.Parameters.Count.ToString()) + ",\"tables\":" + Safe(() => pkg.Tables.Count.ToString()) + "}"
                : Snapshot(app, pkg, packagePath, before, full);
            File.WriteAllText(outPath, snap, new UTF8Encoding(false));
            pkgs.CloseAll();
            string after = Sha(packagePath);
            Console.WriteLine("source sha256 before=" + before + " after=" + after + (before == after ? " UNCHANGED" : " CHANGED"));
            return before == after ? 0 : 3;
        } finally {
            try { app.Exit(); } catch { }
            Marshal.FinalReleaseComObject(app);
            RetryFilter.Revoke();
        }
    }
}
