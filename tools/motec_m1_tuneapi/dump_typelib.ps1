# M1-A investigation tool: dump the M1 Tune COM type library (interfaces,
# members, signatures, help strings) to text WITHOUT launching M1 Tune.
# Reads the typelib resource embedded in M1Tune.exe via oleaut32
# LoadTypeLibEx(REGKIND_NONE): read-only, registers nothing.
param(
    [string]$Exe = "D:\Program Files\MoTeC\M1\Tune\1.5\M1Tune.exe",
    [Parameter(Mandatory = $true)][string]$Out
)
$ErrorActionPreference = 'Stop'
Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using TYPEDESC = System.Runtime.InteropServices.ComTypes.TYPEDESC;
using TYPEATTR = System.Runtime.InteropServices.ComTypes.TYPEATTR;
using VARDESC = System.Runtime.InteropServices.ComTypes.VARDESC;
using FUNCDESC = System.Runtime.InteropServices.ComTypes.FUNCDESC;
using ELEMDESC = System.Runtime.InteropServices.ComTypes.ELEMDESC;
using VARKIND = System.Runtime.InteropServices.ComTypes.VARKIND;
using INVOKEKIND = System.Runtime.InteropServices.ComTypes.INVOKEKIND;
public static class TlbDump {
    [DllImport("oleaut32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
    static extern void LoadTypeLibEx(string file, int regkind, out ITypeLib lib);
    static string Td(ITypeInfo ti, TYPEDESC td) {
        VarEnum vt = (VarEnum)td.vt;
        if (vt == VarEnum.VT_PTR) return Td(ti, (TYPEDESC)Marshal.PtrToStructure(td.lpValue, typeof(TYPEDESC))) + "*";
        if (vt == VarEnum.VT_SAFEARRAY) return "SAFEARRAY(" + Td(ti, (TYPEDESC)Marshal.PtrToStructure(td.lpValue, typeof(TYPEDESC))) + ")";
        if (vt == VarEnum.VT_USERDEFINED) {
            ITypeInfo r; ti.GetRefTypeInfo((int)td.lpValue.ToInt64(), out r);
            string n, d, h; int c; r.GetDocumentation(-1, out n, out d, out c, out h); return n;
        }
        return vt.ToString().Replace("VT_", "");
    }
    public static string Dump(string file) {
        ITypeLib lib; LoadTypeLibEx(file, 2, out lib);
        var sb = new StringBuilder();
        string ln, ld, lh; int lc; lib.GetDocumentation(-1, out ln, out ld, out lc, out lh);
        sb.AppendLine("TYPELIB " + ln + " :: " + ld);
        int n = lib.GetTypeInfoCount();
        for (int i = 0; i < n; i++) {
            ITypeInfo ti; lib.GetTypeInfo(i, out ti);
            string name, doc, hf; int hc; ti.GetDocumentation(-1, out name, out doc, out hc, out hf);
            IntPtr pa; ti.GetTypeAttr(out pa);
            TYPEATTR ta = (TYPEATTR)Marshal.PtrToStructure(pa, typeof(TYPEATTR));
            sb.AppendLine(); sb.AppendLine(ta.typekind + " " + name + "  {" + ta.guid + "}" + (string.IsNullOrEmpty(doc) ? "" : "  // " + doc));
            for (int k = 0; k < ta.cImplTypes; k++) {
                int href; ti.GetRefTypeOfImplType(k, out href); ITypeInfo b; ti.GetRefTypeInfo(href, out b);
                string bn, bd, bh; int bc; b.GetDocumentation(-1, out bn, out bd, out bc, out bh); sb.AppendLine("  : " + bn);
            }
            for (int v = 0; v < ta.cVars; v++) {
                IntPtr pv; ti.GetVarDesc(v, out pv); VARDESC vd = (VARDESC)Marshal.PtrToStructure(pv, typeof(VARDESC));
                string[] nm = new string[1]; int got; ti.GetNames(vd.memid, nm, 1, out got);
                string val = "";
                if (vd.varkind == VARKIND.VAR_CONST) { try { val = " = " + Marshal.GetObjectForNativeVariant(vd.desc.lpvarValue); } catch { } }
                sb.AppendLine("  var " + nm[0] + val); ti.ReleaseVarDesc(pv);
            }
            for (int f = 0; f < ta.cFuncs; f++) {
                IntPtr pf; ti.GetFuncDesc(f, out pf); FUNCDESC fd = (FUNCDESC)Marshal.PtrToStructure(pf, typeof(FUNCDESC));
                string[] nm = new string[fd.cParams + 1]; int got; ti.GetNames(fd.memid, nm, nm.Length, out got);
                string fdoc, fh; int fc; string fn; ti.GetDocumentation(fd.memid, out fn, out fdoc, out fc, out fh);
                var ps = new StringBuilder();
                int sz = Marshal.SizeOf(typeof(ELEMDESC));
                for (int p = 0; p < fd.cParams; p++) {
                    ELEMDESC ed = (ELEMDESC)Marshal.PtrToStructure(new IntPtr(fd.lprgelemdescParam.ToInt64() + p * sz), typeof(ELEMDESC));
                    if (p > 0) ps.Append(", ");
                    ps.Append(Td(ti, ed.tdesc) + " " + (p + 1 < got ? nm[p + 1] : "p" + p));
                }
                string kind = fd.invkind == INVOKEKIND.INVOKE_FUNC ? "func" : fd.invkind.ToString().Replace("INVOKE_", "").ToLower();
                sb.AppendLine("  " + kind + " " + Td(ti, fd.elemdescFunc.tdesc) + " " + nm[0] + "(" + ps + ")" + (string.IsNullOrEmpty(fdoc) ? "" : "  // " + fdoc));
                ti.ReleaseFuncDesc(pf);
            }
            ti.ReleaseTypeAttr(pa);
        }
        return sb.ToString();
    }
}
'@
[TlbDump]::Dump($Exe) | Set-Content -Path $Out -Encoding utf8
"wrote $Out"
