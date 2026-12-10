#!/usr/bin/env python3
"""E3.4-A — standalone AiM .xrk validation tool (independent raw reader).

Not part of ADEF: nothing under adef/ imports this module. Since 0.3.0
(E3.4-B) the byte reader itself -- container grammar, definitions,
DECODE_SUPPORT, the walk and the repeated-run rule -- lives in
adef/adapters/aim_xrk_reader.py and is imported here, so the evidence and
the production adapter decode with ONE implementation. What stays
independent of it: the vendor DLL dump comparison, the Garage comparison,
and `reconcile`, which re-reads every published sample straight from the
source bytes at its published record offset with its own minimal decoder.
Standard library only. It reads a recording read-only and writes
machine-readable evidence JSON.

What it does, per recording:

* byte accounting (E3.4-A-C01): one sequential walk over the WHOLE file that
  assigns every byte to exactly one span -- a framed container block, a framed
  sample record, a verified repeated-copy span, or an unknown span -- and
  proves the spans are contiguous, non-overlapping and sum to the file size.
  Recognising a frame says nothing about what its contents mean.
* decoding: a separately reported step applying a stated rule to each
  recognised record; a frame with no rule is "recognised, not decoded".
* native time structure (C03): per-channel native integer timestamps exactly
  as stored; intervals, duplicates, non-monotonic steps and gaps are counted,
  never smoothed. No common grid, no invented rate.
* Garage comparison: the pinned, unmodified Garage parser's output against
  this reader, sample by sample (Garage is imported read-only; no bytecode is
  written into the snapshot).
* DLL comparison (C02): against a dump written by tools/aim_xrk_dll_reference.py
  (a separate tool); identity, time basis, origin and native/derived status
  are established before any value agreement is claimed.

GPS privacy (GOVERNANCE A.6/A.9, E3.4-A-C05): no coordinate value, derived or
raw, and no route, is ever written to evidence by this tool -- only counts,
intervals, distances, comparison statistics and hashes. Free-text session
metadata that can name a person is redacted (length only).

Usage:
  python -I -B tools/aim_xrk_validation.py account   <xrk> <out.json>
  python -I -B tools/aim_xrk_validation.py garage    <xrk> <garage_dir> <out.json>
  python -I -B tools/aim_xrk_validation.py dll       <xrk> <dll_dump_dir> <out.json>
  python -I -B tools/aim_xrk_validation.py verdicts  <evidence_dir>
  python -I -B tools/aim_xrk_validation.py provenance <out.json> <evidence_dir>...
  python -I -B tools/aim_xrk_validation.py reconcile <xrk> <dataset_root> <dll_dump_dir>
                                                     <accepted_evidence_dir> <out.json>
"""
import array
import collections
import hashlib
import importlib.util
import json
import math
import os
import statistics
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adef.adapters.aim_xrk_reader import (  # noqa: E402  (the shared reader)
    APPROVED_REPEAT_EXCLUSIONS, DECODE_SUPPORT, MIN_FULL_COPIES, REDACT_TAGS,
    REPEAT_PERIOD, TEXT_TAGS, Walk, _chs_fields, _containers, _f32, _num,
    _triples, definitions, find_repeat_run, read, repeat_decision)

TOOL_VERSION = "0.7.0"   # E3.4-C F02: source-bound suspected codes + validity reconciliation (0.6.0: r2 F01/F03/F07/F08)
# 0.5.0 E3.4-C: T-01 GPS u32 re-read, T-02 lap-consensus origin, T-03 gear-label view
DTYPE_FLOAT16 = 20             # Garage's confirmed rule; restated, not imported



# --------------------------------------------------------------------------
# helpers

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def _interval_stats(ts):
    """Native interval structure of an integer timestamp sequence."""
    out = {"count": len(ts)}
    if not ts:
        return out
    out["first"], out["last"] = ts[0], ts[-1]
    if len(ts) < 2:
        return out
    d = [b - a for a, b in zip(ts, ts[1:])]
    pos = [x for x in d if x > 0]
    out["duplicates"] = sum(1 for x in d if x == 0)
    out["nonMonotonic"] = sum(1 for x in d if x < 0)
    out["intervalMin"] = min(d)
    out["intervalMax"] = max(d)
    if pos:
        med = statistics.median(pos)
        out["intervalMedianPositive"] = med
        out["gapsOver2xMedian"] = sum(1 for x in pos if x > 2 * med)
    hist = collections.Counter(d)
    out["distinctIntervals"] = len(hist)
    out["topIntervals"] = [[k, v] for k, v in hist.most_common(5)]
    return out


def _seq_hash(pairs):
    """sha256 over the canonical (timestamp, value) sequence -- lets two
    readers be compared without writing the values themselves."""
    h = hashlib.sha256()
    for t, v in pairs:
        h.update(f"{t}\t{_num(v)}\n".encode())
    return h.hexdigest()


# --------------------------------------------------------------------------
# header: channel table and stream groups

def channel_table(data):
    return definitions(data)[0]


def group_table(data):
    return definitions(data)[1]


# --------------------------------------------------------------------------
# per-recording evidence

def gps_summary(fixes, laps_windows):
    """Aggregates only. No coordinate, raw or derived, leaves this function."""
    if not fixes:
        return {"fixes": 0}
    t = [f[0] & 0xFFFFFFFF for f in fixes]
    sats = [struct.pack("<14i", *f)[51] for f in fixes]   # byte 51: matches the DLL's raw N Satellites on every fix (E3.4-A)
    sp = [math.sqrt(f[8] ** 2 + f[9] ** 2 + f[10] ** 2) / 100.0 for f in fixes]
    path = 0.0
    for a, b in zip(fixes, fixes[1:]):
        path += math.sqrt((b[4] - a[4]) ** 2 + (b[5] - a[5]) ** 2 + (b[6] - a[6]) ** 2) / 100.0
    inside = sum(1 for x in t if any(s <= x < e for s, e in laps_windows))
    return {
        "fixes": len(fixes),
        "loggerTime": _interval_stats(t),
        "satellitesMinMax": [min(sats), max(sats)],
        "speedMaxMs": round(max(sp), 3),
        "pathLengthM": round(path, 1),
        "fixesWithinLapWindows": inside,
        "fixesOutsideLapWindows": len(fixes) - inside,
        "constantZeroFields": [o for o, i in ((8, 2), (52, 13)) if all(f[i] == 0 for f in fixes)],
        "rawFieldsSha256": hashlib.sha256(
            b"".join(struct.pack("<14i", *f) for f in fixes)).hexdigest(),
        "note": "aggregates only; coordinates withheld (GOVERNANCE A.9)",
    }


def build(path):
    data = open(path, "rb").read()
    r = read(data, sha256_file(path))
    chans, groups, defrep, w = r["chans"], r["groups"], r["definitions"], r["walk"]
    acc = r["accounting"]
    # lap payload: u16, u16 lap number, u32 duration ms (+4), u32 (+8),
    # u32 (+12), u32 lap end on the logger clock (+16). +4/+16 are checked
    # against each other here (end[k] - duration[k] == end[k-1]) and against
    # the DLL's get_lap_info; +0, +8 and +12 are not interpreted.
    laps = [{"field0": a, "lap": b, "durationMs": c, "field8": e, "field12": f2,
             "endMs": f3} for (a, b, c, e, f2, f3) in w.laps]
    for k in range(1, len(laps)):
        laps[k]["startEqualsPreviousEnd"] = (
            laps[k]["endMs"] - laps[k]["durationMs"] == laps[k - 1]["endMs"])
    windows = [(l["endMs"] - l["durationMs"], l["endMs"]) for l in laps]
    per = []
    member_of = {m: g for g, ms in groups.items() for m in ms}
    for c in chans:
        smp = w.samples.get(("ch", c["index"]), [])
        ts = [t for t, _ in smp]
        vals = [v for _, v in smp]
        kind = ("(G" if c["index"] in member_of else None)
        nonfinite = sum(1 for v in vals if isinstance(v, float) and not math.isfinite(v))
        distinct = len(set(map(_num, vals)))
        per.append({
            "index": c["index"], "short": c["short"], "name": c["name"],
            "dtype": c["dtype"], "width": c["width"], "acq": c["acq"],
            "periodField": c["periodField"], "declaredSamples": c["declaredSamples"],
            "streamGroup": member_of.get(c["index"]),
            "samples": len(smp),
            "batchRecords": w.batches.get(c["index"], 0),
            "framedNotDecodedRecords": w.undecoded_ch.get(c["index"], 0),
            "lossyValuesRefused": w.lossy.get(c["index"], 0),
            "recordKinds": dict(w.ch_kinds.get(c["index"], {})),
            "decodeRule": sorted({f"{k} dtype {c['dtype']} width {c['width']}: "
                                  f"{DECODE_SUPPORT.get((k, c['dtype'], c['width']), 'unsupported')}"
                                  for k in set(w.ch_kinds.get(c["index"], {}))
                                  | set(w.undecoded_kinds.get(c["index"], {}))}) or None,
            "definitionStatus": c["definitionStatus"],
            "time": _interval_stats(ts),
            "distinctValues": distinct,
            "constant": distinct == 1 if smp else None,
            "nonFinite": nonfinite,
            "stateLabels": w.state_labels.get(c["index"]),
            "sequenceSha256": _seq_hash(smp) if smp else None,
        })
    meta = []
    for pos, tag, txt in w.meta:
        if tag in TEXT_TAGS:
            meta.append({"offset": pos, "tag": tag, "text": txt})
        else:
            meta.append({"offset": pos, "tag": tag, "redacted": True, "length": len(txt)})
    return data, chans, groups, w, {
        "tool": "aim_xrk_validation", "toolVersion": TOOL_VERSION,
        "file": os.path.basename(path), "sha256": sha256_file(path),
        "accounting": acc,
        "channelTable": {"count": len(chans), "groups": {str(k): v for k, v in groups.items()}},
        "definitions": defrep,
        "channels": per,
        "laps": laps,
        "gps": gps_summary(w.gps, windows),
        "metadata": meta,
    }


# --------------------------------------------------------------------------
# Garage comparison

