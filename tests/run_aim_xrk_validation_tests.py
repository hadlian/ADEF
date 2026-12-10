#!/usr/bin/env python3
"""E3.4-A amendments: focused tests for the standalone AiM validation tool
(tools/aim_xrk_validation.py), findings E3.4-A-F01 to F06, plus the E3.4-B
source-specific repeated-run restriction (A07, A07b, A11), and the
E3.4-C tool corrections T-02 and T-03 (A12, A13).

Every recording and DLL dump here is synthetic and invented in this file.
No real log, vendor binary, vendor header or GPS value is used or committed.
Since tool 0.3.0 the byte reader is adef/adapters/aim_xrk_reader.py, which
the tool imports; these tests exercise it through the tool.

    python -I -B tests/run_aim_xrk_validation_tests.py
"""
from __future__ import annotations

import array
import importlib.util
import json
import pathlib
import shutil
import struct
import sys
import tempfile

ROOT = pathlib.Path(__file__).parents[1]
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location(
    "aim_xrk_validation", ROOT / "tools" / "aim_xrk_validation.py")
V = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V)

RESULTS = []
P = V.REPEAT_PERIOD


def report(test_id, label, passed, measured):
    status = "PASS" if passed else "FAIL"
    RESULTS.append((test_id, label, status, measured))
    print(f"[{status}] {test_id}  {label}")
    print(f"       {measured}")


# ---------------------------------------------------------------- builders

def container(tag, payload, checksum=None):
    t = tag.encode("ascii").ljust(4, b"\x00")
    ck = sum(payload) & 0xFFFF if checksum is None else checksum
    return (b"<h" + t + struct.pack("<I", len(payload)) + b"\x00>" + payload
            + b"<" + t + struct.pack("<H", ck) + b">")


def chs(index, name, dtype, width, period_us=10000, group=0):
    b = bytearray(112)
    struct.pack_into("<I", b, 0, index)
    struct.pack_into("<I", b, 8, group)
    struct.pack_into("<I", b, 20, dtype)
    b[24:24 + len(name[:8])] = name[:8].encode()
    b[32:32 + len(name[:32])] = name[:32].encode()
    struct.pack_into("<I", b, 64, period_us)
    struct.pack_into("<I", b, 72, width)
    return container("CHS", bytes(b))


def lap(duration_ms, end_ms, number=1):
    return container("LAP", struct.pack("<HHIIII", 0, number, duration_ms, 0, 0, end_ms))


def rec_s(ts, cid, value_bytes):
    return b"(S" + struct.pack("<IH", ts, cid) + value_bytes + b")"


def rec_m(ts, cid, values_bytes, count):
    return b"(M" + struct.pack("<IHH", ts, cid, count) + values_bytes + b")"


def f16(x):
    return struct.pack("<e", x)


def write(d, name, data):
    p = pathlib.Path(d) / name
    p.write_bytes(data)
    return str(p)


def dump(d, laps, channels):
    """A synthetic DLL dump directory in the format the harness writes."""
    dd = pathlib.Path(d) / "dump"
    dd.mkdir()
    chans = []
    for i, (name, times, values) in enumerate(channels):
        tn, vn = f"c{i}_t.f64", f"c{i}_v.f64"
        (dd / tn).write_bytes(array.array("d", times).tobytes())
        (dd / vn).write_bytes(array.array("d", values).tobytes())
        chans.append({"idx": i, "name": name, "units": "u", "count": len(times),
                      "times": tn, "values": vn})
    (dd / "index.json").write_text(json.dumps(
        {"laps": laps, "channels": chans, "gpsRaw": [], "gpsDerived": []}))
    return str(dd)


# ---------------------------------------------------------------- F01

