#!/usr/bin/env python3
"""E3.4-C — expanded-corpus evaluation driver for the AiM adapter.

Not part of ADEF: nothing under adef/ imports this. Standard library only.
It only ORCHESTRATES the existing, accepted tools and the adapter, each in its
own process, for one recording of the frozen E3.4-C corpus
(local/aim-xrk/e3.4c/CORPUS-MANIFEST.json):

    python -I -B tools/aim_xrk_corpus_eval.py run <ID> <phase>
        phase directory: local/aim-xrk/e3.4c/<phase>/<ID>/
        1. source sha256 == frozen identity (refuses otherwise)
        2. tools/aim_xrk_validation.py account   -> account.json
        3. tools/aim_xrk_validation.py garage    -> garage.json (pinned Garage)
        4. tools/aim_xrk_dll_reference.py inspect + run (controlled DLL) -> dll/
        5. tools/aim_xrk_validation.py dll       -> dll-compare.json
        6. tools/aim_xrk_validation.py verdicts  -> verdicts.json
        7. measure: adapter build_dataset() in a separate process, wall time
           and peak working set                  -> build.json, dataset/
        8. tools/aim_xrk_validation.py reconcile -> reconcile.json
        9. source sha256 re-checked              -> steps.json

    python -I -B tools/aim_xrk_corpus_eval.py measure <xrk> <dataset_root> <out.json>
        (step 7's child: imports the adapter, builds, reports time and the
        process's own PeakWorkingSetSize via GetProcessMemoryInfo)

Holdouts (role "holdout" in the manifest) are refused unless the phase is
"C3", so a development phase can never read one by accident.

The dll/ dump holds GPS arrays with coordinates: local only (GOVERNANCE A.9).
"""
import collections
import ctypes
import hashlib
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E34C = os.path.join(ROOT, "local", "aim-xrk", "e3.4c")
GARAGE = os.path.join(ROOT, "vendor", "garage-snapshot")
# The accepted DLL procedure (REPORT.md §44.3): the harness's parent runs from a
# NON-packaged interpreter (a packaged parent adds a capability SID to the
# AppContainer child, which the child then refuses), and the child runtime is
# copied from this interpreter's installation.
DLL_PARENT = os.environ.get("ADEF_E34C_DLL_PARENT",
                            os.path.join(os.path.expanduser("~"), "anaconda3", "python.exe"))
TOOL_VERSION = "0.1.0"


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _peak_working_set():
    class PMC(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
    c = PMC()
    c.cb = ctypes.sizeof(PMC)
    k32 = ctypes.WinDLL("kernel32")
    psapi = ctypes.WinDLL("psapi")
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(PMC), ctypes.c_ulong]
    if not psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb):
        return None
    return {"peakWorkingSetBytes": c.PeakWorkingSetSize, "peakPagefileBytes": c.PeakPagefileUsage}


def measure(xrk, dataset_root, out):
    sys.path.insert(0, ROOT)
    t0 = time.perf_counter()
    from adef.adapters import aim_xrk_adapter as ad
    before = sha256_file(xrk)
    res = {"adapter": ad.ADAPTER_ID, "adapterVersion": ad.ADAPTER_VERSION}
    try:
        r = ad.build_dataset(xrk, dataset_root)
        res.update(outcome="published" if r["published"] else "not published",
                   generationId=r["generationId"], contentHash=r["contentHash"],
                   verification={k: (v if not isinstance(v, (list, dict)) else v)
                                 for k, v in r["verification"].items()})
    except Exception as ex:  # a refusal is a result, recorded as such
        res.update(outcome="refused", refusal=f"{type(ex).__name__}: {ex}")
    res["seconds"] = round(time.perf_counter() - t0, 3)
    res["memory"] = _peak_working_set()
    res["sourceUnchanged"] = sha256_file(xrk) == before
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1, default=str)
    return 0


def _py(args, log, timeout, exe=None, env=None):
    t0 = time.perf_counter()
    p = subprocess.run([exe or sys.executable, "-I", "-B", *args], cwd=ROOT,
                       capture_output=True, text=True, timeout=timeout,
                       env=None if env is None else {**os.environ, **env})
    with open(log, "a", encoding="utf-8", newline="\n") as f:
        f.write(f"$ {' '.join(args)}\n{p.stdout}{p.stderr}exit={p.returncode}\n")
    return {"args": args[0].split("/")[-1] + " " + (args[1] if len(args) > 1 else ""),
            "exit": p.returncode, "seconds": round(time.perf_counter() - t0, 2)}