def load_garage(garage_dir):
    sys.dont_write_bytecode = True
    p = os.path.join(garage_dir, "parsers", "aim_xrk.py")
    spec = importlib.util.spec_from_file_location("garage_aim_xrk", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, sha256_file(p)


def compare_garage(path, garage_dir):
    data, chans, groups, w, ev = build(path)
    g, gsha = load_garage(garage_dir)
    log = g.parse_log(path)
    gdata = g._load(path)
    gs = g.samples(gdata, log)
    gt = g.sample_times(gdata, log)
    gstream = g.stream(gdata, log)
    ggps = g.gps(gdata)
    out = {"garageParserSha256": gsha, "garageChannels": len(log["channels"]),
           "garageLaps": [l["duration_ms"] for l in log["laps"]],
           "garageLoadedBytes": len(gdata), "fileBytes": len(data)}
    rows = []
    gstream_by_idx = {}
    gtab = g.group_table(gdata)
    for s in gstream:
        idxs = gtab.get(s["group"])
        if idxs and s["slot"] < len(idxs):
            gstream_by_idx[idxs[s["slot"]]] = s
    for c in chans:
        i = c["index"]
        mine = w.samples.get(("ch", i), [])
        if i in gstream_by_idx:
            s = gstream_by_idx[i]
            theirs = list(zip(s["times"], s["values"]))
            route = "stream()"
        else:
            theirs = list(zip(gt.get(i, []), gs.get(i, [])))
            route = "samples()/sample_times()"
        same_vals = [_num(v) for _, v in mine] == [_num(v) for _, v in theirs]
        same_ts = [t for t, _ in mine] == [t for t, _ in theirs]
        row = {"index": i, "name": c["name"], "route": route,
               "raw": len(mine), "garage": len(theirs),
               "valuesIdentical": same_vals, "timestampsIdentical": same_ts}
        if not (same_vals and same_ts):
            # multiset of exact (timestamp, value) pairs present in both
            ca = collections.Counter((t, _num(v)) for t, v in mine)
            cb = collections.Counter((t, _num(v)) for t, v in theirs)
            common = sum((ca & cb).values())
            row["pairsInBoth"] = common
            row["rawOnlyPairs"] = len(mine) - common
            row["garageOnlyPairs"] = len(theirs) - common
        if not same_ts and mine and theirs and len(mine) == len(theirs):
            row["timestampMismatches"] = sum(1 for a, b in zip(mine, theirs) if a[0] != b[0])
        rows.append(row)
    out["channels"] = rows
    out["gps"] = {"garageFixes": len(ggps), "rawFixes": len(w.gps),
                  "rawFieldsIdentical": [tuple(f["raw"][n] for n in (
                      "t_ms", "tow_ms", "zero_1", "week_word", "ecef_x_cm", "ecef_y_cm",
                      "ecef_z_cm", "satellites", "ecef_vx_cms", "ecef_vy_cms",
                      "ecef_vz_cms", "unknown_44", "unknown_48", "zero_2"))
                      for f in ggps] == [tuple(f) for f in w.gps]}
    out["sessionUtc"] = str(g.session_utc(gdata)) if ggps else None
    return ev, out


# --------------------------------------------------------------------------
# DLL comparison (C02)

def _read_dump(dump_dir):
    idx = json.load(open(os.path.join(dump_dir, "index.json")))

    def arr(name):
        a = array.array("d")
        with open(os.path.join(dump_dir, name), "rb") as f:
            a.frombytes(f.read())
        return a
    return idx, arr


def _norm(s):
    return s.replace("_", " ")


def _f32r(x):
    """x rounded to the nearest float32 (the DLL's own storage precision)."""
    try:
        return struct.unpack("<f", struct.pack("<f", x))[0]
    except OverflowError:
        return x


_BASE = [("identity", lambda a: float(a)), ("/1000", lambda a: float(a) / 1000.0),
         ("*1000", lambda a: float(a) * 1000.0), ("/100", lambda a: float(a) / 100.0),
         ("*0.01", lambda a: float(a) * 0.01), ("/10", lambda a: float(a) / 10.0),
         ("*10", lambda a: float(a) * 10.0), ("*0.1", lambda a: float(a) * 0.1),
         # float32 arithmetic: f32(f32(a) * f32(0.001)); exact emulation, since
         # the float64 product of two float32 values is exact before rounding
         ("*0.001 in float32", lambda a: _f32r(_f32r(float(a)) * _f32r(0.001)))]
# (label, function) -- each tested exactly over every pair, never fitted. The
# "->f32" variants mean: the DLL value equals the float32 rounding of the
# converted raw value, i.e. the conversion followed by float32 storage.
CONVERSIONS = _BASE + [(l + "->f32", (lambda f: lambda a: _f32r(f(a)))(f)) for l, f in _BASE]
# E3.4-C r2 (F01, F07): the scale each conversion applies. Two conversions of
# one scale are the same claim; agreement that holds under conversions of more
# than one scale (e.g. on constant zeros) does not establish any of them.
SCALE_OF = {"identity": 1.0, "/1000": 1e-3, "*1000": 1e3, "/100": 1e-2, "*0.01": 1e-2,
            "/10": 1e-1, "*10": 10.0, "*0.1": 1e-1, "*0.001 in float32": 1e-3}
# keys added in tool 0.6.0; evidence written by earlier versions lacks them, so
# reconcile() leaves them out when it compares new rows with accepted ones
ADDED_0_6 = ("valueEvidence", "finiteRecordedDistinct", "finiteRecordedNonzeroDistinct",
             "scalesAlsoExact", "discriminatesConversion", "vendorClockAlignment",
             "suspectedCodes", "suspectedCodesNote")   # the last two: tool 0.7.0 (F02)


def _scale(label):
    return SCALE_OF[label[:-5] if label.endswith("->f32") else label]


def _strip_0_6(x):
    if isinstance(x, dict):
        return {k: _strip_0_6(v) for k, v in x.items() if k not in ADDED_0_6}
    if isinstance(x, list):
        return [_strip_0_6(v) for v in x]
    return x
TIME_TOL_MS = 1e-6   # a DLL float64 time maps to integer ms k iff |t*1000 - k| <= this


def _ms(t):
    k = round(t * 1000.0)
    return k if abs(t * 1000.0 - k) <= TIME_TOL_MS else None


def _value_agreement(pairs):
    """Agreement of (raw, dll) pairs by NUMERICAL equality (Python float ==
    after the stated conversion) -- not bit equality; bit-identical pairs are
    counted separately. Pairs with a non-finite value on either side are
    accounted apart and never counted as measurement agreement (F05). The
    first conversion under which every finite pair is equal is reported;
    otherwise statistics under the conversion with most equal pairs."""
    pairs = [(a, b) for a, b in pairs if a is not None]
    fin, nonfin = [], collections.Counter()
    for a, b in pairs:
        fa = float(a)
        if math.isfinite(fa) and math.isfinite(b):
            fin.append((a, b))
        elif math.isnan(fa) and math.isnan(b):
            nonfin["bothNaN (not a measurement)"] += 1
        elif fa == b:
            nonfin["sameInfinity (not a measurement)"] += 1
        else:
            nonfin["mismatch"] += 1
    out = {"compared": len(fin), "equality": "numerical (float ==), not bitwise",
           "nonFinitePairs": dict(nonfin)}
    # E3.4-C r2 (F01): what the compared values can show at all
    dist = {float(a) for a, _ in fin}
    out["finiteRecordedDistinct"] = len(dist)
    out["finiteRecordedNonzeroDistinct"] = sum(1 for x in dist if x != 0.0)
    out["valueEvidence"] = ("all non-finite" if not fin and nonfin else
                            "no comparable pairs" if not fin else
                            "constant zero" if dist == {0.0} else
                            "constant nonzero" if len(dist) == 1 else "varying finite")
    out["discriminatesConversion"] = False
    if not fin:
        out["exact"] = 0
        return out

    def bits(x):
        return struct.pack("<d", float(x))
    for label, f in CONVERSIONS:
        if all(f(a) == b for a, b in fin):
            scales = sorted({_scale(lb) for lb, g in CONVERSIONS if all(g(a) == b for a, b in fin)})
            out.update({"exact": len(fin), "conversion": label,
                        "bitIdentical": sum(1 for a, b in fin if bits(f(a)) == bits(b)),
                        "scalesAlsoExact": scales,
                        # F07: one scale only, from >= 2 distinct finite values
                        # of which at least one is nonzero
                        "discriminatesConversion": (len(scales) == 1 and len(dist) >= 2
                                                    and out["finiteRecordedNonzeroDistinct"] >= 1)})
            return out
    best = None
    for label, f in CONVERSIONS:
        n = sum(1 for a, b in fin if f(a) == b)
        if best is None or n > best[1]:
            best = (label, n)
    label, n = best
    f = dict(CONVERSIONS)[label]
    diffs = [abs(f(a) - b) for a, b in fin if f(a) != b]
    rel = [abs(f(a) - b) / abs(b) for a, b in fin if f(a) != b and b != 0]
    out.update({"exact": n, "conversion": label, "disagree": len(fin) - n,
                "maxAbsDiff": max(diffs) if diffs else None,
                "maxRelDiff": max(rel) if rel else None})
    return out


CLS_NATIVE = "native timestamp and value correspondence"
CLS_NATIVE_PARTIAL = "native timestamp correspondence, partial"
CLS_RECORD_ORDER = "record-order correspondence; DLL-synthesised in-record times"
CLS_UNRESOLVED = "unresolved sample correspondence"
CLS_SECONDARY = "secondary (DLL times not all native)"


#: E3.4-C F02 (approved proposal v2 §5.3): the values the vendor reference
#: displays in place of a recorded code it does not treat as a measurement
#: (REPORT.md §48: 0 and -10). Used ONLY to read the vendor side of a
#: comparison - never to classify a recorded value by itself.
VENDOR_SUBSTITUTION_VALUES = (0.0, -10.0)


def _finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _suspected_codes(mine, paired, recids, ords, cls, raw_unm, dll_unm):
    """E3.4-C F02 (S03, S04): the recorded codes of one channel that the
    vendor reference consistently substitutes, with every classified row
    bound to its source identity [record offset, ordinal]. Returns
    (codes, note); codes is [] unless the evidence is non-vacuous:

      - the correspondence is native or record-order (never secondary,
        unresolved or a vendor re-pairing);
      - every finite pair whose recorded value is a code disagrees, all
        with ONE vendor value that is one of VENDOR_SUBSTITUTION_VALUES
        (0, -10) and that no known conversion scale (SCALE_OF) produces
        from the code - so a scaled channel is never read as sentinels;
      - any other disagreement refuses the channel, so every other finite
        pair is exact; and the channel is constant at the code or agrees
        exactly on >= 2 other distinct values;
      - the caller excludes channels to which the vendor applies an
        interpretation (VENDOR_KEYS: label, gear, compact-set rotation).

    Substituted rows are the code's paired rows; a row holding the code
    that the vendor did not pair is listed separately (unassessed). No
    global numerical rule: a code exists only in this channel's evidence."""
    if cls not in (CLS_NATIVE, CLS_RECORD_ORDER, CLS_NATIVE_PARTIAL):
        return [], None
    if len(recids) != len(mine) or len(ords) != len(mine):
        return [], "no per-sample record identity"
    by_code = collections.defaultdict(list)
    exact_other = n_nonfinite = 0
    exact_values = set()
    for i, b in paired.items():
        a = mine[i][1]
        if not (_finite(a) and _finite(b)):
            n_nonfinite += 1
            continue
        if a == b:
            exact_other += 1
            exact_values.add(a)
        else:
            by_code[a].append((i, b))
    if not by_code:
        return [], None
    # non-vacuous (S03): either the channel holds only the code (constant at
    # it), or its other values vary AND agree exactly - a channel where
    # every pair disagrees is a conversion, never a set of codes
    recorded = {v for _t, v in mine if _finite(v)}
    if not (len(recorded) == 1 or len(exact_values) >= 2):
        return [], (f"no exact agreement on >= 2 other distinct values "
                    f"({len(exact_values)}) and not constant: disagreement is not "
                    f"attributable to codes")
    codes = []
    for code, lst in sorted(by_code.items()):
        vend = {b for _, b in lst}
        exact_at = sum(1 for i, b in paired.items() if mine[i][1] == code and b == code)
        if len(vend) != 1 or exact_at:
            return [], (f"recorded value {code!r} is not substituted consistently "
                        f"(vendor values {sorted(vend)[:4]}, {exact_at} exact pair(s))")
        s_ = next(iter(vend))
        if s_ not in VENDOR_SUBSTITUTION_VALUES:
            return [], (f"recorded {code!r} -> vendor {s_!r}: not one of the vendor's "
                        f"substitution values {VENDOR_SUBSTITUTION_VALUES}")
        if any(abs(code * k - s_) <= 1e-6 * max(1.0, abs(s_)) or _f32r(code * k) == s_
               for k in SCALE_OF.values()):
            return [], (f"recorded {code!r} -> vendor {s_!r} is explained by a known "
                        f"conversion scale: not a substitution")
        sub = sorted(i for i, _ in lst)
        unm = [i for i in range(len(mine)) if i not in paired and mine[i][1] == code]
        codes.append({
            "code": code, "vendorValue": s_, "pairsAtCode": len(sub),
            "substitutedRows": [[recids[i], ords[i]] for i in sub],
            "unmatchedRowsAtCode": [[recids[i], ords[i]] for i in unm],
            "exactOtherPairs": exact_other, "nonFinitePairs": n_nonfinite,
            "comparedPairs": len(paired), "rawUnmatched": raw_unm,
            "dllUnmatched": dll_unm, "correspondence": cls})
    ids = [tuple(x) for c_ in codes for x in c_["substitutedRows"] + c_["unmatchedRowsAtCode"]]
    if len(ids) != len(set(ids)):
        return [], "source identities of the code rows are not unique"
    return codes, None


def _row_suspected_codes(row, mine, paired, recids, ords):
    """E3.4-C F02 vendor-interpretation exclusion: a comparison row to which
    the vendor applies an interpretation of the stored value (any
    VENDOR_KEYS entry: label-as-number, gear label, compact-set rotation)
    gets no suspected code, whatever _suspected_codes() would derive - the
    disagreement is a transformation, not a substitution. Otherwise the
    row's codes come from _suspected_codes()."""
    if any(k in row for k in VENDOR_KEYS):
        return [], ("vendor interpretation applies: disagreement is a "
                    "transformation, not a substitution")
    return _suspected_codes(mine, paired, recids, ords, row["comparison"],
                            row.get("rawUnmatched"), row.get("dllUnmatched"))


def compact_rotation_agreement(sets_, dms, v, origin, per):
    """One-to-one test of the compact-set rotation hypothesis. sets_ is a list
    of [set timestamp, [stored values]]; dms the DLL times in integer ms (or
    None); v the DLL values. Each hypothesised (timestamp) takes the first
    unused DLL sample at exactly that timestamp, if any."""
    q = collections.defaultdict(collections.deque)
    for j, k in enumerate(dms):
        if k is not None:
            q[k + origin].append(j)
    hyp = collections.Counter()
    pairs, raw_un = [], 0
    for tt, vals in sets_:
        for i_, a in enumerate(vals[1:] + vals[:1]):
            k_ = tt + i_ * per
            hyp[k_] += 1
            if q.get(k_):
                pairs.append((a, v[q[k_].popleft()]))
            else:
                raw_un += 1
    out = _value_agreement(pairs)
    out["pairs"] = len(pairs)
    out["rawSamplesWithoutDllSample"] = raw_un
    out["dllSamplesUnused"] = len(v) - len(pairs)
    out["hypothesisedTimestampCollisions"] = sum(n - 1 for n in hyp.values() if n > 1)
    out["setSizes"] = dict(sorted(collections.Counter(str(len(x[1])) for x in sets_).items()))
    out["status"] = "vendor interpretation; recorded order is the stored order"
    return out


def compare_dll(path, dump_dir, built=None):
    data, chans, groups, w, ev = built or build(path)
    idx, arr = _read_dump(dump_dir)
    res = {"dllLibrary": [idx.get("libraryDate"), idx.get("libraryTime")]}

    # 1. time origin, from laps: raw lap k starts at endMs - durationMs on the
    #    logger clock; the DLL reports lap starts in seconds from lap 1.
    raw_laps = ev["laps"]
    dll_laps = idx.get("laps", [])
    origin = raw_laps[0]["endMs"] - raw_laps[0]["durationMs"] if raw_laps else None
    # E3.4-C T-02: the lap-1 rule (E3.4-A) is a hypothesis that held on both
    # acceptance recordings. On another recording (V11) the DLL reports lap 1
    # at 0 s while every later lap start sits at (raw start - 1 ms): its time
    # origin is not the lap-1 start. Where the DLL's starts of laps 2..n ALL
    # give one and the same origin (raw start - DLL start) and it differs from
    # the lap-1 start, that measured origin is used and disclosed; otherwise
    # the accepted rule stands unchanged (and so does this output). Either way
    # the origin stays a hypothesis that every channel must then reproduce on
    # native timestamps before any correspondence is claimed.
    consensus = sorted({(raw_laps[k]["endMs"] - raw_laps[k]["durationMs"]) - _ms(dl["start"])
                        for k, dl in enumerate(dll_laps)
                        if 1 <= k < len(raw_laps) and _ms(dl["start"]) is not None})
    lap1_origin = origin
    # E3.4-C r2 (F03): a consensus resting on one lap is not a consensus; at
    # least two DLL laps (2..n) paired with recorded LAP blocks must agree
    n_cons = sum(1 for k, dl in enumerate(dll_laps)
                 if 1 <= k < len(raw_laps) and _ms(dl["start"]) is not None)
    origin_from_consensus = (len(consensus) == 1 and origin is not None
                             and consensus[0] != origin and n_cons >= 2)
    if origin_from_consensus:
        origin = consensus[0]
    lap_rows = []
    for k, dl in enumerate(dll_laps):
        row = {"lap": k + 1, "dllStart": dl["start"], "dllDuration": dl["duration"]}
        if k < len(raw_laps):
            rl = raw_laps[k]
            row["rawStartMs"] = rl["endMs"] - rl["durationMs"]
            row["rawDurationMs"] = rl["durationMs"]
            row["durationExact"] = _ms(dl["duration"]) == rl["durationMs"]
            row["startExact"] = _ms(dl["start"]) == row["rawStartMs"] - origin
        else:
            row["raw"] = "no <hLAP block"
        lap_rows.append(row)
    res["laps"] = {"raw": len(raw_laps), "dll": len(dll_laps), "rows": lap_rows,
                   "originMs": origin,
                   "originRule": "origin = raw lap-1 start (endMs - durationMs); "
                                 "hypothesis: dll_t == (ts_ms - origin) / 1000.0 exactly"}
    if origin_from_consensus:
        res["laps"]["originRule"] = (
            "origin = raw start - DLL start, identical for every DLL lap 2..n "
            "(E3.4-C T-02); the lap-1 start differs; hypothesis: "
            "dll_t == (ts_ms - origin) / 1000.0 exactly")
        res["laps"]["lap1StartMs"] = lap1_origin
        res["laps"]["vendorClockAlignment"] = (
            "the vendor clock is aligned to the logger clock by lap 2..n "
            "consensus: a derived alignment, not a native timestamp of the "
            "recording; native timestamps are published unchanged")
        res["laps"]["lapsInConsensus"] = sum(1 for k, dl in enumerate(dll_laps)
                                             if 1 <= k < len(raw_laps))
    elif len(consensus) == 1 and origin is not None and consensus[0] != origin:
        res["laps"]["vendorClockAlignment"] = (
            f"lap 2..n consensus differs from the lap-1 start but rests on {n_cons} "
            f"lap(s) (< 2): not adopted; the lap-1 hypothesis stands")
    tm = idx.get("dateAndTime")
    if tm:
        res["dateAndTime"] = {"dll": f"{tm[5] + 1900:04d}-{tm[4] + 1:02d}-{tm[3]:02d} "
                                     f"{tm[2]:02d}:{tm[1]:02d}:{tm[0]:02d}",
                              "fileTMD_TMT": " ".join(m["text"] for m in ev["metadata"]
                                                     if m["tag"] in ("TMD", "TMT"))}
    res["sessionDurationS"] = idx.get("sessionDuration")

    # 2. channel identity
    exact = collections.defaultdict(list)
    norm = collections.defaultdict(list)
    for c in chans:
        exact[c["name"]].append(c)
        norm[_norm(c["name"])].append(c)
    # duplicate channel-table entries (e.g. the GPS composite) collapse by index
    rows = []
    matched = set()
    for ch in idx["channels"]:
        row = {"dllIndex": ch["idx"], "dllName": ch["name"], "dllUnits": ch["units"],
               "dllSamples": ch["count"]}
        cands = {c["index"]: c for c in exact.get(ch["name"], []) + norm.get(_norm(ch["name"]), [])}
        rule = "name (exact, or with '_' read as ' ')"
        t = arr(ch["times"]) if ch["count"] > 0 else []
        if len(cands) > 1 and ch["count"] > 0:
            # several channels carry this name: identity only if exactly one
            # candidate's native timestamps reproduce EVERY DLL time
            fits = []
            for c_ in cands.values():
                nat = [tt for tt, _ in w.samples.get(("ch", c_["index"]), [])]
                dms = [_ms(tt) for tt in t]
                if origin is not None and len(nat) == len(t) and all(k is not None and k + origin == n_
                                              for k, n_ in zip(dms, nat)):
                    fits.append(c_)
            row["identityCandidates"] = sorted(cands)
            if len(fits) == 1:
                cands = {fits[0]["index"]: fits[0]}
                rule = "name + complete native timestamp-sequence agreement"
        if len(cands) != 1:
            row["identity"] = "unresolved" if not cands else "ambiguous"
            row["comparison"] = "not comparable"
            rows.append(row)
            continue
        c = next(iter(cands.values()))
        matched.add(c["index"])
        row.update({"rawIndex": c["index"], "rawName": c["name"], "identityRule": rule,
                    "vendorClockAlignment": ("lap 2..n consensus (T-02)" if origin_from_consensus else
                                       "lap-1 start (E3.4-A hypothesis)" if origin is not None
                                       else "none: no usable lap information")})
        mine = w.samples.get(("ch", c["index"]), [])
        row["rawSamples"] = len(mine)
        if ch["count"] <= 0:
            row["comparison"] = "not comparable (DLL returns no samples)"
            rows.append(row)
            continue
        v = arr(ch["values"])
        paired = {}      # raw sample index -> the vendor value paired with it (F02)
        # 3. sample origin and native status: every DLL time must map to a
        #    native integer-ms timestamp under the origin hypothesis
        native_ts = collections.defaultdict(list)
        for i_, (tt, vv) in enumerate(mine):
            native_ts[tt].append(i_)
        dms = [_ms(tt) for tt in t]
        not_int = sum(1 for k in dms if k is None)
        if origin is None:
            # E3.4-C r2 (F03): no usable lap information -> no time origin, so
            # no DLL time can be placed on the logger clock: nothing is matched
            dms = [None] * len(t)
        on_native = sum(1 for k in dms if k is not None and k + origin in native_ts)
        row["dllTimesOnNativeTimestamps"] = on_native
        row["dllTimesNotIntegerMs"] = not_int
        batch = w.batches.get(c["index"], 0)
        in_order = len(t) == len(mine) and all(
            k is not None and k + origin == n_[0] for k, n_ in zip(dms, mine))
        if in_order:
            row["timeBasis"] = ("dll_t*1000 + origin == native ts (integer ms, "
                                f"tolerance {TIME_TOL_MS} ms on the float64 time) for every sample")
            pairs = [(a, b) for (_, a), b in zip(mine, v)]
            paired = dict(enumerate(v))
            row["alignment"] = "one-to-one in record order"
            row["comparison"] = CLS_NATIVE
            row["rawUnmatched"] = row["dllUnmatched"] = 0
        elif len(t) == len(mine) and c["periodField"] % 1000 == 0:
            # equal counts establish nothing on their own (F01). The record-
            # order correspondence is accepted only if EVERY DLL time equals
            # record timestamp + in-record ordinal x declared period.
            per = c["periodField"] // 1000
            ords = w.ordinals.get(c["index"], [])
            spaced = sum(1 for (tt, _), o, k in zip(mine, ords, dms)
                         if k is not None and tt + o * per == k + origin)
            row["timeBasis"] = ("record timestamp + in-record ordinal x declared period "
                                f"({c['periodField']} us): {spaced}/{len(t)} DLL times")
            if len(ords) == len(mine) and spaced == len(t):
                pairs = [(a, b) for (_, a), b in zip(mine, v)]
                paired = dict(enumerate(v))
                row["alignment"] = "one-to-one in record order; timing hypothesis holds for every sample"
                row["comparison"] = CLS_RECORD_ORDER
                row["rawUnmatched"] = row["dllUnmatched"] = 0
            else:
                pairs = []
                row["alignment"] = "none: timing hypothesis fails"
                row["comparison"] = CLS_UNRESOLVED
                row["rawUnmatched"], row["dllUnmatched"] = len(mine), len(t)
                row["diagnosticRecordOrderValues"] = _value_agreement(
                    [(a, b) for (_, a), b in zip(mine, v)])
        elif len(t) == len(mine):
            pairs = []
            row["alignment"] = "none: declared period not in whole ms"
            row["comparison"] = CLS_UNRESOLVED
            row["rawUnmatched"], row["dllUnmatched"] = len(mine), len(t)
        else:
            # align only at exact native timestamps; never interpolate
            dl = collections.defaultdict(list)
            for k, vv in zip(dms, v):
                if k is not None:
                    dl[k + origin].append(vv)
            pairs, ru, du = [], 0, 0
            for ts_ in set(native_ts) | set(dl):
                rv = [mine[i_][1] for i_ in native_ts.get(ts_, [])]
                dv = dl.get(ts_, [])
                pairs += list(zip(rv, dv))
                # in record order within one timestamp (the pairing evidence)
                paired.update(zip(native_ts.get(ts_, []), dv))
                ru += max(0, len(rv) - len(dv))
                du += max(0, len(dv) - len(rv))
            du += len(t) - sum(len(x) for x in dl.values())
            row["timeBasis"] = "aligned at exact native timestamps only"
            row["alignment"] = "by exact timestamp, in-order within a timestamp"
            row["rawUnmatched"], row["dllUnmatched"] = ru, du
            row["comparison"] = (CLS_NATIVE_PARTIAL if on_native == len(t) else CLS_SECONDARY)
        row["values"] = _value_agreement(pairs)
        # compact sets (vendor interpretation, F06): the DLL presents each
        # set's stored values rotated left by one, the i-th at set timestamp +
        # i x declared period. Tested one-to-one (F02): every DLL sample is
        # used at most once, duplicate DLL timestamps are kept apart, and
        # overlapping sets cannot reuse a DLL sample.
        sid = w.setids.get(c["index"], [])
        if len(sid) == len(mine) and all(x is not None for x in sid) \
                and c["periodField"] % 1000 == 0 and len(t):
            per = c["periodField"] // 1000
            sets_ = collections.OrderedDict()
            for s_, (tt, a) in zip(sid, mine):
                sets_.setdefault(s_, [tt, []])[1].append(a)
            if any(len(x[1]) > 1 for x in sets_.values()):
                row["vendorInterpretationCompactSetRotation"] = compact_rotation_agreement(
                    list(sets_.values()), dms, v, origin, per)
        lab = w.labels.get(c["index"])
        if lab and len(lab) == len(mine) and pairs and \
                row["values"].get("exact") != row["values"].get("compared"):
            # vendor interpretation (F06): the DLL presents an 8-byte state as
            # its ASCII label read as a number (empty label -> 0). The recorded
            # representation (u16 state + label) is not replaced by this.
            num = [float(x) if x.strip().lstrip("-").replace(".", "", 1).isdigit() else 0.0
                   for x in lab]
            if len(num) == len(v):
                row["vendorInterpretationLabelAsNumber"] = _value_agreement(list(zip(num, v)))
            la = row["vendorInterpretationLabelAsNumber"]
            if len(num) == len(v) and la.get("exact") != la.get("compared"):
                # E3.4-C T-03: a second vendor presentation of gear-like
                # states, observed on V01 and V02 (every pair): a numeric
                # label reads as its number, "R" as -1, "N" as 0, and any
                # other label as the stored u16 state. Disclosure only; the
                # recorded state and label are never replaced by it.
                gl = [float(x) if x.strip().isdigit() else -1.0 if x.strip() == "R"
                      else 0.0 if x.strip() == "N" else float(a)
                      for x, (_t, a) in zip(lab, mine)]
                row["vendorInterpretationGearLabel"] = _value_agreement(list(zip(gl, v)))
        # E3.4-C F02: source-bound suspected codes, each row bound to its
        # source identity (record offset, ordinal) and vendor pairing; never
        # where the vendor applies an interpretation of the stored value
        sc, note = _row_suspected_codes(row, mine, paired, w.recids.get(c["index"], []),
                                        w.ordinals.get(c["index"], []))
        if sc:
            row["suspectedCodes"] = sc
        elif note and row["values"].get("disagree"):
            row["suspectedCodesNote"] = note
        rows.append(row)
    res["channels"] = rows
    rr = ev["accounting"].get("repeatedRun")
    if rr and rr.get("byteRunLocated"):      # F04 (E3.4-B): no run located -> no inventory
        # F04: does the vendor's own sample inventory count the run's records?
        full = rr["fullCopies"]
        inv = collections.Counter()
        for r in rows:
            per_copy = rr["samplesPerCopyByChannel"].get(str(r.get("rawIndex")))
            if not per_copy or r["dllSamples"] <= 0:
                if per_copy:
                    inv["channelsInRunWithoutDllSamples"] += 1
                continue
            inv["channelsInRunWithDllSamples"] += 1
            inv["dllCountEqualsRawWithRunExcluded"] += r["dllSamples"] == r["rawSamples"]
            inv["dllCountEqualsRawWithRunIncluded"] += \
                r["dllSamples"] == r["rawSamples"] + full * per_copy
        res["repeatedRunInventory"] = dict(inv, decision=rr["decision"], fullCopies=full)
    res["rawChannelsWithSamplesNotMatched"] = [
        {"index": c["index"], "name": c["name"], "samples": len(w.samples.get(("ch", c["index"]), []))}
        for c in chans if c["index"] not in matched and w.samples.get(("ch", c["index"]))]

    # 4. raw GPS: every receiver field against the DLL's raw GPS channels
    #    (statistics only -- no coordinate is written)
    fix = w.gps
    gmap = {"ECEF position_X": (4, "/100"), "ECEF position_Y": (5, "/100"),
            "ECEF position_Z": (6, "/100"), "ECEF velocity_X": (8, "/100"),
            "ECEF velocity_Y": (9, "/100"), "ECEF velocity_Z": (10, "/100"),
            "N Satellites": (51, "byte"), "ITOW": (1, "identity"),
            "Week N": (3, "low16")}
    graw = []
    for ch in idx.get("gpsRaw", []):
        row = {"dllName": ch["name"], "dllUnits": ch["units"], "dllSamples": ch["count"],
               "rawFixes": len(fix)}
        m = gmap.get(ch["name"])
        if m is None or ch["count"] <= 0:
            row["comparison"] = "not comparable (no field mapping)"
            graw.append(row)
            continue
        t = arr(ch["times"])
        v = arr(ch["values"])
        fi, conv = m
        if len(t) == len(fix):
            row["timesOnNative"] = sum(1 for f, tt in zip(fix, t)
                                       if _ms(tt) is not None and origin is not None
                                       and _ms(tt) + origin == (f[0] & 0xFFFFFFFF))
            vals = [(f[fi] & 0xFFFF) if conv == "low16"
                    else struct.pack("<14i", *f)[fi] if conv == "byte" else f[fi] for f in fix]
            pairs = list(zip(vals, v))
            agree = _value_agreement(pairs)
            row["values"] = {k: agree[k] for k in agree if k not in ("maxAbsDiff",)}
            if "maxAbsDiff" in agree:
                row["values"]["maxAbsDiffPresent"] = agree["maxAbsDiff"] is not None
        else:
            row["comparison"] = "counts differ"
        graw.append(row)
    res["gpsRaw"] = graw
    res["gpsDerived"] = {
        "channels": [{"name": c["name"], "units": c["units"], "samples": c["count"]}
                     for c in idx.get("gpsDerived", [])],
        "status": "derived by the DLL at its own computation rate (resampled); "
                  "not compared for native agreement (decision 3)"}
    gd = idx.get("gpsDerived", [])
    if gd and gd[0]["count"] > 1:
        t = arr(gd[0]["times"])
        d = sorted(set(round(b - a, 6) for a, b in zip(t, t[1:])))
        res["gpsDerived"]["timeSteps"] = d[:5]
    return ev, res


# --------------------------------------------------------------------------
# five independent verdicts (D7) from the evidence files

GARAGE_STREAM_STATUS_NOTE = ("Garage's own stream naming status (confirmed/probable/"
                             "candidate) is an input, not a result")


CLASS_KEY = {CLS_NATIVE: "native", CLS_NATIVE_PARTIAL: "nativePartial",
             CLS_RECORD_ORDER: "recordOrder", CLS_SECONDARY: "secondary",
             CLS_UNRESOLVED: "unresolved"}
VENDOR_KEYS = ("vendorInterpretationCompactSetRotation", "vendorInterpretationLabelAsNumber",
               "vendorInterpretationGearLabel")


def _nonfinite(x):
    return sum((x or {}).get("nonFinitePairs", {}).values())


def accuracy_verdict(n, d):
    """Numerical-accuracy verdict for one channel from its DLL comparison row.
    The recorded representation is judged first; a vendor interpretation
    (F06) is reported as such and never as recorded-value agreement."""
    if d is None:
        return "no independent reference (not exposed by DLL)"
    cls = d.get("comparison", "")
    if cls.startswith("not comparable"):
        return ("not comparable (no samples on either side)" if n == 0
                else "not comparable (DLL returns no samples)")
    if cls == CLS_UNRESOLVED:
        return f"not established [{cls}]"
    vals = d.get("values", {})
    nf = _nonfinite(vals)
    tail = f"; {nf} non-finite pairs, not measurements" if nf else ""
    vend = [(k, d[k]) for k in VENDOR_KEYS if k in d]
    if cls == CLS_SECONDARY:
        if vend:
            k, x = vend[0]
            return (f"partial, secondary only ({x['exact']} of {x['pairs']} equal under "
                    f"{k}; {x['rawSamplesWithoutDllSample']} raw and {x['dllSamplesUnused']} "
                    f"DLL samples unmatched) [{cls}]")
        return f"partial, secondary only ({vals.get('exact')} of {vals.get('compared')}) [{cls}]"
    if vals.get("compared") and vals["exact"] == vals["compared"]:
        conv = vals["conversion"]
        return (("exact" if conv == "identity" else f"exact under conversion {conv}")
                + tail + f" [{cls}]")
    full = [k for k, x in vend if x.get("compared") and x["exact"] == x["compared"]
            and x.get("rawSamplesWithoutDllSample", 0) == 0 and x.get("dllSamplesUnused", 0) == 0]
    if full:
        return (f"recorded values differ; agreement only under vendor interpretation "
                f"({full[0]}){tail} [{cls}]")
    if vals.get("compared"):
        return f"disagree ({vals['compared'] - vals['exact']} of {vals['compared']}){tail} [{cls}]"
    return f"not comparable{tail} [{cls}]"


def verdicts(ev_dir):
    acc = json.load(open(os.path.join(ev_dir, "account.json")))
    dll = json.load(open(os.path.join(ev_dir, "dll-compare.json")))["dll"]
    gar = json.load(open(os.path.join(ev_dir, "garage.json")))["garage"]
    a = acc["accounting"]
    file_complete = a["complete"]
    by_raw = {r["rawIndex"]: r for r in dll["channels"] if "rawIndex" in r}
    g_by = {r["index"]: r for r in gar["channels"]}
    rows = []
    for c in acc["channels"]:            # one entry per channel index (F03)
        d = by_raw.get(c["index"])
        n = c["samples"]
        # 1. byte accounting (file-level completeness; unknown spans are
        #    reported at file level and never attributed to a channel)
        if not file_complete:
            ba = "partial"
        else:
            ba = "accounted" if (n or c.get("framedNotDecodedRecords")) else \
                "accounted (no records for this channel)"
        # 2. decoding (F03: supported combinations only)
        rules = c.get("decodeRule") or []
        if c.get("framedNotDecodedRecords"):
            why = ("conflicting definitions" if c["definitionStatus"] == "conflicting" else
                   "; ".join(r for r in rules if r.endswith("unsupported")) or
                   f"width {c['width']} has no framing rule in this record kind")
            dec = f"not decoded ({c['framedNotDecodedRecords']} framed records: {why})"
        else:
            dec = f"decoded ({n})" if n else "no records"
        acc_v = accuracy_verdict(n, d)
        if d is not None and (d.get("vendorClockAlignment") or "").startswith("lap 2..n"):
            # E3.4-C r2 (F03): the timestamps compared are native, but the
            # vendor clock was placed on them by a derived alignment
            acc_v += " (vendor clock aligned by lap 2..n consensus, not by the lap-1 start)"
        cmp_ = None
        if d is not None and "values" in d:
            cmp_ = {"class": d["comparison"], "dllSamples": d["dllSamples"],
                    "rawSamples": d.get("rawSamples"), "rawUnmatched": d.get("rawUnmatched"),
                    "dllUnmatched": d.get("dllUnmatched"), "timeBasis": d.get("timeBasis"),
                    "vendorClockAlignment": d.get("vendorClockAlignment"),
                    "recordedValues": d["values"],
                    "suspectedCodes": d.get("suspectedCodes"),
                    **{k: d[k] for k in VENDOR_KEYS if k in d}}
        # 4. engineering units (C04)
        vendor_unit = d.get("dllUnits") if d else None
        conv = d["values"].get("conversion") if d and d.get("values", {}).get("compared") else None
        # E3.4-C r2 (F01, F07): a conversion is "demonstrated" only by values
        # that discriminate it from the other scales; otherwise say why not
        if conv is not None and not d["values"].get("discriminatesConversion"):
            conv = (f"not demonstrated: values {d['values'].get('valueEvidence')!r}, "
                    f"agreement holds under scales {d['values'].get('scalesAlsoExact')}"
                    if d["values"].get("exact") == d["values"].get("compared") else None)
        if vendor_unit is None:
            unit_v = "unknown (no vendor unit; the log stores none)"
        elif vendor_unit.strip() in ("", "#"):
            unit_v = f"unknown / dimensionless (vendor unit '{vendor_unit}')"
        else:
            unit_v = f"probable: vendor display unit '{vendor_unit}' (not independently verified)"
        # 5. channel semantics
        const = c.get("constant")
        if d is None:
            sem = "unknown (name from channel table only)" if n else "unknown (no samples)"
        elif const:
            sem = "candidate (file and vendor agree on name; constant all session)"
        elif n:
            sem = "probable (file and vendor agree on name; physical meaning not independently established)"
        else:
            sem = "unknown (no samples)"
        rows.append({
            "index": c["index"], "name": c["name"], "samples": n, "streamGroup": c["streamGroup"],
            "definitionStatus": c["definitionStatus"], "recordKinds": c.get("recordKinds"),
            "time": {k: c["time"].get(k) for k in ("first", "last", "duplicates", "nonMonotonic",
                                                     "intervalMedianPositive", "gapsOver2xMedian")},
            "batchRecords": c["batchRecords"],
            "verdicts": {"byteAccounting": ba, "decoding": dec, "numericalAccuracy": acc_v,
                         "engineeringUnits": unit_v, "channelSemantics": sem},
            "units": {"decodingRule": rules, "dtype": c["dtype"], "width": c["width"],
                      "vendorDisplayUnit": vendor_unit, "conversionDemonstrated": conv,
                      "physicalSensorAccuracy": "not claimed"},
            "dllComparison": cmp_,
            "valueEvidence": (d["values"].get("valueEvidence")
                              if d is not None and "values" in d else None),
            "garage": {k: g_by.get(c["index"], {}).get(k) for k in
                       ("garage", "valuesIdentical", "timestampsIdentical", "pairsInBoth")},
        })
    summ = collections.defaultdict(collections.Counter)
    for r in rows:
        for k, v in r["verdicts"].items():
            summ[k][v.split(" [")[0].split(" (")[0].split(";")[0]] += 1
    # comparison coverage (C02), one-to-one, by correspondence class. The
    # recorded representation is counted; vendor interpretations are an
    # overlay and are never added to the recorded counts.
    cov = collections.Counter()
    for r in dll["channels"]:
        cov["dllChannels"] += 1
        cov["dllSamples"] += r["dllSamples"]
        if r["dllSamples"] == 0:
            cov["dllChannelsWithNoSamples"] += 1
            continue
        cls = r.get("comparison", "")
        key = CLASS_KEY.get(cls)
        if key is None:
            cov["dllSamplesNotComparable"] += r["dllSamples"]
            continue
        if key == "unresolved":
            cov["unresolvedDllSamples"] += r["dllSamples"]
            cov["unresolvedRawSamples"] += r.get("rawSamples") or 0
            continue
        if key == "secondary":
            x = r.get("vendorInterpretationCompactSetRotation")
            if x:
                cov["secondaryPairs"] += x["pairs"]
                cov["secondaryEqual"] += x["exact"]
                cov["secondaryNonFinitePairs"] += _nonfinite(x)
                cov["dllSamplesUnmatched"] += x["dllSamplesUnused"]
                cov["rawSamplesUnmatched"] += x["rawSamplesWithoutDllSample"]
            else:
                v = r["values"]
                cov["secondaryPairs"] += v["compared"] + _nonfinite(v)
                cov["secondaryEqual"] += v.get("exact", 0)
                cov["dllSamplesUnmatched"] += r.get("dllUnmatched") or 0
                cov["rawSamplesUnmatched"] += r.get("rawUnmatched") or 0
            continue
        v = r["values"]
        nf = _nonfinite(v)
        cov[key + "Compared"] += v["compared"]
        cov[key + "RecordedEqual"] += v.get("exact", 0)
        cov[key + "RecordedDisagree"] += v["compared"] - v.get("exact", 0)
        cov[key + "NonFinitePairs"] += nf
        cov["dllSamplesUnmatched"] += r.get("dllUnmatched") or 0
        cov["rawSamplesUnmatched"] += r.get("rawUnmatched") or 0
        if v["compared"] != v.get("exact", 0):
            for k in VENDOR_KEYS:
                x = r.get(k)
                if x and x.get("compared") and x["exact"] == x["compared"]:
                    cov["recordedDisagreeExplainedByVendorInterpretation"] += \
                        v["compared"] - v.get("exact", 0)
                    break
    cov["rawSamplesAllChannels"] = sum(r["samples"] for r in rows)
    cov["rawSamplesInChannelsNotExposedByDll"] = sum(
        a_["samples"] for a_ in dll["rawChannelsWithSamplesNotMatched"])
    pk = [k for k in cov if k.endswith(("Compared", "NonFinitePairs")) and not k.startswith("secondary")]
    cov["check_dllSide"] = (sum(cov[k] for k in pk) + cov["secondaryPairs"]
                            + cov["dllSamplesUnmatched"] + cov["unresolvedDllSamples"]
                            + cov["dllSamplesNotComparable"]) == cov["dllSamples"]
    out = {"recording": acc["file"], "sha256": acc["sha256"],
           "comparisonCoverage": dict(cov),
           "fileAccounting": {"complete": file_complete,
                              "unknownBytes": a["unknownSpans"]["bytes"],
                              "repeatedRun": a.get("repeatedRun", {}).get("decision")},
           "definitions": acc.get("definitions"),
           "summary": {k: dict(v) for k, v in summ.items()},
           "channels": rows,
           "gpsRaw": dll["gpsRaw"], "gpsDerived": dll["gpsDerived"], "laps": dll["laps"],
           "repeatedRunInventory": dll.get("repeatedRunInventory"),
           "dateAndTime": dll.get("dateAndTime"),
           "note": GARAGE_STREAM_STATUS_NOTE}
    with open(os.path.join(ev_dir, "verdicts.json"), "w", newline="\n") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"summary": out["summary"], "coverage": out["comparisonCoverage"]}, indent=1))
    return 0


# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# E3.4-B: source-bound validation provenance for the production adapter

GPS_FIELD_OF = {"ITOW": 1, "Week N": 3, "ECEF position_X": 4, "ECEF position_Y": 5,
                "ECEF position_Z": 6, "ECEF velocity_X": 8, "ECEF velocity_Y": 9,
                "ECEF velocity_Z": 10, "N Satellites": 12}


def _cmp_facts(v, ctx=None, method=None):
    """compared / exact / conversion of one value comparison, or None. Since
    E3.4-C r2 (F07, F08) also what the agreement can discriminate and HOW the
    pairs were formed (the comparison method), with the coverage that bounds
    it: unmatched samples on either side and non-finite pairs."""
    if not v or not v.get("compared"):
        return None
    ctx = ctx or {}
    return {"compared": v["compared"], "exact": v.get("exact"),
            "conversion": v.get("conversion"),
            "valueEvidence": v.get("valueEvidence"),
            "finiteRecordedDistinct": v.get("finiteRecordedDistinct"),
            "finiteRecordedNonzeroDistinct": v.get("finiteRecordedNonzeroDistinct"),
            "scalesAlsoExact": v.get("scalesAlsoExact"),
            "discriminatesConversion": bool(v.get("discriminatesConversion")),
            "nonFinitePairs": sum((v.get("nonFinitePairs") or {}).values()),
            "method": method, "correspondence": ctx.get("class"),
            "vendorClockAlignment": ctx.get("vendorClockAlignment"),
            "rawSamples": ctx.get("rawSamples"), "rawUnmatched": ctx.get("rawUnmatched"),
            "dllUnmatched": ctx.get("dllUnmatched")}


