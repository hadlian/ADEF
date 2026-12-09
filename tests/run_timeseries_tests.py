#!/usr/bin/env python3
"""E3.2 - generic, manufacturer-blind time-series primitives
(adef/core/timeseries.py). Synthetic only: no AiM/MaxxECU adapter exists
yet and none is authorized; nothing here reads a real log or claims
real-format validation. A wholly separate file and suite from
tests/run_tests.py - imports nothing from it, and does not modify it.

Documented regression procedure (E3.2-F10): a complete regression run
for this module is BOTH of the following, in either order -

    python tests/run_timeseries_tests.py
    python tests/run_tests.py

- this file alone never certifies the existing ADEF suite, and
tests/run_tests.py alone never exercises this module.

Several tests below (marked "before-fix / after-fix") were written to
fail against the implementation as it stood at the start of the
E3.2 independent implementation review (E3.2-F01 through F10), and were
confirmed to fail against that prior implementation before the
corresponding fix was made - see the E3.2-F0x disposition this suite's
own checkpoint report sent alongside it. They assert the CORRECTED
behaviour unconditionally, since the prior, defective implementation no
longer exists in this file to compare against.
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

from adef.core import timeseries as ts  # noqa: E402
from adef.core.envelope import (  # noqa: E402
    CanonicalItem, build_envelope, compute_coverage, sha256_hex,
    canonical_bytes,
)

RESULTS = []


def report(test_id, label, passed, measured, status=None):
    if status is None:
        status = "PASS" if passed else "FAIL"
    RESULTS.append((test_id, label, status, measured))
    print(f"[{status}] {test_id}  {label}")
    print(f"       {measured}")


def _tmp():
    return pathlib.Path(tempfile.mkdtemp(prefix="adef-ts-test-"))


def _raises(exc_type, fn, *a, **kw):
    try:
        fn(*a, **kw)
        return False
    except exc_type:
        return True
    except Exception:
        return False


def _write_ch(d, name, samples, value_type="int", timestamp_type="float"):
    meta = ts.write_channel_samples(d / name, samples, value_type, timestamp_type)
    return {"id": name.rsplit(".", 1)[0], "file": name, "valueType": value_type,
            "timestampType": timestamp_type, **meta}


# --------------------------------------------------------------- coverage

def t01_exact_match_is_coverage_complete():
    channels = [{"declared": 10, "read": 10}, {"declared": 5, "read": 5}]
    c = ts.channel_sample_coverage(channels)
    ok = c == {"expected": 15, "extracted": 15, "unknown": 0, "discovered": 15}
    report("T01", "channel_sample_coverage: every channel exactly matching "
                  "its own declared count reports expected==extracted, "
                  "unknown 0", ok, c)


def t02_equal_and_opposite_channel_discrepancy_stays_unknown():
    channels = [{"declared": 10, "read": 12}, {"declared": 10, "read": 8}]
    c = ts.channel_sample_coverage(channels)
    ok = (c["expected"] == 20 and c["extracted"] == 20 and c["unknown"] == 2)
    report("T02", "channel_sample_coverage: equal-and-opposite per-channel "
                  "discrepancy (one +2 over, one -2 under) reports unknown "
                  "!= 0 even though aggregate extracted == aggregate "
                  "expected", ok, c)


def t03_f08_unknown_denominator_never_counted_as_not_extracted():
    """E3.2-F08, before-fix / after-fix: the reviewer's own evidence was
    that the FIRST implementation folded an unknown-denominator
    channel's full read count into `unknown`, which
    envelope.py's own _default_limitations() then rendered as "N
    item(s) not extracted (unknown)" - describing successfully
    extracted samples as not extracted. channel_sample_coverage() no
    longer does this: such a channel contributes 0 to `unknown`
    (its samples ARE extracted), while `expected` still becomes None
    for the whole level (the uncertainty is real and still signalled,
    just never through the misleading word)."""
    channels = [{"declared": 10, "read": 10}, {"declared": None, "read": 7}]
    c = ts.channel_sample_coverage(channels)
    ok = (c["expected"] is None and c["extracted"] == 17 and c["unknown"] == 0)
    report("T03", "channel_sample_coverage: a channel with no independent "
                  "declared count contributes NOTHING to unknown (its "
                  "samples were successfully read) while still forcing "
                  "the level's expected to None - before this fix, "
                  "unknown was 7 for this exact input; it is now 0",
           ok, c)


def t04_invalid_coverage_inputs_rejected():
    neg_read = _raises(ValueError, ts.channel_sample_coverage,
                        [{"declared": 1, "read": -1}])
    neg_declared = _raises(ValueError, ts.channel_sample_coverage,
                            [{"declared": -1, "read": 0}])
    bool_read = _raises(ValueError, ts.channel_sample_coverage,
                         [{"declared": 1, "read": True}])
    empty_ok = ts.channel_sample_coverage([]) == \
        {"expected": 0, "extracted": 0, "unknown": 0, "discovered": 0}
    ok = neg_read and neg_declared and bool_read and empty_ok
    report("T04", "channel_sample_coverage: a negative read count, a "
                  "negative declared count, and a bool masquerading as a "
                  "count are all rejected; an empty channel list reports "
                  "a confirmed, not uncertain, zero",
           ok, f"neg_read rejected={neg_read} neg_declared rejected="
               f"{neg_declared} bool rejected={bool_read} empty={empty_ok}")


def t05_f08_integration_partial_status_and_matching_warning():
    """E3.2-F08's "reconcile with existing ... semantics" half: the
    level still reads PARTIAL end to end through the real, unmodified
    core (because expected is None - the core's own pre-existing
    signal), with no misleading "not extracted" sentence now that
    unknown is 0 for this channel; coverage_warnings() supplies the
    disclosure that used to ride on the (now removed) misleading
    wording, via build_envelope()'s own, pre-existing `warnings`
    extension point - not a new mechanism, not a core change."""
    from adef.core.envelope import _extraction_status, _default_limitations
    channels = [{"declared": 10, "read": 10}, {"declared": None, "read": 7}]
    level_counts = {"samples": ts.channel_sample_coverage(channels)}
    coverage = compute_coverage(level_counts)
    status = _extraction_status(coverage)
    default_lims = _default_limitations(coverage)
    warnings = ts.coverage_warnings(channels)
    item = CanonicalItem(id="channel/synthetic/a", level="channels",
                          kind="channel-meta", provenance="named", value=1)
    envelope = build_envelope("synthetic-ts-adapter", "0.0.0-test",
                               "0" * 64, [item], level_counts, warnings=warnings)
    no_misleading_wording = not any("not extracted" in lim for lim in default_lims)
    warning_present = any("no independently declared" in w
                           for w in envelope["content"]["limitations"])
    ok = (status == "partial" and no_misleading_wording and warning_present)
    report("T05", "integration: the equal-and-opposite / unknown-"
                  "denominator level still reads PARTIAL end to end via "
                  "the real, unmodified core (expected is None); "
                  "_default_limitations() no longer renders any 'not "
                  "extracted' sentence for the successfully-read samples; "
                  "coverage_warnings() supplies the matching disclosure "
                  "via build_envelope()'s own existing `warnings` "
                  "parameter", ok,
           f"status={status!r} default_lims={default_lims} "
           f"final_limitations={envelope['content']['limitations']}")


# ------------------------------------------------------------ serialization

def t06_type_preserving_serialization():
    int_ok = ts.serialize_value(1, "int") == "1"
    float_ok = ts.serialize_value(1, "float") == "1.0"
    string_ok = ts.serialize_value("hello", "string") == "s:hello"
    int_rejects_float = _raises(ValueError, ts.serialize_value, 1.5, "int")
    float_rejects_bool = _raises(ValueError, ts.serialize_value, True, "float")
    string_rejects_tab = _raises(ValueError, ts.serialize_value, "a\tb", "string")
    roundtrip = (ts.parse_value(ts.serialize_value(42, "int"), "int") == 42
                 and isinstance(ts.parse_value(ts.serialize_value(42, "int"),
                                                "int"), int))
    ok = (int_ok and float_ok and string_ok and int_rejects_float
          and float_rejects_bool and string_rejects_tab and roundtrip)
    report("T06", "serialize_value: an int-typed value serializes as a "
                  "plain integer, never reformatted as a float; a string "
                  "is prefixed 's:'; round-trip keeps the int type",
           ok, f"int={int_ok} float={float_ok} string={string_ok} "
               f"int_rejects_float={int_rejects_float} "
               f"float_rejects_bool={float_rejects_bool} "
               f"string_rejects_tab={string_rejects_tab} "
               f"roundtrip_keeps_int_type={roundtrip}")


def t07_non_finite_values_independently():
    import math
    nan_s = ts.serialize_value(float("nan"), "float")
    inf_s = ts.serialize_value(float("inf"), "float")
    ninf_s = ts.serialize_value(float("-inf"), "float")
    nan_rt = ts.parse_value(nan_s, "float")
    inf_rt = ts.parse_value(inf_s, "float")
    ninf_rt = ts.parse_value(ninf_s, "float")
    ok = (nan_s == "nan" and inf_s == "inf" and ninf_s == "-inf"
          and math.isnan(nan_rt) and inf_rt == float("inf")
          and ninf_rt == float("-inf"))
    report("T07", "serialize_value/parse_value: NaN, +Inf and -Inf each "
                  "round-trip through their own literal token, tested on "
                  "their own, not folded into the missing-value test", ok,
           f"nan->{nan_s!r} inf->{inf_s!r} -inf->{ninf_s!r} roundtrip "
           f"nan={math.isnan(nan_rt)} inf={inf_rt} -inf={ninf_rt}")


def t08_f03_missing_invalid_and_null_are_three_distinct_tokens():
    """E3.2-F03: MISSING (structural absence) and INVALID (decode
    failure) are now distinct from each other and from the generic
    None/"null" (distinction not available). All three round-trip
    through their own literal token and are never conflated."""
    cases = [(None, "null"), (ts.MISSING, "missing"), (ts.INVALID, "invalid")]
    all_ok = True
    detail = []
    for value_type in ts.VALUE_TYPES:
        for value, token in cases:
            s = ts.serialize_value(value, value_type)
            rt = ts.parse_value(s, value_type)
            match = (s == token and rt is value)
            all_ok = all_ok and match
            detail.append(f"{value_type}/{value!r}->{s!r}->{rt!r}")
    distinct = len({ts.serialize_value(v, "int") for v, _ in cases}) == 3
    ok = all_ok and distinct
    report("T08", "serialize_value/parse_value: MISSING, INVALID and None "
                  "are three distinct, independently round-tripping "
                  "tokens ('missing'/'invalid'/'null') across every "
                  "value_type, never conflated with each other", ok,
           "; ".join(detail))


def t09_f04_string_serialization_reversible_including_reserved_lookalikes():
    """E3.2-F04, before-fix / after-fix: the reviewer's own evidence was
    that the literal string value "null" round-tripped to None (the
    sentinel), not back to the string "null" - a real content value was
    silently swallowed by the reserved-token scheme. Every string is
    now unconditionally "s:"-prefixed before storage, so it can never
    be mistaken for a sentinel, which never carries that prefix."""
    cases = ["", "null", "missing", "invalid", "nan", "inf", "-inf",
             "s:already-prefixed-looking", "ordinary content",
             "s:", "123", "True"]
    results = {}
    for s in cases:
        token = ts.serialize_value(s, "string")
        rt = ts.parse_value(token, "string")
        results[s] = (token, rt)
    all_reversible = all(rt == s for s, (_token, rt) in results.items())
    all_prefixed = all(token.startswith("s:") for _s, (token, _rt) in results.items())
    never_becomes_sentinel = all(rt is not None and rt is not ts.MISSING
                                  and rt is not ts.INVALID
                                  for _s, (_t, rt) in results.items())
    ok = all_reversible and all_prefixed and never_becomes_sentinel
    report("T09", "serialize_value/parse_value: every string tried - "
                  "including literal content equal to 'null', 'missing', "
                  "'invalid', the non-finite float tokens, an empty "
                  "string, and content that already looks prefixed - "
                  "round-trips to EXACTLY itself, not to a sentinel; "
                  "before this fix, the literal string 'null' round-"
                  "tripped to None instead of the string 'null'", ok,
           results)


# --------------------------------------------------------------- timestamps

def t10_f02_adjacent_integer_timestamps_above_2pow53_stay_distinct():
    """E3.2-F02, before-fix / after-fix: the reviewer's own evidence was
    that write_channel_samples() unconditionally passed every timestamp
    through float(), and float(2**53) == float(2**53 + 1) - two
    genuinely distinct integer timestamps collapsed to the same stored
    value. timestamp_type="int" now stores the exact integer text, never
    converting through float at all."""
    d = _tmp()
    try:
        a, b = 2 ** 53, 2 ** 53 + 1
        collapse_under_float = float(a) == float(b)
        ts.write_channel_samples(d / "ch.tsv", [(a, 1), (b, 2)], "int", "int")
        back = ts.read_channel_samples(d / "ch.tsv", "int", "int")
        distinct = back[0][0] != back[1][0] and back[0][0] == a and back[1][0] == b
        ok = collapse_under_float and distinct
        report("T10", "write_channel_samples/read_channel_samples with "
                      "timestamp_type='int': 2**53 and 2**53+1 - which "
                      "float() itself collapses to the same double - "
                      "round-trip as the two DISTINCT integers they are; "
                      "before this fix, write_channel_samples had no "
                      "timestamp_type at all and always called float()",
               ok, f"float() collapses them={collapse_under_float} "
                   f"round_tripped={[t for t, v in back]} distinct={distinct}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t11_f02_float_timestamps_and_type_validation():
    d = _tmp()
    try:
        samples = [(0.0, 1), (1234.5678, 2), (-1.5, 3)]
        ts.write_channel_samples(d / "ch.tsv", samples, "int", "float")
        back = ts.read_channel_samples(d / "ch.tsv", "int", "float")
        fractional_ok = back == samples
        rejects_bad_type = _raises(ValueError, ts.write_channel_samples,
                                    d / "bad.tsv", [(0.0, 1)], "int", "string")
        rejects_none_timestamp = _raises(ValueError, ts.write_channel_samples,
                                          d / "bad2.tsv", [(None, 1)], "int", "float")
        ok = fractional_ok and rejects_bad_type and rejects_none_timestamp
        report("T11", "fractional float timestamps still round-trip "
                      "exactly via repr(); timestamp_type is validated "
                      "against {'int','float'} only ('string' rejected); "
                      "a None timestamp is rejected outright - every "
                      "sample has exactly one position in time", ok,
               f"fractional_ok={fractional_ok} "
               f"rejects_bad_type={rejects_bad_type} "
               f"rejects_none_timestamp={rejects_none_timestamp}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


# --------------------------------------------------------------- the writer

def t12_write_preserves_order_duplicates_and_async_vs_sync_timing():
    d = _tmp()
    try:
        sync_samples = [(i * 10.0, i) for i in range(5)]
        async_samples = [(0.0, 1), (3.3, 2), (3.3, 3), (1.0, 4), (9.9, 5)]
        meta_sync = ts.write_channel_samples(d / "sync.tsv", sync_samples, "int", "float")
        meta_async = ts.write_channel_samples(d / "async.tsv", async_samples, "int", "float")
        back_sync = ts.read_channel_samples(d / "sync.tsv", "int", "float")
        back_async = ts.read_channel_samples(d / "async.tsv", "int", "float")
        sync_ok = back_sync == sync_samples
        async_ok = back_async == async_samples
        ok = (sync_ok and async_ok and meta_sync["lines"] == 5
              and meta_async["lines"] == 5)
        report("T12", "an evenly-spaced (synchronous) series and an "
                      "irregular (asynchronous) series - including a "
                      "duplicate timestamp and an out-of-order step - "
                      "both round-trip in EXACT original order, never "
                      "sorted or deduplicated", ok,
               f"sync_ok={sync_ok} async_ok={async_ok} "
               f"async_read_back={back_async}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t13_deterministic_serialization_and_hash():
    d = _tmp()
    try:
        samples = [(0.0, 1), (1.0, 2), (2.0, None), (3.0, 3)]
        m1 = ts.write_channel_samples(d / "a.tsv", samples, "int", "float")
        m2 = ts.write_channel_samples(d / "b.tsv", samples, "int", "float")
        same_bytes = (d / "a.tsv").read_bytes() == (d / "b.tsv").read_bytes()
        same_hash = m1["sha256"] == m2["sha256"]
        lf_only = b"\r\n" not in (d / "a.tsv").read_bytes()
        chans_order_1 = [{"id": "b", "file": "b.tsv", "valueType": "int",
                          "timestampType": "float", **{k: m2[k] for k in ("sha256", "lines", "bytes")}},
                         {"id": "a", "file": "a.tsv", "valueType": "int",
                          "timestampType": "float", **{k: m1[k] for k in ("sha256", "lines", "bytes")}}]
        chans_order_2 = list(reversed(chans_order_1))
        gen1, gen2 = d / "gen1", d / "gen2"
        gen1.mkdir()
        gen2.mkdir()
        ts.write_manifest(gen1, chans_order_1)
        ts.write_manifest(gen2, chans_order_2)
        manifest_order_independent = (
            (gen1 / "manifest.json").read_bytes()
            == (gen2 / "manifest.json").read_bytes())
        ok = same_bytes and same_hash and lf_only and manifest_order_independent
        report("T13", "deterministic serialization: identical samples "
                      "written twice produce byte-identical files and "
                      "hashes; LF-only even on Windows; a manifest's "
                      "bytes do not depend on the order its channel list "
                      "was given in", ok,
               f"same_bytes={same_bytes} same_hash={same_hash} "
               f"lf_only={lf_only} "
               f"manifest_order_independent={manifest_order_independent}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


# -------------------------------------------------------------- manifest

def t14_manifest_rejects_duplicate_id_at_write_time():
    d = _tmp()
    try:
        chans = [{"id": "x", "file": "x.tsv", "sha256": "0" * 64, "lines": 0,
                  "bytes": 0, "valueType": "int", "timestampType": "float"},
                 {"id": "x", "file": "y.tsv", "sha256": "1" * 64, "lines": 0,
                  "bytes": 0, "valueType": "int", "timestampType": "float"}]
        rejected = _raises(ValueError, ts.write_manifest, d, chans)
        report("T14", "write_manifest: a duplicate channel id is refused "
                      "at write time", rejected, f"rejected={rejected}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t15_manifest_rejects_unsafe_relative_path():
    d = _tmp()
    try:
        cases = ["../outside.tsv", "/abs.tsv", "a\\b.tsv", "C:/x.tsv", "", None]
        rejected = all(
            _raises(ValueError, ts.write_manifest, d,
                    [{"id": "x", "file": bad, "sha256": "0" * 64,
                      "lines": 0, "bytes": 0, "valueType": "int",
                      "timestampType": "float"}])
            for bad in cases)
        report("T15", "write_manifest: an unsafe relative path (parent "
                      "escape, absolute, backslash, drive letter, empty, "
                      "or missing entirely) is refused at write time for "
                      "every case tried", rejected,
               f"all rejected={rejected} cases={cases}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t16_f06_manifest_rejects_ambiguous_file_reference():
    d = _tmp()
    try:
        meta = ts.write_channel_samples(d / "shared.tsv", [(0.0, 1)], "int", "float")
        chans = [{"id": "a", "file": "shared.tsv", "valueType": "int",
                  "timestampType": "float", **meta},
                 {"id": "b", "file": "shared.tsv", "valueType": "int",
                  "timestampType": "float", **meta}]
        rejected = _raises(ValueError, ts.write_manifest, d, chans)
        report("T16", "write_manifest: two different channel ids both "
                      "claiming the exact same file is refused at write "
                      "time as an ambiguous file reference (E3.2-F06)",
               rejected, f"rejected={rejected}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t17_f06_manifest_rejects_unrecognised_types():
    d = _tmp()
    try:
        meta = ts.write_channel_samples(d / "a.tsv", [(0.0, 1)], "int", "float")
        bad_value_type = _raises(ValueError, ts.write_manifest, d,
                                  [{"id": "a", "file": "a.tsv", "valueType":
                                    "double", "timestampType": "float", **meta}])
        bad_ts_type = _raises(ValueError, ts.write_manifest, d,
                               [{"id": "a", "file": "a.tsv", "valueType":
                                 "int", "timestampType": "string", **meta}])
        ok = bad_value_type and bad_ts_type
        report("T17", "write_manifest: an unrecognised valueType or "
                      "timestampType is refused at write time (E3.2-F06)",
               ok, f"bad_value_type_rejected={bad_value_type} "
                   f"bad_timestamp_type_rejected={bad_ts_type}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ----------------------------------------------------------- the verifier

def t18_verifier_catches_missing_hash_byte_and_sample_count_mismatches():
    d = _tmp()
    try:
        samples = [(0.0, 1), (1.0, 2), (2.0, 3)]
        meta = ts.write_channel_samples(d / "ch.tsv", samples, "int", "float")
        ts.write_manifest(d, [{"id": "ch", "file": "ch.tsv", "valueType": "int",
                               "timestampType": "float", **meta}])
        clean = ts.verify_dataset(d)

        (d / "ch.tsv").unlink()
        missing = ts.verify_dataset(d)

        ts.write_channel_samples(d / "ch.tsv", [(0.0, 999)], "int", "float")
        corrupted = ts.verify_dataset(d)

        ok = (clean["allOk"] is True
              and missing["allOk"] is False
              and "missingFile" in missing["channels"]["ch"]["issues"]
              and corrupted["allOk"] is False
              and "hashMismatch" in corrupted["channels"]["ch"]["issues"]
              and "byteCountMismatch" in corrupted["channels"]["ch"]["issues"]
              and "sampleCountMismatch" in corrupted["channels"]["ch"]["issues"])
        report("T18", "verify_dataset: a clean dataset verifies allOk; "
                      "deleting the channel file is reported as "
                      "missingFile; substituting a shorter, different "
                      "file is reported as hashMismatch, "
                      "byteCountMismatch AND sampleCountMismatch together",
               ok, f"clean={clean['allOk']} missing_issues="
                   f"{missing['channels']['ch']['issues']} "
                   f"corrupted_issues={corrupted['channels']['ch']['issues']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t19_f06_verifier_catches_malformed_record_structure():
    """E3.2-F06: structural validation is INDEPENDENT of the hash/byte/
    line-count checks - a file can match its own recorded hash exactly
    (because the hash was computed over this very content) and still be
    structurally invalid (a record with no tab, two tabs, or an
    unparsable field for its declared type)."""
    d = _tmp()
    try:
        raw = b"0.0\tnot-a-prefixed-string\n1.0\t1\textra\n2.0\n"
        (d / "ch.tsv").write_bytes(raw)
        meta = {"sha256": sha256_hex(raw), "lines": raw.count(b"\n"),
                "bytes": len(raw)}
        ts.write_manifest(d, [{"id": "ch", "file": "ch.tsv", "valueType": "string",
                               "timestampType": "float", **meta}])
        result = ts.verify_dataset(d)
        ok = (result["allOk"] is False
              and "malformedRecord" in result["channels"]["ch"]["issues"]
              and "hashMismatch" not in result["channels"]["ch"]["issues"])
        report("T19", "verify_dataset: a channel file that matches its "
                      "own recorded hash/byte/line counts exactly (so "
                      "none of those three checks fire) is still caught "
                      "as malformedRecord once its actual records are "
                      "parsed against their declared type (E3.2-F06)",
               ok, result["channels"]["ch"])
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t20_verifier_rejects_unsupported_format_version():
    d = _tmp()
    try:
        (d / "manifest.json").write_text(
            json.dumps({"format": ts.SAMPLES_FORMAT, "formatVersion": 999,
                        "channels": []}), encoding="utf-8")
        r = ts.verify_dataset(d)
        ok = (r["versionSupported"] is False and r["allOk"] is False
              and r["datasetIssues"] == ["unsupportedVersion"])
        report("T20", "verify_dataset: a manifest claiming a format "
                      "version this code does not recognise is rejected "
                      "outright", ok, r)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t21_f06_verifier_rejects_wrong_format_identifier():
    d = _tmp()
    try:
        (d / "manifest.json").write_text(
            json.dumps({"format": "some_other_format",
                        "formatVersion": ts.SAMPLES_FORMAT_VERSION,
                        "channels": []}), encoding="utf-8")
        r = ts.verify_dataset(d)
        (d / "manifest.json").write_text("{not valid json", encoding="utf-8")
        malformed_json = ts.verify_dataset(d)
        ok = (r["allOk"] is False and r["datasetIssues"] == ["unsupportedFormat"]
              and malformed_json["allOk"] is False
              and malformed_json["datasetIssues"] == ["malformedJson"])
        report("T21", "verify_dataset: a manifest with the right version "
                      "number but a wrong/unrecognised format identifier "
                      "string is rejected as unsupportedFormat, distinct "
                      "from a version mismatch (E3.2-F06); malformed JSON "
                      "in manifest.json produces a structured "
                      "'malformedJson' result, never an uncaught "
                      "exception", ok,
               f"wrong_format={r['datasetIssues']} "
               f"malformed_json={malformed_json['datasetIssues']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t22_verifier_catches_hand_crafted_duplicate_and_unsafe_entries():
    d = _tmp()
    try:
        (d / "x.tsv").write_bytes(b"0.0\t1\n")
        bad_manifest = {
            "format": ts.SAMPLES_FORMAT, "formatVersion": 1,
            "channels": [
                {"id": "x", "file": "x.tsv", "sha256": sha256_hex(b"0.0\t1\n"),
                 "lines": 1, "bytes": 6, "valueType": "int", "timestampType": "float"},
                {"id": "x", "file": "x.tsv", "sha256": sha256_hex(b"0.0\t1\n"),
                 "lines": 1, "bytes": 6, "valueType": "int", "timestampType": "float"},
                {"id": "y", "file": "../outside.tsv", "sha256": "0" * 64,
                 "lines": 0, "bytes": 0, "valueType": "int", "timestampType": "float"},
            ],
        }
        (d / "manifest.json").write_text(json.dumps(bad_manifest), encoding="utf-8")
        r = ts.verify_dataset(d)
        ok = (r["allOk"] is False
              and "duplicateIdentifier" in r["channels"]["x"]["issues"]
              and "unsafeRelativePath" in r["channels"]["y"]["issues"])
        report("T22", "verify_dataset: a hand-crafted manifest (simulating "
                      "tampering or corruption, not produced by "
                      "write_manifest) with a duplicate id and an unsafe "
                      "relative path is still caught", ok, r["channels"])
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t23_f06_verifier_catches_duplicate_identifier_in_envelope():
    d = _tmp()
    try:
        meta = ts.write_channel_samples(d / "a.tsv", [(0.0, 1)], "int", "float")
        ts.write_manifest(d, [{"id": "a", "file": "a.tsv", "valueType": "int",
                               "timestampType": "float", **meta}])
        duplicated_items = {"items": [
            {"id": "a", "level": "channels", "meta": {"samplesFile": "a.tsv",
             "samplesSha256": meta["sha256"]}},
            {"id": "a", "level": "channels", "meta": {"samplesFile": "a.tsv",
             "samplesSha256": meta["sha256"]}},
        ]}
        envelope = {"content": duplicated_items,
                    "runMetadata": {"contentHash": sha256_hex(canonical_bytes(duplicated_items))}}
        (d / "envelope.json").write_text(json.dumps(envelope), encoding="utf-8")
        r = ts.verify_dataset(d)
        ok = (r["allOk"] is False
              and any(i.startswith("duplicateIdentifierInEnvelope:")
                      for i in r["datasetIssues"]))
        report("T23", "verify_dataset: duplicate identifiers are detected "
                      "in the ENVELOPE's own items list too, not only in "
                      "the manifest (E3.2-F06)", ok, r["datasetIssues"])
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t24_f06_verifier_catches_ambiguous_file_reference_hand_crafted():
    d = _tmp()
    try:
        (d / "shared.tsv").write_bytes(b"0.0\t1\n")
        manifest = {
            "format": ts.SAMPLES_FORMAT, "formatVersion": 1,
            "channels": [
                {"id": "a", "file": "shared.tsv", "sha256": sha256_hex(b"0.0\t1\n"),
                 "lines": 1, "bytes": 6, "valueType": "int", "timestampType": "float"},
                {"id": "b", "file": "shared.tsv", "sha256": sha256_hex(b"0.0\t1\n"),
                 "lines": 1, "bytes": 6, "valueType": "int", "timestampType": "float"},
            ],
        }
        (d / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        r = ts.verify_dataset(d)
        issues_b = r["channels"]["b"]["issues"]
        ok = r["allOk"] is False and "ambiguousFileReference" in issues_b
        report("T24", "verify_dataset: two different channel ids in a "
                      "hand-crafted manifest both referencing the same "
                      "file is caught as ambiguousFileReference even when "
                      "write_manifest() did not produce the manifest "
                      "(E3.2-F06)", ok, r["channels"])
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t25_f07_path_containment_resolved_against_junction_escape():
    """E3.2-F07: demonstrates a dataset cannot reference an artifact
    outside its own generation boundary even via a filesystem-level
    escape (a Windows directory junction), not just a string-level
    "..". Falls back to a direct unit test of the containment helper if
    this environment refuses to create a junction (reported as
    PASS-FALLBACK, not silently passed as an ordinary PASS)."""
    d = _tmp()
    try:
        outside = d / "outside"
        outside.mkdir()
        (outside / "secret.tsv").write_bytes(b"0.0\t1\n")
        gen_dir = d / "gen"
        gen_dir.mkdir()
        junction = gen_dir / "escape"
        made_junction = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(junction), str(outside)],
            capture_output=True, text=True).returncode == 0

        if made_junction:
            rel = "escape/secret.tsv"
            string_level_safe = ts._is_safe_relative_path(rel)
            resolved_contained = ts._resolves_within_generation(gen_dir, rel)
            ok = string_level_safe and not resolved_contained
            report("T25", "path containment: a syntactically safe relative "
                          "path that resolves, via a real Windows "
                          "directory junction planted inside the "
                          "generation directory, to a file OUTSIDE it, is "
                          "accepted by the string-level check alone but "
                          "REJECTED by the filesystem-level resolved-"
                          "containment check - demonstrating a dataset "
                          "cannot reference an artifact outside its own "
                          "generation boundary (E3.2-F07)", ok,
                   f"string_level_safe={string_level_safe} "
                   f"resolved_contained={resolved_contained} (must be "
                   f"False)")
        else:
            unsafe_but_would_resolve_outside = "../outside/secret.tsv"
            resolved_contained = ts._resolves_within_generation(
                gen_dir, unsafe_but_would_resolve_outside)
            ok = not resolved_contained
            report("T25", "path containment: this environment refused to "
                          "create a directory junction (no privilege), so "
                          "the filesystem-level resolved-containment check "
                          "is instead exercised directly against a path "
                          "that would resolve outside the generation "
                          "directory, confirming it independently rejects "
                          "escape - the junction-based demonstration above "
                          "is the stronger test and was attempted first",
                   ok, f"resolved_contained={resolved_contained} (must be "
                       f"False); fallback used because mklink /J failed "
                       f"in this session",
                   status="PASS-FALLBACK" if ok else "FAIL")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t26_f07_malformed_pointer_content_rejected():
    d = _tmp()
    try:
        d.mkdir(exist_ok=True)
        (d / "samples.current").write_text("../../../etc/passwd", encoding="utf-8")
        rejected = _raises(ValueError, ts.current_generation, d)
        (d / "samples.current").write_text("not-sixteen-hex-chars", encoding="utf-8")
        rejected2 = _raises(ValueError, ts.current_generation, d)
        gen_dir_rejected = _raises(ValueError, ts.generation_dir_for, d,
                                    "../../etc")
        ok = rejected and rejected2 and gen_dir_rejected
        report("T26", "current_generation()/generation_dir_for(): a "
                      "pointer file (or caller-supplied id) whose content "
                      "is not the exact 16-hex-character shape "
                      "stage_generation() produces is rejected outright, "
                      "never fed into a path join (E3.2-F07)", ok,
               f"traversal_pointer_rejected={rejected} "
               f"malformed_pointer_rejected={rejected2} "
               f"malformed_id_arg_rejected={gen_dir_rejected}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _build_envelope_for_channels(channel_metas, warnings=None):
    """Binds ALL of GROK-E3.2-F01's required sample-metadata fields
    (not only file+hash) and reconciles the coverage level's own
    `extracted` with each channel's real persisted line count
    (GROK-E3.2-F02) - declared==read==lines, so these synthetic fixtures
    read as a clean, COMPLETE level by default; a test that wants to
    exercise a reconciliation mismatch does so explicitly, not as a
    side effect of this helper's own bookkeeping."""
    items = [CanonicalItem(id=cm["id"], level="channels", kind="channel-meta",
                            provenance="named",
                            meta={"samplesFile": cm["file"],
                                  "samplesSha256": cm["sha256"],
                                  "samplesLines": cm["lines"],
                                  "samplesBytes": cm["bytes"],
                                  "samplesValueType": cm["valueType"],
                                  "samplesTimestampType": cm["timestampType"],
                                  "clockIdentity": "unknown"})
             for cm in channel_metas]
    level_counts = {"samples": ts.channel_sample_coverage(
        [{"declared": cm["lines"], "read": cm["lines"]} for cm in channel_metas])}
    return build_envelope("synthetic-ts-adapter", "0.0.0-test", "0" * 64,
                           items, level_counts, warnings=warnings or [])