def run(rid, phase):
    man = json.load(open(os.path.join(E34C, "CORPUS-MANIFEST.json"), encoding="utf-8"))
    rec = next(r for r in man["recordings"] if r["id"] == rid)
    if rec["role"] == "holdout" and phase != "C3":
        print(f"refused: {rid} is a reserved holdout; only phase C3 may read it")
        return 2
    xrk = os.path.join(E34C, "corpus", f"{rid}.xrk")
    ev = os.path.join(E34C, phase, rid)
    os.makedirs(ev, exist_ok=True)
    log = os.path.join(ev, "steps.log")
    steps = {"tool": "aim_xrk_corpus_eval", "toolVersion": TOOL_VERSION, "id": rid,
             "phase": phase, "frozenSha256": rec["sha256"]}
    steps["sourceBefore"] = sha256_file(xrk)
    if steps["sourceBefore"] != rec["sha256"]:
        steps["refused"] = "working copy does not match the frozen identity"
        json.dump(steps, open(os.path.join(ev, "steps.json"), "w"), indent=1)
        return 1
    V = "tools/aim_xrk_validation.py"
    D = "tools/aim_xrk_dll_reference.py"
    j = lambda n: os.path.join(ev, n)  # noqa: E731
    s = steps["steps"] = []
    s.append(_py([V, "account", xrk, j("account.json")], log, 1800))
    s.append(_py([V, "garage", xrk, GARAGE, j("garage.json")], log, 1800))
    c1dump = os.path.join(E34C, "C1", rid, "dll")
    if phase != "C1" and rec["role"] == "working" and os.path.isdir(c1dump):
        # the vendor reference is a fixed dump of the same bytes: reused, not
        # re-executed (the DLL is run only where no dump exists yet)
        dump = c1dump
        steps["dllDump"] = "reused from phase C1 (same frozen source; no re-execution)"
    else:
        s.append(_py([D, "inspect", ev], log, 600))
        s.append(_py([D, "run", xrk, ev, "900"], log, 1200, exe=DLL_PARENT,
                     env={"ADEF_E34A_CHILD_RUNTIME": sys.base_prefix}))
        steps["dllParentInterpreter"] = DLL_PARENT
        dump = j("dll")
    if os.path.isdir(dump):
        s.append(_py([V, "dll", xrk, dump, j("dll-compare.json")], log, 3600))
        s.append(_py([V, "verdicts", ev], log, 600))
    s.append(_py([os.path.relpath(__file__, ROOT), "measure", xrk, j("dataset"),
                  j("build.json")], log, 3600))
    if os.path.isdir(dump) and os.path.exists(j("verdicts.json")):
        s.append(_py([V, "reconcile", xrk, j("dataset"), dump, ev, j("reconcile.json")],
                     log, 3600))
    steps["sourceAfter"] = sha256_file(xrk)
    steps["sourceUnchanged"] = steps["sourceAfter"] == rec["sha256"]
    with open(j("steps.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(steps, f, indent=1)
    print(json.dumps({"id": rid, "steps": [(x["args"], x["exit"], x["seconds"]) for x in s],
                      "sourceUnchanged": steps["sourceUnchanged"]}))
    return 0


_HDR_TEXT = ("MANL", "MODL", "DVER", "HWNF")


def header_facts(path):
    """Logger/hardware/ECU text and the SRC logger unit field, by an own,
    minimal container scan (independent of the shared reader). The unit field
    is a device serial: it is returned for LOCAL use only; shared output
    carries a pseudonym (see summary)."""
    import re
    import struct
    data = open(path, "rb").read(1 << 20)
    out, unit, src6 = {}, None, None
    for m in re.finditer(rb"<h([A-Za-z0-9]{3,4}|[A-Za-z0-9]{3}\x00)", data):
        i = m.start()
        if i + 12 > len(data) or data[i + 11] != 0x3E:
            continue
        tag = data[i + 2:i + 6].rstrip(b"\x00 ").decode("latin1")
        n = struct.unpack_from("<I", data, i + 6)[0]
        pl = data[i + 12:i + 12 + n]
        if tag in _HDR_TEXT and tag not in out:
            out[tag] = pl.split(b"\x00")[0].decode("latin1", "replace").strip()
        elif tag == "SRC" and unit is None and pl[:4] == b"idn\x01" and len(pl) >= 16:
            unit = struct.unpack_from("<I", pl, 12)[0]
            src6 = struct.unpack_from("<H", pl, 6)[0]
    return {"ecuManufacturer": out.get("MANL"), "ecuModel": out.get("MODL"),
            "ecuDefinitionVersion": out.get("DVER"), "hardware": out.get("HWNF"),
            "loggerUnitLocal": unit, "srcField6Local": src6}


def _time_structure(chs):
    t = collections.Counter()
    for c in chs:
        tm = c.get("time") or {}
        if not tm.get("count"):
            continue
        t["channelsWithSamples"] += 1
        t["withDuplicateTimestamps"] += bool(tm.get("duplicates"))
        t["nonMonotonic"] += bool(tm.get("nonMonotonic"))
        t["moreThanOneDistinctInterval"] += (tm.get("distinctIntervals") or 0) > 1
        t["withGapsOver2xMedian"] += bool(tm.get("gapsOver2xMedian"))
        t["batchChannels"] += bool(c.get("batchRecords"))
    return dict(t)


def summarize(phase):
    man = json.load(open(os.path.join(E34C, "CORPUS-MANIFEST.json"), encoding="utf-8"))
    pseud = {}
    rows = []
    for rec in man["recordings"]:
        ev = os.path.join(E34C, phase, rec["id"])
        if not os.path.exists(os.path.join(ev, "steps.json")):
            continue
        J = lambda n: (json.load(open(os.path.join(ev, n), encoding="utf-8"))  # noqa: E731
                       if os.path.exists(os.path.join(ev, n)) else None)
        st, acc, ver, b, rc = (J("steps.json"), J("account.json"), J("verdicts.json"),
                               J("build.json"), J("reconcile.json"))
        dll = (J("dll-compare.json") or {}).get("dll") or {}
        drun = J("dll-run.json") or {}
        gar = (J("garage.json") or {}).get("garage") or {}
        hf = header_facts(os.path.join(E34C, "corpus", f"{rec['id']}.xrk"))
        u = hf.pop("loggerUnitLocal")
        hf.pop("srcField6Local")
        pseud.setdefault(u, f"L{len(pseud) + 1:02d}")
        a = acc["accounting"]
        env = None
        gens = [d for d in os.listdir(os.path.join(ev, "dataset"))] if os.path.isdir(
            os.path.join(ev, "dataset")) else []
        for d in gens:
            pth = os.path.join(ev, "dataset", d, "envelope.json")
            if os.path.exists(pth) and b and b.get("generationId") and b["generationId"] in d:
                env = json.load(open(pth, encoding="utf-8"))
        cov = env["content"]["coverage"] if env else None
        unsup = collections.Counter()
        for c in acc["channels"]:
            for r_ in c.get("decodeRule") or []:
                if r_.endswith("unsupported"):
                    unsup[r_.replace(": unsupported", "")] += c.get("framedNotDecodedRecords", 0)
        units = collections.Counter()
        if env:
            for it in env["content"]["items"]:
                if it.get("kind") == "timeseries-channel" and "#" not in it["id"]:
                    units["withCanonicalUnit" if it.get("unit") else "unitUnknown"] += 1
        rows.append({
            "id": rec["id"], "role": rec["role"], "sha256": rec["sha256"],
            "sizeBytes": rec["sizeBytes"],
            "integrity": {"frozenMatchBefore": st.get("sourceBefore") == rec["sha256"],
                          "unchangedAfterAllSteps": st.get("sourceUnchanged")},
            "logger": {"loggerPseudonym": pseud[u], **hf},
            "session": {"date": rec["sessionDate"], "trackHeader": rec["track"]},
            "byteAccounting": {k: a.get(k) for k in ("fileBytes", "complete", "unaccountedBytes",
                                                     "overlappingSpans", "bytesByCategory")}
                              | {"unknownSpans": a["unknownSpans"]["count"],
                                 "unknownBytes": a["unknownSpans"]["bytes"],
                                 "containerChecksums": a["containerChecksums"],
                                 "repeatedTail": a.get("repeatedTail"),
                                 "compactSetIntegrity": a.get("compactSetIntegrity")},
            "records": {"recognisedByKind": {k: v["count"] for k, v in a["recognisedByKind"].items()
                                             if k[0] == "("},
                        "decodedByKind": {k: v for k, v in a["decodedByKind"].items() if k[0] == "("},
                        "notDecodedByKind": a["recognisedNotDecodedByKind"],
                        "unsupportedRecordsByRule": dict(unsup)},
            "channels": {"definitions": len(acc["channels"]),
                         "decodedWithSamples": sum(1 for c in acc["channels"] if c["samples"]),
                         "framedNotDecoded": sum(1 for c in acc["channels"]
                                                 if c.get("framedNotDecodedRecords")),
                         "noRecords": sum(1 for c in acc["channels"] if not c["samples"]
                                          and not c.get("framedNotDecodedRecords")),
                         "definitionConflicts": sum(1 for c in acc["channels"]
                                                    if c.get("definitionStatus") == "conflicting")},
            "nativeTime": _time_structure(acc["channels"]),
            "gps": {k: acc["gps"].get(k) for k in ("fixes", "satellitesMinMax",
                                                    "fixesWithinLapWindows",
                                                    "fixesOutsideLapWindows")}
                   | {"intervalMedianMs": acc["gps"]["loggerTime"].get("intervalMedianPositive")},
            "laps": len(acc["laps"]),
            "garage": None if not gar else {
                "channelsCompared": len(gar["channels"]),
                "channelsValuesAndTimestampsIdentical": sum(
                    1 for g in gar["channels"] if g.get("valuesIdentical")
                    and g.get("timestampsIdentical")),
                "rawSamplesNotInGarage": sum(g.get("rawOnlyPairs", 0) for g in gar["channels"]),
                "garageOnlySamples": sum(g.get("garageOnlyPairs", 0) for g in gar["channels"]),
                "gpsRawFieldsIdentical": (gar.get("gps") or {}).get("rawFieldsIdentical"),
                "laps": len(gar.get("garageLaps") or [])},
            "vendorReference": {"dllRun": {"ok": (drun.get("child") or {}).get("ok", drun.get("ok")),
                                           "capabilityCount": ((drun.get("child") or {})
                                                               .get("token") or {}).get("capabilityCount"),
                                           "seconds": ((drun.get("controls") or {})
                                                       .get("process") or {}).get("seconds")},
                                "comparisonCoverage": (ver or {}).get("comparisonCoverage"),
                                "laps": {k: (dll.get("laps") or {}).get(k) for k in ("raw", "dll")}
                                        | {"allRawLapsExact": all(
                                            r_.get("durationExact") and r_.get("startExact")
                                            for r_ in (dll.get("laps") or {}).get("rows", [])
                                            if "rawDurationMs" in r_)},
                                "dateAndTimeEqualsHeader": (ver or {}).get("dateAndTime")},
            "verdicts": (ver or {}).get("summary"),
            "publication": {"outcome": (b or {}).get("outcome"),
                            "refusal": (b or {}).get("refusal"),
                            "verificationAllOk": ((b or {}).get("verification") or {}).get("allOk"),
                            "extractionStatus": env["content"]["extractionStatus"] if env else None,
                            "coverage": cov, "units": dict(units)},
            "reconciliation": None if not rc else {
                "totals": rc["sourceReread"]["totals"],
                "sourceShaMatchesEnvelope": rc["sourceShaMatchesEnvelope"],
                "vendorRowsIdentical": [rc["vendorReference"]["channelRowsIdenticalToAccepted"],
                                        rc["vendorReference"]["channelRows"]],
                "verdictsIdentical": [rc["channelVerdictsIdenticalToAccepted"], rc["channelVerdicts"]]},
            "performance": {"buildSeconds": (b or {}).get("seconds"),
                            "peakWorkingSetBytes": ((b or {}).get("memory") or {}).get("peakWorkingSetBytes"),
                            "stepSeconds": {x["args"]: x["seconds"] for x in st.get("steps", [])}},
        })
    out = os.path.join(E34C, phase, "summary.json")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"phase": phase, "recordings": rows}, f, indent=1)
    with open(os.path.join(E34C, phase, "logger-pseudonyms.LOCAL.json"), "w",
              encoding="utf-8", newline="\n") as f:
        json.dump({v: k for k, v in pseud.items()}, f, indent=1)
    print(out)
    return 0


def main(a):
    if a[:1] == ["summary"] and len(a) == 2:
        return summarize(a[1])
    if a[:1] == ["run"] and len(a) == 3:
        return run(a[1], a[2])
    if a[:1] == ["measure"] and len(a) == 4:
        return measure(*a[1:])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