def t01_f01_equal_counts_incompatible_timing_unresolved():
    d = tempfile.mkdtemp()
    try:
        # origin = lap-1 start = 2000 - 1000 = 1000 ms; period 10 ms
        body = (chs(1, "Acc", 20, 2) + lap(1000, 2000)
                + rec_m(1100, 1, f16(1.0) + f16(2.0) + f16(3.0), 3)
                + rec_m(1130, 1, f16(4.0) + f16(5.0) + f16(6.0), 3))
        x = write(d, "a.xrk", body)
        vals = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
        good = [0.100, 0.110, 0.120, 0.130, 0.140, 0.150]
        bad = [0.100, 0.105, 0.110, 0.115, 0.120, 0.125]   # same count, other timing
        out = {}
        for label, times in (("compatible", good), ("incompatible", bad)):
            dd = dump(pathlib.Path(d), [{"start": 0.0, "duration": 1.0}],
                      [("Acc", times, vals)])
            _, res = V.compare_dll(x, dd)
            r = res["channels"][0]
            out[label] = (r["comparison"], r["values"].get("compared"), r["values"].get("exact"))
            shutil.rmtree(dd)
        ok = (out["compatible"] == (V.CLS_RECORD_ORDER, 6, 6)
              and out["incompatible"][0] == V.CLS_UNRESOLVED
              and out["incompatible"][1] == 0)
        verdict = V.accuracy_verdict(6, {"comparison": V.CLS_UNRESOLVED, "values": {}})
        ok = ok and verdict.startswith("not established")
        report("A01", "F01 equal counts with incompatible timing are unresolved, "
                      "not agreement", ok, f"{out}; verdict={verdict!r}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------- F02

def t02_f02_overlapping_sets_one_to_one():
    # two 4-value sets 10 ms apart at a 5 ms period overlap at 1010 and 1015
    sets_ = [[1000, [1.0, 2.0, 3.0, 4.0]], [1010, [5.0, 6.0, 7.0, 8.0]]]
    dms = [0, 5, 10, 15, 20, 25]                 # one DLL sample per time
    v = [2.0, 3.0, 4.0, 1.0, 7.0, 8.0]
    r = V.compact_rotation_agreement(sets_, dms, v, 1000, 5)
    ok = (r["pairs"] == 6 and r["rawSamplesWithoutDllSample"] == 2
          and r["dllSamplesUnused"] == 0 and r["hypothesisedTimestampCollisions"] == 2
          and r["pairs"] + r["rawSamplesWithoutDllSample"] == 8)
    report("A02", "F02 overlapping compact sets never reuse a DLL sample",
           ok, {k: r[k] for k in ("pairs", "exact", "rawSamplesWithoutDllSample",
                                  "dllSamplesUnused", "hypothesisedTimestampCollisions")})


def t03_f02_duplicate_dll_timestamps_kept_apart():
    sets_ = [[1000, [1.0, 2.0]], [1000, [3.0, 4.0]]]   # two sets, same timestamp
    dms = [0, 0, 5, 5]                                # duplicate DLL timestamps
    v = [2.0, 4.0, 1.0, 3.0]
    r = V.compact_rotation_agreement(sets_, dms, v, 1000, 5)
    ok = r["pairs"] == 4 and r["exact"] == 4 and r["dllSamplesUnused"] == 0 \
        and r["rawSamplesWithoutDllSample"] == 0
    # one DLL sample fewer: exactly one raw sample must stay unmatched
    r2 = V.compact_rotation_agreement(sets_, [0, 0, 5], v[:3], 1000, 5)
    ok = ok and r2["pairs"] == 3 and r2["rawSamplesWithoutDllSample"] == 1
    report("A03", "F02 duplicate DLL timestamps are consumed one to one",
           ok, f"full={r['pairs']}/{r['exact']}, short={r2['pairs']} pairs, "
               f"{r2['rawSamplesWithoutDllSample']} raw unmatched")


# ---------------------------------------------------------------- F03

def t04_f03_conflicting_definitions_not_decoded():
    d = tempfile.mkdtemp()
    try:
        body = (chs(1, "A", 20, 2) + chs(1, "A", 20, 2)          # identical duplicate
                + chs(2, "B", 20, 2) + chs(2, "B", 6, 2)         # conflicting dtype
                + chs(3, "C", 20, 2) + chs(3, "C", 20, 4)        # conflicting width
                + rec_s(10, 1, f16(1.5)) + rec_s(10, 2, f16(2.5)) + rec_s(10, 3, f16(3.5)))
        x = write(d, "a.xrk", body)
        _, chans, _, w, ev = V.build(x)
        st = {c["index"]: c["definitionStatus"] for c in chans}
        decoded = {k[1]: len(l) for k, l in w.samples.items()}
        rep = ev["definitions"]
        ok = (st == {1: "identical duplicates", 2: "conflicting", 3: "conflicting"}
              and decoded == {1: 1}
              and w.undecoded_ch[2] == 1                      # framed, not decoded
              and ev["accounting"]["unknownSpans"]["bytes"] == 11   # C cannot be framed
              and ev["accounting"]["complete"])
        conf = {e["index"]: e.get("conflictingFields") for e in rep["duplicateOrConflicting"]}
        ok = ok and conf[2] == ["dtype"] and "width" in conf[3]
        report("A04", "F03 identical vs conflicting definitions; conflicts never "
                      "overwritten or decoded", ok,
               f"status={st}; decoded={decoded}; conflicts={conf}; "
               f"unknownBytes={ev['accounting']['unknownSpans']['bytes']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t05_f03_invalid_container_is_not_a_definition():
    good = chs(1, "A", 20, 2)
    bad = bytearray(chs(2, "B", 20, 2))
    bad[-3] ^= 0xFF                                   # corrupt the checksum
    chans, _, rep = V.definitions(good + bytes(bad))
    ok = [c["index"] for c in chans] == [1] and rep["channelDefinitionContainers"] == 1
    report("A05", "F03 a definition is read only from a structurally valid container",
           ok, f"channels={[c['index'] for c in chans]}")


def t06_f03_unsupported_combination_stays_undecoded():
    d = tempfile.mkdtemp()
    try:
        body = (chs(1, "Int", 1, 2) + chs(2, "Half", 20, 2) + chs(3, "Clk", 3, 4)
                + rec_s(10, 1, struct.pack("<h", -7)) + rec_s(10, 2, f16(0.5))
                + rec_s(10, 3, struct.pack("<f", 1.0)))
        x = write(d, "a.xrk", body)
        _, _, _, w, ev = V.build(x)
        decoded = {k[1] for k in w.samples}
        rules = {c["index"]: c["decodeRule"] for c in ev["channels"]}
        ok = (decoded == {2} and w.undecoded_ch[1] == 1 and w.undecoded_ch[3] == 1
              and ev["accounting"]["complete"]
              and ev["accounting"]["recognisedNotDecodedByKind"].get("(S") == 2
              and rules[1] == ["(S dtype 1 width 2: unsupported"])
        report("A06", "F03 unsupported (kind, dtype, width) is framed but not decoded "
                      "(no guess from width)", ok, f"decoded={decoded}; rules={rules}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------- F04

def _period_block(t0):
    """Exactly P bytes of whole records: 5 x 11-byte + 5037 x 13-byte (S."""
    out = bytearray()
    for i in range(5):
        out += rec_s(t0 + i, 1, f16(float(i)))
    for i in range(5037):
        out += rec_s(t0 + 5 + i, 2, struct.pack("<f", float(i) + 0.25))
    assert len(out) == P
    return bytes(out)


def _repeat_file(copies, after):
    head = chs(1, "A", 20, 2) + chs(2, "B", 6, 4) + rec_s(1, 1, f16(9.0))
    block = _period_block(100)
    return head + block + block * copies + after


_TRAILER = container("VEH", b"x\x00") + container("TRK", b"y\x00")


def _approve(sha, boundaries):
    V.APPROVED_REPEAT_EXCLUSIONS[sha] = {"recording": "synthetic test",
                                         "boundaries": boundaries,
                                         "evidence": "synthetic"}


def t07_f04_tail_excluded_only_when_criteria_hold():
    """E3.4-B: exclusion happens only for an APPROVED source whose located
    run reproduces the established boundaries and meets every criterion.
    The synthetic file is approved here for the duration of the test only."""
    d = tempfile.mkdtemp()
    x = write(d, "a.xrk", _repeat_file(3, _TRAILER))
    sha = V.sha256_file(x)
    try:
        located = V.build(x)[4]["accounting"]["repeatedRun"]["locatedBoundaries"]
        _approve(sha, dict(located))
        _, _, _, w, ev = V.build(x)
        rr = ev["accounting"]["repeatedRun"]
        n = sum(len(l) for l in w.samples.values())
        ok = rr["decision"].startswith("excluded") and n == 1 + 5042 \
            and ev["accounting"]["complete"] and rr["approvedExclusionReproduced"] is True
        report("A07", "F04/E3.4-B an approved source whose run reproduces the established "
                      "boundaries and meets every criterion is excluded and disclosed",
               ok, f"decision={rr['decision']!r}; samples={n}; fullCopies={rr['fullCopies']}")
    finally:
        V.APPROVED_REPEAT_EXCLUSIONS.pop(sha, None)
        shutil.rmtree(d, ignore_errors=True)


def t07b_approved_source_with_unreproduced_boundaries_is_preserved():
    d = tempfile.mkdtemp()
    x = write(d, "a.xrk", _repeat_file(3, _TRAILER))
    sha = V.sha256_file(x)
    try:
        located = dict(V.build(x)[4]["accounting"]["repeatedRun"]["locatedBoundaries"])
        located["fullCopies"] += 1                 # established evidence differs
        _approve(sha, located)
        _, _, _, w, ev = V.build(x)
        rr = ev["accounting"]["repeatedRun"]
        n = sum(len(l) for l in w.samples.values())
        ok = (rr["decision"].startswith("NOT excluded") and n == 1 + 5042 * 4
              and rr["establishedBoundariesReproduced"] is False
              and rr["approvedExclusionReproduced"] is False)
        report("A07b", "E3.4-B an approved source whose located run does NOT reproduce "
                       "the established boundaries is not excluded (preserved, flagged)",
               ok, f"decision={rr['decision']!r}; samples={n}; "
                   f"reproduced={rr['establishedBoundariesReproduced']}")
    finally:
        V.APPROVED_REPEAT_EXCLUSIONS.pop(sha, None)
        shutil.rmtree(d, ignore_errors=True)


def t11_unapproved_qualifying_run_is_preserved():
    """E3.4-B negative test: a run that meets EVERY former criterion, in a
    source that is not approved, is preserved and reported as an observation."""
    d = tempfile.mkdtemp()
    try:
        x = write(d, "a.xrk", _repeat_file(3, _TRAILER))
        assert V.sha256_file(x) not in V.APPROVED_REPEAT_EXCLUSIONS
        _, _, _, w, ev = V.build(x)
        rr = ev["accounting"]["repeatedRun"]
        n = sum(len(l) for l in w.samples.values())
        ok = (rr["decision"].startswith("NOT excluded")
              and "not approved" in rr["decision"]
              and rr["criteriaWouldHaveHeld"] is True
              and rr["sourceApprovedForExclusion"] is False
              and n == 1 + 5042 * 4 and ev["accounting"]["complete"])
        report("A11", "E3.4-B an otherwise qualifying repeated run from an unapproved "
                      "source is preserved (all records walked) and reported",
               ok, f"decision={rr['decision']!r}; criteriaWouldHaveHeld="
                   f"{rr['criteriaWouldHaveHeld']}; samples={n}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t08_f04_legitimate_repeated_records_preserved():
    d = tempfile.mkdtemp()
    try:
        out = {}
        # (a) a byte-identical run followed by a NEW sample record: no trailer
        a = _repeat_file(3, rec_s(999999, 1, f16(1.0)) + container("VEH", b"x\x00"))
        x = write(d, "a.xrk", a)
        _, _, _, w, ev = V.build(x)
        n = sum(len(l) for l in w.samples.values())
        dec = ev["accounting"]["repeatedRun"]["decision"]
        out["a"] = (dec, n)
        ok = dec.startswith("NOT excluded") and n == 1 + 5042 * 4 + 1
        # (b) a run of only one full copy, given to the decision directly
        b = _repeat_file(1, container("VEH", b"x\x00"))
        chans, groups, _ = V.definitions(b)
        start = len(b) - len(container("VEH", b"x\x00")) - 2 * P
        w = V.Walk(b, chans, groups, (start, start + 2 * P))
        w.run()
        okb, crit = V.repeat_decision(b, (start, start + 2 * P), chans, groups, w)
        out["b"] = (crit["decision"], crit.get("fullCopies"))
        ok = ok and not okb and crit["fullCopies"] == 1 and not crit["fullCopiesOk"]
        # (c) the same bytes with no detectable run: every record walked
        _, _, _, w, ev = V.build(write(d, "c.xrk", b))
        n = sum(len(l) for l in w.samples.values())
        out["c"] = (ev["accounting"].get("repeatedRun", {}).get("decision", "no run detected"), n)
        ok = ok and n == 1 + 5042 * 2
        report("A08", "F04 repeated records are preserved when any criterion fails",
               ok, out)
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------- F05

def t09_f05_numerical_not_bitwise_and_nonfinite_apart():
    nan, inf = float("nan"), float("inf")
    r = V._value_agreement([(1.0, 1.0), (0.0, -0.0), (nan, nan), (inf, inf), (2.0, nan)])
    ok = (r["compared"] == 2 and r["exact"] == 2 and r["bitIdentical"] == 1
          and r["equality"].startswith("numerical")
          and sum(r["nonFinitePairs"].values()) == 3
          and r["nonFinitePairs"].get("mismatch") == 1)
    report("A09", "F05 numerical equality, bit identity counted apart; non-finite "
                  "pairs never measurement agreement", ok, r)


# ---------------------------------------------------------------- F06

def t10_f06_recorded_representation_kept():
    d = tempfile.mkdtemp()
    try:
        state = struct.pack("<H", 0) + b"4\x00\x00\x00\x00\x00"
        body = (chs(1, "Gear", 15, 8) + chs(2, "Acc", 20, 2) + lap(1000, 2000)
                + rec_s(1100, 1, state) + rec_m(1100, 2, f16(1.0) + f16(2.0), 2))
        x = write(d, "a.xrk", body)
        dd = dump(pathlib.Path(d), [{"start": 0.0, "duration": 1.0}],
                  [("Gear", [0.1], [4.0]), ("Acc", [0.1, 0.11], [1.0, 2.0])])
        _, res = V.compare_dll(x, dd)
        _, _, _, w, _ = V.build(x)
        g = res["channels"][0]
        rec = w.samples[("ch", 1)][0]
        verdict = V.accuracy_verdict(1, g)
        ok = (rec == (1100, 0) and w.labels[1] == ["4"]
              and w.ordinals[2] == [0, 1] and len(set(w.recids[2])) == 1
              and g["values"]["exact"] == 0
              and g["vendorInterpretationLabelAsNumber"]["exact"] == 1
              and verdict.startswith("recorded values differ"))
        report("A10", "F06 recorded state, label, record identity and ordinal kept; "
                      "vendor label-as-number reported apart", ok,
               f"recorded={rec}, label={w.labels[1]}, ordinals={w.ordinals[2]}, verdict={verdict!r}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------- E3.4-C

def _state(code, label):
    return struct.pack("<H", code) + label.encode().ljust(6, bytes(1))


def t12_e34c_t02_lap_consensus_origin():
    """T-02: when the DLL's starts of laps 2..n all give one origin that
    differs from the lap-1 start, that origin is used and disclosed (V11);
    when laps 2..n disagree, the accepted lap-1 rule stands unchanged."""
    d = tempfile.mkdtemp()
    try:
        body = (chs(1, "Acc", 20, 2) + lap(1000, 2000, 1) + lap(1000, 3000, 2)
                + lap(1000, 4000, 3)
                + rec_s(1100, 1, f16(1.0)) + rec_s(1110, 1, f16(2.0)))
        x = write(d, "a.xrk", body)
        out = {}
        for label, starts, times in (
                ("consensus", [0.0, 1.999, 2.999], [1.099, 1.109]),
                ("noConsensus", [0.0, 1.999, 2.998], [0.100, 0.110])):
            dd = dump(pathlib.Path(d), [{"start": s_, "duration": 1.0} for s_ in starts],
                      [("Acc", times, [1.0, 2.0])])
            _, res = V.compare_dll(x, dd)
            r = res["channels"][0]
            out[label] = {"origin": res["laps"]["originMs"],
                          "lap1": res["laps"].get("lap1StartMs"),
                          "rule": res["laps"]["originRule"][:22],
                          "cmp": r["comparison"], "exact": r["values"].get("exact")}
            shutil.rmtree(dd)
        c, n = out["consensus"], out["noConsensus"]
        ok = (c["origin"] == 1 and c["lap1"] == 1000 and c["cmp"] == V.CLS_NATIVE
              and c["exact"] == 2
              and n["origin"] == 1000 and n["lap1"] is None
              and n["rule"].startswith("origin = raw lap-1") and n["cmp"] == V.CLS_NATIVE)
        report("A12", "E3.4-C T-02: a single lap 2..n origin differing from lap 1 is used and "
                      "disclosed; without consensus the lap-1 origin is kept", ok, out)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t13_e34c_t03_gear_label_view_is_disclosure_only():
    """T-03: a gear state the DLL shows as digit->number, R->-1, N->0, other
    labels -> stored u16 is reported under its own vendor key; when the
    label-as-number view is already exact, no gear-label view is produced."""
    d = tempfile.mkdtemp()
    try:
        body = (chs(1, "Gear", 15, 8) + lap(1000, 2000)
                + rec_s(1100, 1, _state(5, "3")) + rec_s(1110, 1, _state(1, "R"))
                + rec_s(1120, 1, _state(2, "N")) + rec_s(1130, 1, _state(80, "P")))
        x = write(d, "a.xrk", body)
        times = [0.100, 0.110, 0.120, 0.130]
        out = {}
        for label, vals in (("gearLabel", [3.0, -1.0, 0.0, 80.0]),
                            ("labelAsNumber", [3.0, 0.0, 0.0, 0.0])):
            dd = dump(pathlib.Path(d), [{"start": 0.0, "duration": 1.0}],
                      [("Gear", times, vals)])
            _, res = V.compare_dll(x, dd)
            r = res["channels"][0]
            out[label] = {"recorded": (r["values"].get("compared"), r["values"].get("exact")),
                          "labelAsNumber": (r.get("vendorInterpretationLabelAsNumber") or {}).get("exact"),
                          "gearLabel": (r.get("vendorInterpretationGearLabel") or {}).get("exact")}
            shutil.rmtree(dd)
        g, l = out["gearLabel"], out["labelAsNumber"]
        ok = (g["recorded"] == (4, 1) and g["labelAsNumber"] == 2 and g["gearLabel"] == 4
              and l["labelAsNumber"] == 4 and l["gearLabel"] is None
              and "vendorInterpretationGearLabel" in V.VENDOR_KEYS)
        report("A13", "E3.4-C T-03: the gear-label vendor view is reported separately, only "
                      "when label-as-number is not exact; recorded values are not replaced",
               ok, out)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _cmp_case(d, body, laps, channels):
    x = write(d, "a.xrk", body)
    dd = dump(pathlib.Path(d), laps, channels)
    try:
        _, res = V.compare_dll(x, dd)
    finally:
        shutil.rmtree(dd)
    return res


def t14_r2_f03_time_origin_negatives():
    """F03 negatives: an extra vendor final lap, a one-lap 'consensus', an
    incorrect lap correspondence, no lap information, a residual offset and
    duplicate timestamps never yield an exact native-timestamp verdict that
    the data do not support."""
    d = tempfile.mkdtemp()
    try:
        acc = chs(1, "Acc", 20, 2)
        recs = rec_s(2100, 1, f16(1.0)) + rec_s(2110, 1, f16(2.0)) + rec_s(2120, 1, f16(3.0))
        L3 = lap(1000, 2000, 1) + lap(1000, 3000, 2) + lap(1000, 4000, 3)
        L4 = L3 + lap(1000, 5000, 4)
        vals = [1.0, 2.0, 3.0]
        at = lambda origin: [(t - origin) / 1000.0 for t in (2100, 2110, 2120)]
        out = {}
        # (a) extra vendor final lap: ignored; laps 2..3 agree -> origin 1
        r = _cmp_case(d, acc + L3 + recs, [{"start": x, "duration": 1.0} for x in
                                           (0.0, 1.999, 2.999, 3.999)], [("Acc", at(1), vals)])
        ch = r["channels"][0]
        out["extraFinalLap"] = (r["laps"]["originMs"], ch["comparison"],
                                ch["vendorClockAlignment"], r["laps"]["rows"][3].get("raw"),
                                r["laps"].get("lapsInConsensus"))
        # (b) one lap 2..n only: not a consensus; the lap-1 rule stands
        r = _cmp_case(d, acc + lap(1000, 2000, 1) + lap(1000, 3000, 2) + recs,
                      [{"start": x, "duration": 1.0} for x in (0.0, 1.999)],
                      [("Acc", at(1), vals)])
        out["singleLap"] = (r["laps"]["originMs"], r["channels"][0]["comparison"],
                            "not adopted" in r["laps"].get("vendorClockAlignment", ""))
        # (c) incorrect correspondence: the vendor dropped lap 2, so its laps
        #     pair with the wrong LAP blocks; the consistent but wrong origin
        #     is refuted by the channel timestamps
        r = _cmp_case(d, acc + L4 + recs, [{"start": x, "duration": 1.0} for x in
                                           (0.0, 2.999, 3.999)], [("Acc", at(1), vals)])
        out["wrongPairing"] = (r["laps"]["originMs"], r["channels"][0]["comparison"],
                               r["channels"][0].get("values", {}).get("exact"))
        # (d) no usable lap information
        r = _cmp_case(d, acc + recs, [], [("Acc", at(1000), vals)])
        ch = r["channels"][0]
        out["noLaps"] = (r["laps"]["originMs"], ch["comparison"], ch["vendorClockAlignment"],
                         ch["dllTimesOnNativeTimestamps"])
        # (e) residual offset of 0.4 ms on every vendor time
        r = _cmp_case(d, acc + L3 + recs, [{"start": 0.0, "duration": 1.0}],
                      [("Acc", [t + 0.0004 for t in at(1000)], vals)])
        out["residualOffset"] = (r["channels"][0]["comparison"],
                                 r["channels"][0]["dllTimesNotIntegerMs"])
        # (f) duplicate recorded timestamps: the vendor keeps one -> partial
        r = _cmp_case(d, acc + L3 + rec_s(2100, 1, f16(1.0)) + rec_s(2100, 1, f16(2.0))
                      + rec_s(2110, 1, f16(3.0)), [{"start": 0.0, "duration": 1.0}],
                      [("Acc", [1.1, 1.11], [1.0, 3.0])])
        ch = r["channels"][0]
        out["duplicateTs"] = (ch["comparison"], ch.get("rawUnmatched"))
        ok = (out["extraFinalLap"] == (1, V.CLS_NATIVE, "lap 2..n consensus (T-02)",
                                       "no <hLAP block", 2)
              and out["singleLap"][0] == 1000 and out["singleLap"][1] != V.CLS_NATIVE
              and out["singleLap"][2]
              and out["wrongPairing"][1] != V.CLS_NATIVE and not out["wrongPairing"][2]
              and out["noLaps"][0] is None and out["noLaps"][1] != V.CLS_NATIVE
              and out["noLaps"][2].startswith("none") and out["noLaps"][3] == 0
              and out["residualOffset"][0] != V.CLS_NATIVE and out["residualOffset"][1] == 3
              and out["duplicateTs"] == (V.CLS_NATIVE_PARTIAL, 1))
        report("A14", "E3.4-C r2 F03: extra vendor lap ignored; one-lap consensus, wrong lap "
                      "pairing, no laps, residual offsets and duplicate timestamps never give "
                      "an exact native-timestamp verdict; the alignment basis is stated",
               ok, out)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t15_r2_f01_evidence_classes_and_vacuous_comparisons():
    """F01: varying, constant-zero, constant-nonzero, all-non-finite and empty
    comparisons are told apart; only varying values discriminate a scale."""
    d = tempfile.mkdtemp()
    try:
        names = ("Var", "Zero", "Const", "NonFin", "Empty")
        body = b"".join(chs(i + 1, n, 20, 2) for i, n in enumerate(names)) + lap(1000, 2000)
        stored = {1: (1.0, 2.0, 3.0), 2: (0.0, 0.0, 0.0), 3: (5.0, 5.0, 5.0),
                  4: (float("-inf"),) * 3, 5: (7.0, 8.0, 9.0)}
        for cid, vs in stored.items():
            for k, v in enumerate(vs):
                body += rec_s(1100 + 10 * k, cid, f16(v))
        times = [0.100, 0.110, 0.120]
        dllv = {"Var": [1.0, 2.0, 3.0], "Zero": [0.0] * 3, "Const": [5.0] * 3,
                "NonFin": [0.0] * 3}
        res = _cmp_case(d, body, [{"start": 0.0, "duration": 1.0}],
                        [(n, times, dllv[n]) for n in names[:4]] + [("Empty", [], [])])
        by = {r["dllName"]: r for r in res["channels"]}
        ev = {n: (by[n].get("values") or {}).get("valueEvidence") for n in names}
        disc = {n: (by[n].get("values") or {}).get("discriminatesConversion") for n in names}
        scales = {n: (by[n].get("values") or {}).get("scalesAlsoExact") for n in names}
        ok = (ev == {"Var": "varying finite", "Zero": "constant zero",
                     "Const": "constant nonzero", "NonFin": "all non-finite", "Empty": None}
              and disc["Var"] is True and disc["Zero"] is False and disc["Const"] is False
              and not disc["NonFin"] and len(scales["Zero"]) > 1 and scales["Var"] == [1.0]
              and by["Empty"]["comparison"].startswith("not comparable")
              and (by["NonFin"]["values"]["compared"], by["NonFin"]["values"]["exact"]) == (0, 0))
        report("A15", "E3.4-C r2 F01: comparisons are classed varying / constant zero / constant "
                      "nonzero / all non-finite / empty; constant and vacuous agreement never "
                      "discriminates a scale", ok,
               {"evidence": ev, "discriminates": disc, "scales": scales})
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    tests = [t01_f01_equal_counts_incompatible_timing_unresolved,
             t02_f02_overlapping_sets_one_to_one,
             t03_f02_duplicate_dll_timestamps_kept_apart,
             t04_f03_conflicting_definitions_not_decoded,
             t05_f03_invalid_container_is_not_a_definition,
             t06_f03_unsupported_combination_stays_undecoded,
             t07_f04_tail_excluded_only_when_criteria_hold,
             t07b_approved_source_with_unreproduced_boundaries_is_preserved,
             t08_f04_legitimate_repeated_records_preserved,
             t09_f05_numerical_not_bitwise_and_nonfinite_apart,
             t10_f06_recorded_representation_kept,
             t11_unapproved_qualifying_run_is_preserved,
             t12_e34c_t02_lap_consensus_origin,
             t13_e34c_t03_gear_label_view_is_disclosure_only,
             t14_r2_f03_time_origin_negatives,
             t15_r2_f01_evidence_classes_and_vacuous_comparisons]
    for t in tests:
        try:
            t()
        except Exception as e:  # a crash is a FAIL, never a silent pass
            report(t.__name__.split("_")[0].upper(), t.__name__, False,
                   f"raised {type(e).__name__}: {e}")
    passed = sum(1 for r in RESULTS if r[2] == "PASS")
    failed = [r[0] for r in RESULTS if r[2] != "PASS"]
    print(f"\n{passed}/{len(RESULTS)} tests passed. Failed: {failed or 'none'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
