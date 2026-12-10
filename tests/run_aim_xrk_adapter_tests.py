#!/usr/bin/env python3
"""E3.4-B: AiM .xrk production adapter (adef/adapters/aim_xrk_adapter.py,
`aim-xrk-shim`) over the shared reader (adef/adapters/aim_xrk_reader.py).

Two groups:
  S  synthetic recordings invented in this file (always run)
  R  real data: the two E3.4 acceptance recordings in git-ignored local/.
     Reported SKIP - never PASS - when a recording is absent.

No adapter test uses the vendor DLL. R03 reads the accepted E3.4-A evidence
(git-ignored) only as a reference for counts and sequence hashes.

A complete E3.4-B regression run is all five suites:
    python tests/run_tests.py
    python tests/run_timeseries_tests.py
    python tests/run_maxxecu_log_tests.py
    python -I -B tests/run_aim_xrk_validation_tests.py
    python -I -B tests/run_aim_xrk_adapter_tests.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import re
import json
import pathlib
import shutil
import struct
import sys
import tempfile

ROOT = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True

from adef.adapters import aim_xrk_adapter as A  # noqa: E402
from adef.adapters import aim_xrk_reader as R  # noqa: E402
from adef.core import timeseries as ts  # noqa: E402
from adef.core.envelope import CanonicalItem, build_envelope  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "aim_xrk_validation", ROOT / "tools" / "aim_xrk_validation.py")
V = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V)

LOCAL = ROOT / "local" / "aim-xrk"
REAL = {
    "e46-canada": {"file": "e46-canada_watkins-glen_2026-08-18_0265.xrk",
                   "sha": "c0522211749a5e5a94f350435f4b1ceca2a36e38f406087939d3646ae7b51777",
                   "sourceSamples": 704995, "valueSamples": 498915,
                   "recordsUnknown": 14495, "bytesUnknown": 0, "laps": 6, "fixes": 15850},
    "porsche-914": {"file": "porsche-914_monticello_2026-10-26_0154.xrk",
                    "sha": "b50764ff2dd5fc7fbc4fe0766cc6acfdad4572e1bd33f413dc5a33dc5b446b5f",
                    "sourceSamples": 3346655, "valueSamples": 2918857,
                    "recordsUnknown": 44062, "bytesUnknown": 4, "laps": 4, "fixes": 32906},
}
RESULTS = []


def report(test_id, label, passed, measured, status=None):
    if status is None:
        status = "PASS" if passed else "FAIL"
    RESULTS.append((test_id, label, status, measured))
    print(f"[{status}] {test_id}  {label}")
    print(f"       {measured}")


def skip(test_id, label, reason):
    report(test_id, label, False, f"SKIPPED: {reason}", status="SKIP")


# ---------------------------------------------------------------- builders

def container(tag, payload, checksum=None):
    t = tag.encode("ascii").ljust(4, b"\x00")
    ck = sum(payload) & 0xFFFF if checksum is None else checksum
    return (b"<h" + t + struct.pack("<I", len(payload)) + b"\x00>" + payload
            + b"<" + t + struct.pack("<H", ck) + b">")


def chs(index, name, dtype, width, period_us=10000, group=0, checksum=None):
    b = bytearray(112)
    struct.pack_into("<I", b, 0, index)
    struct.pack_into("<I", b, 8, group)
    struct.pack_into("<I", b, 20, dtype)
    b[24:24 + len(name[:8])] = name[:8].encode()
    b[32:32 + len(name[:32])] = name[:32].encode()
    struct.pack_into("<I", b, 64, period_us)
    struct.pack_into("<I", b, 72, width)
    return container("CHS", bytes(b), checksum)


def grp(g, members):
    return container("GRP", struct.pack(f"<HH{len(members)}H", g, len(members), *members))


def rec_s(t, cid, vb):
    return b"(S" + struct.pack("<IH", t, cid) + vb + b")"


def rec_m(t, cid, vbs):
    return b"(M" + struct.pack("<IHH", t, cid, len(vbs)) + b"".join(vbs) + b")"


def rec_g(t, g, vb):
    return b"(G" + struct.pack("<IH", t, g) + vb + b")"


def rec_c(flag, cid, body):
    return b"(c" + bytes([flag]) + struct.pack("<H", cid << 3) + b"\x84" + \
        bytes([len(body)]) + body + b")"


def gps_fix(t, fields13):
    return container("GPS", struct.pack("<14i", t, *fields13))


def lap(duration_ms, end_ms, number=1):
    return container("LAP", struct.pack("<HHIIII", 0, number, duration_ms, 0, 0, end_ms))


def f16(x):
    return struct.pack("<e", x)


def f32(x):
    return struct.pack("<f", x)


def i32(x):
    return struct.pack("<i", x)


def state(code, label):
    return struct.pack("<H", code) + label.encode().ljust(6, b"\x00")


class Rec:
    """Concatenates pieces and remembers each piece's byte offset."""

    def __init__(self):
        self.b = bytearray()
        self.at = {}

    def add(self, piece, key=None):
        if key is not None:
            self.at[key] = len(self.b)
        self.b += piece
        return self

    def write(self, d, name="synthetic.xrk"):
        p = pathlib.Path(d) / name
        p.write_bytes(bytes(self.b))
        return p


GPS_A = [11, 0, 2300, 123456789, -98765432, 456789012, 0, 150, -250, 30, 0,
         (9 << 24) | 77, 0]
GPS_B = [51, 0, 2300, 123456790, -98765433, 456789011, 0, 151, -251, 31, 0,
         (8 << 24) | 77, 0]


def everything():
    """One recording holding every record kind and container the adapter
    publishes. Returns (Rec, expectations)."""
    r = Rec()
    r.add(chs(1, "SpdF", 6, 4) + chs(2, "AccH", 20, 2, period_us=5000)
          + chs(3, "GrA", 6, 4, group=7) + chs(4, "GrB", 15, 8, group=7)
          + chs(5, "Gear", 15, 8) + chs(6, "Cmp", 20, 2, period_us=5000)
          + chs(7, "St8", 15, 8) + chs(8, "Pred", 12, 4) + chs(9, "U8", 5, 1)
          + chs(10, "I16", 4, 2) + grp(7, [3, 4])
          + container("TRK", b"Synthetic Circuit\x00")
          + container("RCR", b"Jane Roe jane.roe@example.com\x00"))
    r.add(rec_s(10, 1, f32(1.5)), "s1a")
    r.add(rec_s(10, 1, f32(2.5)), "s1b")          # duplicate timestamp
    r.add(rec_s(5, 1, f32(-0.0)), "s1c")          # non-monotonic, -0.0 kept
    r.add(rec_m(20, 2, [f16(1.0), f16(2.0), f16(3.0)]), "m2")
    r.add(rec_g(30, 7, f32(7.25) + state(2, "D")), "g7")
    r.add(rec_s(40, 5, state(3, "3")), "s5")
    r.add(rec_c(0, 6, struct.pack("<I", 100) + f16(4.0) + f16(5.0)), "c6")
    r.add(rec_c(0, 9, struct.pack("<I", 200) + bytes([42, 43])), "c9")
    r.add(rec_c(1, 6, f16(6.0) + f16(7.0)), "c6b")  # continuation after ch 9 opened
    r.add(rec_c(0, 7, struct.pack("<I", 300) + state(1, "N")[:4]), "c7")
    r.add(rec_c(1, 7, state(1, "N")[4:]), "c7b")
    r.add(rec_c(0, 10, struct.pack("<I", 400) + struct.pack("<hh", -2, 3)), "c10")
    r.add(rec_s(500, 8, i32(-12290)), "s8")
    r.add(gps_fix(600, GPS_A), "gpsA")
    r.add(gps_fix(640, GPS_B), "gpsB")
    r.add(lap(700, 800), "lap1")
    exp = {
        "1": [(10, 1.5), (10, 2.5), (5, -0.0)],
        "2": [(20, 1.0), (20, 2.0), (20, 3.0)],
        "3": [(30, 7.25)], "4": [(30, 2)],
        "5": [(40, 3)],
        "6": [(100, 4.0), (100, 5.0), (100, 6.0), (100, 7.0)],
        "7": [(300, 1)], "8": [(500, -12290)],
        "9": [(200, 42), (200, 43)], "10": [(400, -2), (400, 3)],
    }
    return r, exp


def published(root):
    gid = ts.current_generation(root)
    return None if gid is None else ts.generation_dir_for(root, gid)


def content(gdir):
    return json.loads((pathlib.Path(gdir) / "envelope.json").read_text(encoding="utf-8"))["content"]


def chan_samples(gdir, c, cid):
    it = [i for i in c["items"] if i["id"] == cid and i["level"] == "channels"][0]
    m = it["meta"]
    return ts.read_channel_samples(pathlib.Path(gdir) / m["samplesFile"],
                                   m["samplesValueType"], "int"), m


def _tmp():
    return pathlib.Path(tempfile.mkdtemp(prefix="adef-aim-test-"))


# ---------------------------------------------------------------- S tests