def provenance(out, ev_dirs):
    """The accepted per-channel verdicts and probable vendor display units of
    each verified recording, keyed by source sha256 and channel index, for
    adef/adapters/aim_xrk_validated_sources.json. Only verdict text, unit
    text and aggregate counts -- no sample value and no GPS coordinate."""
    sources = {}
    for ev in ev_dirs:
        v = json.load(open(os.path.join(ev, "verdicts.json"), encoding="utf-8"))
        label = os.path.basename(os.path.dirname(os.path.abspath(ev)))
        extra = {}
        parts = os.path.abspath(ev).replace("\\", "/").split("/")
        if "e3.4c" in parts:
            # E3.4-C: .../e3.4c/<phase>[/<group>]/<ID or car>/ -- label by the
            # recording directory; acceptance recordings keep their own label
            # and their E3.4 acceptance-corpus description
            label = parts[-1]
            if "acceptance" not in parts:
                extra = {"corpus": "E3.4-C working corpus (frozen by sha256)",
                         "evidence": "REPORT.md §48, §49 (round 2)"}
        chans = {}
        for c in v["channels"]:
            chans[str(c["index"])] = {
                "name": c["name"], "verdicts": c["verdicts"],
                "vendorDisplayUnit": c["units"]["vendorDisplayUnit"],
                "conversionDemonstrated": c["units"]["conversionDemonstrated"],
                # E3.4-B-F01: the facts the adapter's unit rule needs
                "recordedValueComparison": _cmp_facts(
                    (c.get("dllComparison") or {}).get("recordedValues"),
                    c.get("dllComparison"), "recorded values at their recorded pairing"),
                "compactSetRotationComparison": _cmp_facts(
                    (c.get("dllComparison") or {}).get("vendorInterpretationCompactSetRotation"),
                    c.get("dllComparison"),
                    "vendor compact-set rotation: values re-paired by the vendor's rule, "
                    "not native timestamp identity")}
            # E3.4-C F02: source-bound suspected codes (rows by source identity)
            sc = (c.get("dllComparison") or {}).get("suspectedCodes")
            if sc:
                chans[str(c["index"])]["suspectedCodes"] = sc
        gps = {}
        for g in v.get("gpsRaw", []):
            fi = GPS_FIELD_OF.get(g["dllName"])
            if fi is None:
                continue
            vals = g.get("values", {})
            gps[str(fi)] = {"vendorName": g["dllName"], "vendorUnit": g["dllUnits"],
                            "conversion": vals.get("conversion"),
                            "compared": vals.get("compared"), "exact": vals.get("exact"),
                            "timesOnNative": g.get("timesOnNative"),
                            "fixes": g.get("rawFixes")}
        laps = v.get("laps", {})
        rows = laps.get("rows", [])
        sources[v["sha256"]] = {
            "recording": label,
            "channels": chans,
            "gpsFields": gps,
            "laps": {"recorded": laps.get("raw"), "vendorReference": laps.get("dll"),
                     "recordedLapsExact": all(r.get("durationExact") and r.get("startExact")
                                              for r in rows if "rawDurationMs" in r)},
            "comparisonCoverage": v.get("comparisonCoverage"),
            **extra,
        }
    res = {"schema": "aim-xrk-validated-sources/4",
           "validityRule": ("a channel's suspected codes are recorded values the vendor "
                            "reference consistently substitutes with one of its "
                            "substitution values (0 or -10; never a conversion scale) at "
                            "native or record-order correspondence, on a channel that is "
                            "constant at the code or agrees exactly on >= 2 other distinct "
                            "values, with no vendor interpretation (label, gear, compact-"
                            "set rotation) applied; rows are bound to source "
                            "identity [record offset, ordinal]; rows at a code the vendor "
                            "did not pair are unassessed (E3.4-C F02)"),
           "generatedBy": f"tools/aim_xrk_validation.py {TOOL_VERSION} provenance",
           "unitRule": ("a stored unit needs exact agreement that discriminates one scale "
                        "(>= 2 distinct finite values, one nonzero, no other scale exact); "
                        "constant or non-discriminating agreement leaves it unknown "
                        "(E3.4-C r2 F07)"),
           "evidence": ("REPORT.md §44, §45 (E3.4-A ACCEPTED WITH DOCUMENTED LIMITATIONS), §46"
                        if not any("e3.4c" in os.path.abspath(e) for e in ev_dirs) else
                        "REPORT.md §44-§47 (E3.4-A, E3.4-B ACCEPTED WITH DOCUMENTED "
                        "LIMITATIONS); §48 (E3.4-C working corpus)"),
           "note": "verdicts are bound to these exact source bytes (sha256); any other "
                   "source carries no validation claim",
           "sources": dict(sorted(sources.items()))}
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1, sort_keys=True, ensure_ascii=False)
        f.write("\n")
    print(json.dumps({"out": out, "sources": len(sources)}))
    return 0


