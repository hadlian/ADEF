#!/usr/bin/env python3
"""E3.3-B: MaxxECU log adapter (adef/adapters/maxxecu_log_adapter.py) and
the corrected independent validation tool (tools/maxxecu_log_validation.py).

Three groups, in this order:
  V  validation-tool corrections E3.3-A-F06..F10 (synthetic, always run)
  S  adapter, synthetic invented archives (always run)
  R  real data: the verified Porsche 914 log and, optionally, the MTune CSV
     export, both in git-ignored local/. Reported SKIP - never PASS - when
     the evidence is absent.

Every synthetic archive here is invented in this file. No real log,
calibration, serial or name is committed.

A complete regression run for E3.3-B is all three suites:
    python tests/run_tests.py
    python tests/run_timeseries_tests.py
    python tests/run_maxxecu_log_tests.py
"""
from __future__ import annotations

import contextlib
import decimal
import hashlib
import importlib.util
import io
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import warnings
import zipfile

ROOT = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True

from adef.adapters import maxxecu_log_adapter as A  # noqa: E402
from adef.core import timeseries as ts  # noqa: E402
from adef.core.envelope import canonical_bytes, sha256_hex  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "maxxecu_log_validation", ROOT / "tools" / "maxxecu_log_validation.py")
V = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V)

REAL_LOG = (ROOT / "local" / "maxxecu-log" / "porsche-914"
            / "porsche-914_2025-04-27_162645.MaxxECU-Zip-log")
REAL_SHA = "ece07bb1276cb8c5fa9ad385f4a28368139996ce77c3fc50df18eea2d9b7329f"
REAL_CSV = (ROOT / "local" / "maxxecu-log" / "porsche-914" / "e3.3a-evidence"
            / "mtune-1.162.1_csv-export.csv")
GARAGE = ROOT / "vendor" / "garage-snapshot"
GARAGE_PIN = "c10fcb13383a873ff591b8ab302998dc2facc661"

RESULTS = []


def report(test_id, label, passed, measured, status=None):
    if status is None:
        status = "PASS" if passed else "FAIL"
    RESULTS.append((test_id, label, status, measured))
    print(f"[{status}] {test_id}  {label}")
    print(f"       {measured}")


def skip(test_id, label, reason):
    report(test_id, label, False, f"SKIPPED: {reason}", status="SKIP")


def _tmp():
    return pathlib.Path(tempfile.mkdtemp(prefix="adef-mxlog-test-"))


# ------------------------------------------------------- synthetic archives
HEADS = ["RPM [61]", "Lambda [5]", "Coolant temp [18]", "Fuel cut reason [584]",
         "Log Timestamp [498]"]
ROWS = [["1000", "0.001", "20.5", "0", "-0.01"],
        ["1010", "0.001", "20.5", "0", "40.12"],
        ["1500", "0.95", "20.6", "1", "40"],
        ["1500", "0.97", "20.6", "1", "39.9"],
        ["2000", "0.002", "20.7", "0", "40.5"],
        ["2000", "1.01", "20.7", "0", "40.01"]]
CUM = [0, 4012, 8012, 12002, 16052, 20053]
INVENTED_SERIAL = "ZZ-INVENTED-SERIAL-77"
LOG_NAME = "log_2030-01-02_030405_678.MaxxECU-Log"
TUNE_NAME = "Embedded Tune 2030-01-02_030415.MaxxECU-save"


def tune_xml(ids=(61, 5, 18, 584, 498), limits=(0, 50, 100, 0, 0), count=None):
    s = [f'<ECUSettingsItem name="LoggingV2 CH{k}">{i}</ECUSettingsItem>'
         for k, i in enumerate(ids, 1)]
    s += [f'<ECUSettingsItem name="LoggingV2 RateLimit CH{k}">{v}</ECUSettingsItem>'
          for k, v in enumerate(limits, 1)]
    s.append(f'<ECUSettingsItem name="Logging CH Count">'
             f'{len(ids) if count is None else count}</ECUSettingsItem>')
    return ("<MaxxECUSettingsFile><Fileinfo><ECUSerial>" + INVENTED_SERIAL +
            "</ECUSerial><ECUFWVersion>9.9.9</ECUFWVersion></Fileinfo>" + "".join(s) +
            "</MaxxECUSettingsFile>").encode("cp1252")


def log_bytes(heads=HEADS, rows=ROWS, sep=b"\r\n", tab=True):
    t = "\t" if tab else ""
    lines = ["\t".join(heads) + t] + ["\t".join(r) + t for r in rows]
    return sep.join(x.encode("cp1252") for x in lines) + sep


def make_archive(path, *, log=None, log_name=LOG_NAME, meta=b"LogRate=0.04\r\n",
                 tune=None, tune_name=TUNE_NAME, extra=()):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
            if tune is not False:
                z.writestr(tune_name, tune if tune is not None else tune_xml())
            if meta is not None:
                z.writestr("fileinfo01.LogMetaData", meta)
            z.writestr(log_name, log if log is not None else log_bytes())
            for name, data in extra:
                z.writestr(name, data)
    return path


def fixture(d, name="synthetic.MaxxECU-Zip-log", **kw):
    return make_archive(d / name, **kw)


def published(root):
    gid = ts.current_generation(root)
    return ts.generation_dir_for(root, gid) if gid else None


def env_content(gen_dir):
    return json.loads((gen_dir / "envelope.json").read_text(encoding="utf-8"))["content"]


def item(content, iid):
    return next(i for i in content["items"] if i["id"] == iid)


def samples(gen_dir, content, cid):
    m = item(content, cid)["meta"]
    return ts.read_channel_samples(gen_dir / m["samplesFile"], m["samplesValueType"],
                                   m["samplesTimestampType"])