def s01_every_record_kind_published_exactly():
    d = _tmp()
    try:
        r, exp = everything()
        src = r.write(d)
        res = A.build_dataset(src, d / "ds")
        g = published(d / "ds")
        c = content(g)
        bad = {}
        for cid, want in exp.items():
            got, _m = chan_samples(g, c, cid)
            if [(t, v) for t, v in got] != want or any(
                    isinstance(v, float) and str(v) != str(w) for (_, v), (_, w) in zip(got, want)):
                bad[cid] = got
        rec = {cid: [v for _, v in chan_samples(g, c, f"{cid}#record")[0]] for cid in exp}
        want_rec = {"1": [r.at["s1a"], r.at["s1b"], r.at["s1c"]], "2": [r.at["m2"]] * 3,
                    "3": [r.at["g7"]], "4": [r.at["g7"]], "5": [r.at["s5"]],
                    "6": [r.at["c6"]] * 4, "7": [r.at["c7"]], "8": [r.at["s8"]],
                    "9": [r.at["c9"]] * 2, "10": [r.at["c10"]] * 2}
        ords = {cid: [v for _, v in chan_samples(g, c, f"{cid}#ordinal")[0]]
                for cid in ("2", "6", "9", "10")}
        labels = {cid: [v for _, v in chan_samples(g, c, f"{cid}#label")[0]] for cid in ("4", "5", "7")}
        ok = (res["published"] and not bad and rec == want_rec
              and ords == {"2": [0, 1, 2], "6": [0, 1, 2, 3], "9": [0, 1], "10": [0, 1]}
              and labels == {"4": ["D"], "5": ["3"], "7": ["N"]})
        report("S01", "every record kind ((S float32/binary16/int32/state, (M batch, (G mixed "
                      "widths float32 + state, (c sets incl. 8-byte state, uint8, int16) published with exact "
                      "stored values, native timestamps, record offsets, ordinals and labels",
               ok, f"published={res['published']} valueMismatches={bad} "
                   f"recordOffsetsExact={rec == want_rec} ordinals={ords} labels={labels}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s02_duplicate_and_non_monotonic_timestamps_preserved():
    d = _tmp()
    try:
        r, _ = everything()
        A.build_dataset(r.write(d), d / "ds")
        g = published(d / "ds")
        got, m = chan_samples(g, content(g), "1")
        neg_zero = struct.pack("<d", got[2][1]) == struct.pack("<d", -0.0)
        ok = [t for t, _ in got] == [10, 10, 5] and neg_zero and m["timestampUnit"] == "ms"
        report("S02", "duplicate and non-monotonic native timestamps kept in stored order "
                      "(never sorted or deduplicated); -0.0 kept as -0.0",
               ok, f"timestamps={[t for t, _ in got]} negZeroKept={neg_zero}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s03_no_synthesized_or_common_grid_time():
    d = _tmp()
    try:
        r, _ = everything()
        A.build_dataset(r.write(d), d / "ds")
        g = published(d / "ds")
        c = content(g)
        chans = [i for i in c["items"] if i["level"] == "channels"]
        ts_types = {i["meta"]["samplesTimestampType"] for i in chans}
        derived = [i["id"] for i in chans if i["meta"].get("derivation") != "recorded"]
        m2, meta2 = chan_samples(g, c, "2")
        ok = (ts_types == {"int"} and not derived
              and [t for t, _ in m2] == [20, 20, 20]
              and meta2["declaredPeriodField"] == 5000
              and "no in-record time is synthesized" in meta2["inRecordTime"])
        report("S03", "D6: no synthesized in-record time and no common grid - batch values "
                      "all carry the record timestamp; every channel recorded, int timestamps",
               ok, f"timestampTypes={ts_types} nonRecorded={derived} "
                   f"batchTimestamps={[t for t, _ in m2]}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s04_b01_interleaved_compact_sets_keep_their_own_timestamp():
    d = _tmp()
    try:
        r, _ = everything()
        A.build_dataset(r.write(d), d / "ds")
        g = published(d / "ds")
        got, _ = chan_samples(g, content(g), "6")
        ok = [t for t, _ in got] == [100, 100, 100, 100]
        report("S04", "B-01: a compact-set continuation that follows ANOTHER channel's set "
                      "opening keeps its own set's timestamp (100), not the other set's (200)",
               ok, f"channel 6 timestamps={[t for t, _ in got]}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s05_failed_row_alignment_prevents_publication():
    d = _tmp()
    try:
        r, _ = everything()
        src = r.write(d)
        first = A.build_dataset(src, d / "ds")
        real_extract = A.extract

        def broken(path):
            x = real_extract(path)
            x["channels"] = [(cid, o, vt, (s[:-1] if cid == "1#record" else s), m, u)
                             for cid, o, vt, s, m, u in x["channels"]]
            return x
        A.extract = broken
        try:
            second = A.build_dataset(src, d / "ds")
        finally:
            A.extract = real_extract
        issues = second["verification"]["channels"].get("1#record", {}).get("issues", [])
        ok = (first["published"] and not second["published"]
              and "rowAlignmentCountMismatch" in issues
              and ts.current_generation(d / "ds") == first["generationId"])
        report("S05", "a companion that loses one row fails the core rowAlignedWith "
                      "verification; publication refused and the previous generation stays "
                      "current", ok, f"secondPublished={second['published']} issues={issues} "
                                     f"current==first={ts.current_generation(d / 'ds') == first['generationId']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s06_undecoded_records_retained_in_coverage():
    d = _tmp()
    try:
        r = Rec().add(chs(1, "Strt", 1, 2) + chs(2, "Ok", 20, 2)
                      + rec_s(5, 1, b"\x01\x00") + rec_s(6, 1, b"\x02\x00")
                      + rec_s(7, 2, f16(1.0)))
        res = A.build_dataset(r.write(d), d / "ds")
        c = content(published(d / "ds"))
        cov = c["coverage"]
        ids = {i["id"] for i in c["items"] if i["level"] == "channels"}
        und = [i for i in c["items"] if i["id"] == "undecoded/1"]
        ok = (res["published"] and cov["records"]["unknown"] == 2
              and cov["records"]["expected"] == 3 and cov["records"]["extracted"] == 1
              and cov["sourceChannels"]["unknown"] == 1 and "1" not in ids and "2" in ids
              and und and und[0]["provenance"] == "unknown"
              and und[0]["meta"]["framedNotDecodedRecords"] == 2)
        report("S06", "framed records of an unsupported (kind, dtype, width) combination are "
                      "retained in coverage as unknown, never published as values",
               ok, f"records={cov['records']} sourceChannels={cov['sourceChannels']} "
                   f"undecodedItem={bool(und)}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s07_lossy_values_refused():
    d = _tmp()
    try:
        snan = struct.pack("<I", 0x7FA00001)                  # NaN with a payload
        bad_label = struct.pack("<H", 1) + b"\xc3\xa9\x00\x00\x00\x00"
        r = Rec().add(chs(1, "F", 6, 4) + chs(2, "S", 15, 8)
                      + rec_s(1, 1, snan) + rec_s(2, 1, f32(1.0))
                      + rec_s(3, 2, bad_label) + rec_s(4, 2, state(2, "2")))
        res = A.build_dataset(r.write(d), d / "ds")
        g = published(d / "ds")
        c = content(g)
        f, mf = chan_samples(g, c, "1")
        s, ms = chan_samples(g, c, "2")
        ok = (res["published"] and f == [(2, 1.0)] and s == [(4, 2)]
              and mf["lossyValuesRefused"] == 1 and ms["lossyValuesRefused"] == 1
              and c["coverage"]["records"]["unknown"] == 2)
        report("S07", "a value that would not re-encode to its stored bytes (NaN payload, "
                      "non-ASCII state label) is refused and counted, never published lossy",
               ok, f"floatChannel={f} stateChannel={s} lossy={mf['lossyValuesRefused']},"
                   f"{ms['lossyValuesRefused']} recordsUnknown={c['coverage']['records']['unknown']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s08_checksum_mismatch_detected():
    d = _tmp()
    try:
        bad_gps = container("GPS", struct.pack("<14i", 600, *GPS_A), checksum=1)
        r = Rec().add(chs(1, "A", 20, 2) + chs(2, "B", 20, 2, checksum=7)
                      + rec_s(1, 1, f16(1.0)) + rec_s(2, 2, f16(2.0)) + bad_gps)
        res = A.build_dataset(r.write(d), d / "ds")
        c = content(published(d / "ds"))
        ids = {i["id"] for i in c["items"] if i["level"] == "channels"}
        acc = c["byteAccounting"]
        ok = (res["published"] and "2" not in ids and "gps/f01" not in ids
              and c["coverage"]["bytes"]["unknown"] > 0
              and acc["containerChecksums"]["failed"] >= 1
              and c["coverage"]["sourceChannels"]["expected"] == 1
              and any(w.startswith("bytes:") for w in c["warnings"]))
        report("S08", "a container with a bad checksum is detected: a bad CHS is not a "
                      "definition, a bad GPS fix is not published, their bytes are unknown "
                      "in coverage and disclosed", ok,
               f"channels={sorted(ids)} unknownBytes={c['coverage']['bytes']['unknown']} "
               f"checksumFailures={acc['containerChecksums']['failed']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


P = R.REPEAT_PERIOD


def _period_block(t0):
    out = bytearray()
    for i in range(5):
        out += rec_s(t0 + i, 1, f16(float(i)))
    for i in range(5037):
        out += rec_s(t0 + 5 + i, 2, f32(float(i) + 0.25))
    assert len(out) == P
    return bytes(out)


def _repeat_recording(copies):
    block = _period_block(100)
    return Rec().add(chs(1, "A", 20, 2) + chs(2, "B", 6, 4) + rec_s(1, 1, f16(9.0))
                     + block + block * copies
                     + container("VEH", b"x\x00") + container("TRK", b"y\x00"))


def s09_repeated_run_source_restriction():
    d = _tmp()
    try:
        out = {}
        src = _repeat_recording(3).write(d)
        sha = hashlib.sha256(src.read_bytes()).hexdigest()
        # (a) unapproved: preserved, observed, disclosed
        res = A.build_dataset(src, d / "a")
        c = content(published(d / "a"))
        n = c["coverage"]["sourceSamples"]["extracted"]
        rr = c["byteAccounting"]["repeatedRun"]
        out["a"] = (n, rr["criteriaWouldHaveHeld"])
        ok = (res["published"] and n == 1 + 5042 * 4 and rr["criteriaWouldHaveHeld"]
              and any("NOT excluded" in w for w in c["warnings"]))
        located = rr["locatedBoundaries"]
        # (b) approved with the established boundaries: excluded
        R.APPROVED_REPEAT_EXCLUSIONS[sha] = {"recording": "synthetic", "evidence": "synthetic",
                                             "boundaries": dict(located)}
        try:
            res = A.build_dataset(src, d / "b")
            c = content(published(d / "b"))
            n = c["coverage"]["sourceSamples"]["extracted"]
            out["b"] = n
            ok = ok and res["published"] and n == 1 + 5042
            # (c) approved but the established boundaries are not reproduced: refused
            R.APPROVED_REPEAT_EXCLUSIONS[sha]["boundaries"] = dict(located, end=located["end"] + 1)
            try:
                A.build_dataset(src, d / "c")
                refused = False
            except A.SourceRefused:
                refused = True
            staged = list((d / "c").glob("samples.*")) if (d / "c").exists() else []
            out["c"] = (refused, len(staged))
            ok = ok and refused and not staged
        finally:
            R.APPROVED_REPEAT_EXCLUSIONS.pop(sha, None)
        report("S09", "repeated run: an unapproved source keeps every record (observation "
                      "only); an approved source with reproduced boundaries is excluded; an "
                      "approved source whose boundaries do not reproduce is refused, nothing "
                      "staged", ok, out)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s10_disputed_value_published_as_recorded():
    d = _tmp()
    try:
        r, _ = everything()
        A.build_dataset(r.write(d), d / "ds")
        g = published(d / "ds")
        got, m = chan_samples(g, content(g), "8")
        ok = got == [(500, -12290)] and m["samplesValueType"] == "int"
        report("S10", "a disputed int32 -12,290 is published as recorded (no sentinel "
                      "substitution)", ok, f"samples={got}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s11_privacy():
    d = _tmp()
    try:
        r, _ = everything()
        src = r.write(d, "Jane_Roe_private_session.xrk")
        A.build_dataset(src, d / "ds")
        g = published(d / "ds")
        text = "".join(p.read_text(encoding="utf-8") for p in g.rglob("*") if p.is_file())
        c = content(g)
        rcr = [i["meta"] for i in c["items"] if i["level"] == "metadata" and i["meta"]["tag"] == "RCR"]
        ok = ("Jane" not in text and "jane.roe" not in text and "private_session" not in text
              and str(d) not in text and "Synthetic Circuit" in text
              and rcr and rcr[0].get("redacted") is True and "text" not in rcr[0])
        report("S11", "privacy: person-identifying session text is length-only, no source "
                      "filename or path anywhere in the generation; public circuit text kept",
               ok, f"nameAbsent={'Jane' not in text} filenameAbsent={'private_session' not in text} "
                   f"rcr={rcr}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s12_deterministic_publication():
    d = _tmp()
    try:
        r, _ = everything()
        src = r.write(d)
        a = A.build_dataset(src, d / "a")
        b = A.build_dataset(src, d / "b")
        ga, gb = published(d / "a"), published(d / "b")

        def files(g):
            out = {}
            for p in sorted(g.rglob("*")):
                if p.is_file():
                    data = p.read_bytes()
                    if p.name == "envelope.json":
                        e = json.loads(data)
                        e.pop("runMetadata")
                        data = json.dumps(e, sort_keys=True).encode()
                    out[p.relative_to(g).as_posix()] = data
            return out
        ok = files(ga) == files(gb) and a["contentHash"] == b["contentHash"]
        report("S12", "deterministic publication: two builds give byte-identical channel "
                      "files and manifest, identical canonical content and content hash",
               ok, f"sameFiles={files(ga) == files(gb)} sameHash={a['contentHash'] == b['contentHash']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s13_gps_full_precision_local_absent_from_shared_evidence():
    d = _tmp()
    try:
        r, _ = everything()
        src = r.write(d)
        A.build_dataset(src, d / "ds")
        g = published(d / "ds")
        c = content(g)
        cols = {k: [v for _, v in chan_samples(g, c, f"gps/f{k:02d}")[0]] for k in range(1, 14)}
        exact = all(cols[k] == [GPS_A[k - 1], GPS_B[k - 1]] for k in range(1, 14))
        t = [t for t, _ in chan_samples(g, c, "gps/f05")[0]]
        ev = str(d / "account.json")
        V.main(["account", str(src), ev])
        shared = pathlib.Path(ev).read_text(encoding="utf-8")
        coords = [GPS_A[3], GPS_A[4], GPS_A[5], GPS_B[3], GPS_B[4], GPS_B[5]]
        leaked = [x for x in coords if str(x) in shared or str(x / 100.0) in shared]
        ok = exact and t == [600, 640] and not leaked
        report("S13", "A.9: recorded GPS fields published raw at full precision at native "
                      "fix timestamps (local dataset), and absent from the validation tool's "
                      "shareable evidence", ok,
               f"rawFieldsExact={exact} fixTimes={t} coordinateValuesInSharedEvidence={leaked}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s14_vendor_interpretations_not_published():
    d = _tmp()
    try:
        r, _ = everything()
        A.build_dataset(r.write(d), d / "ds")
        g = published(d / "ds")
        c = content(g)
        st, m = chan_samples(g, c, "5")
        ids = sorted(i["id"] for i in c["items"] if i["level"] == "channels")
        calc = [i["id"] for i in c["items"] if i["level"] == "channels"
                and i["meta"].get("derivation") == "calculated"]
        rot, _ = chan_samples(g, c, "6")
        ok = (st == [(40, 3)] and m["samplesValueType"] == "int" and not calc
              and [v for _, v in rot] == [4.0, 5.0, 6.0, 7.0]
              and not any("rotat" in i or "vendor" in i for i in ids))
        report("S14", "vendor interpretations are not published: a state stays u16 + label "
                      "(not label-as-number), a compact set stays in stored order (not "
                      "rotated), no calculated channel exists", ok,
               f"state={st} compactValues={[v for _, v in rot]} calculated={calc}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s15_refused_source_stages_nothing():
    d = _tmp()
    try:
        src = Rec().add(rec_s(1, 1, f16(1.0)) + b"junk").write(d)
        try:
            A.build_dataset(src, d / "ds")
            refused = False
        except A.SourceRefused as e:
            refused, msg = True, str(e)
        staged = list((d / "ds").glob("samples.*")) if (d / "ds").exists() else []
        ok = refused and not staged and str(d) not in msg
        report("S15", "a source with no valid channel definition is refused before anything "
                      "is staged; the message carries no path", ok,
               f"refused={refused} staged={len(staged)}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s16_boundaries_unregistered_no_vendor_or_garage_dependency():
    import adef.adapters  # noqa: F401  (registers every registered adapter)
    from adef.core import registry
    reg = [str(a) for a in getattr(registry, "_ADAPTERS", getattr(registry, "ADAPTERS", []))]
    names = " ".join(reg).lower()
    import ast
    deps = {}
    for p in (ROOT / "adef" / "adapters").glob("aim_xrk_*.py"):
        mods = set()
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Import):
                mods |= {a.name for a in n.names}
            elif isinstance(n, ast.ImportFrom):
                mods.add(n.module or "")
        deps[p.name] = sorted(m for m in mods if not (
            m.startswith("adef.") or m in ("__future__", "collections", "hashlib", "json",
                                           "math", "pathlib", "struct")))
    core = " ".join(p.read_text(encoding="utf-8").lower()
                    for p in (ROOT / "adef" / "core").glob("*.py"))
    ok = ("aim" not in names and "xrk" not in names and not any(deps.values())
          and not re.search(r"(aim|xrk)", core))
    report("S16", "the adapter is not registered; adapter and reader import only the "
                  "standard library and adef (no ctypes/DLL binding, Garage or tools/); "
                  "the core names no AiM/XRK", ok,
           f"registeredMentionsAim={'aim' in names} deps={deps}")


def s17_coverage_levels_reconcile():
    d = _tmp()
    try:
        r, _ = everything()
        A.build_dataset(r.write(d), d / "ds")
        g = published(d / "ds")
        c = content(g)
        cov = c["coverage"]
        man = json.loads((g / "manifest.json").read_text(encoding="utf-8"))["channels"]
        lines = sum(m["lines"] for m in man)
        ok = (cov["samples"]["extracted"] == lines
              == cov["sourceSamples"]["extracted"] + cov["companionSamples"]["extracted"]
              and cov["records"]["extracted"] + cov["records"]["unknown"] == cov["records"]["expected"]
              and cov["bytes"]["extracted"] + cov["bytes"]["unknown"] == cov["bytes"]["expected"]
              and cov["channels"]["extracted"] == len(man)
              and c["extractionStatus"] == "partial")
        report("S17", "coverage: samples = manifest lines = source + companion; records and "
                      "bytes extracted + unknown = expected; status partial (no sample "
                      "denominator)", ok,
               f"samples={cov['samples']['extracted']} lines={lines} records={cov['records']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------- E3.4-B amendments (F01-F05)

def _prov_for(sha, entries):
    """A temporary verified-source provenance table for a synthetic source."""
    return {sha: {"recording": "synthetic", "gpsFields": {}, "comparisonCoverage": {},
                  "laps": {"recorded": 1, "vendorReference": 1, "recordedLapsExact": True},
                  "channels": {str(i): {"name": n, "verdicts": {"v": "synthetic"},
                                        "vendorDisplayUnit": vu, "conversionDemonstrated":
                                            (rec or rot or {}).get("conversion"),
                                        "recordedValueComparison": rec,
                                        "compactSetRotationComparison": rot}
                               for i, (n, vu, rec, rot) in entries.items()}}}


def _cmp(compared, exact, conversion, evidence="varying finite", distinct=3,
         scales=None, method="recorded values at their recorded pairing",
         correspondence="native timestamp and value correspondence"):
    """One provenance comparison fact. The default models what tool 0.6.0
    writes for varying recorded values that discriminate one scale (E3.4-C r2
    F07); S18 relies on that default."""
    disc = evidence == "varying finite" and exact == compared and distinct >= 2
    return {"compared": compared, "exact": exact, "conversion": conversion,
            "valueEvidence": evidence, "finiteRecordedDistinct": distinct,
            "finiteRecordedNonzeroDistinct": distinct if evidence != "constant zero" else 0,
            "scalesAlsoExact": scales if scales is not None else [1.0],
            "discriminatesConversion": disc, "nonFinitePairs": 0, "method": method,
            "correspondence": correspondence, "vendorClockAlignment": None,
            "rawSamples": compared, "rawUnmatched": 0, "dllUnmatched": 0}


def s18_f01_canonical_unit_is_the_stored_unit():
    d = _tmp()
    try:
        r, exp = everything()
        src = r.write(d)
        sha = hashlib.sha256(src.read_bytes()).hexdigest()
        table = _prov_for(sha, {
            1: ("SpdF", "km/h", _cmp(3, 3, "identity"), None),
            2: ("AccH", "V", _cmp(3, 3, "*0.001 in float32"), None),
            3: ("GrA", "bar", _cmp(1, 1, "*0.1"), None),
            4: ("GrB", "C", _cmp(3, 1, "identity"), None),
            5: ("Gear", "#", _cmp(1, 1, "identity"), None),
            6: ("Cmp", "lambda", _cmp(4, 1, "identity"), _cmp(4, 4, "identity")),
            7: ("St8", None, None, None), 8: ("Pred", " ", _cmp(1, 1, "identity"), None),
            9: ("U8", "kgf", None, None), 10: ("I16", "V", _cmp(2, 2, "*10"), None)})
        real = A._provenance_table
        A._provenance_table = lambda: table
        try:
            A.build_dataset(src, d / "v")
        finally:
            A._provenance_table = real
        A.build_dataset(src, d / "u")                  # same bytes, no provenance
        out, vals = {}, {}
        for tag in ("v", "u"):
            g = published(d / tag)
            c = content(g)
            for i in c["items"]:
                if i["level"] == "channels" and "sourceIndex" in i["meta"]:
                    m = i["meta"]
                    out[(tag, i["id"])] = (i.get("unit"), m["storedUnit"],
                                           m["vendorDisplayUnit"], m["vendorConversion"],
                                           m["unitConfidence"].split(" ")[0])
            vals[tag] = {cid: chan_samples(g, c, cid)[0] for cid in exp}
        want = {"1": ("km/h", "km/h", "km/h", "display = stored", "probable"),
                "2": ("mV", "mV", "V", "display = stored *0.001 in float32", "probable"),
                "3": (None, None, "bar", "display = stored *0.1", "unknown"),
                "4": (None, None, "C", None, "unknown"),
                "5": (None, None, "#", "display = stored", "unknown"),
                "6": ("lambda", "lambda", "lambda", "display = stored", "probable"),
                "7": (None, None, None, None, "unknown"),
                "8": (None, None, " ", "display = stored", "unknown"),
                "9": (None, None, "kgf", None, "unknown"),
                "10": (None, None, "V", "display = stored *10", "unknown")}
        got = {k[1]: v for k, v in out.items() if k[0] == "v"}
        unk = {k[1]: v for k, v in out.items() if k[0] == "u"}
        ok = (got == want and all(v == (None, None, None, None, "unknown") for v in unk.values())
              and vals["v"] == vals["u"]
              and [v for _, v in vals["v"]["2"]] == [1.0, 2.0, 3.0])
        report("S18", "F01: the canonical unit is the unit of the PUBLISHED number - identity "
                      "-> vendor unit; exact x0.001 'V' -> 'mV' (never 'V'); other "
                      "non-identity scalings, partial agreement, '#', blank and missing "
                      "units -> unknown, with vendor unit, conversion and confidence kept "
                      "separately; an unverified source has no unit; values unchanged",
               ok, {"mismatches": {k: (got.get(k), w) for k, w in want.items() if got.get(k) != w},
                    "unverifiedAllUnknown": all(v[0] is None for v in unk.values()),
                    "valuesUnchanged": vals["v"] == vals["u"]})
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _mixed_group():
    return Rec().add(chs(3, "GrA", 6, 4, group=7) + chs(11, "Unk", 1, 2, group=7)
                     + chs(12, "GrC", 6, 4, group=7) + grp(7, [3, 11, 12])
                     + rec_g(10, 7, f32(1.25) + b"\x01\x02" + f32(-3.5))
                     + rec_g(20, 7, f32(2.25) + b"\x03\x04" + f32(-4.5)))


def s19_f02_mixed_width_group_and_undecoded_metadata():
    d = _tmp()
    try:
        src = _mixed_group().write(d)
        res = A.build_dataset(src, d / "ds")
        g = published(d / "ds")
        c = content(g)
        und = [i["meta"] for i in c["items"] if i["id"] == "undecoded/11"]
        m = und[0] if und else {}
        a = [v for _, v in chan_samples(g, c, "3")[0]]
        cc = [v for _, v in chan_samples(g, c, "12")[0]]
        meta_ok = (m.get("dtype") == 1 and m.get("width") == 2
                   and m.get("definitionStatus") == "single" and m.get("streamGroup") == 7
                   and m.get("framedNotDecodedRecordsByKind") == {"(G": 2}
                   and m.get("framedNotDecodedRecords") == 2 and m.get("decodedSamples") == 0
                   and m.get("name") == "Unk")
        pub = V.load_published(d / "ds")
        data = src.read_bytes()
        rr = {x["channel"]: x for x in V.reread_published(data, pub)["channels"]}
        exact = rr["3"]["status"] == rr["12"]["status"] == "exact"
        # the same dataset with the undecoded member's width withheld: the
        # member after it must be UNVERIFIABLE, never read at a guessed offset
        for it in pub["content"]["items"]:
            if it["id"] == "undecoded/11":
                it["meta"] = {k: v for k, v in it["meta"].items() if k != "width"}
        rr2 = {x["channel"]: x for x in V.reread_published(data, pub)["channels"]}
        ok = (res["published"] and meta_ok and a == [1.25, 2.25] and cc == [-3.5, -4.5]
              and exact and rr2["3"]["status"] == "exact"
              and rr2["12"]["status"] == "unverifiable"
              and rr2["12"].get("unverifiableMemberWidthUnknown") == 2
              and "valueEqual" not in rr2["12"])
        report("S19", "F02: mixed-width group (float32, undecodable 2-byte, float32): the "
                      "decoded members publish exactly; the undecoded member's item keeps "
                      "dtype, width, definition status, group, record kinds and counts; the "
                      "byte re-read uses that width, and with the width withheld reports the "
                      "following member UNVERIFIABLE instead of reading at width 0",
               ok, {"undecodedMeta": m, "rereadStatus": {k: v["status"] for k, v in rr.items()},
                    "withWidthWithheld": {k: v["status"] for k, v in rr2.items()}})
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s20_f03_compact_set_integrity():
    d = _tmp()
    try:
        bad16 = struct.pack("<H", 0x7C01)              # NaN with a payload: refused as lossy
        r = Rec().add(chs(6, "Cmp", 20, 2) + chs(7, "St8", 15, 8) + chs(9, "U8", 5, 1)
                      + chs(10, "I16", 4, 2) + chs(13, "B16", 20, 2))
        r.add(rec_c(0, 6, struct.pack("<I", 100) + f16(1.0)), "open6")       # valid
        r.add(rec_c(2, 6, f16(2.0)), "flag2")                                # unestablished flag
        r.add(rec_c(1, 6, f16(3.0)), "orphan6")                              # set was closed
        r.add(rec_c(0, 9, struct.pack("<I", 200) + bytes([1])), "open9")    # valid
        r.add(rec_c(0, 9, b"\x05\x00"), "mal9")                              # malformed opening
        r.add(rec_c(1, 9, bytes([2])), "stale9")                             # must not reuse ts 200
        r.add(rec_c(1, 10, struct.pack("<h", 7)), "orphan10")                # no opening ever
        r.add(rec_c(0, 13, struct.pack("<I", 300) + bad16), "undec13")       # opening refused
        r.add(rec_c(1, 13, f16(8.0)), "after13")                             # set has an undecoded record
        r.add(rec_c(0, 7, struct.pack("<I", 400) + state(1, "A")[:4]), "s7a")   # half state
        r.add(rec_c(0, 7, struct.pack("<I", 410) + state(2, "B")[:4]), "s7b")   # interrupts it
        r.add(rec_c(1, 7, state(2, "B")[4:]), "s7b2")                        # completes B
        r.add(rec_c(0, 7, struct.pack("<I", 420) + state(3, "C")[:4]), "s7c")
        r.add(rec_c(1, 7, b"\x00\x00"), "s7c2")                              # not a half state
        r.add(rec_c(0, 7, struct.pack("<I", 430) + state(4, "D")[:4]), "s7d")   # never completed
        src = r.write(d)
        res = A.build_dataset(src, d / "ds")
        g = published(d / "ds")
        c = content(g)
        got = {cid: chan_samples(g, c, cid)[0] for cid in ("6", "7", "9")}
        ids = {i["id"] for i in c["items"] if i["level"] == "channels"}
        integ = c["byteAccounting"]["compactSetIntegrity"]
        cov = c["coverage"]["records"]
        want_integ = {"unestablishedFlag": 1, "orphanedContinuation": 3,
                      "malformedOpening": 1, "valueNotDecodable": 1,
                      "continuationOfUndecodedSet": 1, "interruptedState": 2,
                      "stateContinuationNotHalfState": 1, "incompleteStateAtEnd": 1}
        x = A.extract(src)
        w = x["walk"]
        ok = (res["published"] and got["6"] == [(100, 1.0)] and got["9"] == [(200, 1)]
              and got["7"] == [(410, 2)]
              and [v for _, v in chan_samples(g, c, "7#label")[0]] == ["B"]
              and [v for _, v in chan_samples(g, c, "7#record")[0]] == [r.at["s7b"]]
              and "10" not in ids and "13" not in ids and integ == want_integ
              and cov["expected"] == 15 and cov["extracted"] == 4 and cov["unknown"] == 11
              and w.decoded["(c"] == 4 and w.not_decoded["(c"] == 11)
        report("S20", "F03: only flags 0/1 accepted; an unestablished flag or malformed "
                      "opening closes the set (no stale timestamp reused); orphaned "
                      "continuations, continuations of an undecoded set, interrupted, "
                      "malformed and unfinished 8-byte states are not decoded and are "
                      "counted by reason; a half state is never counted as decoded",
               ok, {"published": {k: v for k, v in got.items()}, "integrity": integ,
                    "records": cov})
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s21_f04_approved_source_without_run_is_refused():
    d = _tmp()
    try:
        r, _ = everything()
        src = r.write(d)
        sha = hashlib.sha256(src.read_bytes()).hexdigest()
        R.APPROVED_REPEAT_EXCLUSIONS[sha] = {
            "recording": "synthetic", "evidence": "synthetic",
            "boundaries": {"periodicFrom": 1, "end": 2, "excludedStart": 1,
                           "fullCopies": 2, "trailerBytes": 0}}
        try:
            try:
                A.build_dataset(src, d / "ds")
                refused, msg = False, ""
            except A.SourceRefused as e:
                refused, msg = True, str(e)
            rep = R.read(src.read_bytes())["repeat"]
        finally:
            R.APPROVED_REPEAT_EXCLUSIONS.pop(sha, None)
        staged = list((d / "ds").glob("samples.*")) if (d / "ds").exists() else []
        after = A.build_dataset(src, d / "ok")        # not approved: publishes normally
        ok = (refused and not staged and rep is not None and rep["located"] is None
              and rep["approved"] and not rep["excluded"] and after["published"])
        report("S21", "F04: the approved source in which NO periodic run is detected does not "
                      "reproduce its established exclusion and is refused, nothing staged; "
                      "the same bytes unapproved publish normally", ok,
               {"refused": refused, "staged": len(staged),
                "decision": rep and rep["report"]["decision"]})
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s22_f05_reread_detects_duplicates_and_omissions():
    d = _tmp()
    try:
        r, _ = everything()
        src = r.write(d)
        A.build_dataset(src, d / "ds")
        data = src.read_bytes()
        pub = V.load_published(d / "ds")
        base = {x["channel"]: x["status"] for x in V.reread_published(data, pub)["channels"]}
        ch = pub["channels"]
        # channel 1: one sample published twice (same source reference)
        for cid in ("1", "1#record"):
            ch[cid]["samples"] = ch[cid]["samples"] + ch[cid]["samples"][:1]
        # channel 2: the middle value of its 3-value batch omitted
        for cid in ("2", "2#record", "2#ordinal"):
            ch[cid]["samples"] = [ch[cid]["samples"][0], ch[cid]["samples"][2]]
        # channel 9: an invalid offset and a negative ordinal
        ch["9#record"]["samples"] = [(ch["9#record"]["samples"][0][0], 3)] + \
            ch["9#record"]["samples"][1:]
        ch["9#ordinal"]["samples"] = ch["9#ordinal"]["samples"][:1] + \
            [(ch["9#ordinal"]["samples"][1][0], -1)]
        rr = {x["channel"]: x for x in V.reread_published(data, pub)["channels"]}
        r1, r2, r9 = rr["1"], rr["2"], rr["9"]
        ok = (set(base.values()) == {"exact"}
              and r1["status"] == "mismatch" and r1.get("duplicateSourceReference") == 1
              and r1.get("outOfSourceOrder") == 1
              and r2["status"] == "mismatch" and r2.get("omittedFromReferencedRecords") == 1
              and r2.get("recordsWithBrokenOrdinalSequence") == 1
              and r9["status"] == "mismatch" and r9.get("invalidRecordOffset") == 1
              and r9.get("negativeOrdinal") == 1
              and all(x["status"] == "exact" for k, x in rr.items() if k not in ("1", "2", "9")))
        report("S22", "F05: the independent re-read fails a channel with a duplicated source "
                      "reference (and its out-of-order row), a value omitted from a "
                      "referenced batch (broken ordinal sequence), an invalid record offset "
                      "and a negative ordinal; untouched channels stay exact",
               ok, {k: {kk: vv for kk, vv in rr[k].items()
                        if kk not in ("rule", "recordKinds")} for k in ("1", "2", "9")})
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------- R tests

_REAL = {}


# ---------------------------------------------------------------- E3.4-C

def s23_e34c_new_rules_decode_exactly_and_keep_sentinels():
    """E3.4-C (REPORT.md §48): (G 20/2 binary16, (G 4/2 int16 and (M 6/4
    float32 decode exactly; stored sentinel codes the vendor substitutes
    (binary16 -inf, int16 0xCFFF) are published as recorded."""
    d = _tmp()
    try:
        r = Rec().add(chs(1, "GH", 20, 2, group=7) + chs(2, "GI", 4, 2, group=7)
                      + chs(3, "MF", 6, 4) + grp(7, [1, 2]))
        r.add(rec_g(10, 7, f16(1.5) + struct.pack("<h", -300)))
        r.add(rec_g(20, 7, struct.pack("<H", 0xFC00) + struct.pack("<H", 0xCFFF)))
        r.add(rec_m(30, 3, [f32(1.25), f32(-2.5), f32(-0.0)]))
        src = r.write(d)
        res = A.build_dataset(src, d / "ds")
        g = published(d / "ds")
        c = content(g)
        got = {cid: chan_samples(g, c, cid)[0] for cid in ("1", "2", "3")}
        exp = {"1": [(10, 1.5), (20, float("-inf"))], "2": [(10, -300), (20, -12289)],
               "3": [(30, 1.25), (30, -2.5), (30, -0.0)]}
        pub = V.load_published(d / "ds")
        rr = {x["channel"]: x["status"] for x in V.reread_published(src.read_bytes(), pub)["channels"]}
        und = [i["id"] for i in c["items"] if i["id"].startswith("undecoded/")]
        signs = [str(v) for _, v in got["3"]]
        ok = (res["published"] and got == exp and signs[-1] == "-0.0"
              and all(rr.get(k) == "exact" for k in ("1", "2", "3"))
              and not und and c["coverage"]["records"]["unknown"] == 0)
        report("S23", "E3.4-C rules: (G 20/2 binary16, (G 4/2 int16 and (M 6/4 float32 "
                      "decode exactly at their record timestamps; -inf (0xFC00) and "
                      "0xCFFF (-12289) are published as recorded, not as the vendor's 0",
               ok, {"published": {k: [list(x) for x in v] for k, v in got.items()},
                    "reread": rr, "undecoded": und})
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s24_e34c_rules_are_kind_specific_and_unestablished_stay_undecoded():
    """Negative: each new rule holds only for its record kind; combinations
    without sufficient evidence stay framed-not-decoded, and a decoded group
    member after an undecoded one is still read at the right offset."""
    d = _tmp()
    try:
        r = Rec().add(chs(1, "Gear", 11, 2, group=7) + chs(2, "Ang", 1, 2, group=7)
                      + chs(3, "Ok", 6, 4, group=7) + chs(4, "Flg", 13, 1, group=7)
                      + grp(7, [1, 2, 3, 4])
                      + chs(5, "SInt", 4, 2) + chs(6, "MInt", 4, 2) + chs(7, "Strt", 1, 2)
                      + chs(8, "Clk", 3, 4) + chs(9, "Clk0", 0, 4) + chs(10, "GHs", 20, 2))
        r.add(rec_g(10, 7, struct.pack("<hh", -12290, -5) + f32(2.75) + b"\x01"))
        r.add(rec_s(20, 5, struct.pack("<h", 7)))                 # (S 4/2: not (G/(c
        r.add(rec_m(30, 6, [struct.pack("<h", 1), struct.pack("<h", 2)]))  # (M 4/2
        r.add(rec_s(40, 7, b"\x01\x00"))
        r.add(rec_s(50, 8, struct.pack("<I", 50)) + rec_s(50, 9, struct.pack("<I", 50)))
        r.add(rec_s(60, 10, f16(0.5)))                            # (S 20/2: supported
        src = r.write(d)
        res = A.build_dataset(src, d / "ds")
        g = published(d / "ds")
        c = content(g)
        ids = {i["id"] for i in c["items"] if i["level"] == "channels"}
        und = {i["id"]: i["meta"] for i in c["items"] if i["id"].startswith("undecoded/")}
        want_und = {f"undecoded/{k}" for k in (1, 2, 4, 5, 6, 7, 8, 9)}
        ok3 = chan_samples(g, c, "3")[0] == [(10, 2.75)]
        ok10 = chan_samples(g, c, "10")[0] == [(60, 0.5)]
        ok = (res["published"] and set(und) == want_und and ok3 and ok10
              and not any(k in ids for k in ("1", "2", "4", "5", "6", "7", "8", "9"))
              and und["undecoded/1"]["framedNotDecodedRecordsByKind"] == {"(G": 1}
              and und["undecoded/6"]["framedNotDecodedRecordsByKind"] == {"(M": 1}
              and c["coverage"]["records"]["unknown"] == 6)
        report("S24", "E3.4-C negative: (G 11/2, (G 1/2, (G 13/1, (S 4/2, (M 4/2, (S 1/2, "
                      "(S 3/4 and (S 0/4 stay framed-not-decoded (no rule from width or from "
                      "another kind); the decoded group member after them is exact",
               ok, {"undecoded": sorted(und), "records": c["coverage"]["records"],
                    "member3": ok3, "s20": ok10})
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s25_e34c_t01_gps_timestamp_top_bit_rereads():
    """T-01: a GPS fix whose time field has the top bit set (published as
    u32) is restored to the reader's int32 by published_walk, so the byte
    re-read and the vendor comparison pack it unchanged (V03 crashed in C1);
    an ordinary fix time is untouched."""
    d = _tmp()
    try:
        hi = -2147483632                                   # 0x80000010 as int32
        r = Rec().add(chs(1, "SpdF", 6, 4) + rec_s(10, 1, f32(1.0)))
        r.add(gps_fix(600, GPS_A)).add(gps_fix(hi, GPS_B))
        src = r.write(d)
        res = A.build_dataset(src, d / "ds")
        pub = V.load_published(d / "ds")
        published_t = [t for t, _ in pub["channels"]["gps/f01"]["samples"]]
        _, _, _, w0, ev = V.build(str(src))
        w, _ = V.published_walk(src.read_bytes(), pub, ev["accounting"])
        ok = (res["published"] and published_t == [600, hi + (1 << 32)]
              and [g[0] for g in w.gps] == [600, hi]
              and [tuple(g) for g in w.gps] == [tuple(g) for g in w0.gps])
        report("S25", "E3.4-C T-01: GPS fix time with the top bit set is published as u32 "
                      "and restored to the recorded int32 for re-read; ordinary times unchanged",
               ok, {"published": published_t, "walk": [g[0] for g in w.gps]})
    finally:
        shutil.rmtree(d, ignore_errors=True)


def s26_r2_f07_non_discriminating_agreement_sets_no_unit():
    """F07: exact agreement on constant zeros, on a constant, or under more
    than one scale does not establish a stored unit; discriminating agreement
    does; a provenance entry without the 0.6.0 facts is not trusted."""
    cases = {
        "varying": _cmp(100, 100, "identity"),
        "constantZero": _cmp(100, 100, "identity", evidence="constant zero", distinct=1,
                             scales=[0.001, 0.01, 0.1, 1.0, 10.0, 1000.0]),
        "constantNonzero": _cmp(100, 100, "identity", evidence="constant nonzero", distinct=1),
        "twoScales": _cmp(100, 100, "identity", scales=[0.001, 1.0]) | {
            "discriminatesConversion": False},
        "milliVarying": _cmp(100, 100, "*0.001 in float32", scales=[0.001]),
        "milliConstantZero": _cmp(100, 100, "*0.001 in float32", evidence="constant zero",
                                  distinct=1, scales=[0.001, 1.0]),
        "preR2Facts": {"compared": 100, "exact": 100, "conversion": "identity"},
    }
    got = {}
    for k, c in cases.items():
        u = A._units({"vendorDisplayUnit": "V", "recordedValueComparison": c,
                      "compactSetRotationComparison": None})
        got[k] = (u["storedUnit"], u["vendorConversion"], u["unitConfidence"].split(" ")[0])
    ok = (got["varying"] == ("V", "display = stored", "probable")
          and got["milliVarying"] == ("mV", "display = stored *0.001 in float32", "probable")
          and all(got[k] == (None, None, "unknown") for k in
                  ("constantZero", "constantNonzero", "twoScales", "milliConstantZero",
                   "preR2Facts")))
    report("S26", "E3.4-C r2 F07: constant-zero, constant, multi-scale and fact-less agreement "
                  "establish no stored unit and no conversion; varying discriminating "
                  "agreement does (identity -> V, x0.001 -> mV); vendor unit kept apart",
           ok, got)


def s27_r2_f08_unit_basis_names_the_comparison_method():
    """F08 (negative test): a unit resting on compact-set rotation or record
    order must say so and must not be described as native timestamp identity;
    a native comparison says native, with its alignment and coverage."""
    rot = _cmp(50, 50, "identity", method="vendor compact-set rotation: values re-paired "
               "by the vendor's rule, not native timestamp identity",
               correspondence="secondary (DLL times not all native)")
    rec_partial = _cmp(50, 10, "identity")
    order = _cmp(50, 50, "identity",
                 correspondence="record-order correspondence; DLL-synthesised in-record times")
    native = _cmp(50, 50, "identity") | {"rawUnmatched": 3, "nonFinitePairs": 2,
                                         "vendorClockAlignment": "lap 2..n consensus (T-02)"}
    b = {k: A._units({"vendorDisplayUnit": "C", "recordedValueComparison": r,
                      "compactSetRotationComparison": t})["unitBasis"]
         for k, (r, t) in {"rotation": (rec_partial, rot), "recordOrder": (order, None),
                           "native": (native, None)}.items()}
    ok = ("compact-set rotation" in b["rotation"] and "not native timestamp identity" in b["rotation"]
          and "at native timestamps" not in b["rotation"]
          and "record order" in b["recordOrder"] and "at native timestamps" not in b["recordOrder"]
          and "at native timestamps" in b["native"] and "lap 2..n consensus" in b["native"]
          and "3 recorded samples unmatched" in b["native"]
          and "2 non-finite pairs excluded" in b["native"])
    report("S27", "E3.4-C r2 F08: the unit basis states the comparison method - rotation and "
                  "record order are never described as native timestamp identity; native "
                  "comparisons state their alignment, unmatched samples and non-finite pairs",
           ok, b)


def _real(car):
    p = LOCAL / car / REAL[car]["file"]
    if not p.is_file():
        return None
    if car not in _REAL:
        root = _tmp()
        before = hashlib.sha256(p.read_bytes()).hexdigest()
        res = A.build_dataset(p, root)
        g = published(root)
        _REAL[car] = {"root": root, "path": p, "res": res, "gen": g,
                      "content": content(g) if g else None, "before": before}
    return _REAL[car]


def r01_publish_verify_inventory():
    for car, e in REAL.items():
        x = _real(car)
        tid = f"R01-{car}"
        if x is None:
            skip(tid, "real recording publishes and verifies", "recording not in local/")
            continue
        cov = x["content"]["coverage"]
        ok = (x["res"]["published"] and x["before"] == e["sha"]
              and cov["sourceSamples"]["extracted"] == e["sourceSamples"]
              and cov["records"]["unknown"] == e["recordsUnknown"]
              and cov["bytes"]["unknown"] == e["bytesUnknown"])
        report(tid, f"{car}: publishes, verifies (row alignment included) and reproduces the "
                    f"§45 inventory", ok,
               f"published={x['res']['published']} sourceSamples="
               f"{cov['sourceSamples']['extracted']} recordsUnknown={cov['records']['unknown']} "
               f"bytesUnknown={cov['bytes']['unknown']}")


def r02_every_published_sample_reread_from_source_bytes():
    for car, e in REAL.items():
        x = _real(car)
        tid = f"R02-{car}"
        if x is None:
            skip(tid, "independent re-read of every published sample", "recording not in local/")
            continue
        pub = V.load_published(x["root"])
        t = V.reread_published(x["path"].read_bytes(), pub)["totals"]
        ok = (t["samples"] == e["valueSamples"] == t["timestampEqual"] == t["valueEqual"]
              == t["reEncodesToStoredBytes"] == t["valuesInReferencedRecords"]
              and t["channelsExact"] == t["channels"]
              and not t.get("channelsUnverifiable") and not t.get("channelsMismatch")
              and t["labelEqual"] == t["labelReEncodesToStoredBytes"]
              and not any(t.get(k) for k in ("duplicateSourceReference", "outOfSourceOrder",
                                             "negativeOrdinal", "invalidRecordOffset",
                                             "recordsWithBrokenOrdinalSequence",
                                             "omittedFromReferencedRecords"))
              and t["gps:fixesExact"] == e["fixes"] and t["lap:lapsExact"] == e["laps"])
        report(tid, f"{car}: every published value, native timestamp, record offset, ordinal "
                    f"and label re-read exactly from the source bytes (independent decoder, "
                    f"labels fully re-encoded); source references unique and in source "
                    f"order; every referenced record complete; every GPS fix and LAP "
                    f"record exact", ok,
               {k: t.get(k) for k in ("samples", "timestampEqual", "valueEqual",
                                      "reEncodesToStoredBytes", "valuesInReferencedRecords",
                                      "labelEqual", "labelReEncodesToStoredBytes",
                                      "channelsExact", "channels", "channelsUnverifiable",
                                      "gps:fixesExact", "lap:lapsExact")})


def r03_published_equals_accepted_e34a_evidence():
    for car in REAL:
        x = _real(car)
        tid = f"R03-{car}"
        acc_p = LOCAL / car / "e3.4a-evidence" / "account.json"
        if x is None or not acc_p.is_file():
            skip(tid, "published data vs accepted E3.4-A evidence",
                 "recording or accepted evidence not in local/")
            continue
        acc = json.loads(acc_p.read_text(encoding="utf-8"))
        pub = V.load_published(x["root"])
        diff = []
        for a in acc["channels"]:
            p = pub["channels"].get(str(a["index"]))
            s = p["samples"] if p else []
            if len(s) != a["samples"] or (s and V._seq_hash(s) != a["sequenceSha256"]):
                diff.append(a["index"])
        # B-01: only channel 123 (914) may differ, and only in its timestamps
        b01 = True
        if car == "porsche-914":
            s = pub["channels"]["123"]["samples"]
            b01 = (diff == [123] and len(s) == 261896
                   and all(b >= a for a, b in zip([t for t, _ in s], [t for t, _ in s][1:])))
        ok = (diff == [] if car == "e46-canada" else b01)
        report(tid, f"{car}: per-channel sample counts and (timestamp, value) sequence "
                    f"hashes equal the accepted E3.4-A evidence"
                    + (" except B-01 (channel 123 timestamps; now monotonic)"
                       if car == "porsche-914" else ""), ok,
               f"channels={len(acc['channels'])} differing={diff}")


def r04_repeat_rule_gps_laps_and_sources_unchanged():
    for car, e in REAL.items():
        x = _real(car)
        tid = f"R04-{car}"
        if x is None:
            skip(tid, "repeat rule, GPS, laps, source unchanged", "recording not in local/")
            continue
        c = x["content"]
        rr = c["byteAccounting"].get("repeatedRun")
        laps = [i for i in c["items"] if i["id"] == "lap/number"][0]["meta"]["samplesLines"]
        fixes = [i for i in c["items"] if i["id"] == "gps/f01"][0]["meta"]["samplesLines"]
        after = hashlib.sha256(x["path"].read_bytes()).hexdigest()
        rule = (rr is None if car == "e46-canada" else
                rr["sourceApprovedForExclusion"] and rr["approvedExclusionReproduced"]
                and rr["fullCopies"] == 1615)
        ok = rule and laps == e["laps"] and fixes == e["fixes"] and after == e["sha"]
        report(tid, f"{car}: repeated-run rule (914 approved and reproduced; e46 none), every "
                    f"recorded GPS fix and only recorded LAP records published, source unchanged",
               ok, f"repeatedRun={None if rr is None else rr['decision']!r} laps={laps} "
                   f"fixes={fixes} sourceUnchanged={after == e['sha']}")


def r05_privacy_real():
    for car, e in REAL.items():
        x = _real(car)
        tid = f"R05-{car}"
        if x is None:
            skip(tid, "privacy on real data", "recording not in local/")
            continue
        g = x["gen"]
        stem = pathlib.Path(e["file"]).stem
        text = (g / "envelope.json").read_text(encoding="utf-8") + \
            (g / "manifest.json").read_text(encoding="utf-8")
        red = [i["meta"] for i in x["content"]["items"]
               if i["level"] == "metadata" and i["meta"]["tag"] in R.REDACT_TAGS]
        ok = stem not in text and all("text" not in m and m["redacted"] for m in red)
        report(tid, f"{car}: no source filename in the envelope or manifest; person-"
                    f"identifying session text length-only", ok,
               f"filenameAbsent={stem not in text} redactedTags={len(red)}")


def r06_deterministic_real():
    for car in REAL:
        x = _real(car)
        tid = f"R06-{car}"
        if x is None:
            skip(tid, "deterministic publication on real data", "recording not in local/")
            continue
        root = _tmp()
        try:
            res = A.build_dataset(x["path"], root)
            g = published(root)
            same = all((g / p.relative_to(x["gen"])).read_bytes() == p.read_bytes()
                       for p in (x["gen"] / "channels").iterdir()) and                 (g / "manifest.json").read_bytes() == (x["gen"] / "manifest.json").read_bytes()
            ok = res["contentHash"] == x["res"]["contentHash"] and same
            report(tid, f"{car}: a second build gives identical channel files, manifest and "
                        f"content hash", ok,
                   f"sameHash={res['contentHash'] == x['res']['contentHash']} sameFiles={same}")
        finally:
            shutil.rmtree(root, ignore_errors=True)


MILLI = {"e46-canada": {"8", "35"}, "porsche-914": {"10", "85"}}


def r07_units_real():
    for car in REAL:
        x = _real(car)
        tid = f"R07-{car}"
        if x is None:
            skip(tid, "units on real data", "recording not in local/")
            continue
        bad, milli, n_unit, n_open = [], set(), 0, 0
        for i in x["content"]["items"]:
            m = i["meta"]
            if i["level"] != "channels" or "sourceIndex" not in m:
                continue
            u, vu, conv = i.get("unit"), m["vendorDisplayUnit"], m["vendorConversion"]
            if u != m["storedUnit"]:
                bad.append(i["id"])
            if u is None:
                n_open += bool((vu or "").strip() not in ("", "#"))
                continue
            n_unit += 1
            if u == vu and conv == "display = stored":
                continue
            if u == "m" + vu and conv.startswith("display = stored *0.001"):
                milli.add(i["id"])
                continue
            bad.append(i["id"])
        ok = not bad and milli == MILLI[car]
        report(tid, f"{car}: every canonical unit is the stored unit - vendor unit only under "
                    f"exact identity, 'mV' (not the vendor's 'V') for the x0.001 channels, "
                    f"otherwise unknown with the vendor unit kept apart", ok,
               f"withUnit={n_unit} vendorUnitButUnknown={n_open} milli={sorted(milli)} "
               f"violations={bad}")


def r08_approved_source_without_run_refused_real():
    car = "porsche-914"
    p = LOCAL / car / REAL[car]["file"]
    if not p.is_file():
        skip("R08", "approved 914 with no detected run is refused", "recording not in local/")
        return
    root = _tmp()
    real = R.find_repeat_run
    R.find_repeat_run = lambda data, P=R.REPEAT_PERIOD: None
    try:
        try:
            A.build_dataset(p, root)
            refused = False
        except A.SourceRefused:
            refused = True
        staged = list(root.glob("samples.*"))
    finally:
        R.find_repeat_run = real
        shutil.rmtree(root, ignore_errors=True)
    ok = refused and not staged
    report("R08", "F04: the approved porsche-914 recording, when no periodic run is detected "
                  "(run detection disabled), is refused; nothing staged", ok,
           f"refused={refused} staged={len(staged)}")


# ------------------------------------------------- E3.4-C F02: validity (A-1..A-12)
# Source-bound suspected codes (S03, S04) and the validity companion. Real-data
# tests use the E3.4-C V08 recording and the 914 acceptance recording; they
# report SKIP - never PASS - when a recording or its vendor dump is absent.

V08 = LOCAL / "e3.4c" / "corpus" / "V08.xrk"
V08_DUMP = LOCAL / "e3.4c" / "C1" / "V08" / "dll"
V08_R2 = LOCAL / "e3.4c" / "r2" / "working" / "V08" / "final1"
_V08 = {}


def _v08(provenance=None):
    """V08 published with the shipped provenance (cached), or with a given
    provenance table (not cached)."""
    if not V08.is_file():
        return None
    if provenance is None and _V08:
        return _V08
    root = _tmp()
    real = A._provenance_table
    if provenance is not None:
        A._provenance_table = lambda: provenance
    try:
        res = A.build_dataset(V08, root)
    finally:
        A._provenance_table = real
    g = published(root)
    x = {"root": root, "res": res, "gen": g, "content": content(g) if g else None}
    if provenance is None:
        _V08.update(x)
    else:
        _EXTRA_ROOTS.append(root)
    return x


_EXTRA_ROOTS = []


def _items(c):
    return {i["id"]: i for i in c["items"] if i["level"] == "channels"}


def _validity_view(x):
    """{parent id: (parent samples, classes, parent meta)} of a published dataset."""
    out = {}
    it = _items(x["content"])
    for cid, i in it.items():
        vc = i["meta"].get("validityChannel")
        if vc:
            ps, pm = chan_samples(x["gen"], x["content"], cid)
            cs, _ = chan_samples(x["gen"], x["content"], vc)
            out[cid] = (ps, [v for _, v in cs], pm)
    return out


def _paired(vals, vend, missing=()):
    mine = [(10 * i, v) for i, v in enumerate(vals)]
    paired = {i: b for i, b in enumerate(vend) if i not in missing}
    return mine, paired, [100 + i for i in range(len(vals))], [0] * len(vals)


def a01_suspected_rows_flagged_and_recorded_values_kept():
    found = []
    for name, x in (("V08", _v08()), ("porsche-914", _real("porsche-914"))):
        if x is None or not x.get("gen"):
            continue
        view = _validity_view(x)
        vr = ts.verify_dataset(x["gen"], require_envelope=True)
        for cid, (ps, cls, pm) in view.items():
            codes = {r["evidence"]["vendorValue"]: r for r in pm["validityRules"]}
            sus = [i for i, c in enumerate(cls) if c == "suspected"]
            code_vals = {ps[i][1] for i in sus}
            found.append({"recording": name, "channel": pm["name"], "suspected": len(sus),
                          "unassessed": cls.count("unassessed"),
                          "recordedAtSuspected": sorted(code_vals),
                          "vendorValueNotPublished": all(ps[i][1] not in codes for i in sus),
                          "tally": vr["channels"][cid]["valueQuality"].get("suspected"),
                          "allOk": vr["allOk"]})
    if not found:
        skip("A-1", "F02 A-1: source-bound suspected codes on real data",
             "V08 / porsche-914 not in local/")
        return
    by = {(f["recording"], f["channel"]): f for f in found}
    ok = (("V08", "BRAKE_SWITCH") in by
          and by[("V08", "BRAKE_SWITCH")]["recordedAtSuspected"] == [-12289]
          and all(f["suspected"] > 0 and f["vendorValueNotPublished"]
                  and f["tally"] == f["suspected"] and f["allOk"] for f in found))
    report("A-1", "F02 A-1: SHA-256- and channel-bound suspected codes are flagged "
                  "'suspected'; the parent keeps the recorded code (no vendor value "
                  "substituted); counts are re-derived, not hard-coded", ok, found)


def a02_same_number_elsewhere_not_flagged():
    mine, paired, rec, od = _paired([-12289, 5, 7, -12289], [-12289, 5, 7, -12289])
    sc, _ = V._suspected_codes(mine, paired, rec, od, V.CLS_NATIVE, 0, 0)
    x = _v08()
    other = None
    if x and x.get("gen"):
        view = _validity_view(x)
        other = []
        for cid, i in _items(x["content"]).items():
            m = i["meta"]
            if "sourceIndex" in m and cid not in view and i["meta"].get("samplesValueType") == "int":
                vals = {v for _, v in chan_samples(x["gen"], x["content"], cid)[0]}
                if -12289 in vals:
                    other.append(cid)
    ok = sc == [] and (other is None or other == [])
    report("A-2", "F02 A-2: the same number where the vendor agrees exactly yields no "
                  "code (no global value rule); no other V08 channel holding -12289 has "
                  "a companion", ok, {"codes": sc, "otherChannelsWithValue": other})


def a03_non_finite_keeps_value_level_category():
    mine, paired, rec, od = _paired([float("-inf"), 1.0, 2.0, -12289.0],
                                    [0.0, 1.0, 2.0, 0.0])
    sc, _ = V._suspected_codes(mine, paired, rec, od, V.CLS_NATIVE, 0, 0)
    ok_syn = (len(sc) == 1 and sc[0]["code"] == -12289.0 and sc[0]["nonFinitePairs"] == 1
              and [100, 0] not in sc[0]["substitutedRows"])
    x = _v08()
    ok_real, meas = True, "V08 absent"
    if x and x.get("gen"):
        names = {i["meta"].get("name"): cid for cid, i in _items(x["content"]).items()}
        mil = names.get("MIL_CHK_ENG")
        ok_real = mil is not None and "validityChannel" not in _items(x["content"])[mil]["meta"]
        meas = {"MIL_CHK_ENG companion": not ok_real}
    report("A-3", "F02 A-3: non-finite values carry no flag and no rule (value-level "
                  "category stands); an all -inf channel has no companion",
           ok_syn and ok_real, {"synthetic": sc and sc[0]["nonFinitePairs"], "real": meas})


def _v08_reconcile(x):
    data = V08.read_bytes()
    pub = V.load_published(x["root"])
    chans, groups, _ = V.definitions(data)
    w, evx = V.published_walk(data, pub, pub["content"]["byteAccounting"])
    evx.update(file=V08.name, sha256=hashlib.sha256(data).hexdigest())
    _e, cmp_pub = V.compare_dll(str(V08), str(V08_DUMP), built=(data, chans, groups, w, evx))
    return pub, cmp_pub


def a04_row_level_reconciliation_detects_misclassification():
    x = _v08()
    if x is None or not V08_DUMP.is_dir():
        skip("A-4", "F02 A-4: row-level validity reconciliation", "V08 or its dump absent")
        return
    pub, cmp_pub = _v08_reconcile(x)
    good = V.validity_reconcile(pub, cmp_pub)
    import copy
    bad_pub = copy.deepcopy(pub)
    cid = next(c for c, v in bad_pub["channels"].items() if v["meta"].get("validityChannel"))
    vc = bad_pub["channels"][cid]["meta"]["validityChannel"]
    s0 = bad_pub["channels"][vc]["samples"]
    bad_pub["channels"][vc]["samples"] = [(s0[0][0], "unflagged")] + s0[1:]
    bad = V.validity_reconcile(bad_pub, cmp_pub)
    row = next(r for r in bad["channels"] if r.get("companion") == vc)
    ok = (good.get("companions") == 1 and good.get("rowsDisagree") == 0
          and good.get("companionsAllRowsAgree") == 1
          and good["channels"][0]["aggregate"]["countsReconcile"] is True
          and bad.get("rowsDisagree") == 1 and row["aggregate"]["countsReconcile"] is False)
    report("A-4", "F02 A-4: every classified row is recomputed from its source identity "
                  "and the vendor pairing (all agree); one mis-classified row is caught "
                  "per row, and the aggregate count check is reported separately",
           ok, {"good": {k: good.get(k) for k in ("companions", "rowsChecked", "rowsDisagree")},
                "tampered": {"rowsDisagree": bad.get("rowsDisagree"),
                             "countsReconcile": row["aggregate"]["countsReconcile"]}})


def a05_undecoded_cffe_produces_no_sample_and_no_companion():
    d = _tmp()
    try:
        r = Rec().add(chs(1, "Gear", 11, 2, group=7) + chs(3, "Ok", 6, 4, group=7)
                      + grp(7, [1, 3]))
        r.add(rec_g(10, 7, struct.pack("<h", -12290) + f32(2.75)))
        src = r.write(d)
        sha = hashlib.sha256(src.read_bytes()).hexdigest()
        table = _prov_for(sha, {3: ("Ok", "", _cmp(1, 1, "identity"), None)})
        table[sha]["channels"]["1"] = {"name": "Gear", "suspectedCodes": [
            {"code": -12290, "vendorValue": -10.0, "pairsAtCode": 1,
             "substitutedRows": [[0, 0]], "unmatchedRowsAtCode": []}]}
        real = A._provenance_table
        A._provenance_table = lambda: table
        try:
            res = A.build_dataset(src, d / "ds")
        finally:
            A._provenance_table = real
        g = published(d / "ds")
        c = content(g)
        ids = set(_items(c))
        und = {i["id"]: i["meta"] for i in c["items"] if i["id"] == "undecoded/1"}
        ok = (res["published"] and "1" not in ids
              and not any(i.endswith("#validity") for i in ids)
              and und["undecoded/1"]["framedNotDecodedRecordsByKind"] == {"(G": 1})
        report("A-5", "F02 A-5: 0xCFFE in an undecoded (G 11/2 record yields no sample and "
                      "no companion row, even with evidence naming it", ok, sorted(ids))
    finally:
        shutil.rmtree(d, ignore_errors=True)


def a06_unverified_recording_has_no_companion():
    x = _v08(provenance={})
    if x is None:
        skip("A-6", "F02 A-6: unverified recording", "V08 not in local/")
        return
    vr = ts.verify_dataset(x["gen"], require_envelope=True)
    comps = [c for c in _items(x["content"]) if c.endswith("#validity")]
    status = {c["validityAssessed"] for c in vr["channels"].values()}
    ok = (x["res"]["published"] and comps == [] and status == {False}
          and vr["census"]["validityChannels"] == 0)
    report("A-6", "F02 A-6: the same recording without source-bound provenance publishes "
                  "no validity companion; every channel reports validityAssessed false",
           ok, {"companions": comps, "assessed": sorted(status)})


def a07_equal_timestamp_swap_detected_by_reread_not_by_core():
    vals = [(10, -12289), (10, -12289), (10, 7)]
    good = ["suspected", "unassessed", "unflagged"]
    swapped = ["unassessed", "suspected", "unflagged"]
    rules = [{"ruleId": "s", "class": "suspected", "basis": "b", "evidence": "e",
              "rows": [[0, 1]], "rowCount": 1},
             {"ruleId": "u", "class": "unassessed", "basis": "b", "evidence": "e",
              "rows": [[1, 2]], "rowCount": 1}]
    rules_sw = [{**rules[0], "rows": [[1, 2]]}, {**rules[1], "rows": [[0, 1]]}]

    def pub(cls, rl):
        m = {"sourceIndex": 5, "validityChannel": "5#validity", "validityRules": rl}
        return {"channels": {"5": {"meta": m, "samples": vals},
                             "5#record": {"meta": {}, "samples": [(10, 100), (10, 200),
                                                                  (10, 300)]},
                             "5#validity": {"meta": {}, "samples": [(10, c) for c in cls]}}}
    cmp_pub = {"channels": [{"rawIndex": 5, "suspectedCodes": [
        {"code": -12289, "vendorValue": 0.0, "pairsAtCode": 1,
         "substitutedRows": [[100, 0]], "unmatchedRowsAtCode": [[200, 0]]}]}]}
    g = V.validity_reconcile(pub(good, rules), cmp_pub)
    s = V.validity_reconcile(pub(swapped, rules_sw), cmp_pub)
    # the core alone: the swapped classification verifies (documented limitation)
    d = _tmp()
    try:
        gid, gdir = ts.stage_generation(d)
        items, man = [], []
        for cid, smp, vt, extra in (
                ("5", vals, "int", {"validityChannel": "5#validity", "validityRules": rules_sw}),
                ("5#validity", [(10, c) for c in swapped], "string",
                 {"channelRole": "validity", "validityOf": "5", "rowAlignedWith": "5"})):
            rel = f"{cid.replace('#', '_')}.tsv"
            wm = ts.write_channel_samples(gdir / rel, smp, vt, "int")
            man.append({"id": cid, "file": rel, "valueType": vt, "timestampType": "int", **wm})
            items.append(CanonicalItem(id=cid, level="channels", kind="c", provenance="named",
                                       meta={"samplesFile": rel, "samplesSha256": wm["sha256"],
                                             "samplesLines": wm["lines"],
                                             "samplesBytes": wm["bytes"],
                                             "samplesValueType": vt,
                                             "samplesTimestampType": "int",
                                             "clockIdentity": "k", **extra}))
        ts.write_manifest(gdir, man)
        env = build_envelope("t", "0", "0" * 64, items,
                             {"samples": ts.channel_sample_coverage(
                                 [{"declared": 3, "read": 3}])})
        (gdir / "envelope.json").write_text(json.dumps(env), encoding="utf-8")
        core_ok = ts.verify_dataset(gdir, require_envelope=True)["allOk"]
    finally:
        shutil.rmtree(d, ignore_errors=True)
    ok = g["rowsDisagree"] == 0 and s["rowsDisagree"] == 2 and core_ok is True
    report("A-7", "F02 A-7 / S04: classes swapped between two rows with EQUAL timestamps "
                  "and EQUAL recorded values but different evidence (substituted vs "
                  "unpaired) pass the core (documented limitation) and are caught by the "
                  "source-identity re-read", ok,
           {"goodDisagree": g["rowsDisagree"], "swappedDisagree": s["rowsDisagree"],
            "coreAllOk": core_ok})


def a08_coverage_identical_with_and_without_companions():
    x = _v08()
    if x is None:
        skip("A-8", "F02 A-8: coverage separation", "V08 not in local/")
        return
    import copy
    table = copy.deepcopy(A._provenance_table())
    for src in table.values():
        for ch in src["channels"].values():
            ch.pop("suspectedCodes", None)
    y = _v08(provenance=table)
    v1 = ts.verify_dataset(x["gen"], require_envelope=True)
    v2 = ts.verify_dataset(y["gen"], require_envelope=True)
    ok = (x["content"]["coverage"] == y["content"]["coverage"]
          and v1["census"]["validityChannels"] >= 1 and v2["census"]["validityChannels"] == 0
          and v1["census"]["samplesExcludingValidity"] == v2["census"]["samplesExcludingValidity"]
          and v1["allOk"] and v2["allOk"])
    report("A-8", "F02 A-8: coverage levels are identical with and without validity "
                  "companions; the census separates the companion rows",
           ok, {"withCensus": v1["census"], "withoutCensus": v2["census"]})


def a09_vacuous_or_conversion_evidence_creates_no_rule():
    cases = {
        "constantZeroExact": _paired([0, 0, 0], [0.0, 0.0, 0.0]),
        "allNonFinite": _paired([float("inf")] * 3, [0.0] * 3),
        "noPairs": _paired([-12289, 5], [0.0, 5.0], missing=(0, 1)),
        "scaledChannel": _paired([10, 20, 30], [1.0, 2.0, 3.0]),
        "everyPairDisagrees": _paired([10, 20, -12289], [11.0, 21.0, 0.0]),
        "inconsistentSubstitution": _paired([-12289, -12289, 5, 6], [0.0, 1.0, 5.0, 6.0]),
        "notASubstitutionValue": _paired([0, 5, 6, 0], [5.0, 5.0, 6.0, 5.0]),
        "labelOffset": _paired([49, 50, 51, 78], [1.0, 2.0, 3.0, 0.0]),
    }
    res = {k: V._suspected_codes(*v, V.CLS_NATIVE, 0, 0) for k, v in cases.items()}
    sec = V._suspected_codes(*_paired([-12289, 5, 6], [0.0, 5.0, 6.0]), V.CLS_SECONDARY, 0, 0)
    x = _v08()
    ev_ok, ev = True, None
    if x and x.get("gen"):
        rl = [r for v in _validity_view(x).values() for r in v[2]["validityRules"]]
        ev = sorted(rl[0]["evidence"]) if rl else None
        ev_ok = bool(rl) and all(k in rl[0]["evidence"] for k in (
            "comparedPairs", "pairsAtCode", "rawUnmatched", "dllUnmatched",
            "nonFinitePairs", "exactOtherPairs", "comparison"))
    ok = all(r[0] == [] for r in res.values()) and sec[0] == [] and ev_ok
    report("A-9", "F02 A-9: constant-zero, all non-finite, unpaired, scaled, all-"
                  "disagreeing, inconsistent, non-substitution-value (gear remap), label-"
                  "offset and secondary-correspondence evidence create no code through "
                  "the derivation conditions alone (the vendor-interpretation guard is "
                  "tested on its own in A-9b); a real rule's evidence reports comparison coverage, unmatched "
                  "and non-finite counts", ok,
           {k: (len(v[0]), v[1]) for k, v in res.items()} | {"evidenceKeys": ev})


def a09b_vendor_interpretation_guard_itself_refuses():
    """The exclusion guard on its own: inputs that _suspected_codes() WOULD
    accept (a label channel whose 'N' code 78 the vendor shows as 0, every
    other pair exact) yield a code without a vendor-interpretation key, and
    none with each VENDOR_KEYS entry - so the refusal is the guard's."""
    mine, paired, rec, od = _paired([1, 2, 3, 78, 2], [1.0, 2.0, 3.0, 0.0, 2.0])
    base = {"comparison": V.CLS_NATIVE, "rawUnmatched": 0, "dllUnmatched": 0}
    plain, _ = V._row_suspected_codes(dict(base), mine, paired, rec, od)
    direct, _ = V._suspected_codes(mine, paired, rec, od, V.CLS_NATIVE, 0, 0)
    guarded = {}
    for k in V.VENDOR_KEYS:
        sc, note = V._row_suspected_codes({**base, k: {"exact": 5}}, mine, paired, rec, od)
        guarded[k] = (len(sc), note)
    ok = (len(plain) == 1 and plain[0]["code"] == 78 and plain[0]["vendorValue"] == 0.0
          and plain == direct and len(V.VENDOR_KEYS) == 3
          and all(n == 0 and note and "vendor interpretation" in note
                  for n, note in guarded.values()))
    report("A-9b", "F02 §52: the vendor-interpretation guard itself refuses: the same "
                   "evidence that yields code 78 -> 0 without an interpretation key "
                   "yields no code with each of the three VENDOR_KEYS", ok,
           {"withoutKey": [(c["code"], c["vendorValue"]) for c in plain], "withKey": guarded})


def a10_unpaired_code_row_is_unassessed():
    mine, paired, rec, od = _paired([-12289, 5, 6, -12289, 7], [0.0, 5.0, 6.0, 0.0, 7.0],
                                    missing=(3,))
    sc, _ = V._suspected_codes(mine, paired, rec, od, V.CLS_NATIVE_PARTIAL, 1, 0)
    classes, rules = A._validity_classes(9, mine, rec, od, sc, {"recording": "syn"})
    ok = (classes == ["suspected", "unflagged", "unflagged", "unassessed", "unflagged"]
          and {r["ruleId"] for r in rules} == {"aim-sentinel--12289-substituted",
                                               "aim-sentinel--12289-unmatched"}
          and next(r for r in rules if r["class"] == "unassessed")["rows"] == [[3, 4]])
    report("A-10", "F02 A-10: a row at the code that the vendor did not pair is "
                   "'unassessed' under its own rule, never 'suspected' or 'unflagged'",
           ok, {"classes": classes, "rules": [(r["ruleId"], r["rows"]) for r in rules]})


def a11_parent_files_byte_identical_to_round2():
    x = _v08()
    if x is None or not V08_R2.is_dir():
        skip("A-11", "F02 A-11: parent files identical to round 2", "V08 or its r2 dataset absent")
        return
    gid = (V08_R2 / "samples.current").read_text().strip()
    old = {c["id"]: c["sha256"] for c in json.loads(
        (V08_R2 / f"samples.{gid}" / "manifest.json").read_text())["channels"]}
    new = {c["id"]: c["sha256"] for c in json.loads(
        (pathlib.Path(x["gen"]) / "manifest.json").read_text())["channels"]}
    added = sorted(set(new) - set(old))
    ok = (all(new.get(k) == v for k, v in old.items())
          and added and all(a.endswith("#validity") for a in added))
    report("A-11", "F02 A-11: every round-2 sample file is byte-identical; only validity "
                   "companions are added", ok, {"files": len(old), "added": added})


def a12_holdouts_get_no_provenance_and_no_rule():
    man = LOCAL / "e3.4c" / "CORPUS-MANIFEST.json"
    if not man.is_file():
        skip("A-12", "F02 A-12: holdouts", "corpus manifest absent")
        return
    recs = json.loads(man.read_text(encoding="utf-8"))["recordings"]
    hold = {r["sha256"] for r in recs if r["id"].startswith("H")}
    table = A._provenance_table()
    ok = len(hold) == 3 and not (hold & set(table))
    report("A-12", "F02 A-12: H1-H3 (labelled regression) have no provenance entry, so no "
                   "validity rule and no companion", ok, {"holdouts": len(hold),
                                                          "inProvenance": len(hold & set(table))})


def as03_adapter_refuses_inconsistent_evidence():
    mine, paired, rec, od = _paired([-12289, 5, 6, -12289], [0.0, 5.0, 6.0, 0.0])
    sc, _ = V._suspected_codes(mine, paired, rec, od, V.CLS_NATIVE, 0, 0)
    out = {}
    import copy
    for name, mutate in (
            ("identityAbsent", lambda c: c[0]["substitutedRows"].append([999, 0])),
            ("valueNotCode", lambda c: c[0]["substitutedRows"].__setitem__(0, [101, 0])),
            ("strayCodeRow", lambda c: c[0]["substitutedRows"].pop())):
        c2 = copy.deepcopy(sc)
        mutate(c2)
        try:
            A._validity_classes(9, mine, rec, od, c2, {"recording": "syn"})
            out[name] = "accepted"
        except A.SourceRefused:
            out[name] = "refused"
    ok = all(v == "refused" for v in out.values())
    report("A-S03", "F02 S03: the adapter refuses evidence whose rows are absent, hold "
                    "another value, or leave a code row unaccounted for", ok, out)


AIM_VA_TESTS = [a01_suspected_rows_flagged_and_recorded_values_kept,
                a02_same_number_elsewhere_not_flagged,
                a03_non_finite_keeps_value_level_category,
                a04_row_level_reconciliation_detects_misclassification,
                a05_undecoded_cffe_produces_no_sample_and_no_companion,
                a06_unverified_recording_has_no_companion,
                a07_equal_timestamp_swap_detected_by_reread_not_by_core,
                a08_coverage_identical_with_and_without_companions,
                a09_vacuous_or_conversion_evidence_creates_no_rule,
                a09b_vendor_interpretation_guard_itself_refuses,
                a10_unpaired_code_row_is_unassessed,
                a11_parent_files_byte_identical_to_round2,
                a12_holdouts_get_no_provenance_and_no_rule,
                as03_adapter_refuses_inconsistent_evidence]


def main():
    tests = [s01_every_record_kind_published_exactly,
             s02_duplicate_and_non_monotonic_timestamps_preserved,
             s03_no_synthesized_or_common_grid_time,
             s04_b01_interleaved_compact_sets_keep_their_own_timestamp,
             s05_failed_row_alignment_prevents_publication,
             s06_undecoded_records_retained_in_coverage,
             s07_lossy_values_refused,
             s08_checksum_mismatch_detected,
             s09_repeated_run_source_restriction,
             s10_disputed_value_published_as_recorded,
             s11_privacy,
             s12_deterministic_publication,
             s13_gps_full_precision_local_absent_from_shared_evidence,
             s14_vendor_interpretations_not_published,
             s15_refused_source_stages_nothing,
             s16_boundaries_unregistered_no_vendor_or_garage_dependency,
             s17_coverage_levels_reconcile,
             s18_f01_canonical_unit_is_the_stored_unit,
             s19_f02_mixed_width_group_and_undecoded_metadata,
             s20_f03_compact_set_integrity,
             s21_f04_approved_source_without_run_is_refused,
             s22_f05_reread_detects_duplicates_and_omissions,
             s23_e34c_new_rules_decode_exactly_and_keep_sentinels,
             s24_e34c_rules_are_kind_specific_and_unestablished_stay_undecoded,
             s25_e34c_t01_gps_timestamp_top_bit_rereads,
             s26_r2_f07_non_discriminating_agreement_sets_no_unit,
             s27_r2_f08_unit_basis_names_the_comparison_method,
             r01_publish_verify_inventory,
             r02_every_published_sample_reread_from_source_bytes,
             r03_published_equals_accepted_e34a_evidence,
             r04_repeat_rule_gps_laps_and_sources_unchanged,
             r05_privacy_real,
             r06_deterministic_real,
             r07_units_real,
             r08_approved_source_without_run_refused_real,
             *AIM_VA_TESTS]
    try:
        for t in tests:
            try:
                t()
            except Exception as e:  # a crash is a FAIL, never a silent pass
                report(t.__name__.split("_")[0].upper(), t.__name__, False,
                       f"raised {type(e).__name__}: {e}")
    finally:
        for x in _REAL.values():
            shutil.rmtree(x["root"], ignore_errors=True)
        for r in ([_V08["root"]] if _V08 else []) + _EXTRA_ROOTS:
            shutil.rmtree(r, ignore_errors=True)
    passed = sum(1 for r in RESULTS if r[2] == "PASS")
    skipped = [r[0] for r in RESULTS if r[2] == "SKIP"]
    failed = [r[0] for r in RESULTS if r[2] not in ("PASS", "SKIP")]
    print(f"\n{passed}/{len(RESULTS)} tests passed, {len(skipped)} skipped. "
          f"Failed: {failed or 'none'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
