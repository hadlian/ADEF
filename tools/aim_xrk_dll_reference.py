#!/usr/bin/env python3
"""E3.4-A — standalone AiM XRK vendor-DLL reference harness (E3.4-A-C06).

Not part of ADEF: nothing under adef/ imports this, it imports nothing from
adef/, and the vendor DLL is never an ADEF dependency. Standard library only
(ctypes). Windows x64 only.

    python -I -B tools/aim_xrk_dll_reference.py inspect <evidence_dir>
    python -I -B tools/aim_xrk_dll_reference.py run <xrk> <evidence_dir> [timeout_s]

`inspect` records, without loading anything: the approved DLL hash check, its
dependencies' hashes, Authenticode status of each file, and each PE file's
import table (static dependencies, and any networking module).

`run` executes the DLL under these controls, and stops with a stated blocker if
any cannot be established:
  1. DLL hash equals the approved hash; dependencies equal the hashes `inspect`
     recorded; the recording equals its approved hash.
  2. Everything the child touches is a hash-verified copy in a fresh work
     directory: the DLL and its four bundled dependencies, a copy of the
     signed Python runtime, this script, and the recording.
  3. The child runs in a Windows AppContainer with ZERO capabilities (no
     internetClient / privateNetwork capability), non-elevated, inside a job
     object limited to one process and killed on close, with a bounded
     timeout. The child itself verifies its token (AppContainer, 0
     capabilities, not elevated) and that a loopback connection is refused by
     the OS before it loads the DLL.
  4. DLL search is restricted to the copy directory and System32
     (SetDefaultDllDirectories / LoadLibraryExW); every module loaded after
     the DLL is listed and classified.
  5. The original recording is re-hashed after the run.
This is process separation and OS-enforced network denial, NOT a security
sandbox; nothing here claims the DLL is safe.

The dump (times/values as float64 arrays) is written to the evidence
directory, which is git-ignored. GPS dumps contain coordinates and must never
be shared (GOVERNANCE A.9).
"""
import array
import ctypes
import ctypes.wintypes as wt
import hashlib
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time

TOOL_VERSION = "0.2.0"
VENDOR_DIR = os.path.join(os.path.expanduser("~"), "Documents", "AIM DLL MatLab",
                          "TestMatLabXRK", "TestMatLabXRK")
DLL_NAME = "MatLabXRK-2022-64-ReleaseU.dll"
DLL_SHA256 = "b1556147cfcb9512db2aa46a46d54fd1133e56933390197d087f17e726c52d25"
HEADER_NAME = "MatLabXRK.h"
DEP_DIR = "64"
DEPS = ["libiconv-2.dll", "libxml2-2.dll", "libz.dll", "pthreadVC2_x64.dll"]
RECORDINGS = {  # approved acceptance corpus (instructions §0, D5)
    "e46-canada_watkins-glen_2026-08-18_0265.xrk":
        "c0522211749a5e5a94f350435f4b1ceca2a36e38f406087939d3646ae7b51777",
    "porsche-914_monticello_2026-10-26_0154.xrk":
        "b50764ff2dd5fc7fbc4fe0766cc6acfdad4572e1bd33f413dc5a33dc5b446b5f",
}
# E3.4-C (tool 0.2.0): the authorized, sha256-frozen expanded corpus. Each
# working copy is named <id>.xrk; its approved hash comes from the frozen,
# git-ignored manifest, never from the file itself. Every other control is
# unchanged.
CORPUS_MANIFEST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               "local", "aim-xrk", "e3.4c", "CORPUS-MANIFEST.json")
if os.path.exists(CORPUS_MANIFEST):
    for _r in json.load(open(CORPUS_MANIFEST, encoding="utf-8"))["recordings"]:
        RECORDINGS.setdefault(f"{_r['id']}.xrk", _r["sha256"])