# --------------------------------------------------------------------------
# E3.4-B: reconciliation of a PUBLISHED dataset (aim-xrk-shim) against the
# source bytes and against the accepted E3.4-A evidence and vendor dumps.

def load_published(dataset_root):
    """{"genDir", "content", "channels": {id: {"meta", "samples"}}} of the
    current generation, read through the core's own sample reader."""
    from adef.core import timeseries as ts
    gid = ts.current_generation(dataset_root)
    if gid is None:
        raise SystemExit("no published generation")
    gdir = ts.generation_dir_for(dataset_root, gid)
    env = json.load(open(os.path.join(gdir, "envelope.json"), encoding="utf-8"))
    out = {}
    for it in env["content"]["items"]:
        if it["level"] != "channels":
            continue
        m = it["meta"]
        out[it["id"]] = {"meta": m, "samples": ts.read_channel_samples(
            os.path.join(gdir, m["samplesFile"]), m["samplesValueType"], "int")}
    return {"genDir": str(gdir), "generationId": gid, "content": env["content"],
            "channels": out}


def _grp_members(data):
    """Group member lists from <hGRP> containers, parsed here with a minimal
    reader of its own (independent of the shared walker)."""
    out = {}
    i = data.find(b"<hGRP\x00")
    while i >= 0:
        size = struct.unpack_from("<I", data, i + 6)[0]
        body = data[i + 12:i + 12 + size]
        if len(body) >= 4:
            g, cnt = struct.unpack_from("<HH", body, 0)
            if 4 + 2 * cnt <= len(body):
                out.setdefault(g, list(struct.unpack_from(f"<{cnt}H", body, 4)))
        i = data.find(b"<hGRP\x00", i + 1)
    return out