def run_tool(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = V.main([str(a) for a in argv])
    return code, buf.getvalue()


def staged_dirs(root):
    return sorted(p.name for p in pathlib.Path(root).glob("samples.*") if p.is_dir())


# ============================================ V: validation-tool F06..F10
def _mini_raw(rows=2):
    return {"heads": ["A [1]", "B [2]"], "names": ["A", "B"], "ids": [1, 2],
            "cols": [["1"] * rows, ["2.5"] * rows], "summary": {"rows": rows}}


def _mini_log(rows=2, chans=(("A", 1), ("B", 2))):
    return {"channels": [{"name": n, "id": i} for n, i in chans], "rows": rows,
            "rate_s": 0.04, "duration_s": rows * 0.04, "date": "", "time": ""}


def v01_f06_garage_truncated_and_surplus_rejected():
    raw = _mini_raw()
    cases = {
        "original probe: 2 expected, 1 extracted sample":
            (_mini_log(), {"A": [1.0], "B": [2.5, 2.5]}),
        "surplus sample": (_mini_log(), {"A": [1.0, 1.0, 1.0], "B": [2.5, 2.5]}),
        "missing channel": (_mini_log(chans=(("A", 1),)), {"A": [1.0, 1.0]}),
        "surplus channel": (_mini_log(chans=(("A", 1), ("B", 2), ("C", 3))),
                            {"A": [1.0, 1.0], "B": [2.5, 2.5], "C": [0.0, 0.0]}),
        "reordered channels": (_mini_log(chans=(("B", 2), ("A", 1))),
                               {"B": [2.5, 2.5], "A": [1.0, 1.0]}),
        "Garage row count differs": (_mini_log(rows=3), {"A": [1.0, 1.0], "B": [2.5, 2.5]}),
        "collapsed duplicate name": (_mini_log(), {"A": [1.0, 1.0]}),
    }
    rejected = {}
    for label, (log, series) in cases.items():
        try:
            V.reconcile_garage(raw, log, series)
            rejected[label] = False
        except V.Rejected:
            rejected[label] = True
    clean = V.reconcile_garage(raw, _mini_log(), {"A": [1.0, 1.0], "B": [2.5, 2.5]})
    ok = all(rejected.values()) and clean["complete"] and clean["cells"] == 4 \
        and clean["expected_cells"] == 4 and clean["mismatched"] == 0
    report("V01", "E3.3-A-F06: Garage reconciliation rejects truncated, surplus, "
                  "missing, surplus-channel, reordered and collapsed inputs; a "
                  "complete one compares exactly rows x channels cells", ok,
           f"rejected={rejected} clean_cells={clean['cells']}/{clean['expected_cells']}")


def v02_f06_mismatch_is_not_acceptance():
    raw = _mini_raw()
    g = V.reconcile_garage(raw, _mini_log(), {"A": [1.0, 9.0], "B": [2.5, 2.5]})
    res = {"garage": g, "timestamp": {"every_token_exact_integer_ticks": True},
           "source_bound_evidence": {}}
    acc = V.acceptance(res)
    ok = g["mismatched"] == 1 and acc["accepted"] is False \
        and "garage cells mismatched == 0" in acc["failed"]
    report("V02", "E3.3-A-F06/F07: a complete comparison with one unresolved "
                  "discrepancy is NOT an accepted result", ok,
           f"mismatched={g['mismatched']} acceptance={acc['accepted']} failed={acc['failed']}")


def _csv(d, lines, name="x.csv"):
    p = d / name
    p.write_bytes(("\r\n".join(lines) + "\r\n").encode("cp1252"))
    return p


def v03_f07_csv_incomplete_surplus_misaligned_rejected():
    d = _tmp()
    try:
        raw = _mini_raw()
        good = ["A [1],B [2],", "1,2.5,", "1,2.5,"]
        cases = {
            "original probe: 1 of 2 rows": ["A [1],B [2],", "1,2.5,"],
            "surplus row": good + ["1,2.5,"],
            "missing column": ["A [1],", "1,", "1,"],
            "surplus column": ["A [1],B [2],C [3],", "1,2.5,0,", "1,2.5,0,"],
            "reordered header": ["B [2],A [1],", "2.5,1,", "2.5,1,"],
            "ragged row": ["A [1],B [2],", "1,2.5,", "1,"],
            "non-uniform trailing delimiter": ["A [1],B [2],", "1,2.5", "1,2.5,"],
            "blank line inside": ["A [1],B [2],", "1,2.5,", "", "1,2.5,"],
            "non-numeric cell": ["A [1],B [2],", "1,2.5,", "1,x,"],
        }
        rejected = {}
        for label, lines in cases.items():
            try:
                V.reconcile_mtune_csv(raw, _csv(d, lines))
                rejected[label] = False
            except V.Rejected:
                rejected[label] = True
        clean = V.reconcile_mtune_csv(raw, _csv(d, good))
        f32 = V.reconcile_mtune_csv(raw, _csv(d, ["A [1],B [2],", "1,2.5000001,", "1,2.5,"]))
        diff = V.reconcile_mtune_csv(raw, _csv(d, ["A [1],B [2],", "1,2.6,", "1,2.5,"]))
        ok = (all(rejected.values()) and clean["cells_compared"] == clean["expected_cells"] == 4
              and clean["cells_exact_as_double"] == 4
              and f32["cells_equal_only_at_float32"] == 1 and f32["cells_different"] == 0
              and diff["cells_different"] == 1)
        report("V03", "E3.3-A-F07: CSV reconciliation rejects incomplete, surplus and "
                      "misaligned exports; keeps exact vs float32-equal vs different "
                      "apart; compared cells == rows x columns", ok,
               f"rejected={rejected} clean={clean['cells_compared']}/{clean['expected_cells']} "
               f"f32_only={f32['cells_equal_only_at_float32']} different={diff['cells_different']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _structural_cases(d):
    """(label, archive path) for every malformed input both the tool (F08)
    and the adapter must refuse. All invented."""
    ok_log = log_bytes()
    crc = fixture(d, "crc.MaxxECU-Zip-log")
    b = bytearray(crc.read_bytes())
    pos = b.find(b"\r\n1010\t")
    b[pos + 3] = ord("9")                       # flip one stored data byte
    crc.write_bytes(bytes(b))
    return [
        ("CRC corruption", crc),
        ("two log members", fixture(d, "two.MaxxECU-Zip-log",
                                    extra=[("log_2030-01-02_030406_000.MaxxECU-Log", ok_log)])),
        ("duplicate member names", fixture(d, "dup.MaxxECU-Zip-log",
                                           extra=[(LOG_NAME, ok_log)])),
        ("two tune members", fixture(d, "twotune.MaxxECU-Zip-log",
                                     extra=[("Embedded Tune 2030-01-02_030416.MaxxECU-save",
                                             tune_xml())])),
        ("empty line", fixture(d, "empty.MaxxECU-Zip-log",
                               log=ok_log.replace(b"\r\n1500\t0.95", b"\r\n\r\n1500\t0.95"))),
        ("ragged short row", fixture(d, "short.MaxxECU-Zip-log",
                                     log=log_bytes(rows=ROWS[:2] + [ROWS[2][:4]] + ROWS[3:]))),
        ("ragged long row", fixture(d, "long.MaxxECU-Zip-log",
                                    log=log_bytes(rows=ROWS[:2] + [ROWS[2] + ["7"]] + ROWS[3:]))),
        ("missing trailing tab", fixture(d, "notab.MaxxECU-Zip-log", log=log_bytes(tab=False))),
        ("bare LF records", fixture(d, "lf.MaxxECU-Zip-log", log=log_bytes(sep=b"\n"))),
        ("malformed header", fixture(d, "head.MaxxECU-Zip-log",
                                     log=log_bytes(heads=["RPM"] + HEADS[1:]))),
        ("duplicate channel id", fixture(d, "dupid.MaxxECU-Zip-log",
                                         log=log_bytes(heads=["RPM [61]", "Lambda [61]"] + HEADS[2:]))),
        ("duplicate channel name", fixture(d, "dupname.MaxxECU-Zip-log",
                                           log=log_bytes(heads=["RPM [61]", "RPM [5]"] + HEADS[2:]))),
        ("invalid numeric token", fixture(d, "nan.MaxxECU-Zip-log",
                                          log=log_bytes(rows=ROWS[:3] + [["1500", "x", "20.6", "1", "39.9"]] + ROWS[4:]))),
        ("non-ASCII data", fixture(d, "nonascii.MaxxECU-Zip-log",
                                   log=ok_log.replace(b"\t20.6\t1\t40", b"\t20\xe96\t1\t40"))),
        ("unsupported timestamp precision", fixture(d, "ts3.MaxxECU-Zip-log",
                                                    log=log_bytes(rows=ROWS[:2] + [ROWS[2][:4] + ["40.125"]] + ROWS[3:]))),
    ]


def v04_f08_structural_preconditions_enforced():
    d = _tmp()
    try:
        out = {}
        for label, p in _structural_cases(d):
            code, text = run_tool([p])
            out[label] = (code, json.loads(text).get("rejected") is not None if code == 2 else text[:60])
        good_code, _ = run_tool([fixture(d, "good.MaxxECU-Zip-log")])
        ok = all(c == 2 for c, _ in out.values()) and good_code == 0
        report("V04", "E3.3-A-F08: every structural requirement (CRC, duplicate/"
                      "ambiguous members, header grammar, duplicate id/name, ragged "
                      "rows, trailing tab, CRLF, empty line, numeric/ASCII tokens, "
                      "timestamp precision) is an enforced precondition: exit 2 "
                      "'rejected'; a well-formed archive exits 0", ok,
               f"{sum(1 for c, _ in out.values() if c == 2)}/{len(out)} rejected; good={good_code}; "
               + "; ".join(f"{k}={c}" for k, (c, _) in out.items() if c != 2))
    finally:
        shutil.rmtree(d, ignore_errors=True)


def v05_f09_source_bound_evidence_not_applied_to_unrelated_source():
    d = _tmp()
    try:
        out = d / "v.json"
        code, _ = run_tool([fixture(d), "--json", out])
        r = json.loads(out.read_text(encoding="utf-8"))
        text = out.read_text(encoding="utf-8")
        prov = {i["what"]: i for i in r["provenance"]["items"]}
        ok = (code == 0 and r["source"]["sha256"] != REAL_SHA
              and r["source_bound_evidence"]["status"].startswith("not applicable")
              and "mtune_reference_points" not in r["source_bound_evidence"]
              and r["timebase_physics"]["status"].startswith("not applicable")
              and "MTune 'Downloaded'" not in prov
              and prov["log member name time"]["status"].startswith("not interpreted")
              and "START OF THE DOWNLOAD" not in text and "60-2" not in text
              and "16:26:55" not in text and "47.316" not in text
              and r["durations"]["garage_nominal_duration_s"] == "0.24"
              and r["durations"]["garage_nominal_final_sample_s"] == "0.20"
              and r["durations"]["reconstructed_final_sample_s"] == "0.20053")
        report("V05", "E3.3-A-F09: an unrelated source gets no MTune observations, "
                      "no trigger-wheel expectation and no provenance conclusion; "
                      "nominal duration, nominal final-sample time and reconstructed "
                      "final-sample time are three separate figures", ok,
               f"exit={code} bound={r['source_bound_evidence']['status'][:40]!r} "
               f"durations={r['durations']['garage_nominal_duration_s']}/"
               f"{r['durations']['garage_nominal_final_sample_s']}/"
               f"{r['durations']['reconstructed_final_sample_s']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def v06_f09_reference_points_separate_observation_inference_identity():
    tsd = {"_cum": CUM}
    pts = V.mtune_reference_points(tsd, "0.04", [{"label": "0.160s", "seconds": "0.160",
                                                  "evidence": "x", "context": "y"}])
    p = pts[0]
    ok = (p["native_observation"]["status"].startswith("independently observed")
          and p["row_association"]["status"].startswith("INFERRED")
          and p["row_association"]["inferred_row"] == 4
          and p["row_identity_independently_verified"] is False
          and "garage_nominal_row_clock_s" in p)
    report("V06", "E3.3-A-F09: a reference point keeps the native observation, the "
                  "nearest-time row inference and row identity (not verified) apart", ok,
           {k: p[k] for k in ("row_identity_independently_verified", "difference_ms")}
           | {"inferred_row": p["row_association"]["inferred_row"]})


def v07_f10_privacy_and_role_association():
    d = _tmp()
    try:
        secret = "Zzinventedperson"
        arch = fixture(d, f"{secret}-outer.MaxxECU-Zip-log",
                       log_name=f"log_{secret} Private_2030.MaxxECU-Log",
                       tune_name=f"Tune of {secret}.MaxxECU-save",
                       meta=f"LogRate=0.04\r\nOwner={secret}\r\n".encode(),
                       log=log_bytes(heads=[f"RPM zz.{secret}@example.invalid [61]"] + HEADS[1:]),
                       extra=[(f"notes-{secret}.txt", b"x")])
        out = d / "v.json"
        code, stdout = run_tool([arch, "--json", out])
        text = out.read_text(encoding="utf-8")
        r = json.loads(text)
        names = [m["name"] for m in r["source"]["members"]]
        bad = fixture(d, f"{secret}-bad.MaxxECU-Zip-log",
                      log_name=f"log_{secret}.MaxxECU-Log", log=log_bytes(tab=False))
        bcode, bout = run_tool([bad])
        missing = d / f"{secret}-absent.MaxxECU-Zip-log"
        ecode, eout = run_tool([missing])
        leaks = [s for s, t in (("json", text), ("stdout", stdout), ("rejection", bout),
                                ("error", eout)) if secret in t or "example.invalid" in t]
        ok = (code == 0 and not leaks
              and sum(1 for n in names if n.startswith("withheld")) == 3
              and r["source"]["logmetadata"]["recognised"] == {"LogRate": "0.04"}
              and r["source"]["logmetadata"]["other_keys"] == 1
              and r["provenance"]["items"][1]["value"] is None
              and bcode == 2 and ecode == 3 and json.loads(eout) == {"error": "FileNotFoundError"})
        report("V07", "E3.3-A-F10: members associated by role (withheld names no "
                      "longer break provenance); invented private tokens in the outer "
                      "name, member names, LogMetaData and a header never reach the "
                      "JSON, stdout, a rejection or an error message", ok,
               f"exit={code} withheld={sum(1 for n in names if n.startswith('withheld'))} "
               f"leaks={leaks} rejection_exit={bcode} error_exit={ecode}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def v08_b_f01_precision_loss_never_accepted():
    """E3.3-B-F01, the reviewer's reproduction: float(token) == value
    accepted both cells; the exact-decimal rule must not."""
    raw = {"heads": ["A [1]", "B [2]"], "names": ["A", "B"],
           "cols": [["9007199254740993"], ["1.00000000000000001"]], "summary": {"rows": 1}}
    log = _mini_log(rows=1, chans=(("A", 1), ("B", 2)))
    g = V.reconcile_garage(raw, log, {"A": [9007199254740992.0], "B": [1.0]})
    acc = V.acceptance({"garage": g, "timestamp": {"every_token_exact_integer_ticks": True},
                        "source_bound_evidence": {}})
    ordinary = ["0.95", "20.6", "40.12", "40.10", "0.001", "-0.01", "876.26338", "1000",
                "-32768", "65535", "9007199254740992", "0"]
    kept = all(V.preserves_value(t, float(t)) for t in ordinary)
    huge = "1" + "0" * 400
    tiny = "0." + "0" * 400 + "1"
    bad = [V.preserves_value(huge, float(huge)), V.preserves_value(tiny, float(tiny)),
           V.preserves_value("1", float("inf")), V.preserves_value("1", float("nan")),
           V.preserves_value("1", None)]
    ok = (g["complete"] and g["cells"] == 2 and g["mismatched"] == 2
          and g["precision_lost_tokens"] == 2
          and g["every_token_recoverable_from_its_double"] is False
          and acc["accepted"] is False and kept and not any(bad))
    report("V08", "E3.3-B-F01 (tool): the reproduced 9007199254740993 / "
                  "1.00000000000000001 cells are mismatches and the result is NOT "
                  "accepted; ordinary decimals, trailing zeros and supported "
                  "integers pass; overflow, underflow and non-finite never pass", ok,
           f"mismatched={g['mismatched']} lost={g['precision_lost_tokens']} "
           f"accepted={acc['accepted']} ordinary_ok={kept} bad_passed={bad}")


# ================================================ S: adapter, synthetic
def s01_publish_verify_and_coverage_separation():
    d = _tmp()
    try:
        r = A.build_dataset(fixture(d), d / "ds")
        g = published(d / "ds")
        c = env_content(g)
        cov = {k: (v["expected"], v["extracted"], v["unknown"]) for k, v in c["coverage"].items()}
        want = {"sourceChannels": (5, 5, 0), "derivedChannels": (1, 1, 0),
                "channels": (6, 6, 0), "sourceSamples": (30, 30, 0),
                "derivedSamples": (6, 6, 0), "samples": (36, 36, 0),
                "archiveMembers": (3, 3, 0)}
        origins = {i["id"]: i["meta"].get("channelOrigin") for i in c["items"]
                   if i["level"] == "channels"}
        ok = (r["published"] and r["verification"]["allOk"] and cov == want
              and c["extractionStatus"] == "complete"
              and sum(1 for o in origins.values() if o == "source") == 5
              and origins.get("5/measurement") == "derived"
              and ts.verify_dataset(g, require_envelope=True)["allOk"])
        report("S01", "synthetic archive publishes through finalize_generation and "
                      "verifies; source, derived and total channel/sample coverage "
                      "are separate levels and derived channels do not inflate "
                      "source coverage", ok, f"coverage={cov}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s02_exact_timestamps_and_clock_metadata():
    d = _tmp()
    try:
        A.build_dataset(fixture(d), d / "ds")
        g = published(d / "ds")
        c = env_content(g)
        s61 = samples(g, c, "61")
        s498 = samples(g, c, "498")
        m = item(c, "61")["meta"]
        clock = item(c, "archive/log")["meta"]["clock"]
        ok = ([t for t, _ in s61] == CUM and all(type(t) is int for t, _ in s61)
              and [v for _, v in s498] == [-0.01, 40.12, 40.0, 39.9, 40.5, 40.01]
              and m["timestampUnit"] == "10us" and m["timestampBasis"] == "relative"
              and m["clockIdentity"] == ts.clock_identity(c["sourceSha256"], "ecu-log-timestamp")
              and clock["row0IntervalTicks"] == -1 and clock["finalTicks"] == 20053
              and all(item(c, i["id"])["meta"]["clockIdentity"] == m["clockIdentity"]
                      for i in c["items"] if i["level"] == "channels"))
        report("S02", "timestamps are exact integer 10 us ticks (t0 = 0; row 0's "
                      "-0.01 preserved as data, excluded from time); one "
                      "session-specific relative clock on every channel", ok,
               f"ticks={[t for t, _ in s61]} final={clock['finalTicks']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s03_status_codes_preserved_and_missing_in_derived():
    d = _tmp()
    try:
        A.build_dataset(fixture(d), d / "ds")
        g = published(d / "ds")
        c = env_content(g)
        rec = [v for _, v in samples(g, c, "5")]
        der = samples(g, c, "5/measurement")
        q = ts.value_quality_counts(der)
        vq = ts.verify_dataset(g)["channels"]["5/measurement"]["valueQuality"]
        valid = [v for _, v in der if v is not ts.MISSING]
        m5, m584 = item(c, "5")["meta"], item(c, "584")["meta"]
        dm = item(c, "5/measurement")["meta"]
        ok = (rec == [0.001, 0.001, 0.95, 0.97, 0.002, 1.01]
              and [v is ts.MISSING for _, v in der] == [True, True, False, False, True, False]
              and q["missing"] == 3 and q["valid"] == 3 and q["invalid"] == 0
              and vq["missing"] == 3 and min(valid) == 0.95
              and m5["statusCodeRows"] == {"ERROR": 1, "Warmup": 2}
              and dm["derivation"] == "calculated" and dm["derivedFrom"] == "5"
              and dm["statusCodesMappedToMissing"] == ["---", "ERROR", "Warmup"]
              and m5["derivation"] == "recorded"
              and m584["lookupKind"] == "bitfield"
              and not any(i["id"] == "584/measurement" for i in c["items"]))
        report("S03", "lambda status codes: recorded channel keeps every code "
                      "(Warmup x2, ERROR x1); derived channel holds MISSING for all "
                      "three code kinds, so valid-only statistics exclude them; a "
                      "bitfield channel gets no derived channel", ok,
               f"quality={q} valid_min={min(valid)} codes={m5['statusCodeRows']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s04_ambiguous_codes_not_resolved():
    amb = A._status_code_rule({"lookup": "0=---;1=Warmup", "scale": 0.001,
                               "minValue": 0, "maxValue": 2})
    norange = A._status_code_rule({"lookup": "0=---;1=Warmup", "scale": 0.001})
    clear = A._status_code_rule({"lookup": "0=---;1=Warmup;2=ERROR", "scale": 0.001,
                                 "minValue": 0.3, "maxValue": 2.4})
    enum = A._status_code_rule({"lookup": "0=Off;1=On", "scale": 1})
    ok = (amb[0] == "ambiguous" and norange[0] == "ambiguous"
          and clear[0] == "status-codes" and enum[0] == "enumeration")
    report("S04", "a code that could also be a reading (inside the declared range, "
                  "or no declared range) is classified ambiguous - never resolved "
                  "into a derived channel", ok,
           f"inside={amb[0]} no_range={norange[0]} outside={clear[0]} scale1={enum[0]}")


def s05_sample_and_hold_units_types_ranges():
    d = _tmp()
    try:
        A.build_dataset(fixture(d), d / "ds")
        g = published(d / "ds")
        c = env_content(g)
        m = {i: item(c, i)["meta"] for i in ("61", "5", "18", "584", "498")}
        ok = (m["61"]["observedValueChanges"] == 3 and m["61"]["recordedRows"] == 6
              and m["61"]["acquisitionCount"] is None
              and m["61"]["acquisitionCountStatus"] == "not determinable from the file"
              and m["5"]["logRateLimitMs"] == 50 and m["18"]["logRateLimitMs"] == 100
              and m["61"]["samplesValueType"] == "int" and m["584"]["samplesValueType"] == "int"
              and m["18"]["samplesValueType"] == "float"
              and (m["61"]["unit"], m["61"]["unitStatus"]) == ("rpm", "definition-derived")
              and (m["18"]["unit"], m["18"]["unitStatus"]) == ("C", "probable")
              and (m["584"]["unit"], m["584"]["unitStatus"]) == (None, "unknown")
              and m["61"]["definitionDisplayRange"] == [0, 18000]
              and "NOT a physical validity limit" in m["61"]["definitionDisplayRangeNote"])
        report("S05", "rows, observed changes, configured rate limits and "
                      "acquisitions (unknown) are separate; int/float chosen from "
                      "definition scale; unit status definition-derived / probable "
                      "/ unknown; display range never a validity limit", ok,
               {k: (v["unit"], v["unitStatus"], v["samplesValueType"]) for k, v in m.items()})
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s06_non_positive_intervals_preserved_and_flagged():
    d = _tmp()
    try:
        rows = [r[:] for r in ROWS]
        rows[3][4], rows[4][4] = "0", "-1.5"
        A.build_dataset(fixture(d, log=log_bytes(rows=rows)), d / "ds")
        g = published(d / "ds")
        c = env_content(g)
        t = [x for x, _ in samples(g, c, "61")]
        clock = item(c, "archive/log")["meta"]["clock"]
        ok = (t == [0, 4012, 8012, 8012, 7862, 11863]
              and clock["nonPositiveIntervalsAfterRow0"] == 2
              and clock["nonPositiveIntervalRows"] == [3, 4]
              and any("non-positive interval" in w for w in c["warnings"]))
        report("S06", "a zero and a negative interval after row 0 are preserved "
                      "in order (never sorted or repaired) and flagged", ok,
               f"ticks={t} flagged={clock['nonPositiveIntervalRows']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s07_absent_log_timestamp_falls_back_to_row_index():
    d = _tmp()
    try:
        heads = HEADS[:4]
        rows = [r[:4] for r in ROWS]
        arch = fixture(d, log=log_bytes(heads=heads, rows=rows),
                       tune=tune_xml(ids=(61, 5, 18, 584), limits=(0, 0, 0, 0)))
        A.build_dataset(arch, d / "ds")
        g = published(d / "ds")
        c = env_content(g)
        m = item(c, "61")["meta"]
        t = [x for x, _ in samples(g, c, "61")]
        ok = (t == list(range(6)) and m["timestampUnit"] == "row"
              and m["clockIdentity"].endswith(":row-index")
              and any("nominal LogRate is NOT applied" in w for w in c["warnings"]))
        report("S07", "without 'Log Timestamp [498]' timestamps are row indices "
                      "(clock row-index, unit row) with a limitation; nominal "
                      "LogRate is never multiplied in", ok,
               f"ticks={t} unit={m['timestampUnit']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s08_structural_refusals_stage_nothing():
    d = _tmp()
    try:
        root = d / "ds"
        out = {}
        for label, p in _structural_cases(d):
            try:
                A.build_dataset(p, root)
                out[label] = "published"
            except A.SourceRefused as e:
                out[label] = "refused" if "synthetic" not in str(e) else "leaked-name"
        ok = all(v == "refused" for v in out.values()) and staged_dirs(root) == []
        report("S08", "the adapter refuses every malformed archive (CRC, members, "
                      "delimiters, empty line, ragged rows, header, duplicate "
                      "id/name, tokens, ASCII, timestamp precision) before staging "
                      "anything - no silent repair", ok,
               f"{sum(1 for v in out.values() if v == 'refused')}/{len(out)} refused; "
               f"staged={staged_dirs(root)}; "
               + "; ".join(f"{k}={v}" for k, v in out.items() if v != "refused"))
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s09_garage_collision_detection():
    d = _tmp()
    arch = fixture(d)
    real = A._log.series
    out = {}

    def patched(kind):
        def f(path):
            log, series = real(path)
            if kind == "dropped row":
                log = dict(log, rows=log["rows"] - 1)
            elif kind == "short column":
                series = dict(series, RPM=series["RPM"][:-1])
            elif kind == "collapsed column":
                series = {k: v for k, v in series.items() if k != "Lambda"}
            elif kind == "None cell":
                series = dict(series, RPM=[None] + series["RPM"][1:])
            elif kind == "reordered channels":
                log = dict(log, channels=log["channels"][::-1])
            return log, series
        return f
    try:
        for kind in ("dropped row", "short column", "collapsed column", "None cell",
                     "reordered channels"):
            A._log.series = patched(kind)
            try:
                A.build_dataset(arch, d / "ds")
                out[kind] = "published"
            except A.SourceRefused:
                out[kind] = "refused"
    finally:
        A._log.series = real
        shutil.rmtree(d, ignore_errors=True)
    ok = all(v == "refused" for v in out.values())
    report("S09", "collision detection: if Garage's result ever disagrees with the "
                  "validated structure (row count, column length, collapsed name, "
                  "None cell, channel order) the source is refused", ok, out)


def s10_embedded_calibration_linkage_and_serial_absent():
    d = _tmp()
    try:
        arch = fixture(d)
        A.build_dataset(arch, d / "ds")
        g = published(d / "ds")
        c = env_content(g)
        e = c["embeddedCalibration"]
        nested = json.loads((g / e["envelopePath"]).read_text(encoding="utf-8"))
        with zipfile.ZipFile(arch) as z:
            tune_sha = hashlib.sha256(z.read(TUNE_NAME)).hexdigest()
        all_text = "".join(p.read_text(encoding="utf-8") for p in g.rglob("*")
                           if p.is_file())
        ok = (e["sourceSha256"] == tune_sha == nested["content"]["sourceSha256"]
              and e["canonicalContentHash"] == sha256_hex(canonical_bytes(nested["content"]))
              and e["extractedBy"] == "maxxecu-save-shim"
              and "NOT established that it was unchanged" in e["relationship"]
              and item(c, "archive/embedded-tune")["meta"]["sha256"] == tune_sha
              and INVENTED_SERIAL not in all_text
              and ts.verify_dataset(g, require_envelope=True)["allOk"])
        report("S10", "the embedded tune is linked as embeddedCalibration through "
                      "maxxecu-save-shim (hashes bound, verified), its relationship "
                      "to the recording is not overstated, and the ECU serial "
                      "appears nowhere in the generation", ok,
               f"linked={e['extractedBy']} serial_absent={INVENTED_SERIAL not in all_text}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s11_coverage_without_tune_or_with_mismatched_list():
    d = _tmp()
    try:
        A.build_dataset(fixture(d, "a.MaxxECU-Zip-log", tune=False), d / "a")
        ca = env_content(published(d / "a"))
        A.build_dataset(fixture(d, "b.MaxxECU-Zip-log",
                                tune=tune_xml(ids=(61, 5, 18, 584, 498, 17),
                                              limits=(0,) * 6)), d / "b")
        cb = env_content(published(d / "b"))
        ok = (ca["coverage"]["sourceChannels"]["expected"] is None
              and ca["extractionStatus"] == "partial" and "embeddedCalibration" not in ca
              and cb["coverage"]["sourceChannels"]["expected"] == 6
              and cb["coverage"]["sourceChannels"]["unknown"] == 1
              and cb["extractionStatus"] == "partial"
              and any("embedded tune lists 6" in w for w in cb["warnings"])
              and item(cb, "61")["meta"]["logRateLimitMs"] is None)
        report("S11", "no embedded tune: no source-channel denominator (partial, "
                      "disclosed); a tune listing a channel the log lacks: reported "
                      "as unknown, partial, warned - never silently picked", ok,
               f"no_tune={ca['coverage']['sourceChannels']} "
               f"mismatch={cb['coverage']['sourceChannels']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s12_privacy_invented_tokens():
    d = _tmp()
    try:
        secret = "Zzinventedperson"
        vin = "1ZZZZ00ZZZZ000001"
        arch = fixture(d, f"{secret}-outer.MaxxECU-Zip-log",
                       log_name=f"log_{secret}.MaxxECU-Log",
                       meta=f"LogRate=0.04\r\nOwner={secret}\r\n".encode(),
                       log=log_bytes(heads=[f"RPM {secret}@example.invalid [61]",
                                            f"Lambda {vin} [5]"] + HEADS[2:]))
        A.build_dataset(arch, d / "ds")
        g = published(d / "ds")
        text = "".join(p.read_text(encoding="utf-8") for p in g.rglob("*") if p.is_file())
        c = env_content(g)
        lm = item(c, "archive/log-metadata")["meta"]["logMetaData"]
        ok = (secret not in text and vin not in text and "example.invalid" not in text
              and "outer" not in text and INVENTED_SERIAL not in text
              and item(c, "archive/log")["meta"]["memberName"].startswith("withheld")
              and lm["recognised"] == {"LogRate": "0.04"} and lm["otherLines"] == 1
              and "[REDACTED-EMAIL-LIKE]" in item(c, "61")["meta"]["name"]
              and "[REDACTED-VIN-LIKE]" in item(c, "5")["meta"]["name"])
        report("S12", "privacy: invented private tokens in the outer name, a member "
                      "name, LogMetaData and header names (email-, VIN-shaped) never "
                      "reach the published generation; member name withheld; "
                      "LogMetaData only as validated keys", ok,
               f"leak={secret in text} vin={vin in text} logmeta={lm['recognised']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s13_failed_publication_keeps_previous_dataset():
    d = _tmp()
    root = d / "ds"
    real = A._calibration
    try:
        first = A.build_dataset(fixture(d), root)
        before = ts.current_generation(root)

        def stray(x, gen_dir):              # a defect: an unaccounted file
            (gen_dir / "stray.txt").write_text("x", encoding="utf-8")
            return real(x, gen_dir)
        A._calibration = stray
        second = A.build_dataset(fixture(d), root)
        A._calibration = real
        after_fail = ts.current_generation(root)
        try:
            A.build_dataset(fixture(d, "bad.MaxxECU-Zip-log", log=log_bytes(tab=False)), root)
            refused = False
        except A.SourceRefused:
            refused = True
        ok = (first["published"] and not second["published"]
              and "unexpectedFile:stray.txt" in second["verification"]["datasetIssues"]
              and before == after_fail == ts.current_generation(root) == first["generationId"]
              and refused
              and ts.verify_dataset(published(root), require_envelope=True)["allOk"])
        report("S13", "atomic publication: a generation failing verification is not "
                      "published and a refused source stages nothing - the previously "
                      "published dataset stays current and still verifies", ok,
               f"second_published={second['published']} "
               f"issues={second['verification']['datasetIssues']} refused={refused}")
    finally:
        A._calibration = real
        shutil.rmtree(d, ignore_errors=True)


def s14_deterministic_reproducibility():
    d = _tmp()
    try:
        arch = fixture(d)
        r1 = A.build_dataset(arch, d / "a")
        r2 = A.build_dataset(arch, d / "b")
        g1, g2 = published(d / "a"), published(d / "b")
        f1 = {p.relative_to(g1).as_posix(): p.read_bytes() for p in g1.rglob("*")
              if p.is_file() and p.name != "envelope.json"}
        f2 = {p.relative_to(g2).as_posix(): p.read_bytes() for p in g2.rglob("*")
              if p.is_file() and p.name != "envelope.json"}
        ok = r1["contentHash"] == r2["contentHash"] and f1 == f2 \
            and env_content(g1) == env_content(g2)
        report("S14", "deterministic: two builds of one source give the same content "
                      "hash, manifest, channel files and calibration envelope", ok,
               f"contentHash_equal={r1['contentHash'] == r2['contentHash']} files={len(f1)}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s15_gps_channel_preserved_as_recorded():
    d = _tmp()
    try:
        heads = HEADS + ["GPS Speed [1249]"]
        rows = [r + [v] for r, v in zip(ROWS, ["0", "0.5", "12.25", "12.5", "13", "13"])]
        arch = fixture(d, log=log_bytes(heads=heads, rows=rows),
                       tune=tune_xml(ids=(61, 5, 18, 584, 498, 1249), limits=(0,) * 6))
        A.build_dataset(arch, d / "ds")
        g = published(d / "ds")
        c = env_content(g)
        m = item(c, "1249")["meta"]
        vals = [v for _, v in samples(g, c, "1249")]
        ok = (m["derivation"] == "recorded" and m["channelOrigin"] == "source"
              and vals == [0.0, 0.5, 12.25, 12.5, 13.0, 13.0]
              and [t for t, _ in samples(g, c, "1249")] == CUM
              and any("1 GPS channel(s) present ([1249])" in w for w in c["warnings"])
              and c["coverage"]["sourceChannels"]["extracted"] == 6)
        report("S15", "E3-S05: a GPS channel is preserved as a recorded channel on "
                      "the same clock (never derived or resampled) and disclosed; "
                      "a log without one records GPS as absent", ok,
               f"values={vals}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s16_b_f01_precision_loss_refused_ordinary_values_preserved():
    d = _tmp()
    root = d / "ds"
    try:
        first = A.build_dataset(fixture(d), root)
        cases = {
            "9007199254740993 (int channel)": (0, 0, "9007199254740993"),
            "1.00000000000000001 (float channel)": (1, 2, "1.00000000000000001"),
            "overflow to inf": (2, 0, "1" + "0" * 400),
            "underflow to 0": (3, 2, "0." + "0" * 400 + "1"),
        }
        out = {}
        for label, (r, col, tok) in cases.items():
            rows = [x[:] for x in ROWS]
            rows[r][col] = tok
            try:
                A.build_dataset(fixture(d, f"p{r}.MaxxECU-Zip-log", log=log_bytes(rows=rows)), root)
                out[label] = "published"
            except A.SourceRefused as e:
                out[label] = "refused" if tok not in str(e) else "refused-but-echoed"
        rows = [x[:] for x in ROWS]
        rows[0][0], rows[1][0], rows[2][2], rows[3][1] = "9007199254740992", "65535", "20.60", "0.970"
        A.build_dataset(fixture(d, "ok.MaxxECU-Zip-log", log=log_bytes(rows=rows)), d / "ok")
        g = published(d / "ok")
        c = env_content(g)
        rpm = [v for _, v in samples(g, c, "61")]
        clt = [v for _, v in samples(g, c, "18")]
        lam = [v for _, v in samples(g, c, "5")]
        ok = (all(v == "refused" for v in out.values())
              and ts.current_generation(root) == first["generationId"]
              and len(staged_dirs(root)) == 1
              and rpm[:2] == [9007199254740992, 65535] and type(rpm[0]) is int
              and clt[2] == 20.6 and lam[3] == 0.97 and lam[2] == 0.95)
        report("S16", "E3.3-B-F01 (adapter): precision loss, overflow and underflow "
                      "are refused before staging (previous dataset stays current, no "
                      "altered value published); 2**53, 65535, trailing zeros and "
                      "ordinary decimals are preserved exactly", ok,
               f"{out} rpm={rpm[:2]} staged={len(staged_dirs(root))}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s18_b_f01_integer_publication_boundary():
    """E3.3-B-F01 round 3, the reviewer's reproduction: 1000000000000000100
    passes the repr() round-trip check, but int(float) publishes
    1000000000000000128. The published integer must equal the token."""
    d = _tmp()
    root = d / "ds"
    try:
        tok = "1000000000000000100"
        repr_ok, f = A._preserves_value(tok)
        first = A.build_dataset(fixture(d), root)
        rows = [x[:] for x in ROWS]
        rows[2][0] = tok                     # RPM: scale 1, integral -> int channel
        try:
            A.build_dataset(fixture(d, "big.MaxxECU-Zip-log", log=log_bytes(rows=rows)), root)
            outcome = "published"
        except A.SourceRefused as e:
            outcome = "refused" if tok not in str(e) else "refused-but-echoed"
        rows[2][0] = "1000000000000000128"   # exactly representable: published exactly
        A.build_dataset(fixture(d, "ok.MaxxECU-Zip-log", log=log_bytes(rows=rows)), d / "ok")
        g = published(d / "ok")
        c = env_content(g)
        rpm = [v for _, v in samples(g, c, "61")]
        ok = (repr_ok and int(f) == 1000000000000000128 and outcome == "refused"
              and ts.current_generation(root) == first["generationId"]
              and len(staged_dirs(root)) == 1
              and rpm[2] == 1000000000000000128 and type(rpm[2]) is int
              and item(c, "61")["meta"]["samplesValueType"] == "int")
        report("S18", "E3.3-B-F01 integer boundary: 1000000000000000100 in an int "
                      "channel (repr check passes, int(float) would give ...128) is "
                      "refused before staging; an exactly representable integer is "
                      "published exactly", ok,
               f"repr_check={repr_ok} int(float)={int(f)} outcome={outcome} "
               f"exact_case={rpm[2]}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s17_b_f02_conflicting_declared_channel_count():
    d = _tmp()
    try:
        A.build_dataset(fixture(d, tune=tune_xml(count=7)), d / "ds")
        c = env_content(published(d / "ds"))
        cov = c["coverage"]
        ok = (cov["sourceChannels"]["expected"] is None
              and cov["sourceChannels"]["extracted"] == 5
              and cov["channels"]["expected"] is None
              and c["extractionStatus"] == "partial"
              and any("'Logging CH Count' (7) differs" in w for w in c["warnings"])
              and any(l.startswith("sourceChannels: no independent expected count")
                      for l in c["limitations"]))
        report("S17", "E3.3-B-F02: when the tune's 'Logging CH Count' (7) conflicts "
                      "with its LoggingV2 list (5), no denominator is picked: source "
                      "and total channel levels have no expected count, status is "
                      "partial with the core's own limitation line - never complete", ok,
               f"sourceChannels={cov['sourceChannels']} status={c['extractionStatus']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ====================================================== R: real data
def _real_or_skip(test_id, label):
    if not REAL_LOG.is_file():
        skip(test_id, label, "real log not present in local/ (git-ignored)")
        return False
    return True


_REAL = {}


def _real_dataset():
    if "g" not in _REAL:
        root = _tmp()
        _REAL["root"] = root
        _REAL["sha_before"] = hashlib.sha256(REAL_LOG.read_bytes()).hexdigest()
        _REAL["result"] = A.build_dataset(REAL_LOG, root)
        _REAL["g"] = published(root)
        _REAL["c"] = env_content(_REAL["g"]) if _REAL["g"] else None
    return _REAL["g"], _REAL["c"]


def _raw_tokens():
    if "raw" not in _REAL:
        _REAL["raw"] = V.read_raw(REAL_LOG)
    return _REAL["raw"]


def r01_inventory_counts_and_verification():
    label = ("real log: 58 recorded + 3 derived = 61 channels; 21,566 rows each; "
             "1,250,828 + 64,698 = 1,315,526 sample positions; verify_dataset passes")
    if not _real_or_skip("R01", label):
        return
    g, c = _real_dataset()
    cov = {k: (v["expected"], v["extracted"], v["unknown"]) for k, v in c["coverage"].items()}
    m = ts.read_manifest(g)["channels"]
    lines = {ch["lines"] for ch in m}
    ok = (_REAL["result"]["published"] and c["sourceSha256"] == REAL_SHA
          and cov["sourceChannels"] == (58, 58, 0) and cov["derivedChannels"] == (3, 3, 0)
          and cov["channels"] == (61, 61, 0)
          and cov["sourceSamples"] == (1250828, 1250828, 0)
          and cov["derivedSamples"] == (64698, 64698, 0)
          and cov["samples"] == (1315526, 1315526, 0)
          and lines == {21566} and len(m) == 61 and c["extractionStatus"] == "complete"
          and ts.verify_dataset(g, require_envelope=True)["allOk"])
    report("R01", label, ok, f"coverage={cov}")


def r02_independent_raw_numeric_reconciliation():
    label = ("real log: every published recorded cell equals the raw source token's "
             "decimal value (independent raw reader, all 1,250,828 cells)")
    if not _real_or_skip("R02", label):
        return
    g, c = _real_dataset()
    raw = _raw_tokens()
    cells = mism = 0
    for idx, col in zip(raw["ids"], raw["cols"]):
        vals = [v for _, v in samples(g, c, str(idx))]
        if len(vals) != len(col):
            mism += abs(len(vals) - len(col)) + 1
            continue
        for tok, v in zip(col, vals):
            cells += 1
            # E3.3-B-F01: exact decimal semantics per published type - an int
            # by its exact value, a float by its canonical repr(); no float
            # equality fallback.
            exact = (decimal.Decimal(v) if isinstance(v, int) and not isinstance(v, bool)
                     else decimal.Decimal(repr(v)))
            mism += exact != decimal.Decimal(tok)
    ok = cells == 1250828 and mism == 0
    report("R02", label, ok, f"cells={cells} mismatched={mism}")


def r03_exact_timestamps_and_reference_points():
    label = ("real log: published timestamps equal the independent cumulative "
             "ticks on every row; final 87,626,338 ticks (876.26338 s); the six "
             "MTune labels within 0.5 ms at their nearest-time rows")
    if not _real_or_skip("R03", label):
        return
    g, c = _real_dataset()
    raw = _raw_tokens()
    tsd = V.timestamp(raw)
    pub = [t for t, _ in samples(g, c, "61")]
    bound = V.SOURCE_BOUND_EVIDENCE[REAL_SHA]
    pts = V.mtune_reference_points(tsd, "0.04", bound["mtune_reference_points"]
                                   + bound["mtune_supplementary_points"])
    ok = (pub == tsd["_cum"] and pub[-1] == 87626338
          and str(decimal.Decimal(pub[-1]) / 100000) == "876.26338"
          and len(pts) == 6 and all(p["within_display_rounding_0.5ms"] for p in pts)
          and all(p["row_association"]["unambiguous"] for p in pts))
    report("R03", label, ok,
           f"final={pub[-1]} diffs_ms={[p['difference_ms'] for p in pts]}")


def r04_status_codes_real():
    label = ("real log: Lambda 564 / Lambda A 564 / Lambda B 21,566 MISSING "
             "measurement positions; Lambda B has 0 valid measurements; Lambda's "
             "valid-only minimum 0.586; recorded codes preserved")
    if not _real_or_skip("R04", label):
        return
    g, c = _real_dataset()
    q = {i: ts.value_quality_counts(samples(g, c, f"{i}/measurement")) for i in (5, 110, 111)}
    lam = [v for _, v in samples(g, c, "5/measurement") if v is not ts.MISSING]
    rec = [v for _, v in samples(g, c, "5")]
    ok = (q[5]["missing"] == 564 and q[110]["missing"] == 564 and q[111]["missing"] == 21566
          and q[111]["valid"] == 0 and q[5]["valid"] == 21002 and min(lam) == 0.586
          and rec.count(0.001) == 564
          and item(c, "111")["meta"]["statusCodeRows"] == {"---": 21566})
    report("R04", label, ok, f"quality={q} lambda_valid_min={min(lam)}")


def r05_mtune_csv_reconciliation_of_published_dataset():
    label = ("real log vs MTune CSV export: every published recorded cell accounted "
             "for (rows x columns complete), exact or float32-equal, 0 different")
    if not _real_or_skip("R05", label):
        return
    if not REAL_CSV.is_file():
        skip("R05", label, "MTune CSV export not present in local/ (git-ignored)")
        return
    g, c = _real_dataset()
    raw = _raw_tokens()
    pub_raw = {"heads": raw["heads"], "summary": raw["summary"],
               "cols": [[repr(float(v)) for _, v in samples(g, c, str(i))] for i in raw["ids"]]}
    r = V.reconcile_mtune_csv(pub_raw, REAL_CSV)
    ok = (r["complete"] and r["cells_compared"] == r["expected_cells"] == 1250828
          and r["cells_different"] == 0
          and r["cells_exact_as_double"] + r["cells_equal_only_at_float32"] == 1250828)
    report("R05", label, ok, {k: r[k] for k in ("cells_compared", "cells_exact_as_double",
                                                "cells_equal_only_at_float32", "cells_different")})


def r06_units_calibration_privacy_real():
    label = ("real log: unit provenance (definition-derived / probable / user-entered "
             "/ unknown); embedded calibration linked; no ECU serial, outer filename "
             "or path in the generation")
    if not _real_or_skip("R06", label):
        return
    g, c = _real_dataset()
    st = {}
    for i in c["items"]:
        if i["level"] == "channels" and i["meta"]["channelOrigin"] == "source":
            st[i["meta"]["unitStatus"]] = st.get(i["meta"]["unitStatus"], 0) + 1
    sys.path.insert(0, str(GARAGE))
    from parsers import maxxecu_log
    serial = (maxxecu_log.embedded_tune(REAL_LOG) or {}).get("serial")
    text = "".join(p.read_text(encoding="utf-8") for p in g.rglob("*") if p.is_file()
                   and p.suffix == ".json")
    e = c["embeddedCalibration"]
    ok = (bool(serial) and serial not in text and REAL_LOG.name not in text
          and "porsche" not in text.lower() and str(ROOT) not in text
          and "Users" not in text
          and st == {"definition-derived": 32, "unknown": 20, "user-entered": 3,
                     "probable": 3}
          and item(c, "archive/log")["meta"]["memberName"].startswith("log_")
          and e["sourceSha256"] == item(c, "archive/embedded-tune")["meta"]["sha256"])
    report("R06", label, ok, f"unitStatus={st} serial_absent={serial not in text}")


def r07_reproducible_and_sources_unchanged():
    label = ("real log: a second build gives the same content hash; source sha256 "
             "and the pinned Garage snapshot are unchanged")
    if not _real_or_skip("R07", label):
        return
    g, c = _real_dataset()
    root2 = _tmp()
    try:
        r2 = A.build_dataset(REAL_LOG, root2)
        same = r2["contentHash"] == _REAL["result"]["contentHash"]
    finally:
        shutil.rmtree(root2, ignore_errors=True)
    sha_after = hashlib.sha256(REAL_LOG.read_bytes()).hexdigest()
    head = subprocess.run(["git", "-C", str(GARAGE), "rev-parse", "HEAD"],
                          capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(GARAGE), "status", "--porcelain"],
                           capture_output=True, text=True).stdout.strip()
    ok = same and _REAL["sha_before"] == sha_after == REAL_SHA and head == GARAGE_PIN \
        and dirty == ""
    report("R07", label, ok, f"same_hash={same} source_sha_ok={sha_after == REAL_SHA} "
                             f"garage_head_ok={head == GARAGE_PIN} garage_clean={dirty == ''}")


def r08_validation_tool_accepts_real_source():
    label = ("real log: the corrected validation tool accepts the source (all "
             "comparisons complete, 0 discrepancies; with the CSV when present)")
    if not _real_or_skip("R08", label):
        return
    args = [REAL_LOG] + (["--mtune-csv", REAL_CSV] if REAL_CSV.is_file() else [])
    code, out = run_tool(args)
    r = json.loads(out)
    ok = code == 0 and r["acceptance"]["accepted"] and r["final_ticks"] == 87626338
    report("R08", label, ok, f"exit={code} conditions={len(r['acceptance']['conditions'])} "
                             f"failed={r['acceptance']['failed']} csv={REAL_CSV.is_file()}")


def main():
    tests = [
        v01_f06_garage_truncated_and_surplus_rejected,
        v02_f06_mismatch_is_not_acceptance,
        v03_f07_csv_incomplete_surplus_misaligned_rejected,
        v04_f08_structural_preconditions_enforced,
        v05_f09_source_bound_evidence_not_applied_to_unrelated_source,
        v06_f09_reference_points_separate_observation_inference_identity,
        v07_f10_privacy_and_role_association,
        v08_b_f01_precision_loss_never_accepted,
        s01_publish_verify_and_coverage_separation,
        s02_exact_timestamps_and_clock_metadata,
        s03_status_codes_preserved_and_missing_in_derived,
        s04_ambiguous_codes_not_resolved,
        s05_sample_and_hold_units_types_ranges,
        s06_non_positive_intervals_preserved_and_flagged,
        s07_absent_log_timestamp_falls_back_to_row_index,
        s08_structural_refusals_stage_nothing,
        s09_garage_collision_detection,
        s10_embedded_calibration_linkage_and_serial_absent,
        s11_coverage_without_tune_or_with_mismatched_list,
        s12_privacy_invented_tokens,
        s13_failed_publication_keeps_previous_dataset,
        s14_deterministic_reproducibility,
        s15_gps_channel_preserved_as_recorded,
        s16_b_f01_precision_loss_refused_ordinary_values_preserved,
        s17_b_f02_conflicting_declared_channel_count,
        s18_b_f01_integer_publication_boundary,
        r01_inventory_counts_and_verification,
        r02_independent_raw_numeric_reconciliation,
        r03_exact_timestamps_and_reference_points,
        r04_status_codes_real,
        r05_mtune_csv_reconciliation_of_published_dataset,
        r06_units_calibration_privacy_real,
        r07_reproducible_and_sources_unchanged,
        r08_validation_tool_accepts_real_source,
    ]
    try:
        for t in tests:
            try:
                t()
            except Exception as e:  # a crash is a FAIL, never a silent pass
                report(t.__name__.split("_")[0].upper(), t.__name__, False,
                       f"raised {type(e).__name__}: {e}")
    finally:
        if "root" in _REAL:
            shutil.rmtree(_REAL["root"], ignore_errors=True)

    print("\n----- summary -----")
    for tid, _, status, _ in RESULTS:
        print(f"{tid}: {status}")
    passed = sum(1 for r in RESULTS if r[2] == "PASS")
    skipped = [r[0] for r in RESULTS if r[2] == "SKIP"]
    failed = [r[0] for r in RESULTS if r[2] == "FAIL"]
    print(f"\n{passed}/{len(RESULTS)} tests passed, {len(skipped)} skipped "
          f"{skipped or ''}. Failed: {failed or 'none'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