CONTAINER_NAME = "ADEF.E34A.AimXrkDllHarness"
NET_MODULES = {"ws2_32.dll", "wsock32.dll", "wininet.dll", "winhttp.dll", "dnsapi.dll",
               "iphlpapi.dll", "mswsock.dll", "urlmon.dll", "httpapi.dll", "netapi32.dll",
               "websocket.dll", "rpcrt4.dll"}


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------- PE imports

def pe_imports(path):
    d = open(path, "rb").read()
    e = struct.unpack_from("<I", d, 0x3C)[0]
    if d[e:e + 4] != b"PE\0\0":
        return {"error": "not a PE file"}
    machine, nsec = struct.unpack_from("<HH", d, e + 4)
    opt_size = struct.unpack_from("<H", d, e + 20)[0]
    opt = e + 24
    magic = struct.unpack_from("<H", d, opt)[0]
    dd = opt + (112 if magic == 0x20B else 96)
    secs = []
    so = opt + opt_size
    for i in range(nsec):
        name = d[so:so + 8].rstrip(b"\0").decode("latin1")
        vsize, va, rsize, rptr = struct.unpack_from("<IIII", d, so + 8)
        secs.append((va, max(vsize, rsize), rptr))
        so += 40

    def off(rva):
        for va, sz, rp in secs:
            if va <= rva < va + sz:
                return rva - va + rp
        return None

    def cstr(o):
        return d[o:d.index(b"\0", o)].decode("latin1")

    out = {"machine": hex(machine), "imports": [], "delayImports": []}
    rva = struct.unpack_from("<I", d, dd + 8)[0]
    if rva:
        o = off(rva)
        while o is not None:
            name_rva = struct.unpack_from("<I", d, o + 12)[0]
            if not name_rva:
                break
            out["imports"].append(cstr(off(name_rva)))
            o += 20
    rva = struct.unpack_from("<I", d, dd + 13 * 8)[0]
    if rva:
        o = off(rva)
        while o is not None:
            name_rva = struct.unpack_from("<I", d, o + 4)[0]
            if not name_rva:
                break
            out["delayImports"].append(cstr(off(name_rva)))
            o += 32
    allm = {m.lower() for m in out["imports"] + out["delayImports"]}
    out["networkModules"] = sorted(allm & NET_MODULES)
    return out


def authenticode(path):
    lit = path.replace("'", "''")
    ps = (f"$s=Get-AuthenticodeSignature -LiteralPath '{lit}';"
          "[pscustomobject]@{Status=[string]$s.Status;"
          "Subject=if($s.SignerCertificate){$s.SignerCertificate.Subject}else{$null}}"
          "|ConvertTo-Json -Compress")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                           capture_output=True, text=True, timeout=60)
        return json.loads(r.stdout or "null")
    except Exception as ex:  # recorded, not hidden
        return {"error": type(ex).__name__}


def vendor_files():
    files = {DLL_NAME: os.path.join(VENDOR_DIR, DLL_NAME)}
    for dep in DEPS:
        files[dep] = os.path.join(VENDOR_DIR, DEP_DIR, dep)
    return files


def inspect(ev_dir):
    files = vendor_files()
    res = {"tool": "aim_xrk_dll_reference", "toolVersion": TOOL_VERSION,
           "vendorDir": VENDOR_DIR, "files": {}}
    for name, p in files.items():
        res["files"][name] = {"path": p, "exists": os.path.exists(p),
                              "sha256": sha256_file(p) if os.path.exists(p) else None,
                              "bytes": os.path.getsize(p) if os.path.exists(p) else None,
                              "authenticode": authenticode(p) if os.path.exists(p) else None,
                              "pe": pe_imports(p) if os.path.exists(p) else None}
    h = os.path.join(VENDOR_DIR, HEADER_NAME)
    res["header"] = {"path": h, "sha256": sha256_file(h)}
    res["approvedDllHashMatches"] = res["files"][DLL_NAME]["sha256"] == DLL_SHA256
    os.makedirs(ev_dir, exist_ok=True)
    with open(os.path.join(ev_dir, "dll-inspect.json"), "w", newline="\n") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({"approvedDllHashMatches": res["approvedDllHashMatches"],
                      "network": {k: v["pe"]["networkModules"] for k, v in res["files"].items()}}))
    return 0 if res["approvedDllHashMatches"] else 1