_FMT = {"float32": "<f", "binary16": "<e", "int32": "<i", "int16": "<h"}


def _decode(rule, raw):
    if rule == "uint8":
        return raw[0], None
    if rule == "state":
        return (struct.unpack_from("<H", raw, 0)[0],
                raw[2:].split(b"\x00")[0].decode("ascii", "replace"))
    return struct.unpack(_FMT[rule], raw)[0], None


def _c_continuations(data, o, cid):
    """Bodies of the compact-set records of channel `cid` that follow the
    set-opening record at `o`, up to the next opening record of `cid`.
    Candidates are accepted only at a record boundary (preceded by ')' or
    '>') with a matching closer. Only flag 1 continues a set (E3.4-B-F03)."""
    bodies = []
    ln = data[o + 6]
    pos = o + 7 + ln + 1
    n = len(data)
    while True:
        j = data.find(b"(c", pos)
        if j < 0 or j + 7 > n:
            return bodies
        pos = j + 1
        if data[j - 1] not in (0x29, 0x3E) or data[j + 5] != 0x84:
            continue
        flag, ref, ln2 = data[j + 2], struct.unpack_from("<H", data, j + 3)[0], data[j + 6]
        if j + 7 + ln2 >= n or data[j + 7 + ln2] != 0x29:
            continue
        if (ref & 0xFFF) >> 3 != cid:
            continue
        if flag != 1:                  # an opening, or an unestablished flag, ends the set
            return bodies
        bodies.append(data[j + 7:j + 7 + ln2])
        pos = j + 7 + ln2 + 1


COMPLETENESS = {
    "independentlyEstablished": [
        "every published value, native timestamp and label re-read from the source "
        "bytes with this tool's own decoder, and re-encoded to the stored bytes",
        "source references (record offset, ordinal) unique per channel; offsets are "
        "records of the channel's published kinds; ordinals non-negative",
        "published order equals source byte order (record offset, then ordinal)",
        "every referenced record complete: its ordinals are exactly 0..n-1, n counted "
        "here from the record itself ((M count, compact-set bodies, one value for (S/(G)",
        "GPS fixes and LAP records equal their containers field by field",
    ],
    "dependsOnSharedReader": [
        "which records exist: that no record of a channel was missed altogether rests "
        "on the shared reader's complete byte accounting (every byte in exactly one "
        "span) and its record framing, not on this re-read",
        "the per-channel count of framed-but-undecoded records",
        "the repeated-run exclusion boundaries (checked against the established ones)",
    ],
    "corroboratedByVendorReference": [
        "per-channel sample counts against the DLL's own inventory where the DLL "
        "exposes the channel (dll-compare); independent of both readers' framing",
    ],
}