def t27_verifier_catches_envelope_manifest_disagreement():
    d = _tmp()
    try:
        meta = _write_ch(d, "a.tsv", [(0.0, 1)])
        ts.write_manifest(d, [meta])
        agree_env = _build_envelope_for_channels([meta])
        (d / "envelope.json").write_text(json.dumps(agree_env), encoding="utf-8")
        agree = ts.verify_dataset(d)

        bad_meta = dict(meta)
        bad_meta["sha256"] = "0" * 64
        disagree_env = _build_envelope_for_channels([bad_meta])
        (d / "envelope.json").write_text(json.dumps(disagree_env), encoding="utf-8")
        disagree = ts.verify_dataset(d)

        extra_meta = dict(meta); extra_meta["id"] = "b"; extra_meta["file"] = "a.tsv"
        missing_from_manifest_env = _build_envelope_for_channels([meta, extra_meta])
        (d / "envelope.json").write_text(json.dumps(missing_from_manifest_env), encoding="utf-8")
        missing_from_manifest = ts.verify_dataset(d)

        c_meta = _write_ch(d, "c.tsv", [(0.0, 1)])
        ts.write_manifest(d, [meta, c_meta])
        (d / "envelope.json").write_text(json.dumps(agree_env), encoding="utf-8")
        unexpected_entry = ts.verify_dataset(d)

        ok = (agree["allOk"] is True
              and disagree["allOk"] is False
              and "envelopeManifestMismatch" in disagree["channels"]["a"]["issues"]
              and any(i.startswith("missingFromManifest:")
                      for i in missing_from_manifest["datasetIssues"])
              and any(i.startswith("unexpectedManifestEntry:")
                      for i in unexpected_entry["datasetIssues"]))
        report("T27", "verify_dataset: cross-checking the envelope's own "
                      "channel claims against the manifest catches a "
                      "mismatched hash, a channel the envelope names but "
                      "the manifest lacks, and a channel the manifest has "
                      "but the envelope never mentions", ok,
               f"agree={agree['allOk']} disagree_issues="
               f"{disagree['channels']['a']['issues']} "
               f"missing_from_manifest={missing_from_manifest['datasetIssues']} "
               f"unexpected_entry={unexpected_entry['datasetIssues']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t28_f05_verifier_recomputes_primary_envelope_hash():
    """E3.2-F05, before-fix / after-fix: the first implementation
    trusted envelope.json's own runMetadata.contentHash at face value
    and never recomputed it - a tampered envelope.json with its content
    changed but contentHash left stale would verify clean. It is now
    recomputed via envelope.py's own canonical_bytes()/sha256_hex()."""
    d = _tmp()
    try:
        meta = _write_ch(d, "a.tsv", [(0.0, 1)])
        ts.write_manifest(d, [meta])
        env = _build_envelope_for_channels([meta])
        (d / "envelope.json").write_text(json.dumps(env), encoding="utf-8")
        clean = ts.verify_dataset(d)

        tampered = json.loads((d / "envelope.json").read_text(encoding="utf-8"))
        tampered["content"]["warnings"] = ["an attacker edited this field"]
        # runMetadata.contentHash deliberately left stale/unchanged.
        (d / "envelope.json").write_text(json.dumps(tampered), encoding="utf-8")
        tampered_result = ts.verify_dataset(d)

        ok = (clean["allOk"] is True
              and tampered_result["allOk"] is False
              and "envelopeContentHashInvalid" in tampered_result["datasetIssues"])
        report("T28", "verify_dataset: the PRIMARY envelope's own "
                      "runMetadata.contentHash is recomputed from its "
                      "content via canonical_bytes()/sha256_hex() and "
                      "compared, not merely trusted; a tampered content "
                      "with a stale, unchanged contentHash is caught as "
                      "envelopeContentHashInvalid - before this fix, "
                      "nothing recomputed this at all", ok,
               f"clean={clean['allOk']} tampered_issues="
               f"{tampered_result['datasetIssues']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t29_f05_embedded_calibration_tamper_with_stale_self_hash_detected():
    """E3.2-F05, before-fix / after-fix, the EXACT scenario named:
    "Test modification of actual calibration content while leaving its
    stored hash unchanged." The first implementation only compared the
    nested envelope's (possibly also-stale) self-declared contentHash
    against the outer envelope's claim - if BOTH were stale together,
    that comparison matched and the tamper went undetected. The nested
    envelope's own contentHash is now independently recomputed from its
    actual content, closing that gap. Also checks source-identity
    reconciliation (embeddedCalibrationSourceMismatch)."""
    d = _tmp()
    try:
        nested_content = {"adapter": "synthetic-tune-adapter",
                           "sourceSha256": "b" * 64, "calibrationValue": 100}
        nested_hash = sha256_hex(canonical_bytes(nested_content))
        nested_envelope = {"content": nested_content,
                            "runMetadata": {"contentHash": nested_hash}}
        (d / "embedded-calibration").mkdir()
        (d / "embedded-calibration" / "envelope.json").write_text(
            json.dumps(nested_envelope), encoding="utf-8")
        ts.write_manifest(d, [])
        outer_content = {"items": [], "embeddedCalibration": {
            "sourceSha256": "b" * 64, "canonicalContentHash": nested_hash,
            "envelopePath": "embedded-calibration/envelope.json",
            "extractedBy": "synthetic-tune-adapter"}}
        outer = {"content": outer_content,
                 "runMetadata": {"contentHash": sha256_hex(canonical_bytes(outer_content))}}
        (d / "envelope.json").write_text(json.dumps(outer), encoding="utf-8")
        clean = ts.verify_dataset(d)

        tampered_nested_content = dict(nested_content, calibrationValue=999)
        tampered_nested_envelope = {"content": tampered_nested_content,
                                     "runMetadata": {"contentHash": nested_hash}}
        (d / "embedded-calibration" / "envelope.json").write_text(
            json.dumps(tampered_nested_envelope), encoding="utf-8")
        tampered_result = ts.verify_dataset(d)

        (d / "embedded-calibration" / "envelope.json").write_text(
            json.dumps(nested_envelope), encoding="utf-8")
        outer2_content = dict(outer_content)
        outer2_content["embeddedCalibration"] = dict(
            outer_content["embeddedCalibration"], sourceSha256="c" * 64)
        outer2 = {"content": outer2_content,
                  "runMetadata": {"contentHash": sha256_hex(canonical_bytes(outer2_content))}}
        (d / "envelope.json").write_text(json.dumps(outer2), encoding="utf-8")
        source_mismatch_result = ts.verify_dataset(d)

        ok = (clean["allOk"] is True
              and tampered_result["allOk"] is False
              and "embeddedCalibrationEnvelopeHashInvalid" in tampered_result["datasetIssues"]
              and source_mismatch_result["allOk"] is False
              and "embeddedCalibrationSourceMismatch" in source_mismatch_result["datasetIssues"])
        report("T29", "verify_dataset: modifying the embedded calibration "
                      "envelope's actual content while leaving ITS OWN "
                      "stored contentHash unchanged (so it still 'agrees' "
                      "with the outer envelope's stale claim too) is now "
                      "caught as embeddedCalibrationEnvelopeHashInvalid, "
                      "because that hash is independently recomputed from "
                      "the nested content, not merely compared to the "
                      "outer claim; separately, a mismatched source "
                      "identity between the outer claim and the nested "
                      "envelope's own sourceSha256 is caught as "
                      "embeddedCalibrationSourceMismatch (E3.2-F05)", ok,
               f"clean={clean['allOk']} tampered_issues="
               f"{tampered_result['datasetIssues']} source_mismatch_issues="
               f"{source_mismatch_result['datasetIssues']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t30_f01_publish_refuses_unverified_generation_no_bypass():
    """E3.2-F01, before-fix / after-fix: the reviewer's own evidence was
    that publish_generation() could be called directly on a completely
    empty, unverified generation and would succeed with no exception,
    moving the pointer. publish_generation() is now the only public
    pointer-writing path and always verifies first (envelope required);
    a failing generation raises PublicationRefused and the pointer is
    left untouched. The old bare pointer-write helper is now private
    (_write_pointer), so there is no exported function that can reach
    the pointer file without going through verification first."""
    d = _tmp()
    try:
        root = d / "root"
        gen_id, gen_dir = ts.stage_generation(root)
        refused = _raises(ts.PublicationRefused, ts.publish_generation,
                           root, gen_id)
        pointer_absent = ts.current_generation(root) is None
        finalize_same_guarantee = ts.finalize_generation(root, gen_id)["allOk"] is False
        finalize_did_not_publish = ts.current_generation(root) is None
        ok = (refused and pointer_absent and finalize_same_guarantee
              and finalize_did_not_publish)
        report("T30", "publish_generation() on a completely empty, "
                      "unverified generation now raises PublicationRefused "
                      "and leaves the pointer untouched (before this fix, "
                      "it silently succeeded, with no exception, moving "
                      "the pointer onto an unverified generation); "
                      "finalize_generation() gives the same refusal, "
                      "returned rather than raised", ok,
               f"publish_refused={refused} pointer_still_absent="
               f"{pointer_absent} finalize_reports_not_ok="
               f"{finalize_same_guarantee} finalize_did_not_publish="
               f"{finalize_did_not_publish}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t31_f01_publish_requires_envelope_always():
    """E3.2-F01: "A published dataset must always include a valid
    canonical envelope" - this is now hardcoded on the publish path
    (verify_dataset is always called with require_envelope=True from
    publish_generation()/finalize_generation()), not a caller-settable
    option: an otherwise-perfectly-valid manifest+samples generation
    with NO envelope.json at all is still refused."""
    d = _tmp()
    try:
        root = d / "root"
        gen_id, gen_dir = ts.stage_generation(root)
        meta = _write_ch(gen_dir, "a.tsv", [(0.0, 1)])
        ts.write_manifest(gen_dir, [meta])
        refused = _raises(ts.PublicationRefused, ts.publish_generation,
                           root, gen_id)
        lower_layer_verifies_clean_without_envelope = ts.verify_dataset(
            gen_dir, require_envelope=False)["allOk"] is True
        ok = refused and lower_layer_verifies_clean_without_envelope
        report("T31", "publish_generation() refuses a generation whose "
                      "manifest and samples are otherwise entirely valid "
                      "but which has NO envelope.json at all - "
                      "require_envelope=True is hardcoded on the publish "
                      "path, never passed through from the caller; "
                      "verify_dataset() on its own, with "
                      "require_envelope=False, still correctly reports "
                      "that same lower layer as clean (it is; it simply "
                      "cannot be PUBLISHED without an envelope)", ok,
               f"publish_refused={refused} "
               f"lower_layer_clean={lower_layer_verifies_clean_without_envelope}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ------------------------------------------------------- full integration

def t32_full_integration_write_manifest_publish_verify():
    root = _tmp()
    try:
        gen_id, gen_dir = ts.stage_generation(root)
        meta_a = ts.write_channel_samples(
            gen_dir / "channel" / "table" / "0.tsv", [(0, 1), (10, 2)],
            "int", "int")
        meta_b = ts.write_channel_samples(
            gen_dir / "channel" / "table" / "1.tsv",
            [(0.0, 1.5), (10.0, None)], "float", "float")
        chan_a = {"id": "channel/table/0", "file": "channel/table/0.tsv",
                  "valueType": "int", "timestampType": "int", **meta_a}
        chan_b = {"id": "channel/table/1", "file": "channel/table/1.tsv",
                  "valueType": "float", "timestampType": "float", **meta_b}
        ts.write_manifest(gen_dir, [chan_a, chan_b])
        env = _build_envelope_for_channels([chan_a, chan_b])
        (gen_dir / "envelope.json").write_text(json.dumps(env), encoding="utf-8")

        result = ts.publish_generation(root, gen_id)
        current = ts.current_generation(root)
        reverify = ts.verify_dataset(ts.generation_dir_for(root, current),
                                      require_envelope=True)
        ok = (result["allOk"] is True and current == gen_id
              and reverify["allOk"] is True)
        report("T32", "full integration (writer + manifest + publication "
                      "+ verifier, together): a two-channel synthetic "
                      "dataset (one int-timestamped, one float-"
                      "timestamped) is written, manifested, wrapped in a "
                      "real envelope, published, and re-verified clean "
                      "via the published pointer alone", ok,
               f"publish_allOk={result['allOk']} current_generation="
               f"{current == gen_id} reverify_allOk={reverify['allOk']}")
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t33_interrupted_regeneration_preserves_previous_generation():
    root = _tmp()
    try:
        gen1_id, gen1_dir = ts.stage_generation(root)
        meta1 = _write_ch(gen1_dir, "a.tsv", [(0.0, 1)])
        ts.write_manifest(gen1_dir, [meta1])
        env1 = _build_envelope_for_channels([meta1])
        (gen1_dir / "envelope.json").write_text(json.dumps(env1), encoding="utf-8")
        first = ts.publish_generation(root, gen1_id)
        pointer_after_first = ts.current_generation(root)
        original_hash = sha256_hex((gen1_dir / "a.tsv").read_bytes())

        gen2_id, gen2_dir = ts.stage_generation(root)
        ts.write_manifest(gen2_dir, [{"id": "a", "file": "a.tsv",
                          "sha256": "f" * 64, "lines": 1, "bytes": 8,
                          "valueType": "int", "timestampType": "float"}])
        refused = _raises(ts.PublicationRefused, ts.publish_generation,
                           root, gen2_id)

        pointer_after_second = ts.current_generation(root)
        still_intact = (sha256_hex((gen1_dir / "a.tsv").read_bytes())
                         == original_hash)
        ok = (first["allOk"] is True and pointer_after_first == gen1_id
              and refused and pointer_after_second == gen1_id and still_intact)
        report("T33", "a broken/interrupted regeneration (manifest "
                      "written, referenced sample file never arrives) "
                      "raises PublicationRefused and is never published: "
                      "the pointer still names the first, valid "
                      "generation, and that generation's own file is "
                      "byte-for-byte unchanged", ok,
               f"first_ok={first['allOk']} pointer_unchanged="
               f"{pointer_after_second == gen1_id} second_refused={refused} "
               f"original_untouched={still_intact}")
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t34_dataset_relocation_and_subsequent_verification():
    root = _tmp()
    other_root = root.parent / (root.name + "-relocated")
    try:
        gen_id, gen_dir = ts.stage_generation(root)
        meta = _write_ch(gen_dir, "a.tsv", [(0.0, 1), (1.0, 2)])
        ts.write_manifest(gen_dir, [meta])
        env = _build_envelope_for_channels([meta])
        (gen_dir / "envelope.json").write_text(json.dumps(env), encoding="utf-8")
        ts.publish_generation(root, gen_id)

        shutil.copytree(root, other_root)
        relocated_current = ts.current_generation(other_root)
        relocated_result = ts.verify_dataset(
            ts.generation_dir_for(other_root, relocated_current),
            require_envelope=True)
        ok = relocated_current == gen_id and relocated_result["allOk"] is True
        report("T34", "dataset relocation: a whole dataset_root copied to "
                      "a different path still resolves its own current "
                      "generation and verifies clean there - every stored "
                      "reference is relative to the generation directory",
               ok, f"relocated_current_matches={relocated_current == gen_id} "
                   f"relocated_allOk={relocated_result['allOk']}")
    finally:
        shutil.rmtree(root, ignore_errors=True)
        shutil.rmtree(other_root, ignore_errors=True)


def t35_structured_telemetry_via_the_same_generic_primitives():
    d = _tmp()
    try:
        shared_times = [0.0, 100.0, 200.0]
        lat = list(zip(shared_times, [45.1, 45.2, 45.3]))
        lon = list(zip(shared_times, [-122.1, -122.2, -122.3]))
        tow_ms = list(zip(shared_times, [123456, 123556, 123656]))
        utc = list(zip(shared_times, ["2026-08-18T13:41:57Z",
                                       "2026-08-18T13:41:57.1Z",
                                       "2026-08-18T13:41:57.2Z"]))
        chans = [
            {"id": "channel/gps/lat", "file": "gps_lat.tsv", "valueType": "float",
             "timestampType": "float", **ts.write_channel_samples(d / "gps_lat.tsv", lat, "float", "float")},
            {"id": "channel/gps/lon", "file": "gps_lon.tsv", "valueType": "float",
             "timestampType": "float", **ts.write_channel_samples(d / "gps_lon.tsv", lon, "float", "float")},
            {"id": "channel/gps/tow_ms", "file": "gps_tow.tsv", "valueType": "int",
             "timestampType": "float", **ts.write_channel_samples(d / "gps_tow.tsv", tow_ms, "int", "float")},
            {"id": "channel/gps/utc", "file": "gps_utc.tsv", "valueType": "string",
             "timestampType": "float", **ts.write_channel_samples(d / "gps_utc.tsv", utc, "string", "float")},
        ]
        ts.write_manifest(d, chans)
        result = ts.verify_dataset(d)
        rows_agree = (len(ts.read_channel_samples(d / "gps_lat.tsv", "float", "float"))
                      == len(ts.read_channel_samples(d / "gps_utc.tsv", "string", "float"))
                      == 3)
        ok = result["allOk"] is True and rows_agree
        report("T35", "structured telemetry: a GPS-shaped fix (float "
                      "lat/lon, int tow_ms, string utc, all sharing one "
                      "timestamp sequence) is represented and verified "
                      "entirely through the same generic per-channel "
                      "primitives, with no GPS-specific code anywhere in "
                      "this module", ok,
               f"allOk={result['allOk']} rows_agree={rows_agree}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t36_referenced_calibration_artifact_integrity_clean_case():
    d = _tmp()
    try:
        nested_content = {"adapter": "synthetic-tune-adapter",
                           "sourceSha256": "b" * 64}
        nested_hash = sha256_hex(canonical_bytes(nested_content))
        (d / "embedded-calibration").mkdir()
        (d / "embedded-calibration" / "envelope.json").write_text(
            json.dumps({"content": nested_content,
                        "runMetadata": {"contentHash": nested_hash}}),
            encoding="utf-8")
        ts.write_manifest(d, [])
        outer_content = {"items": [], "embeddedCalibration": {
            "sourceSha256": "b" * 64, "canonicalContentHash": nested_hash,
            "envelopePath": "embedded-calibration/envelope.json",
            "extractedBy": "synthetic-tune-adapter"}}
        outer = {"content": outer_content,
                 "runMetadata": {"contentHash": sha256_hex(canonical_bytes(outer_content))}}
        (d / "envelope.json").write_text(json.dumps(outer), encoding="utf-8")
        clean = ts.verify_dataset(d)
        ok = clean["allOk"] is True and clean["datasetIssues"] == []
        report("T36", "verify_dataset: a correctly-formed referenced "
                      "calibration envelope - outer and nested both "
                      "internally hash-consistent, source identities "
                      "agreeing - verifies completely clean", ok, clean)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t37_clock_identity_is_session_specific_not_date_alone():
    id_a = ts.clock_identity("hash1", "domain-a")
    id_a_again = ts.clock_identity("hash1", "domain-a")
    id_b_other_domain = ts.clock_identity("hash1", "domain-b")
    id_c_other_source = ts.clock_identity("hash2", "domain-a")
    rejects_empty = (_raises(ValueError, ts.clock_identity, "", "x")
                      and _raises(ValueError, ts.clock_identity, "x", ""))
    rejects_colon_domain = _raises(ValueError, ts.clock_identity, "x", "a:b")
    ok = (id_a == id_a_again and id_a != id_b_other_domain
          and id_a != id_c_other_source and rejects_empty
          and rejects_colon_domain)
    report("T37", "clock_identity: deterministic for the same (source "
                  "hash, clock domain) pair, and distinct whenever either "
                  "input differs - never resting on recorded date/time",
           ok, f"stable={id_a == id_a_again} domain_sensitive="
               f"{id_a != id_b_other_domain} source_sensitive="
               f"{id_a != id_c_other_source} rejects_empty={rejects_empty} "
               f"rejects_colon={rejects_colon_domain}")


# ----------------------------------------------- scalability & platform

def t38_f09_streaming_scan_correct_on_a_large_file():
    """E3.2-F09: verify_dataset() no longer loads a whole channel file
    into memory (data = fpath.read_bytes()) - it streams through
    _scan_channel_file() one line at a time, hashing/counting/
    validating in a single pass (see the diff: no read_bytes() call
    remains anywhere in the per-channel verification path). This test
    is a correctness proxy at a non-trivial size (50,000 rows): the
    streaming scan must still produce exactly the right hash/byte/line
    counts, since the whole point is that it reaches the same answer
    without the whole-file read."""
    d = _tmp()
    try:
        n = 50_000
        samples = [(float(i), i % 97) for i in range(n)]
        meta = ts.write_channel_samples(d / "big.tsv", samples, "int", "float")
        ts.write_manifest(d, [{"id": "big", "file": "big.tsv", "valueType": "int",
                               "timestampType": "float", **meta}])
        result = ts.verify_dataset(d)
        ok = (result["allOk"] is True and meta["lines"] == n)
        report("T38", f"verify_dataset on a {n}-row channel file (streamed "
                      f"one line at a time via _scan_channel_file, never "
                      f"read as a single whole-file bytes object) produces "
                      f"the correct hash/byte/line counts and verifies "
                      f"clean (E3.2-F09)", ok,
               f"allOk={result['allOk']} lines={meta['lines']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t39_atomic_replace_actually_works_on_this_platform():
    d = _tmp()
    try:
        path = d / "ch.tsv"
        ts.write_channel_samples(path, [(0.0, 1)], "int", "float")
        first_bytes = path.read_bytes()
        ts.write_channel_samples(path, [(0.0, 1), (1.0, 2)], "int", "float")
        second_bytes = path.read_bytes()

        root = d / "root"
        gen1_id, gen1_dir = ts.stage_generation(root)
        ts.write_manifest(gen1_dir, [])
        env1 = _build_envelope_for_channels([])
        (gen1_dir / "envelope.json").write_text(json.dumps(env1), encoding="utf-8")
        ts.publish_generation(root, gen1_id)
        gen2_id, gen2_dir = ts.stage_generation(root)
        ts.write_manifest(gen2_dir, [])
        (gen2_dir / "envelope.json").write_text(json.dumps(env1), encoding="utf-8")
        ts.publish_generation(root, gen2_id)
        pointer_replaced = ts.current_generation(root) == gen2_id

        ok = (first_bytes != second_bytes and pointer_replaced)
        report("T39", f"os.replace()-based atomic overwrite, TESTED on "
                      f"this platform ({sys.platform}): writing the same "
                      f"channel file path twice replaces it cleanly, and "
                      f"publishing a second generation's pointer over an "
                      f"existing one replaces it the same way. macOS "
                      f"behaviour rests on Python's own documented "
                      f"cross-platform guarantee for os.replace(), not an "
                      f"independent run of this suite there.", ok,
               f"second_write_succeeded={first_bytes != second_bytes} "
               f"pointer_replace_succeeded={pointer_replaced} "
               f"platform={sys.platform}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


# --------------------------------------- GROK-E3.2-F01 through F12 (round 2)

def g01_binds_all_relevant_sample_metadata_not_only_file_and_hash():
    """GROK-E3.2-F01: previously the envelope/manifest cross-check
    compared only samplesFile/samplesSha256 - an envelope could omit or
    mismatch lines/bytes/valueType/timestampType entirely and nothing
    caught it. All six are now bound and checked."""
    d = _tmp()
    try:
        meta = _write_ch(d, "a.tsv", [(0.0, 1), (1.0, 2)])
        ts.write_manifest(d, [meta])
        complete_env = _build_envelope_for_channels([meta])
        (d / "envelope.json").write_text(json.dumps(complete_env), encoding="utf-8")
        clean = ts.verify_dataset(d)

        incomplete_env = {"content": {"items": [
            {"id": "a", "level": "channels",
             "meta": {"samplesFile": "a.tsv", "samplesSha256": meta["sha256"]}}]}}
        incomplete_env["runMetadata"] = {
            "contentHash": sha256_hex(canonical_bytes(incomplete_env["content"]))}
        (d / "envelope.json").write_text(json.dumps(incomplete_env), encoding="utf-8")
        incomplete = ts.verify_dataset(d)

        mismatched_env = json.loads(json.dumps(complete_env))
        mismatched_env["content"]["items"][0]["meta"]["samplesLines"] = 999
        mismatched_env["runMetadata"]["contentHash"] = sha256_hex(
            canonical_bytes(mismatched_env["content"]))
        (d / "envelope.json").write_text(json.dumps(mismatched_env), encoding="utf-8")
        mismatched = ts.verify_dataset(d)

        ok = (clean["allOk"] is True
              and incomplete["allOk"] is False
              and "envelopeMetadataIncomplete" in incomplete["channels"]["a"]["issues"]
              and mismatched["allOk"] is False
              and "envelopeManifestMismatch" in mismatched["channels"]["a"]["issues"])
        report("G01", "verify_dataset: an envelope that omits "
                      "samplesLines/samplesBytes/samplesValueType/"
                      "samplesTimestampType entirely is caught as "
                      "envelopeMetadataIncomplete; one that supplies "
                      "samplesLines but with the wrong value is caught "
                      "as envelopeManifestMismatch - before this fix, "
                      "neither case was checked at all (only "
                      "samplesFile/samplesSha256 were)", ok,
               f"clean={clean['allOk']} incomplete_issues="
               f"{incomplete['channels']['a']['issues']} mismatched_issues="
               f"{mismatched['channels']['a']['issues']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def g02_reconciles_persisted_counts_with_reported_extraction():
    """GROK-E3.2-F02: a THIRD, separate check from sampleCountMismatch
    (disk vs. manifest) - the manifest's total persisted line count is
    now reconciled against what the envelope's own coverage.samples
    claims as `extracted`. Demonstrates the two checks are independent:
    disk matches manifest exactly (no sampleCountMismatch anywhere) while
    the manifest's total disagrees with the envelope's own claimed
    extraction count (extractedCountReconciliationMismatch alone)."""
    d = _tmp()
    try:
        meta = _write_ch(d, "a.tsv", [(0.0, 1), (1.0, 2)])  # 2 real lines
        ts.write_manifest(d, [meta])
        clean = ts.verify_dataset(d, require_envelope=False)

        # The envelope claims the adapter extracted 5 samples for this
        # level, though only 2 lines actually exist in the manifest/disk.
        item = CanonicalItem(id="a", level="channels", kind="channel-meta",
                              provenance="named",
                              meta={"samplesFile": meta["file"],
                                    "samplesSha256": meta["sha256"],
                                    "samplesLines": meta["lines"],
                                    "samplesBytes": meta["bytes"],
                                    "samplesValueType": meta["valueType"],
                                    "samplesTimestampType": meta["timestampType"],
                                    "clockIdentity": "unknown"})
        level_counts = {"samples": ts.channel_sample_coverage(
            [{"declared": 5, "read": 5}])}
        env = build_envelope("synthetic-ts-adapter", "0.0.0-test", "0" * 64,
                              [item], level_counts)
        (d / "envelope.json").write_text(json.dumps(env), encoding="utf-8")
        result = ts.verify_dataset(d)

        no_disk_mismatch = "sampleCountMismatch" not in result["channels"]["a"]["issues"]
        ok = (clean["allOk"] is True and result["allOk"] is False
              and "extractedCountReconciliationMismatch" in result["datasetIssues"]
              and no_disk_mismatch)
        report("G02", "verify_dataset: the envelope's own "
                      "coverage.samples.extracted (claimed 5) is "
                      "reconciled against the manifest's total persisted "
                      "line count (actually 2) and caught as "
                      "extractedCountReconciliationMismatch - "
                      "independently of sampleCountMismatch, which does "
                      "NOT fire here since the disk file genuinely "
                      "matches what the manifest itself claims (2 "
                      "lines) - these are two different claims, not one",
               ok, f"clean={clean['allOk']} result_dataset_issues="
                   f"{result['datasetIssues']} no_disk_mismatch="
                   f"{no_disk_mismatch}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def g04_timestamp_validity_rejects_non_finite_and_sentinels():
    """GROK-E3.2-F04: before this fix, write_channel_samples() only
    rejected a None timestamp - MISSING/INVALID (the new value
    sentinels, which make no sense as a TIMESTAMP) and a non-finite
    float timestamp (NaN/Inf - "sample occurred at time NaN" is not a
    meaningful claim) were both silently accepted."""
    d = _tmp()
    try:
        rejects_missing_ts = _raises(ValueError, ts.write_channel_samples,
                                      d / "a.tsv", [(ts.MISSING, 1)], "int", "float")
        rejects_invalid_ts = _raises(ValueError, ts.write_channel_samples,
                                      d / "b.tsv", [(ts.INVALID, 1)], "int", "float")
        rejects_nan_ts = _raises(ValueError, ts.write_channel_samples,
                                  d / "c.tsv", [(float("nan"), 1)], "int", "float")
        rejects_inf_ts = _raises(ValueError, ts.write_channel_samples,
                                  d / "e.tsv", [(float("inf"), 1)], "int", "float")
        ordinary_float_still_works = not _raises(
            ValueError, ts.write_channel_samples, d / "f.tsv", [(1.5, 1)],
            "int", "float")
        ok = (rejects_missing_ts and rejects_invalid_ts and rejects_nan_ts
              and rejects_inf_ts and ordinary_float_still_works)
        report("G04", "write_channel_samples: MISSING, INVALID, NaN and "
                      "Inf are all now rejected as timestamps (every "
                      "sample has exactly one, actual position in time); "
                      "an ordinary finite float timestamp still works - "
                      "before this fix, only None was rejected", ok,
               f"rejects_missing={rejects_missing_ts} "
               f"rejects_invalid={rejects_invalid_ts} "
               f"rejects_nan={rejects_nan_ts} rejects_inf={rejects_inf_ts} "
               f"ordinary_still_works={ordinary_float_still_works}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def g06_physical_file_identity_catches_path_aliases():
    """GROK-E3.2-F06: two different channels referencing the same
    physical file under two different STRING spellings - a redundant
    "./" prefix, and (on Windows, this platform) different case - must
    both be caught as the same underlying ambiguity that identical raw
    strings already were. A case-insensitive alias is Windows-specific
    by nature of the filesystem being tested; the "./" case is
    platform-generic and demonstrated unconditionally."""
    d = _tmp()
    try:
        meta = ts.write_channel_samples(d / "shared.tsv", [(0.0, 1)], "int", "float")
        dot_slash_rejected = _raises(
            ValueError, ts.write_manifest, d,
            [{"id": "a", "file": "shared.tsv", "valueType": "int",
              "timestampType": "float", **meta},
             {"id": "b", "file": "./shared.tsv", "valueType": "int",
              "timestampType": "float", **meta}])

        case_rejected = None
        if sys.platform == "win32":
            case_rejected = _raises(
                ValueError, ts.write_manifest, d,
                [{"id": "a", "file": "SHARED.TSV", "valueType": "int",
                  "timestampType": "float", **meta},
                 {"id": "b", "file": "shared.tsv", "valueType": "int",
                  "timestampType": "float", **meta}])

        raw_string_rejected = _raises(
            ValueError, ts.write_manifest, d,
            [{"id": "a", "file": "shared.tsv", "valueType": "int",
              "timestampType": "float", **meta},
             {"id": "b", "file": "shared.tsv", "valueType": "int",
              "timestampType": "float", **meta}])

        ok = dot_slash_rejected and raw_string_rejected and (
            case_rejected is not False)
        report("G06", "write_manifest: 'shared.tsv' and './shared.tsv' - "
                      "two different strings resolving to the exact same "
                      "physical file - are caught as an ambiguous file "
                      "reference exactly like two identical raw strings "
                      f"already were; on this platform ({sys.platform}), "
                      "a case-only difference ('SHARED.TSV' vs "
                      "'shared.tsv') is caught too, since NTFS is "
                      "case-insensitive - checked by physical identity, "
                      "not string equality", ok,
               f"dot_slash_rejected={dot_slash_rejected} "
               f"case_rejected={case_rejected} "
               f"raw_string_rejected={raw_string_rejected}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def g07_generic_channel_metadata_validated_and_unknown_fields_preserved():
    """GROK-E3.2-F07: a generic, OPTIONAL metadata vocabulary
    (clockIdentity, timestampUnit, timestampBasis, unit, derivation) is
    validated for shape when present, never required; any field this
    module does not recognise is passed through completely unchanged -
    "preserve unknown fields explicitly" - never stripped merely for
    being unrecognised."""
    good = {"clockIdentity": ts.clock_identity("a" * 64, "domain"),
            "timestampUnit": "s", "timestampBasis": "absolute",
            "unit": "rpm", "derivation": "recorded",
            "someFutureFieldThisModuleDoesNotKnowAbout": {"nested": 123}}
    validated = ts.validate_channel_metadata(dict(good))
    unknown_preserved = validated.get("someFutureFieldThisModuleDoesNotKnowAbout") == {"nested": 123}
    bad_basis = dict(good, timestampBasis="sideways")
    bad_derivation = dict(good, derivation="guessed")
    empty_unit = dict(good, unit="")
    none_values_allowed = ts.validate_channel_metadata(
        {"clockIdentity": None, "timestampUnit": None, "timestampBasis": None,
         "unit": None, "derivation": None, "extra": "kept"})
    ok = (unknown_preserved
          and _raises(ValueError, ts.validate_channel_metadata, bad_basis)
          and _raises(ValueError, ts.validate_channel_metadata, bad_derivation)
          and _raises(ValueError, ts.validate_channel_metadata, empty_unit)
          and none_values_allowed.get("extra") == "kept")
    report("G07", "validate_channel_metadata: a fully-populated generic "
                  "metadata dict (clock identity, timestamp unit/basis, "
                  "engineering unit, recorded-vs-calculated derivation) "
                  "validates cleanly and its own UNRECOGNISED field is "
                  "returned completely unchanged, not stripped; an "
                  "invalid timestampBasis/derivation value or an empty "
                  "unit string is rejected; every recognised field "
                  "accepts None (not yet known) and an unrecognised "
                  "field survives that too", ok,
           f"unknown_preserved={unknown_preserved} validated={validated}")


def g07b_channel_metadata_wired_into_verify_dataset():
    d = _tmp()
    try:
        meta = _write_ch(d, "a.tsv", [(0.0, 1)])
        ts.write_manifest(d, [meta])
        env = _build_envelope_for_channels([meta])
        env["content"]["items"][0]["meta"]["timestampBasis"] = "not-a-real-basis"
        env["runMetadata"]["contentHash"] = sha256_hex(canonical_bytes(env["content"]))
        (d / "envelope.json").write_text(json.dumps(env), encoding="utf-8")
        result = ts.verify_dataset(d)
        ok = (result["allOk"] is False
              and "invalidChannelMetadata" in result["channels"]["a"]["issues"])
        report("G07b", "verify_dataset: an invalid generic metadata value "
                       "supplied in the envelope's own channel meta "
                       "(timestampBasis='not-a-real-basis') is caught as "
                       "invalidChannelMetadata via validate_channel_"
                       "metadata(), wired into the same cross-check as "
                       "the required sample-metadata fields", ok,
               result["channels"]["a"]["issues"])
    finally:
        shutil.rmtree(d, ignore_errors=True)


def g09_detects_unexpected_file_in_generation_directory():
    """GROK-E3.2-F09: a file present in the generation directory that
    is not the manifest, the envelope, or a manifest-referenced channel
    file - e.g. debris from some other process, or a stray file nobody
    accounted for - is now detected. "Where practical": this is a flat
    inventory comparison, not a cryptographic proof of exhaustiveness,
    and is documented as such."""
    d = _tmp()
    try:
        meta = _write_ch(d, "a.tsv", [(0.0, 1)])
        ts.write_manifest(d, [meta])
        env = _build_envelope_for_channels([meta])
        (d / "envelope.json").write_text(json.dumps(env), encoding="utf-8")
        clean = ts.verify_dataset(d, require_envelope=True)

        (d / "mystery_file.bin").write_bytes(b"nobody knows what this is")
        result = ts.verify_dataset(d, require_envelope=True)
        ok = (clean["allOk"] is True
              and result["allOk"] is False
              and "unexpectedFile:mystery_file.bin" in result["datasetIssues"])
        report("G09", "verify_dataset: a stray file present in the "
                      "generation directory that is accounted for by "
                      "neither the manifest, the envelope, nor any "
                      "channel reference is detected as "
                      "unexpectedFile:<relpath> - a clean generation "
                      "with only its own accounted-for files remains "
                      "allOk", ok,
               f"clean={clean['allOk']} result_issues={result['datasetIssues']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def g10_publish_outcome_always_unambiguous():
    """GROK-E3.2-F10: publish_generation() either returns a dict with
    allOk strictly True, or raises PublicationRefused - it can never
    return a dict with allOk False, which would otherwise leave a
    caller checking the wrong thing (an exception that never comes)
    silently believing a refusal was a success. Exercises both the
    success and refusal paths explicitly against this exact contract."""
    d = _tmp()
    try:
        root = d / "root"
        gen_id, gen_dir = ts.stage_generation(root)
        meta = _write_ch(gen_dir, "a.tsv", [(0.0, 1)])
        ts.write_manifest(gen_dir, [meta])
        env = _build_envelope_for_channels([meta])
        (gen_dir / "envelope.json").write_text(json.dumps(env), encoding="utf-8")
        success_result = ts.publish_generation(root, gen_id)
        success_is_unambiguous = success_result["allOk"] is True

        gen2_id, gen2_dir = ts.stage_generation(root)
        # Nothing written into gen2_dir at all - guaranteed refusal.
        refusal_raises = False
        refusal_result_if_any = "N/A - raised as expected"
        try:
            ts.publish_generation(root, gen2_id)
        except ts.PublicationRefused as exc:
            refusal_raises = True
            refusal_result_if_any = exc.result["allOk"]

        ok = (success_is_unambiguous and refusal_raises
              and refusal_result_if_any is False)
        report("G10", "publish_generation()'s outcome is unambiguous by "
                      "construction: a successful call's own return "
                      "value always has allOk strictly True, and a "
                      "failing call never returns at all - it raises "
                      "PublicationRefused, whose own .result['allOk'] is "
                      "always False - so a caller can never mistake one "
                      "for the other by checking the wrong signal", ok,
               f"success_allOk_true={success_is_unambiguous} "
               f"refusal_raised={refusal_raises} "
               f"refusal_result_allOk={refusal_result_if_any}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def g11_value_quality_independent_of_structural_completeness():
    """GROK-E3.2-F11: a channel can be structurally 100% complete
    (every declared sample found, coverage reads expected==extracted)
    while every one of its persisted VALUES is INVALID - that is not a
    contradiction, and verify_dataset()'s valueQuality tally proves it
    by construction: it is computed, reported, but never consulted by
    any correctness check (allOk is unaffected by it either way)."""
    d = _tmp()
    try:
        samples = [(0.0, ts.INVALID), (1.0, ts.INVALID), (2.0, ts.MISSING),
                   (3.0, 4), (4.0, None)]
        meta = _write_ch(d, "a.tsv", samples, value_type="int")
        ts.write_manifest(d, [meta])
        level_counts = {"samples": ts.channel_sample_coverage(
            [{"declared": 5, "read": 5}])}
        item = CanonicalItem(id="a", level="channels", kind="channel-meta",
                              provenance="named",
                              meta={"samplesFile": meta["file"],
                                    "samplesSha256": meta["sha256"],
                                    "samplesLines": meta["lines"],
                                    "samplesBytes": meta["bytes"],
                                    "samplesValueType": meta["valueType"],
                                    "samplesTimestampType": meta["timestampType"],
                                    "clockIdentity": "unknown"})
        env = build_envelope("synthetic-ts-adapter", "0.0.0-test", "0" * 64,
                              [item], level_counts)
        (d / "envelope.json").write_text(json.dumps(env), encoding="utf-8")
        result = ts.verify_dataset(d, require_envelope=True)
        quality = result["channels"]["a"]["valueQuality"]
        in_memory_quality = ts.value_quality_counts(samples)
        ok = (result["allOk"] is True
              and env["content"]["extractionStatus"] == "complete"
              and quality == {"valid": 1, "missing": 1, "invalid": 2, "unspecified": 1,
                               "nonFinite": 0}
              and in_memory_quality == quality)
        report("G11", "a channel reporting STRUCTURALLY complete "
                      "(expected==extracted==5, extractionStatus "
                      "'complete') has 4 of its 5 persisted values be "
                      "INVALID/MISSING/unspecified - verify_dataset()'s "
                      "valueQuality tally reports this accurately "
                      "without it affecting allOk or the structural "
                      "status at all; value_quality_counts() on the same "
                      "in-memory samples agrees exactly with the "
                      "streamed, on-disk tally", ok,
               f"allOk={result['allOk']} status="
               f"{env['content']['extractionStatus']!r} quality={quality} "
               f"in_memory_quality={in_memory_quality}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


# --------------------------- GROK round 2: corrected F03/F05/F07/F10 (+F04)

def g01b_changing_valuetype_or_timestamptype_alone_is_caught():
    """GROK-E3.2-F01's own stated example: 'Changing either [valueType
    or timestampType] could pass verification without changing sample
    bytes.' Exercises exactly that - the manifest/file are untouched,
    only the ENVELOPE's claimed samplesValueType (then
    samplesTimestampType) is changed - and confirms each alone is
    caught, not only a change bundled with something else (G01 only
    exercised samplesLines)."""
    d = _tmp()
    try:
        meta = _write_ch(d, "a.tsv", [(0.0, 1)])
        ts.write_manifest(d, [meta])

        wrong_value_type = _build_envelope_for_channels([meta])
        wrong_value_type["content"]["items"][0]["meta"]["samplesValueType"] = "string"
        wrong_value_type["runMetadata"]["contentHash"] = sha256_hex(
            canonical_bytes(wrong_value_type["content"]))
        (d / "envelope.json").write_text(json.dumps(wrong_value_type), encoding="utf-8")
        r1 = ts.verify_dataset(d)

        wrong_ts_type = _build_envelope_for_channels([meta])
        wrong_ts_type["content"]["items"][0]["meta"]["samplesTimestampType"] = "int"
        wrong_ts_type["runMetadata"]["contentHash"] = sha256_hex(
            canonical_bytes(wrong_ts_type["content"]))
        (d / "envelope.json").write_text(json.dumps(wrong_ts_type), encoding="utf-8")
        r2 = ts.verify_dataset(d)

        ok = (r1["allOk"] is False
              and "envelopeManifestMismatch" in r1["channels"]["a"]["issues"]
              and r2["allOk"] is False
              and "envelopeManifestMismatch" in r2["channels"]["a"]["issues"])
        report("G01b", "verify_dataset: changing ONLY samplesValueType "
                      "(to 'string') or ONLY samplesTimestampType (to "
                      "'int') in the envelope, with the manifest and "
                      "on-disk file completely untouched, is caught as "
                      "envelopeManifestMismatch either way - this was "
                      "GROK-E3.2-F01's own stated example of a change "
                      "that could previously pass verification without "
                      "touching sample bytes", ok,
               f"value_type_change_issues={r1['channels']['a']['issues']} "
               f"timestamp_type_change_issues={r2['channels']['a']['issues']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def g03_rejects_non_canonical_numeric_tokens():
    """GROK-E3.2-F03: int()/float() are more permissive than this
    format's own canonical form. A hand-crafted file containing
    "1_000", "+5", "00", a leading-whitespace int, "Infinity" or "1e2"
    decodes successfully under Python's own parser, but none of those
    tokens is one serialize_value() would ever itself write - before
    this fix, parse_value() accepted all of them anyway."""
    cases_int = ["1_000", "+5", "00", " 5", "5 "]
    cases_float = ["Infinity", "-Infinity", "1e2", " 1.5", "1.5 "]
    int_rejected = all(_raises(ValueError, ts.parse_value, tok, "int")
                        for tok in cases_int)
    float_rejected = all(_raises(ValueError, ts.parse_value, tok, "float")
                          for tok in cases_float)
    canonical_int_ok = ts.parse_value("1000", "int") == 1000
    canonical_float_ok = ts.parse_value("100.0", "float") == 100.0
    ok = int_rejected and float_rejected and canonical_int_ok and canonical_float_ok
    report("G03", "parse_value: non-canonical numeric tokens "
                  f"{cases_int + cases_float} are all rejected (none is "
                  "a token serialize_value() would ever write); the "
                  "actual canonical tokens '1000' and '100.0' still "
                  "parse correctly", ok,
           f"int_rejected={int_rejected} float_rejected={float_rejected} "
           f"canonical_int_ok={canonical_int_ok} "
           f"canonical_float_ok={canonical_float_ok}")


def g03b_verifier_catches_non_canonical_token_in_a_hand_crafted_file():
    """GROK-E3.2-F03, applied at the verifier: a file written directly
    (bypassing write_channel_samples(), as a tampered or hand-crafted
    file would) with a non-canonical token must be caught by
    verify_dataset() as malformedRecord - the manifest's own recorded
    sha256/bytes/lines still describe this exact file correctly (this
    is not a hash-mismatch scenario), so only the per-record canonical
    check catches it."""
    d = _tmp()
    try:
        raw = b"1_000\ts:ok\n"
        (d / "a.tsv").write_bytes(raw)
        import hashlib as _hashlib
        meta = {"file": "a.tsv", "sha256": _hashlib.sha256(raw).hexdigest(),
                "lines": 1, "bytes": len(raw)}
        ts.write_manifest(d, [{"id": "a", "valueType": "string",
                                "timestampType": "int", **meta}])
        result = ts.verify_dataset(d)
        ok = ("malformedRecord" in result["channels"]["a"]["issues"]
              and "hashMismatch" not in result["channels"]["a"]["issues"])
        report("G03b", "verify_dataset: a hand-written file whose "
                      "sha256/bytes/lines all correctly describe itself "
                      "but whose timestamp token ('1_000') is "
                      "non-canonical is caught as malformedRecord, not "
                      "waved through because the hash/byte/line counts "
                      "happen to agree", ok, result["channels"]["a"]["issues"])
    finally:
        shutil.rmtree(d, ignore_errors=True)


def g05_rejects_integer_to_float_precision_loss():
    """GROK-E3.2-F05: serialize_value(2**53+1, "float") previously
    produced "9007199254740992.0" - float(2**53+1) silently rounds to
    the nearest representable double, which is NOT 2**53+1. This is
    now rejected rather than silently written."""
    unsafe = 2**53 + 1
    safe_large = 2**53  # exactly representable as a double
    rejects_unsafe = _raises(ValueError, ts.serialize_value, unsafe, "float")
    accepts_safe = ts.serialize_value(safe_large, "float") == repr(float(safe_large))
    ordinary_int_as_float_ok = ts.serialize_value(5, "float") == "5.0"
    demonstrated_loss = float(unsafe) != unsafe  # the defect this guards against
    ok = rejects_unsafe and accepts_safe and ordinary_int_as_float_ok and demonstrated_loss
    report("G05", f"serialize_value({unsafe}, 'float') is rejected - "
                  f"float({unsafe}) == {float(unsafe)!r}, silently "
                  f"losing exactness - while {safe_large} (exactly "
                  "representable) and ordinary small ints still "
                  "convert cleanly", ok,
           f"rejects_unsafe={rejects_unsafe} accepts_safe={accepts_safe} "
           f"ordinary_ok={ordinary_int_as_float_ok} "
           f"demonstrated_loss={demonstrated_loss}")


def g07c_clock_identity_mandatory_but_unknown_is_explicitly_representable():
    """GROK-E3.2-F07: 'require clock identity for every published
    time-series channel. Unknown engineering units or uncertain clock
    origin must remain explicitly representable.' A channel whose
    envelope metadata omits clockIdentity entirely must fail
    verification; one that states clockIdentity="unknown" (a genuine,
    representable claim of uncertainty, not an omission) must pass."""
    d = _tmp()
    try:
        meta = _write_ch(d, "a.tsv", [(0.0, 1)])
        ts.write_manifest(d, [meta])

        missing_clock_env = _build_envelope_for_channels([meta])
        del missing_clock_env["content"]["items"][0]["meta"]["clockIdentity"]
        missing_clock_env["runMetadata"]["contentHash"] = sha256_hex(
            canonical_bytes(missing_clock_env["content"]))
        (d / "envelope.json").write_text(json.dumps(missing_clock_env),
                                          encoding="utf-8")
        missing = ts.verify_dataset(d)

        unknown_clock_env = _build_envelope_for_channels([meta])
        unknown_clock_env["content"]["items"][0]["meta"]["clockIdentity"] = "unknown"
        unknown_clock_env["runMetadata"]["contentHash"] = sha256_hex(
            canonical_bytes(unknown_clock_env["content"]))
        (d / "envelope.json").write_text(json.dumps(unknown_clock_env),
                                          encoding="utf-8")
        unknown_ok = ts.verify_dataset(d)

        ok = (missing["allOk"] is False
              and "missingClockIdentity" in missing["channels"]["a"]["issues"]
              and unknown_ok["allOk"] is True)
        report("G07c", "verify_dataset: a channel whose metadata omits "
                      "clockIdentity entirely fails as "
                      "missingClockIdentity; one that explicitly states "
                      "clockIdentity='unknown' - a real claim of "
                      "uncertainty, not a gap - passes cleanly, since "
                      "an uncertain clock origin must remain "
                      "representable, not merely tolerated by omission",
               ok, f"missing_issues={missing['channels']['a']['issues']} "
                   f"unknown_allOk={unknown_ok['allOk']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def g10b_finalize_generation_result_is_falsy_on_failure():
    """GROK-E3.2-F10 (the exact concern): finalize_generation() returns
    a dict even on failure (by design, so a caller can inspect why) -
    but before this fix, that dict was a PLAIN dict, and a plain
    non-empty dict is truthy in Python regardless of its own content.
    A caller who wrote `if finalize_generation(...):` instead of
    checking result["allOk"] would have silently treated a refused
    publication as a success. Demonstrates both directions: a failing
    call's result is falsy, a succeeding call's result is truthy -
    bool(result) now always agrees with result["allOk"]."""
    d = _tmp()
    try:
        root = d / "root"
        bad_id, bad_dir = ts.stage_generation(root)
        # Nothing written into bad_dir - guaranteed to fail verification.
        bad_result = ts.finalize_generation(root, bad_id)
        # A PLAIN dict has no __bool__ at all - Python falls back to
        # __len__, so any non-empty plain dict is unconditionally
        # truthy no matter its content. That is the exact defect: if
        # bad_result's own type had none, bool(bad_result) would be
        # True here regardless of allOk.
        returned_type_defines_bool = "__bool__" in type(bad_result).__dict__
        would_be_truthy_as_plain_dict = len(dict(bad_result)) > 0

        good_id, good_dir = ts.stage_generation(root)
        meta = _write_ch(good_dir, "a.tsv", [(0.0, 1)])
        ts.write_manifest(good_dir, [meta])
        env = _build_envelope_for_channels([meta])
        (good_dir / "envelope.json").write_text(json.dumps(env), encoding="utf-8")
        good_result = ts.finalize_generation(root, good_id)

        ok = (bad_result["allOk"] is False
              and bool(bad_result) is False
              and returned_type_defines_bool
              and would_be_truthy_as_plain_dict
              and good_result["allOk"] is True
              and bool(good_result) is True)
        report("G10b", "finalize_generation(): a FAILED generation's "
                      "result has allOk=False AND is itself falsy "
                      "(bool(result) is False) - not merely a non-empty, "
                      "unconditionally-truthy plain dict, which is what "
                      "this returned before the fix; a SUCCESSFUL "
                      "generation's result is both allOk=True and "
                      "truthy. `if finalize_generation(...):` is now "
                      "unambiguous on its own.", ok,
               f"bad_allOk={bad_result['allOk']} bool(bad)={bool(bad_result)} "
               f"good_allOk={good_result['allOk']} "
               f"bool(good)={bool(good_result)}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def g04b_verifier_rejects_hand_written_sentinel_timestamp():
    """GROK-E3.2-F04 (verifier side): write_channel_samples() already
    refuses to WRITE a MISSING/INVALID/non-finite timestamp (G04 covers
    that). This covers the other half the finding explicitly names -
    "in both writer and verifier" - a hand-written file (bypassing the
    writer) containing the literal token "missing" as a timestamp must
    still be caught by verify_dataset(), not accepted because it
    happens to decode without a Python exception."""
    d = _tmp()
    try:
        raw = b"missing\ts:ok\n"
        (d / "a.tsv").write_bytes(raw)
        import hashlib as _hashlib
        meta = {"file": "a.tsv", "sha256": _hashlib.sha256(raw).hexdigest(),
                "lines": 1, "bytes": len(raw)}
        ts.write_manifest(d, [{"id": "a", "valueType": "string",
                                "timestampType": "float", **meta}])
        result = ts.verify_dataset(d)
        ok = "malformedRecord" in result["channels"]["a"]["issues"]
        report("G04b", "verify_dataset: a hand-written record whose "
                      "timestamp token is the literal 'missing' "
                      "sentinel - never a real position in time - is "
                      "caught as malformedRecord by the verifier, "
                      "matching the writer's own refusal to ever "
                      "produce such a record", ok,
               result["channels"]["a"]["issues"])
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ------------------------------- GROK round 3: FINAL-01 through FINAL-08

def final01_mandatory_coverage_structure_required_for_publication():
    """GROK-E3.2-FINAL-01: a hand-crafted envelope with its "coverage"
    section removed ENTIRELY, and its content hash correctly
    recomputed over that tampered content, must not publish - a
    matching hash only proves the content is self-consistent, never
    that it is a complete, applicable envelope. verify_dataset(d)
    without require_envelope (standalone inspection) is unaffected by
    this - only publication (require_envelope=True) enforces it."""
    d = _tmp()
    try:
        meta = _write_ch(d, "a.tsv", [(0.0, 1)])
        ts.write_manifest(d, [meta])
        env = _build_envelope_for_channels([meta])
        del env["content"]["coverage"]
        env["runMetadata"]["contentHash"] = sha256_hex(canonical_bytes(env["content"]))
        (d / "envelope.json").write_text(json.dumps(env), encoding="utf-8")

        inspect_only = ts.verify_dataset(d, require_envelope=False)
        publish_gate = ts.verify_dataset(d, require_envelope=True)
        ok = (publish_gate["allOk"] is False
              and "missingMandatoryCoverage" in publish_gate["datasetIssues"])
        report("FINAL01", "verify_dataset: an envelope whose 'coverage' "
                      "section was removed entirely, with a correctly "
                      "recomputed content hash, fails PUBLICATION "
                      "(require_envelope=True) as "
                      "missingMandatoryCoverage - a correct hash over "
                      "tampered content is not the same as a complete, "
                      "applicable envelope", ok,
               f"inspect_only_allOk={inspect_only['allOk']} "
               f"publish_gate_issues={publish_gate['datasetIssues']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def final02_extraction_status_recomputed_and_checked():
    """GROK-E3.2-FINAL-02: expected=100, extracted=1, unknown=0, with
    extractionStatus hand-set to "complete" (a claim
    _extraction_status() itself would never produce from those counts -
    it would say "partial") and a correctly recomputed content hash,
    must be rejected as internally inconsistent."""
    d = _tmp()
    try:
        meta = _write_ch(d, "a.tsv", [(0.0, 1)])
        ts.write_manifest(d, [meta])
        item = CanonicalItem(id="a", level="channels", kind="channel-meta",
                              provenance="named",
                              meta={"samplesFile": meta["file"],
                                    "samplesSha256": meta["sha256"],
                                    "samplesLines": meta["lines"],
                                    "samplesBytes": meta["bytes"],
                                    "samplesValueType": meta["valueType"],
                                    "samplesTimestampType": meta["timestampType"],
                                    "clockIdentity": "unknown"})
        level_counts = {"samples": compute_coverage(
            {"samples": {"expected": 100, "extracted": 1, "unknown": 0}})["samples"]}
        env = build_envelope("synthetic-ts-adapter", "0.0.0-test", "0" * 64,
                              [item], {"samples": {"expected": 100,
                                                    "extracted": 1, "unknown": 0}})
        # Tamper with the already-computed, otherwise-honest envelope's
        # own claimed status, then re-sign the content hash over that
        # lie - exactly the attack this finding describes.
        env["content"]["extractionStatus"] = "complete"
        env["runMetadata"]["contentHash"] = sha256_hex(canonical_bytes(env["content"]))
        (d / "envelope.json").write_text(json.dumps(env), encoding="utf-8")
        result = ts.verify_dataset(d, require_envelope=True)
        ok = (result["allOk"] is False
              and "extractionStatusInconsistent" in result["datasetIssues"])
        report("FINAL02", "verify_dataset: an envelope hand-claiming "
                      "extractionStatus='complete' while its OWN "
                      "coverage (expected=100, extracted=1, unknown=0) "
                      "recomputes to 'partial' via the same "
                      "_extraction_status() build_envelope() itself "
                      "calls, is rejected as extractionStatusInconsistent",
               ok, result["datasetIssues"])
    finally:
        shutil.rmtree(d, ignore_errors=True)


def final03_channel_count_reconciled_against_actual_channels():
    """GROK-E3.2-FINAL-03: a dataset with exactly ONE real channel
    (one manifest entry, one envelope item) can hand-claim a "channels"
    coverage level with extracted=100 - this must be reconciled against
    the actual number of validly-identified manifest channels, not
    merely trusted. This is a PERSISTED-count check, not independent
    proof of source completeness - channel_sample_coverage()'s own
    expected/unknown (an upstream claim) is untouched by this."""
    d = _tmp()
    try:
        meta = _write_ch(d, "a.tsv", [(0.0, 1)])
        ts.write_manifest(d, [meta])
        env = _build_envelope_for_channels([meta])
        env["content"]["coverage"]["channels"] = {
            "expected": 100, "extracted": 100, "unknown": 0,
            "discovered": 100, "extractedOfExpected": 1.0}
        env["runMetadata"]["contentHash"] = sha256_hex(canonical_bytes(env["content"]))
        (d / "envelope.json").write_text(json.dumps(env), encoding="utf-8")
        result = ts.verify_dataset(d, require_envelope=True)
        ok = (result["allOk"] is False
              and "channelCountReconciliationMismatch" in result["datasetIssues"])
        report("FINAL03", "verify_dataset: a one-real-channel dataset "
                      "(one manifest entry, one envelope item) claiming "
                      "a 'channels' coverage level with extracted=100 "
                      "is caught as channelCountReconciliationMismatch "
                      "- reconciled against the actual count of "
                      "validly-identified manifest channels (1), not "
                      "merely trusted", ok, result["datasetIssues"])
    finally:
        shutil.rmtree(d, ignore_errors=True)


def final04_unhashable_channel_identifier_is_structured_not_a_crash():
    """GROK-E3.2-FINAL-04: a manifest channel whose id is an empty
    list (unhashable - cannot be used as a dict/set key) previously
    crashed verify_dataset() with an uncaught TypeError. Malformed
    structure must produce a STRUCTURED verification failure instead."""
    d = _tmp()
    try:
        meta = _write_ch(d, "a.tsv", [(0.0, 1)])
        manifest_payload = {
            "format": ts.SAMPLES_FORMAT, "formatVersion": ts.SAMPLES_FORMAT_VERSION,
            # **meta first, "id" overridden after - meta already has its
            # own (string) "id", which would otherwise win if it came
            # last in this literal.
            "channels": [{**meta, "id": []}],
        }
        (d / "manifest.json").write_text(
            json.dumps(manifest_payload), encoding="utf-8")
        raised = False
        try:
            result = ts.verify_dataset(d)
        except TypeError:
            raised = True
            result = None
        ok = (not raised and result is not None and result["allOk"] is False
              and "invalidChannelIdentifier" in result["datasetIssues"])
        report("FINAL04", "verify_dataset: a manifest channel whose id "
                      "is an empty list (unhashable) no longer raises "
                      "an uncaught TypeError - it is caught up front "
                      "and reported as invalidChannelIdentifier, a "
                      "structured verification failure", ok,
               f"raised_typeerror={raised} "
               f"result_issues={result['datasetIssues'] if result else None}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def final05_hard_links_to_the_same_file_are_caught_as_aliases():
    """GROK-E3.2-FINAL-05: two DIFFERENTLY-NAMED hard links to the same
    physical sample file must be caught as the same ambiguous file
    reference - resolve() does not follow a hard link back to one
    canonical name (unlike a symlink), so path-string comparison alone
    would see two distinct files. Falls back to a direct, structural
    check of _real_path_key() (confirming it took the stat-based,
    (st_dev, st_ino) identity path rather than the path-string
    fallback) if this filesystem/platform refuses to create a hard
    link, reported as PASS-FALLBACK, not a silently-passed ordinary
    PASS - same convention as T25's junction fallback."""
    d = _tmp()
    try:
        meta = ts.write_channel_samples(d / "real.tsv", [(0.0, 1)], "int", "float")
        try:
            os.link(d / "real.tsv", d / "linked.tsv")
            made_link = True
        except OSError:
            made_link = False

        if made_link:
            rejected = _raises(
                ValueError, ts.write_manifest, d,
                [{"id": "a", "file": "real.tsv", "valueType": "int",
                  "timestampType": "float", **meta},
                 {"id": "b", "file": "linked.tsv", "valueType": "int",
                  "timestampType": "float", **meta}])
            report("FINAL05", "write_manifest: 'real.tsv' and "
                          "'linked.tsv' - two actual hard links to the "
                          "ONE underlying file, confirmed via "
                          "os.link() - are caught as an ambiguous file "
                          "reference via (st_dev, st_ino) physical "
                          "identity, which path-string resolution "
                          "alone cannot see", rejected,
                   f"rejected={rejected}")
        else:
            key = ts._real_path_key(d, "real.tsv")
            took_stat_based_identity_path = (
                isinstance(key, tuple) and len(key) == 3 and key[0] == "inode")
            report("FINAL05", "write_manifest: this environment refused "
                          "to create a hard link (os.link failed), so "
                          "_real_path_key() is instead checked directly: "
                          "for an EXISTING file it must return the "
                          "stat-based (st_dev, st_ino) identity, not a "
                          "path-string fallback - confirming the "
                          "mechanism that would catch a hard-link alias "
                          "is active, though the stronger end-to-end "
                          "demonstration above could not run here",
                   took_stat_based_identity_path, f"key={key!r}",
                   status="PASS-FALLBACK" if took_stat_based_identity_path
                   else "FAIL")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def final06_limitations_cover_the_unexplained_shortfall_case():
    """GROK-E3.2-FINAL-06: expected=10, extracted=7, unknown=0 reads as
    "partial" (already correct), but _default_limitations() previously
    said NOTHING about why - none of its three existing branches
    (unknown>0, expected is None, extracted>expected) covered a plain
    shortfall with nothing counted as unknown. Now covered by its own
    line."""
    from adef.core.envelope import _default_limitations
    coverage = compute_coverage(
        {"a": {"expected": 10, "extracted": 7, "unknown": 0}})
    lims = _default_limitations(coverage)
    ok = (len(lims) == 1 and "7" in lims[0] and "10" in lims[0]
          and ("fewer" in lims[0] or "shortfall" in lims[0]))
    report("FINAL06", "_default_limitations: expected=10, extracted=7, "
                  "unknown=0 (a status of 'partial' with its own "
                  "unexplained shortfall) now produces exactly one "
                  "explanatory line naming both counts - previously "
                  "produced []", ok, lims)


def final07_nonfinite_values_get_their_own_quality_category():
    """GROK-E3.2-FINAL-07: value_quality_counts() previously reported
    NaN and Infinity as "valid" - neither a sentinel nor ordinary
    numeric data. They are NOT rejected at write time (a genuine,
    preserved sensor-fault reading, unlike a non-finite TIMESTAMP) -
    only their own quality accounting differs, consistently between
    the in-memory helper and the streaming, on-disk verifier, and
    structural completeness (allOk/extractionStatus) is untouched."""
    d = _tmp()
    try:
        samples = [(0.0, float("nan")), (1.0, float("inf")),
                   (2.0, float("-inf")), (3.0, 4.5)]
        in_memory = ts.value_quality_counts(samples)

        meta = ts.write_channel_samples(d / "a.tsv", samples, "float", "float")
        ts.write_manifest(d, [{"id": "a", "file": "a.tsv", "valueType": "float",
                               "timestampType": "float", **meta}])
        level_counts = {"samples": {"expected": 4, "extracted": 4, "unknown": 0}}
        item = CanonicalItem(id="a", level="channels", kind="channel-meta",
                              provenance="named",
                              meta={"samplesFile": "a.tsv",
                                    "samplesSha256": meta["sha256"],
                                    "samplesLines": meta["lines"],
                                    "samplesBytes": meta["bytes"],
                                    "samplesValueType": "float",
                                    "samplesTimestampType": "float",
                                    "clockIdentity": "unknown"})
        env = build_envelope("synthetic-ts-adapter", "0.0.0-test", "0" * 64,
                              [item], level_counts)
        (d / "envelope.json").write_text(json.dumps(env), encoding="utf-8")
        result = ts.verify_dataset(d, require_envelope=True)
        streamed = result["channels"]["a"]["valueQuality"]

        ok = (in_memory == {"valid": 1, "missing": 0, "invalid": 0,
                             "unspecified": 0, "nonFinite": 3}
              and streamed == in_memory
              and result["allOk"] is True
              and env["content"]["extractionStatus"] == "complete")
        report("FINAL07", "value_quality_counts() and the streaming "
                      "verifier agree: 3 of 4 values (NaN, +Inf, -Inf) "
                      "are tallied as 'nonFinite', not 'valid'; "
                      "structural completeness (allOk=True, "
                      "extractionStatus='complete') is completely "
                      "unaffected by this - the non-finite values are "
                      "preserved and still count as successfully "
                      "extracted samples", ok,
               f"in_memory={in_memory} streamed={streamed} "
               f"allOk={result['allOk']}")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def final08_record_without_trailing_lf_is_rejected():
    """GROK-E3.2-FINAL-08: write_channel_samples() terminates every
    record with "\\n", including the last - a hand-crafted file ending
    in `0\\t1` with NO trailing LF, whose manifest sha256/bytes/lines
    all correctly describe that exact byte sequence, must still be
    rejected as malformed - a matching hash only proves the bytes are
    what the manifest says, never that those bytes are a canonically-
    terminated record."""
    d = _tmp()
    try:
        raw = b"0\t1"  # no trailing LF - never what the writer produces
        (d / "a.tsv").write_bytes(raw)
        import hashlib as _hashlib
        meta = {"file": "a.tsv", "sha256": _hashlib.sha256(raw).hexdigest(),
                "lines": 1, "bytes": len(raw)}
        ts.write_manifest(d, [{"id": "a", "valueType": "int",
                                "timestampType": "float", **meta}])
        result = ts.verify_dataset(d)
        ok = ("malformedRecord" in result["channels"]["a"]["issues"]
              and "hashMismatch" not in result["channels"]["a"]["issues"]
              and "byteCountMismatch" not in result["channels"]["a"]["issues"])
        report("FINAL08", "verify_dataset: a hand-crafted file "
                      "'0\\t1' with NO trailing LF - whose manifest "
                      "sha256/bytes/lines all correctly describe "
                      "exactly those bytes - is still rejected as "
                      "malformedRecord: a correct hash/byte-count "
                      "match is not the same as a canonically-"
                      "terminated record", ok, result["channels"]["a"]["issues"])
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ------------------------------------------- E3.3-B: deferred E3.2 gaps

def _e33b_generation_with_tampered_content(mutate):
    """A clean, publishable one-channel generation whose envelope content
    is then mutated by `mutate(content)` and re-hashed, so the content hash
    stays self-consistent and only the malformed field is under test."""
    root = _tmp()
    gen_id, gen_dir = ts.stage_generation(root)
    meta = ts.write_channel_samples(gen_dir / "c.tsv", [(0, 1), (1, 2)],
                                    "int", "int")
    chan = {"id": "c", "file": "c.tsv", "valueType": "int",
            "timestampType": "int", **meta}
    ts.write_manifest(gen_dir, [chan])
    env = _build_envelope_for_channels([chan])
    mutate(env["content"])
    env["runMetadata"]["contentHash"] = sha256_hex(canonical_bytes(env["content"]))
    (gen_dir / "envelope.json").write_text(json.dumps(env), encoding="utf-8")
    return root, gen_id, gen_dir


def _e33b_check(test_id, label, mutate, expected_issue, where="dataset"):
    root, gen_id, gen_dir = _e33b_generation_with_tampered_content(mutate)
    try:
        try:
            result = ts.verify_dataset(gen_dir, require_envelope=True)
            raised = None
        except Exception as e:  # the defect: an uncaught exception
            result, raised = None, type(e).__name__
        try:
            fin = ts.finalize_generation(root, gen_id)
            fin_raised = None
        except Exception as e:
            fin, fin_raised = None, type(e).__name__
        if result is not None and where == "dataset":
            found = expected_issue in result["datasetIssues"]
        elif result is not None:
            found = expected_issue in result["channels"].get("c", {}).get("issues", [])
        else:
            found = False
        ok = (raised is None and fin_raised is None and found
              and result["allOk"] is False and fin["allOk"] is False
              and ts.current_generation(root) is None)
        report(test_id, label, ok,
               f"raised={raised} finalize_raised={fin_raised} "
               f"issue_found={found} allOk={None if result is None else result['allOk']} "
               f"published={ts.current_generation(root)}")
    finally:
        shutil.rmtree(root, ignore_errors=True)


def e33b01_empty_samples_coverage_level_is_structured():
    _e33b_check(
        "E33B-01", "deferred gap 1: content.coverage.samples == {} yields a "
                   "structured failure (malformedCoverageLevel), not KeyError, "
                   "and is not published",
        lambda c: c["coverage"].__setitem__("samples", {}),
        "malformedCoverageLevel:samples")


def e33b02_non_dict_channel_meta_is_structured():
    def mutate(c):
        for it in c["items"]:
            it["meta"] = 7
    _e33b_check(
        "E33B-02", "deferred gap 2: an integer channel item 'meta' yields a "
                   "structured channel failure (invalidChannelMetadata), not "
                   "TypeError, and is not published",
        mutate, "invalidChannelMetadata", where="channel")


def e33b03_non_dict_embedded_calibration_is_structured():
    _e33b_check(
        "E33B-03", "deferred gap 3: content.embeddedCalibration == True "
                   "yields a structured failure "
                   "(malformedEmbeddedCalibrationReference), not "
                   "AttributeError, and is not published",
        lambda c: c.__setitem__("embeddedCalibration", True),
        "malformedEmbeddedCalibrationReference")


def main():
    tests = [
        t01_exact_match_is_coverage_complete,
        t02_equal_and_opposite_channel_discrepancy_stays_unknown,
        t03_f08_unknown_denominator_never_counted_as_not_extracted,
        t04_invalid_coverage_inputs_rejected,
        t05_f08_integration_partial_status_and_matching_warning,
        t06_type_preserving_serialization,
        t07_non_finite_values_independently,
        t08_f03_missing_invalid_and_null_are_three_distinct_tokens,
        t09_f04_string_serialization_reversible_including_reserved_lookalikes,
        t10_f02_adjacent_integer_timestamps_above_2pow53_stay_distinct,
        t11_f02_float_timestamps_and_type_validation,
        t12_write_preserves_order_duplicates_and_async_vs_sync_timing,
        t13_deterministic_serialization_and_hash,
        t14_manifest_rejects_duplicate_id_at_write_time,
        t15_manifest_rejects_unsafe_relative_path,
        t16_f06_manifest_rejects_ambiguous_file_reference,
        t17_f06_manifest_rejects_unrecognised_types,
        t18_verifier_catches_missing_hash_byte_and_sample_count_mismatches,
        t19_f06_verifier_catches_malformed_record_structure,
        t20_verifier_rejects_unsupported_format_version,
        t21_f06_verifier_rejects_wrong_format_identifier,
        t22_verifier_catches_hand_crafted_duplicate_and_unsafe_entries,
        t23_f06_verifier_catches_duplicate_identifier_in_envelope,
        t24_f06_verifier_catches_ambiguous_file_reference_hand_crafted,
        t25_f07_path_containment_resolved_against_junction_escape,
        t26_f07_malformed_pointer_content_rejected,
        t27_verifier_catches_envelope_manifest_disagreement,
        t28_f05_verifier_recomputes_primary_envelope_hash,
        t29_f05_embedded_calibration_tamper_with_stale_self_hash_detected,
        t30_f01_publish_refuses_unverified_generation_no_bypass,
        t31_f01_publish_requires_envelope_always,
        t32_full_integration_write_manifest_publish_verify,
        t33_interrupted_regeneration_preserves_previous_generation,
        t34_dataset_relocation_and_subsequent_verification,
        t35_structured_telemetry_via_the_same_generic_primitives,
        t36_referenced_calibration_artifact_integrity_clean_case,
        t37_clock_identity_is_session_specific_not_date_alone,
        t38_f09_streaming_scan_correct_on_a_large_file,
        t39_atomic_replace_actually_works_on_this_platform,
        g01_binds_all_relevant_sample_metadata_not_only_file_and_hash,
        g02_reconciles_persisted_counts_with_reported_extraction,
        g04_timestamp_validity_rejects_non_finite_and_sentinels,
        g06_physical_file_identity_catches_path_aliases,
        g07_generic_channel_metadata_validated_and_unknown_fields_preserved,
        g07b_channel_metadata_wired_into_verify_dataset,
        g09_detects_unexpected_file_in_generation_directory,
        g10_publish_outcome_always_unambiguous,
        g11_value_quality_independent_of_structural_completeness,
        g01b_changing_valuetype_or_timestamptype_alone_is_caught,
        g03_rejects_non_canonical_numeric_tokens,
        g03b_verifier_catches_non_canonical_token_in_a_hand_crafted_file,
        g05_rejects_integer_to_float_precision_loss,
        g07c_clock_identity_mandatory_but_unknown_is_explicitly_representable,
        g10b_finalize_generation_result_is_falsy_on_failure,
        g04b_verifier_rejects_hand_written_sentinel_timestamp,
        final01_mandatory_coverage_structure_required_for_publication,
        final02_extraction_status_recomputed_and_checked,
        final03_channel_count_reconciled_against_actual_channels,
        final04_unhashable_channel_identifier_is_structured_not_a_crash,
        final05_hard_links_to_the_same_file_are_caught_as_aliases,
        final06_limitations_cover_the_unexplained_shortfall_case,
        final07_nonfinite_values_get_their_own_quality_category,
        final08_record_without_trailing_lf_is_rejected,
        e33b01_empty_samples_coverage_level_is_structured,
        e33b02_non_dict_channel_meta_is_structured,
        e33b03_non_dict_embedded_calibration_is_structured,
    ]
    for t in tests:
        t()

    print("\n----- summary -----")
    for tid, label, status, _ in RESULTS:
        print(f"{tid}: {status}")
    failed = [tid for tid, _, status, _ in RESULTS
              if status not in ("PASS", "PASS-FALLBACK")]
    passed_count = len(RESULTS) - len(failed)
    print(f"\n{passed_count}/{len(RESULTS)} tests passed. "
          f"Failed: {failed or 'none'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