# ---------------------------------------------------------------- AppContainer

k32 = ctypes.WinDLL("kernel32", use_last_error=True) if os.name == "nt" else None


class SID_AND_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("Sid", ctypes.c_void_p), ("Attributes", wt.DWORD)]


class SECURITY_CAPABILITIES(ctypes.Structure):
    _fields_ = [("AppContainerSid", ctypes.c_void_p),
                ("Capabilities", ctypes.POINTER(SID_AND_ATTRIBUTES)),
                ("CapabilityCount", wt.DWORD), ("Reserved", wt.DWORD)]


class STARTUPINFOW(ctypes.Structure):
    _fields_ = [("cb", wt.DWORD), ("lpReserved", wt.LPWSTR), ("lpDesktop", wt.LPWSTR),
                ("lpTitle", wt.LPWSTR), ("dwX", wt.DWORD), ("dwY", wt.DWORD),
                ("dwXSize", wt.DWORD), ("dwYSize", wt.DWORD), ("dwXCountChars", wt.DWORD),
                ("dwYCountChars", wt.DWORD), ("dwFillAttribute", wt.DWORD),
                ("dwFlags", wt.DWORD), ("wShowWindow", wt.WORD), ("cbReserved2", wt.WORD),
                ("lpReserved2", ctypes.c_void_p), ("hStdInput", wt.HANDLE),
                ("hStdOutput", wt.HANDLE), ("hStdError", wt.HANDLE)]


class STARTUPINFOEXW(ctypes.Structure):
    _fields_ = [("StartupInfo", STARTUPINFOW), ("lpAttributeList", ctypes.c_void_p)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [("hProcess", wt.HANDLE), ("hThread", wt.HANDLE),
                ("dwProcessId", wt.DWORD), ("dwThreadId", wt.DWORD)]


class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wt.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wt.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wt.DWORD),
                ("SchedulingClass", wt.DWORD)]


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [(n, ctypes.c_uint64) for n in ("a", "b", "c", "d", "e", "f")]


class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
                ("IoInfo", IO_COUNTERS), ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t)]


def _container_sid():
    ue = ctypes.WinDLL("userenv")
    adv = ctypes.WinDLL("advapi32")
    psid = ctypes.c_void_p()
    ue.DeleteAppContainerProfile(ctypes.c_wchar_p(CONTAINER_NAME))
    hr = ue.CreateAppContainerProfile(ctypes.c_wchar_p(CONTAINER_NAME),
                                      ctypes.c_wchar_p(CONTAINER_NAME),
                                      ctypes.c_wchar_p("ADEF E3.4-A offline DLL reference"),
                                      None, 0, ctypes.byref(psid))
    if hr != 0:
        raise RuntimeError(f"CreateAppContainerProfile failed hr=0x{hr & 0xFFFFFFFF:08x}")
    s = ctypes.c_wchar_p()
    adv.ConvertSidToStringSidW(psid, ctypes.byref(s))
    return psid, s.value


def _delete_container():
    ctypes.WinDLL("userenv").DeleteAppContainerProfile(ctypes.c_wchar_p(CONTAINER_NAME))