def reread_published(data, pub):
    """Every published value channel re-read straight from the source bytes
    at its published record offset and ordinal, with this function's own
    decoder (not the shared walker). GPS and LAP fields are re-read from
    their containers. Counts only; no value is written.

    Per sample: timestamp, value (numerical equality AND re-encoding to the
    stored bytes), label (equality AND full re-encoding to the stored six
    bytes). Per channel (E3.4-B-F05): every (record offset, ordinal) source
    reference is unique, every offset is a record of a published kind,
    ordinals are non-negative, samples are in source order, and each
    referenced record's ordinals are exactly 0..n-1 where n is the number
    of values this function itself finds in that record (so a value
    omitted from a referenced record is counted). A group member whose
    preceding members' widths are not all known is UNVERIFIABLE, never
    read at a guessed offset (E3.4-B-F02).

    Scope (see COMPLETENESS): this proves the published samples and the
    completeness of every record they reference. It does not prove that no
    record of a channel was missed altogether: which records exist is
    established by the shared reader's byte accounting, not here."""
    ch = pub["channels"]
    groups = _grp_members(data)
    widths = {m["meta"]["sourceIndex"]: m["meta"]["width"] for m in ch.values()
              if "sourceIndex" in m["meta"]}
    for it in pub["content"]["items"]:
        if it["level"] == "sourceChannels" and "width" in it["meta"]:
            widths[it["meta"]["index"]] = it["meta"]["width"]
    n_data = len(data)
    rows, tot = [], collections.Counter()
    cache = {}
    for cid, x in sorted(ch.items(), key=lambda kv: kv[0]):
        m = x["meta"]
        if "sourceIndex" not in m:
            continue
        idx, rule, w = m["sourceIndex"], m["decodingRule"], m["width"]
        kinds_ok = {k.encode("latin1") for k in m["recordKinds"]}
        smp = x["samples"]
        rec = [v for _, v in ch[f"{cid}#record"]["samples"]]
        ords = ([v for _, v in ch[f"{cid}#ordinal"]["samples"]]
                if f"{cid}#ordinal" in ch else [0] * len(smp))
        labs = ([v for _, v in ch[f"{cid}#label"]["samples"]]
                if f"{cid}#label" in ch else None)
        c = collections.Counter()
        seen, prev = set(), None
        per_record = collections.defaultdict(list)    # offset -> published ordinals
        in_record = {}                                # offset -> values found in it
        for k, ((t, v), o, od) in enumerate(zip(smp, rec, ords)):
            ref = (o, od)
            if ref in seen:
                c["duplicateSourceReference"] += 1
            seen.add(ref)
            if prev is not None and ref <= prev:
                c["outOfSourceOrder"] += 1
            prev = ref
            if od < 0:
                c["negativeOrdinal"] += 1
                continue
            if not (0 <= o and o + 8 <= n_data) or bytes(data[o:o + 2]) not in kinds_ok:
                c["invalidRecordOffset"] += 1
                continue
            per_record[o].append(od)
            kind = data[o:o + 2]
            raw = None
            if kind == b"(S" and struct.unpack_from("<H", data, o + 6)[0] == idx:
                in_record[o] = 1
                if od == 0:
                    rt, raw = struct.unpack_from("<I", data, o + 2)[0], data[o + 8:o + 8 + w]
            elif kind == b"(M" and struct.unpack_from("<H", data, o + 6)[0] == idx:
                cnt = struct.unpack_from("<H", data, o + 8)[0]
                in_record[o] = cnt
                if od < cnt:
                    rt = struct.unpack_from("<I", data, o + 2)[0]
                    raw = data[o + 10 + od * w:o + 10 + (od + 1) * w]
            elif kind == b"(G":
                mem = groups.get(struct.unpack_from("<H", data, o + 6)[0], [])
                if idx in mem:
                    in_record[o] = 1
                    before = [widths.get(q) for q in mem[:mem.index(idx)]]
                    if any(b is None for b in before):
                        c["unverifiableMemberWidthUnknown"] += 1
                        continue
                    if od == 0:
                        off = o + 8 + sum(before)
                        rt, raw = struct.unpack_from("<I", data, o + 2)[0], data[off:off + w]
            elif kind == b"(c" and data[o + 2] == 0 and \
                    (struct.unpack_from("<H", data, o + 3)[0] & 0xFFF) >> 3 == idx:
                ln = data[o + 6]
                body = data[o + 7:o + 7 + ln]
                if len(body) >= 4:
                    rt = struct.unpack_from("<I", body, 0)[0]
                    key = (idx, o)
                    if key not in cache:
                        cache[key] = body[4:] + b"".join(_c_continuations(data, o, idx))
                    vals = cache[key]
                    in_record[o] = len(vals) // w
                    if (od + 1) * w <= len(vals):
                        raw = vals[od * w:(od + 1) * w]
            if raw is None or len(raw) != w:
                c["recordNotFound"] += 1
                continue
            dv, dl = _decode(rule, raw)
            c["timestampEqual"] += rt == t
            same = (dv == v) or (isinstance(dv, float) and math.isnan(dv)
                                 and isinstance(v, float) and math.isnan(v))
            c["valueEqual"] += same
            if rule in _FMT:
                c["reEncodesToStoredBytes"] += struct.pack(_FMT[rule], v) == raw
            elif rule == "uint8":
                c["reEncodesToStoredBytes"] += bytes([v]) == raw
            else:
                c["reEncodesToStoredBytes"] += struct.pack("<H", v) == raw[:2]
            if labs is not None:
                c["labelEqual"] += labs[k] == dl
                try:
                    enc = labs[k].encode("ascii")
                except (UnicodeEncodeError, AttributeError):
                    enc = None
                c["labelReEncodesToStoredBytes"] += (
                    enc is not None and len(enc) <= 6 and enc.ljust(6, b"\x00") == raw[2:8])
        # completeness of every referenced record (independent of the walker)
        expected = sum(in_record.values())
        for o, got in per_record.items():
            n_in = in_record.get(o)
            if n_in is not None and sorted(got) != list(range(n_in)):
                c["recordsWithBrokenOrdinalSequence"] += 1
        c["valuesInReferencedRecords"] = expected
        c["omittedFromReferencedRecords"] = max(0, expected - len(set(
            (o, od) for o, od in zip(rec, ords) if o in in_record)))
        c["samples"] = len(smp)
        bad_keys = ("recordNotFound", "duplicateSourceReference", "outOfSourceOrder",
                    "negativeOrdinal", "invalidRecordOffset",
                    "recordsWithBrokenOrdinalSequence", "omittedFromReferencedRecords")
        unverifiable = c["unverifiableMemberWidthUnknown"] > 0
        ok = (not unverifiable
              and c["samples"] == c["timestampEqual"] == c["valueEqual"]
              == c["reEncodesToStoredBytes"] == expected
              and not any(c[b] for b in bad_keys)
              and (labs is None or c["labelEqual"] == c["labelReEncodesToStoredBytes"]
                   == c["samples"]))
        status = "exact" if ok else ("unverifiable" if unverifiable else "mismatch")
        rows.append({"channel": cid, "rule": rule, "recordKinds": m["recordKinds"],
                     **{k: v for k, v in c.items() if v or k in ("samples",)},
                     "status": status, "allExact": ok})
        tot.update(c)
        tot["channelsExact"] += ok
        tot["channelsUnverifiable"] += unverifiable
        tot["channelsMismatch"] += status == "mismatch"
        tot["channels"] += 1
    # GPS and LAP containers
    for prefix, tag, n_, fields in (("gps", b"<hGPS\x00", 56, range(1, 14)),
                                    ("lap", b"<hLAP\x00", 20, None)):
        rk = f"{prefix}#record"
        if rk not in ch:
            continue
        c = collections.Counter()
        offs = [v for _, v in ch[rk]["samples"]]
        if prefix == "gps":
            cols = [[v for _, v in ch[f"gps/f{k:02d}"]["samples"]] for k in fields]
            tsl = [t for t, _ in ch["gps/f01"]["samples"]]
            for i, o in enumerate(offs):
                f = struct.unpack("<14i", data[o + 12:o + 12 + 56]) \
                    if data[o:o + 6] == tag else None
                ok = f is not None and (f[0] & 0xFFFFFFFF) == tsl[i] and \
                    all(f[k] == cols[k - 1][i] for k in fields)
                c["fixesExact"] += ok
            c["fixes"] = len(offs)
        else:
            names = ("field0", "number", "durationMs", "field8", "field12")
            cols = {nm: [v for _, v in ch[f"lap/{nm}"]["samples"]] for nm in names}
            tsl = [t for t, _ in ch["lap/number"]["samples"]]
            for i, o in enumerate(offs):
                f = struct.unpack("<HHIIII", data[o + 12:o + 32]) \
                    if data[o:o + 6] == tag else None
                ok = f is not None and f[5] == tsl[i] and all(
                    f[j] == cols[nm][i] for j, nm in enumerate(names))
                c["lapsExact"] += ok
            c["laps"] = len(offs)
        tot.update({f"{prefix}:{k}": v for k, v in c.items()})
    return {"channels": rows, "totals": dict(sorted(tot.items())),
            "completeness": COMPLETENESS}


def published_walk(data, pub, ev_accounting):
    """The published dataset in the shape compare_dll() reads, so the
    ACCEPTED comparison can be run on published values unchanged."""
    from types import SimpleNamespace
    ch = pub["channels"]
    w = SimpleNamespace(samples={}, recids={}, ordinals={}, setids={}, labels={},
                        batches={}, gps=[], laps=[])
    for cid, x in ch.items():
        m = x["meta"]
        if "sourceIndex" not in m or not x["samples"]:
            continue
        idx = m["sourceIndex"]
        w.samples[("ch", idx)] = list(x["samples"])
        rec = [v for _, v in ch[f"{cid}#record"]["samples"]]
        w.recids[idx] = rec
        w.ordinals[idx] = ([v for _, v in ch[f"{cid}#ordinal"]["samples"]]
                           if f"{cid}#ordinal" in ch else [0] * len(rec))
        w.setids[idx] = (rec if set(m["recordKinds"]) == {"(c"} else [None] * len(rec))
        if f"{cid}#label" in ch:
            w.labels[idx] = [v for _, v in ch[f"{cid}#label"]["samples"]]
        if m["batchRecords"]:
            w.batches[idx] = m["batchRecords"]
    if "gps/f01" in ch:
        tsl = [t for t, _ in ch["gps/f01"]["samples"]]
        cols = [[v for _, v in ch[f"gps/f{k:02d}"]["samples"]] for k in range(1, 14)]
        # E3.4-C T-01: the adapter publishes fix field 0 as u32 (its stated
        # type); the reader's walk holds it as the int32 it unpacked. Restore
        # that representation so compare_dll() packs the fix unchanged.
        w.gps = [tuple([t - (1 << 32) if t >= 1 << 31 else t] + [col[i] for col in cols])
                 for i, t in enumerate(tsl)]
    laps = []
    if "lap/number" in ch:
        cols = {nm: [v for _, v in ch[f"lap/{nm}"]["samples"]]
                for nm in ("field0", "number", "durationMs", "field8", "field12")}
        for i, (t, _) in enumerate(ch["lap/number"]["samples"]):
            laps.append({"field0": cols["field0"][i], "lap": cols["number"][i],
                         "durationMs": cols["durationMs"][i], "field8": cols["field8"][i],
                         "field12": cols["field12"][i], "endMs": t})
    meta = [{"tag": it["meta"]["tag"], "text": it["meta"]["text"]}
            for it in pub["content"]["items"]
            if it["level"] == "metadata" and "text" in it["meta"]]
    return w, {"laps": laps, "metadata": meta, "accounting": ev_accounting}