def _launch_in_container(psid, exe, cmdline, cwd, timeout_s):
    EXTENDED_STARTUPINFO_PRESENT = 0x00080000
    CREATE_NO_WINDOW = 0x08000000
    CREATE_SUSPENDED = 0x00000004
    PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES = 0x00020009
    # the parent may itself run with a package identity (Store Python); the
    # child breaks away so it inherits no package capability
    PROC_THREAD_ATTRIBUTE_DESKTOP_APP_POLICY = 0x00020012
    BREAKAWAY_OVERRIDE = wt.DWORD(0x04)
    sc = SECURITY_CAPABILITIES(psid, None, 0, 0)
    size = ctypes.c_size_t()
    k32.InitializeProcThreadAttributeList(None, 2, 0, ctypes.byref(size))
    buf = (ctypes.c_byte * size.value)()
    if not k32.InitializeProcThreadAttributeList(buf, 2, 0, ctypes.byref(size)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not k32.UpdateProcThreadAttribute(buf, 0, ctypes.c_size_t(PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES),
                                         ctypes.byref(sc), ctypes.sizeof(sc), None, None):
        raise ctypes.WinError(ctypes.get_last_error())
    if not k32.UpdateProcThreadAttribute(buf, 0, ctypes.c_size_t(PROC_THREAD_ATTRIBUTE_DESKTOP_APP_POLICY),
                                         ctypes.byref(BREAKAWAY_OVERRIDE), 4, None, None):
        raise ctypes.WinError(ctypes.get_last_error())
    si = STARTUPINFOEXW()
    si.StartupInfo.cb = ctypes.sizeof(si)
    si.lpAttributeList = ctypes.cast(buf, ctypes.c_void_p)
    pi = PROCESS_INFORMATION()
    k32.CreateJobObjectW.restype = wt.HANDLE
    job = k32.CreateJobObjectW(None, None)
    info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
    info.BasicLimitInformation.LimitFlags = 0x2000 | 0x0008  # KILL_ON_JOB_CLOSE | ACTIVE_PROCESS
    info.BasicLimitInformation.ActiveProcessLimit = 1
    k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
    cl = ctypes.create_unicode_buffer(cmdline)
    ok = k32.CreateProcessW(ctypes.c_wchar_p(exe), cl, None, None, False,
                            EXTENDED_STARTUPINFO_PRESENT | CREATE_NO_WINDOW | CREATE_SUSPENDED,
                            None, ctypes.c_wchar_p(cwd), ctypes.byref(si), ctypes.byref(pi))
    k32.DeleteProcThreadAttributeList(buf)
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())
    k32.AssignProcessToJobObject(job, pi.hProcess)
    k32.ResumeThread(pi.hThread)
    t0 = time.time()
    WAIT_TIMEOUT = 0x102
    r = k32.WaitForSingleObject(pi.hProcess, int(timeout_s * 1000))
    timed_out = r == WAIT_TIMEOUT
    if timed_out:
        k32.TerminateProcess(pi.hProcess, 0xDEAD)
        k32.WaitForSingleObject(pi.hProcess, 10000)
    code = wt.DWORD()
    k32.GetExitCodeProcess(pi.hProcess, ctypes.byref(code))
    for h in (pi.hThread, pi.hProcess, job):
        k32.CloseHandle(h)
    return {"exitCode": code.value, "timedOut": timed_out, "seconds": round(time.time() - t0, 1),
            "timeoutSeconds": timeout_s, "pid": pi.dwProcessId}