def validity_reconcile(pub, cmp_pub):
    """E3.4-C F02 (V-A03, V-A05, S03, S04): the published validity
    classifications checked independently, row by row, against the
    suspected codes compare_dll() derives from the PUBLISHED values (each
    re-read from the source bytes in step 1) and the vendor dump. Every row
    is identified by its source record offset and ordinal (the #record and
    #ordinal companions), never by value or timestamp alone, so a class
    swapped between rows - even rows with equal values or timestamps - whose
    evidence differs is caught. Aggregate counts and per-row agreement are
    reported separately."""
    ch = pub["channels"]
    by_src = {r.get("rawIndex"): r for r in cmp_pub["channels"] if "rawIndex" in r}
    out, totals = [], collections.Counter()
    for cid, x in sorted(ch.items()):
        m = x["meta"]
        if "sourceIndex" not in m:
            continue
        codes = (by_src.get(m["sourceIndex"]) or {}).get("suspectedCodes") or []
        vc = m.get("validityChannel")
        if vc is None:
            if codes:
                out.append({"channel": cid, "status": "codes in the evidence, no companion",
                            "sourceBound": bool((m.get("validation") or {}).get("source")),
                            "codes": [c_["code"] for c_ in codes],
                            "rows": sum(c_["pairsAtCode"] + len(c_["unmatchedRowsAtCode"])
                                        for c_ in codes)})
                totals["channelsWithCodesButNoCompanion"] += 1
            continue
        totals["companions"] += 1
        expect = {}
        for c_ in codes:
            for r in c_["substitutedRows"]:
                expect[tuple(r)] = ("suspected", c_["code"])
            for r in c_["unmatchedRowsAtCode"]:
                expect[tuple(r)] = ("unassessed", c_["code"])
        rec = [v for _, v in ch[f"{cid}#record"]["samples"]]
        ordn = ([v for _, v in ch[f"{cid}#ordinal"]["samples"]] if f"{cid}#ordinal" in ch
                else [0] * len(rec))
        comp = ch[vc]["samples"]
        par = x["samples"]
        agree = disagree = 0
        first_bad = []
        pub_counts, exp_counts = collections.Counter(), collections.Counter()
        for i, ((_t, val), (_u, cls), rid, od) in enumerate(zip(par, comp, rec, ordn)):
            e = expect.get((rid, od))
            exp_cls = e[0] if e else "unflagged"
            ok_row = cls == exp_cls and (e is None or val == e[1])
            pub_counts[cls] += 1
            exp_counts[exp_cls] += 1
            if ok_row:
                agree += 1
            else:
                disagree += 1
                if len(first_bad) < 5:
                    first_bad.append({"row": i, "published": cls, "expected": exp_cls})
        lengths_ok = len(par) == len(comp) == len(rec) == len(ordn)
        declared = collections.Counter()
        for r in m.get("validityRules") or []:
            declared[r["class"]] += r["rowCount"]
        out.append({"channel": cid, "companion": vc, "rows": len(par),
                    "lengthsEqual": lengths_ok,
                    "aggregate": {"publishedClassCounts": dict(pub_counts),
                                  "declaredRuleCounts": dict(declared),
                                  "countsReconcile": all(
                                      declared[k] == pub_counts[k]
                                      for k in ("suspected", "confirmedInvalid", "unassessed"))},
                    "perRow": {"rowsChecked": agree + disagree, "agree": agree,
                               "disagree": disagree, "expectedClassCounts": dict(exp_counts),
                               "firstDisagreements": first_bad,
                               "identity": "source record offset + in-record ordinal",
                               "evidence": "vendor pairing of the published, source-re-read "
                                           "values (compare_dll)"}})
        totals["rowsChecked"] += agree + disagree
        totals["rowsDisagree"] += disagree
        totals["companionsAllRowsAgree"] += int(disagree == 0 and lengths_ok)
    return {"rule": "each published validity class equals the class recomputed from the "
                    "source-bound suspected-code evidence at the row's source identity; "
                    "aggregate rule counts are reconciled separately",
            **dict(totals), "channels": out,
            "limitation": "rows whose source identity, value and vendor evidence are all "
                          "identical cannot be told apart; a swap between them is harmless "
                          "because their recomputed class is the same"}


def reconcile(xrk, dataset_root, dump_dir, accepted_dir, out):
    data = open(xrk, "rb").read()
    sha = hashlib.sha256(data).hexdigest()
    pub = load_published(dataset_root)
    c = pub["content"]
    res = {"tool": "aim_xrk_validation", "toolVersion": TOOL_VERSION, "sha256": sha,
           "generationId": pub["generationId"],
           "publishedBy": [c["adapter"], c["adapterVersion"]],
           "sourceShaMatchesEnvelope": c["sourceSha256"] == sha}
    # 1. every published sample against the source bytes
    res["sourceReread"] = reread_published(data, pub)
    # 2. against the ACCEPTED E3.4-A evidence: counts and sequence hashes
    acc = json.load(open(os.path.join(accepted_dir, "account.json"), encoding="utf-8"))
    rows, agree = [], collections.Counter()
    for a in acc["channels"]:
        p = pub["channels"].get(str(a["index"]))
        s = p["samples"] if p else []
        h = _seq_hash(s) if s else None
        same = len(s) == a["samples"] and h == a["sequenceSha256"]
        agree["channelsIdentical" if same else "channelsDiffering"] += 1
        if not same:
            rows.append({"index": a["index"], "accepted": a["samples"], "published": len(s),
                         "published?": p is not None})
    res["acceptedEvidence"] = {"rule": "per channel: published sample count and sha256 "
                                       "of the (timestamp, value) sequence equal the "
                                       "accepted E3.4-A account.json",
                               **dict(agree), "differences": rows}
    # 3. the accepted DLL comparison re-run on the PUBLISHED values
    chans, groups, _ = definitions(data)
    w, evx = published_walk(data, pub, c["byteAccounting"])
    evx.update(file=os.path.basename(xrk), sha256=sha)
    _e, cmp_pub = compare_dll(xrk, dump_dir, built=(data, chans, groups, w, evx))
    dacc = json.load(open(os.path.join(accepted_dir, "dll-compare.json"),
                          encoding="utf-8"))["dll"]
    # rows are compared without the keys tool 0.6.0 added (ADDED_0_6): evidence
    # written by earlier versions does not carry them
    same_rows = sum(1 for a, b in zip(dacc["channels"], cmp_pub["channels"])
                    if _strip_0_6(a) == _strip_0_6(b))
    inv_a = {k: v for k, v in dacc.get("repeatedRunInventory", {}).items() if k != "decision"}
    inv_b = {k: v for k, v in cmp_pub.get("repeatedRunInventory", {}).items()
             if k != "decision"}
    res["vendorReference"] = {
        "rule": "compare_dll() of the accepted E3.4-A comparison, run on the published "
                "values instead of the reader's walk; result compared with the accepted "
                "dll-compare.json",
        "channelRows": len(cmp_pub["channels"]), "channelRowsIdenticalToAccepted": same_rows,
        "everythingElseIdentical": all(
            _strip_0_6(dacc.get(k)) == _strip_0_6(cmp_pub.get(k)) for k in set(dacc) | set(cmp_pub)
            if k not in ("channels", "repeatedRunInventory")),
        "comparedWithout": list(ADDED_0_6),
        "repeatedRunInventoryIdentical": inv_a == inv_b}
    # 3b. E3.4-C F02: independent row-level validity reconciliation
    res["validityReconciliation"] = validity_reconcile(pub, cmp_pub)
    # 4. the five verdicts recomputed from the published comparison
    tmp = os.path.join(os.path.dirname(os.path.abspath(out)), "_published_evidence")
    os.makedirs(tmp, exist_ok=True)
    acc_pub = dict(acc, accounting=c["byteAccounting"])
    for name, obj in (("account.json", acc_pub),
                      ("dll-compare.json", {"recording": acc["file"], "sha256": sha,
                                            "dll": cmp_pub}),
                      ("garage.json", json.load(open(os.path.join(accepted_dir, "garage.json"),
                                                     encoding="utf-8")))):
        with open(os.path.join(tmp, name), "w", encoding="utf-8", newline="\n") as f:
            json.dump(obj, f)
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        verdicts(tmp)
    vp = json.load(open(os.path.join(tmp, "verdicts.json"), encoding="utf-8"))
    va = json.load(open(os.path.join(accepted_dir, "verdicts.json"), encoding="utf-8"))
    res["comparisonCoverage"] = vp["comparisonCoverage"]
    res["comparisonCoverageIdenticalToAccepted"] = \
        vp["comparisonCoverage"] == va["comparisonCoverage"]
    res["channelVerdictsIdenticalToAccepted"] = sum(
        1 for a, b in zip(va["channels"], vp["channels"]) if a["verdicts"] == b["verdicts"])
    res["channelVerdicts"] = len(va["channels"])
    res["summary"] = vp["summary"]
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)
    res["sourceUnchanged"] = hashlib.sha256(open(xrk, "rb").read()).hexdigest() == sha
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({"out": out, "sourceUnchanged": res["sourceUnchanged"]}))
    return 0 if res["sourceUnchanged"] else 1


def main(argv):
    if argv[:1] == ["verdicts"] and len(argv) == 2:
        return verdicts(argv[1])
    if argv[:1] == ["reconcile"] and len(argv) == 6:
        return reconcile(*argv[1:])
    if argv[:1] == ["provenance"] and len(argv) >= 3:
        return provenance(argv[1], argv[2:])
    if len(argv) < 3:
        print(__doc__)
        return 2
    cmd, path, out = argv[0], argv[1], argv[-1]
    before = sha256_file(path)
    if cmd == "account":
        _d, _c, _g, _w, ev = build(path)
        res = ev
    elif cmd == "garage":
        ev, cmp_ = compare_garage(path, argv[2])
        res = {"recording": ev["file"], "sha256": ev["sha256"], "garage": cmp_}
    elif cmd == "dll":
        ev, cmp_ = compare_dll(path, argv[2])
        res = {"recording": ev["file"], "sha256": ev["sha256"], "dll": cmp_}
    else:
        print(__doc__)
        return 2
    after = sha256_file(path)
    res["sourceUnchanged"] = before == after
    with open(out, "w", newline="\n") as f:
        json.dump(res, f, indent=1, sort_keys=False)
    print(json.dumps({"out": out, "sourceUnchanged": before == after}))
    return 0 if before == after else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