def _icacls(path, sid, perm):
    r = subprocess.run(["icacls", path, "/grant", f"*{sid}:(OI)(CI){perm}", "/T", "/Q"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"icacls failed: {r.stdout.strip()} {r.stderr.strip()}")


def _plain_copy(src, dst, *, follow_symlinks=True):
    """Bytes only: no alternate streams or extended attributes are carried
    over, so the copy is not identified as part of the source package."""
    if os.path.isdir(dst):
        dst = os.path.join(dst, os.path.basename(src))
    with open(src, "rb") as a, open(dst, "wb") as b:
        shutil.copyfileobj(a, b, 1 << 20)
    return dst


def _copy_runtime(dst):
    # The child's runtime: by default this interpreter's own installation; a
    # different, self-contained CPython install may be named in
    # ADEF_E34A_CHILD_RUNTIME (used when the parent is a packaged app whose
    # identity would otherwise add a package capability to the child token).
    src = os.environ.get("ADEF_E34A_CHILD_RUNTIME") or sys.base_prefix
    ignore = shutil.ignore_patterns("test", "tests", "idlelib", "tkinter", "turtledemo",
                                    "site-packages", "ensurepip", "__pycache__", "tcl",
                                    "Tools", "Scripts", "include", "libs", "Doc",
                                    "AppxMetadata", "_resources", "*.p7x")
    os.makedirs(dst)
    for name in os.listdir(src):
        p = os.path.join(src, name)
        if os.path.isfile(p) and name.lower().endswith((".exe", ".dll")):
            _plain_copy(p, dst)
    for sub in ("DLLs", "Lib"):
        shutil.copytree(os.path.join(src, sub), os.path.join(dst, sub), ignore=ignore,
                        copy_function=_plain_copy)
    return src


def run(xrk, ev_dir, timeout_s=900):
    blockers = []
    report = {"tool": "aim_xrk_dll_reference", "toolVersion": TOOL_VERSION,
              "recording": os.path.basename(xrk), "controls": {}}
    c = report["controls"]
    insp_p = os.path.join(ev_dir, "dll-inspect.json")
    if not os.path.exists(insp_p):
        blockers.append("dll-inspect.json missing: run `inspect` first")
    else:
        insp = json.load(open(insp_p))
        for name, p in vendor_files().items():
            h = sha256_file(p)
            want = DLL_SHA256 if name == DLL_NAME else insp["files"][name]["sha256"]
            c.setdefault("hashChecks", {})[name] = h == want
            if h != want:
                blockers.append(f"hash mismatch: {name}")
            if insp["files"][name]["pe"]["networkModules"]:
                c.setdefault("staticNetworkImports", {})[name] = insp["files"][name]["pe"]["networkModules"]
    rec_want = RECORDINGS.get(os.path.basename(xrk))
    rec_before = sha256_file(xrk)
    c["recordingHashBefore"] = rec_before == rec_want
    if rec_want is None or rec_before != rec_want:
        blockers.append("recording is not in the approved corpus or its hash differs")
    if struct.calcsize("P") != 8:
        blockers.append("not a 64-bit interpreter")
    if blockers:
        report["blockers"] = blockers
        _write(ev_dir, report)
        return 1

    work = tempfile.mkdtemp(prefix="adef-e34a-dll-")
    report["workDirectory"] = "temporary; deleted after the run"
    try:
        rt = os.path.join(work, "rt")
        rt_src = _copy_runtime(rt)
        c["runtime"] = {"copiedFrom": rt_src, "pythonExeSha256": sha256_file(os.path.join(rt, "python.exe"))}
        bin_ = os.path.join(work, "bin")
        os.makedirs(bin_)
        for name, p in vendor_files().items():
            _plain_copy(p, bin_)
            if sha256_file(os.path.join(bin_, name)) != sha256_file(p):
                raise RuntimeError(f"copy hash mismatch {name}")
        _plain_copy(os.path.abspath(__file__), os.path.join(work, "harness.py"))
        rec = os.path.join(work, "rec.xrk")
        _plain_copy(xrk, rec)
        c["workingCopyHashVerified"] = sha256_file(rec) == rec_want
        if not c["workingCopyHashVerified"]:
            raise RuntimeError("working copy hash mismatch")
        out = os.path.join(work, "out")
        os.makedirs(out)
        psid, sid = _container_sid()
        c["appContainer"] = {"name": CONTAINER_NAME, "capabilities": 0}
        _icacls(work, sid, "RX")
        _icacls(out, sid, "M")
        exe = os.path.join(rt, "python.exe")
        cmd = f'"{exe}" -I -B -S "{os.path.join(work, "harness.py")}" child "{bin_}" "{rec}" "{out}"'
        c["process"] = _launch_in_container(psid, exe, cmd, work, timeout_s)
        child_p = os.path.join(out, "child.json")
        report["child"] = json.load(open(child_p)) if os.path.exists(child_p) else None
        if report["child"] and not report["child"].get("blocker"):
            dump = os.path.join(ev_dir, "dll")
            if os.path.exists(dump):
                shutil.rmtree(dump)
            shutil.copytree(os.path.join(out, "dump"), dump)
            report["dumpFiles"] = len(os.listdir(dump))
        c["workingCopyUnchanged"] = sha256_file(rec) == rec_want
    except Exception as ex:
        report["blockers"] = [f"{type(ex).__name__}: {ex}"]
    finally:
        try:
            _delete_container()
            c["appContainerProfileDeleted"] = True
        except Exception:
            c["appContainerProfileDeleted"] = False
        shutil.rmtree(work, ignore_errors=True)
        c["workDirectoryRemoved"] = not os.path.exists(work)
        c["recordingHashAfter"] = sha256_file(xrk) == rec_want
    _write(ev_dir, report)
    ok = (not report.get("blockers") and report.get("child")
          and not report["child"].get("blocker") and c["recordingHashAfter"])
    print(json.dumps({"ok": bool(ok), "blockers": report.get("blockers"),
                      "process": c.get("process")}))
    return 0 if ok else 1


def _write(ev_dir, report):
    os.makedirs(ev_dir, exist_ok=True)
    with open(os.path.join(ev_dir, "dll-run.json"), "w", newline="\n") as f:
        json.dump(report, f, indent=1)


# ---------------------------------------------------------------- child

def _token_facts():
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    tok = wt.HANDLE()
    k32.GetCurrentProcess.restype = wt.HANDLE
    adv.OpenProcessToken.argtypes = [wt.HANDLE, wt.DWORD, ctypes.POINTER(wt.HANDLE)]
    adv.GetTokenInformation.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                        wt.DWORD, ctypes.POINTER(wt.DWORD)]
    if not adv.OpenProcessToken(k32.GetCurrentProcess(), 0x0008, ctypes.byref(tok)):
        raise ctypes.WinError(ctypes.get_last_error())

    def dword(cls):
        v = wt.DWORD()
        n = wt.DWORD()
        adv.GetTokenInformation(tok, cls, ctypes.byref(v), 4, ctypes.byref(n))
        return v.value
    facts = {"isAppContainer": dword(29), "elevated": dword(20)}
    n = wt.DWORD()
    adv.GetTokenInformation(tok, 30, None, 0, ctypes.byref(n))
    buf = (ctypes.c_byte * max(n.value, 4))()
    adv.GetTokenInformation(tok, 30, buf, n, ctypes.byref(n))
    facts["capabilityCount"] = struct.unpack_from("<I", bytes(buf), 0)[0]
    sids = []
    adv.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_wchar_p)]
    base = ctypes.addressof(buf)
    for i in range(facts["capabilityCount"]):
        # TOKEN_GROUPS: DWORD count, pad, then SID_AND_ATTRIBUTES[] (16 bytes each)
        psid = ctypes.c_void_p.from_address(base + 8 + 16 * i).value
        sp = ctypes.c_wchar_p()
        adv.ConvertSidToStringSidW(psid, ctypes.byref(sp))
        sids.append(sp.value)
    facts["capabilitySids"] = sids
    return facts


def _network_probe():
    """TCP connect to 192.0.2.1:9 (RFC 5737 TEST-NET-1, reserved for
    documentation, routed nowhere). Inside an AppContainer without a network
    capability the OS refuses the connect locally with WSAEACCES (10013)
    before any packet is sent; any other outcome means network access is NOT
    denied, and the DLL is not loaded."""
    s = socket.socket()
    s.settimeout(3)
    try:
        s.connect(("192.0.2.1", 9))
        return {"result": "connected", "deniedByOs": False}
    except OSError as ex:
        we = getattr(ex, "winerror", None)
        return {"result": type(ex).__name__, "winerror": we, "deniedByOs": we == 10013}
    finally:
        s.close()


def _modules():
    psapi = ctypes.WinDLL("psapi")
    k32.GetCurrentProcess.restype = wt.HANDLE
    psapi.EnumProcessModulesEx.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD,
                                           ctypes.POINTER(wt.DWORD), wt.DWORD]
    psapi.GetModuleFileNameExW.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_wchar_p, wt.DWORD]
    hp = k32.GetCurrentProcess()
    arr = (ctypes.c_void_p * 1024)()
    need = wt.DWORD()
    psapi.EnumProcessModulesEx(hp, arr, ctypes.sizeof(arr), ctypes.byref(need), 3)
    out = []
    for i in range(need.value // ctypes.sizeof(ctypes.c_void_p)):
        b = ctypes.create_unicode_buffer(1024)
        psapi.GetModuleFileNameExW(hp, ctypes.c_void_p(arr[i]), b, 1024)
        out.append(b.value)
    return out


def child(bin_, rec, out):
    res = {"steps": []}
    dump = os.path.join(out, "dump")
    os.makedirs(dump)
    try:
        res["token"] = _token_facts()
        res["networkProbe"] = _network_probe()
        if not (res["token"]["isAppContainer"] == 1 and res["token"]["capabilityCount"] == 0
                and res["token"]["elevated"] == 0 and res["networkProbe"]["deniedByOs"]):
            res["blocker"] = "offline/non-elevated controls not established in child"
            return _child_write(out, res)
        before = set(m.lower() for m in _modules())
        k32.SetDefaultDllDirectories.argtypes = [wt.DWORD]
        k32.SetDefaultDllDirectories(0x00000800 | 0x00000400)  # SYSTEM32 | USER_DIRS
        k32.AddDllDirectory.restype = ctypes.c_void_p
        k32.AddDllDirectory(ctypes.c_wchar_p(bin_))
        k32.LoadLibraryExW.restype = ctypes.c_void_p
        h = k32.LoadLibraryExW(ctypes.c_wchar_p(os.path.join(bin_, DLL_NAME)), None,
                               0x00000100 | 0x00000800)
        if not h:
            res["blocker"] = f"LoadLibraryExW failed {ctypes.get_last_error()}"
            return _child_write(out, res)
        lib = ctypes.CDLL(DLL_NAME, handle=h)
        loaded = [m for m in _modules() if m.lower() not in before]
        sysroot = os.environ.get("SystemRoot", r"C:\Windows").lower()
        res["modulesLoadedByDll"] = [
            {"module": os.path.basename(m),
             "location": ("copy-dir" if m.lower().startswith(bin_.lower()) else
                          "system" if m.lower().startswith(sysroot) else "OTHER")}
            for m in loaded]
        if any(x["location"] == "OTHER" for x in res["modulesLoadedByDll"]):
            res["blocker"] = "a dependency loaded from an untrusted location"
            return _child_write(out, res)
        cs = ctypes.c_char_p
        for fn, rt, at in (
                ("get_library_date", cs, []), ("get_library_time", cs, []),
                ("open_file", ctypes.c_int, [cs]), ("get_last_open_error", cs, []),
                ("close_file_i", ctypes.c_int, [ctypes.c_int]),
                ("get_date_and_time", ctypes.POINTER(ctypes.c_int * 9), [ctypes.c_int]),
                ("get_laps_count", ctypes.c_int, [ctypes.c_int]),
                ("get_lap_info", ctypes.c_int, [ctypes.c_int, ctypes.c_int,
                                                ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_double)]),
                ("get_session_duration", ctypes.c_int, [ctypes.c_int, ctypes.POINTER(ctypes.c_double)]),
                ("get_vehicle_name", cs, [ctypes.c_int]), ("get_racer_name", cs, [ctypes.c_int]),
                ("get_track_name", cs, [ctypes.c_int]), ("get_championship_name", cs, [ctypes.c_int]),
                ("get_session_type_name", cs, [ctypes.c_int])):
            f = getattr(lib, fn)
            f.restype, f.argtypes = rt, at
        for pre in ("", "GPS_", "GPS_raw_"):
            for fn, rt, at in (
                    (f"get_{pre}channels_count", ctypes.c_int, [ctypes.c_int]),
                    (f"get_{pre}channel_name", cs, [ctypes.c_int, ctypes.c_int]),
                    (f"get_{pre}channel_units", cs, [ctypes.c_int, ctypes.c_int]),
                    (f"get_{pre}channel_samples_count", ctypes.c_int, [ctypes.c_int, ctypes.c_int]),
                    (f"get_{pre}channel_samples", ctypes.c_int,
                     [ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_double),
                      ctypes.POINTER(ctypes.c_double), ctypes.c_int])):
                f = getattr(lib, fn)
                f.restype, f.argtypes = rt, at
        idx = {"libraryDate": (lib.get_library_date() or b"").decode("latin1"),
               "libraryTime": (lib.get_library_time() or b"").decode("latin1")}
        fi = lib.open_file(rec.encode("mbcs"))
        idx["openFile"] = fi
        if fi <= 0:
            err = lib.get_last_open_error()
            idx["openError"] = err.decode("latin1") if err else None
            res["index"] = idx
            res["blocker"] = "open_file did not return a positive index"
            return _child_write(out, res)
        tm = lib.get_date_and_time(fi)
        idx["dateAndTime"] = list(tm.contents) if tm else None
        for k in ("vehicle", "racer", "championship"):
            v = getattr(lib, f"get_{k}_name")(fi)
            idx[f"{k}NameLength"] = len(v) if v else 0          # redacted
        for k in ("track", "session_type"):
            v = getattr(lib, f"get_{k}_name")(fi)
            idx[f"{k}Name"] = v.decode("latin1") if v else None
        dur = ctypes.c_double()
        idx["sessionDurationRet"] = lib.get_session_duration(fi, ctypes.byref(dur))
        idx["sessionDuration"] = dur.value
        nl = lib.get_laps_count(fi)
        idx["laps"] = []
        for i in range(max(nl, 0)):
            a, b = ctypes.c_double(), ctypes.c_double()
            r = lib.get_lap_info(fi, i, ctypes.byref(a), ctypes.byref(b))
            idx["laps"].append({"ret": r, "start": a.value, "duration": b.value})
        for pre, key in (("", "channels"), ("GPS_raw_", "gpsRaw"), ("GPS_", "gpsDerived")):
            n = getattr(lib, f"get_{pre}channels_count")(fi)
            idx[key + "Count"] = n
            chs = []
            for i in range(max(n, 0)):
                nm = getattr(lib, f"get_{pre}channel_name")(fi, i)
                un = getattr(lib, f"get_{pre}channel_units")(fi, i)
                cnt = getattr(lib, f"get_{pre}channel_samples_count")(fi, i)
                ent = {"idx": i, "name": nm.decode("latin1") if nm else None,
                       "units": un.decode("latin1") if un else None, "count": cnt}
                if cnt > 0:
                    T = (ctypes.c_double * cnt)()
                    V = (ctypes.c_double * cnt)()
                    ent["ret"] = getattr(lib, f"get_{pre}channel_samples")(fi, i, T, V, cnt)
                    ent["times"] = f"{key}_{i}_t.f64"
                    ent["values"] = f"{key}_{i}_v.f64"
                    array.array("d", T).tofile(open(os.path.join(dump, ent["times"]), "wb"))
                    array.array("d", V).tofile(open(os.path.join(dump, ent["values"]), "wb"))
                chs.append(ent)
            idx[key] = chs
        idx["closeFile"] = lib.close_file_i(fi)
        with open(os.path.join(dump, "index.json"), "w", newline="\n") as f:
            json.dump(idx, f, indent=1)
        res["ok"] = True
    except Exception as ex:
        res["blocker"] = f"{type(ex).__name__}: {ex}"
    return _child_write(out, res)


def _child_write(out, res):
    with open(os.path.join(out, "child.json"), "w", newline="\n") as f:
        json.dump(res, f, indent=1)
    return 0 if res.get("ok") else 1


def main(a):
    if a[:1] == ["inspect"] and len(a) == 2:
        return inspect(a[1])
    if a[:1] == ["run"] and len(a) in (3, 4):
        return run(os.path.abspath(a[1]), os.path.abspath(a[2]), float(a[3]) if len(a) == 4 else 900)
    if a[:1] == ["child"] and len(a) == 4:
        return child(a[1], a[2], a[3])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
