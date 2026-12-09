#!/usr/bin/env python3
"""E3.3: independent accuracy validation of a MaxxECU .MaxxECU-Zip-log.

Standalone evidence tool (REPORT.md §38, §39). adef/ never imports it, and
it imports nothing from adef/: it is the independent reference the
production adapter (adef/adapters/maxxecu_log_adapter.py) is checked
against. Standard library only. Its input is opened read-only and nothing
is written except the optional --json summary.

Exit status (E3.3-A-F06/F07: an incomplete comparison or an unresolved
discrepancy never reads as success):
  0  accepted   every precondition held and every comparison was complete
                with zero unresolved discrepancies
  1  not accepted   comparisons were complete but at least one acceptance
                condition failed (listed under "acceptance")
  2  rejected   a structural precondition or a completeness requirement
                failed; no result is produced
  3  error      an unexpected exception; only its type is printed, never
                its message (a message can carry a path or filename)

Sections of the machine-readable summary, each with its own scope (see
"accuracy_scope"; never merged into one "accuracy" figure, E3.3-A-F05):

  source              member identity by ROLE, zip CRC, raw text structure,
                      read WITHOUT Garage; every structural requirement is
                      ENFORCED (E3.3-A-F08), not only recorded
  garage              Garage's unmodified parser (pinned vendor snapshot):
                      channel count, identity, order, per-channel sample
                      counts and total cells must all match the raw source
                      before a single cell is compared (E3.3-A-F06)
  mtune_csv           (with --mtune-csv) MTune's CSV export: rows, columns,
                      header identity/order and row width must all match
                      before cells are compared exactly and at float32
                      (E3.3-A-F07)
  timestamp           per-token exact integer conversion of
                      "Log Timestamp [498]" into 10 us ticks (Decimal, no
                      float); >2 decimals REJECTED, never rounded
  durations           Garage nominal duration (rows x LogRate), Garage
                      nominal final-sample time ((rows-1) x LogRate) and the
                      reconstructed final-sample time, kept distinct
                      (E3.3-A-F09)
  source_bound_evidence
                      native MTune observations, engine expectations and
                      provenance interpretations that were made for ONE
                      verified source; applied only when the input's sha256
                      is that source's (E3.3-A-F09), otherwise "not
                      applicable"
  status_semantics    definition lookup codes inside scaled value columns
  sample_and_hold     recorded rows vs observed changes vs configured rate
                      limits; acquisitions NOT DETERMINABLE
  provenance          every date/time the file carries, by member ROLE,
                      with meaning and uncertainty (E3.3-A-F10)
  accuracy_scope      each kind of agreement, stated separately
  acceptance          the conditions behind the exit status

Privacy (REPORT.md §38.13 decision 3, E3.3-A-F10): the outer filename is
never emitted; a member name is emitted only when it matches a documented
MTune pattern; LogMetaData is emitted only as recognised, validated keys;
channel header text is passed through the same email-/VIN-shaped
redaction ADEF applies to free text; rejection and error messages carry
counts, indices and roles, never a filename, path or member name.

Usage:
  python -I tools/maxxecu_log_validation.py LOG.MaxxECU-Zip-log
         [--mtune-csv EXPORT.csv] [--json OUT.json]
"""
from __future__ import annotations

import argparse
import collections
import csv
import decimal
import hashlib
import io
import json
import math
import pathlib
import re
import statistics
import struct
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
GARAGE = ROOT / "vendor" / "garage-snapshot"
HEAD = re.compile(r"^(.*) \[(\d+)\]$")
NUM = re.compile(r"^-?\d+(\.\d+)?$")
TS_HEADER = "Log Timestamp [498]"
TICKS_PER_MS = 100          # 10 us ticks: the definition's own 0.01 ms scale
MAX_TS_DECIMALS = 2
D = decimal.Decimal

#: Privacy (REPORT.md §38.13, decision 3): an archive member name is emitted
#: only when it matches one of MTune's documented naming patterns.
MEMBER_PATTERNS = {
    "log": re.compile(r"^log_\d{4}-\d{2}-\d{2}_\d{6}_\d{3}\.MaxxECU-Log$"),
    "embedded_tune": re.compile(r"^Embedded Tune \d{4}-\d{2}-\d{2}_\d{6}\.MaxxECU-save$"),
    "log_metadata": re.compile(r"^fileinfo\d{2}\.LogMetaData$"),
}
WITHHELD = "withheld (does not match a documented MTune pattern)"

#: The same two narrow patterns ADEF's existing free-text safeguard uses
#: (adef/adapters/haltech_definition_adapter.py _sanitize_pii; E2.6-F07,
#: E2 final closure). Restated, not imported: this tool stays independent
#: of adef/.
EMAIL_LIKE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
VIN_LIKE = re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b")

#: LogMetaData keys this tool recognises and emits (validated). Any other
#: key is counted, never echoed (E3.3-A-F10: unrestricted text).
LOGMETADATA_KEYS = {"LogRate": re.compile(r"^\d+(\.\d+)?$")}

# ------------------------------------------------- source-bound evidence
#: E3.3-A-F09: observations made for ONE verified source and valid for it
#: alone. Keyed by that source's sha256; nothing here is applied to any
#: other input.
PORSCHE_914_SHA256 = "ece07bb1276cb8c5fa9ad385f4a28368139996ce77c3fc50df18eea2d9b7329f"
SOURCE_BOUND_EVIDENCE = {
    PORSCHE_914_SHA256: {
        "source": "Porsche 914 MaxxECU log verified in E3.3-A (REPORT.md §34, §38)",
        #: Manual readings of MaxxECU MTune 1.162.1's log viewer, offline, on
        #: a scratch copy, 2026-12-09. Each label is a view-edge time at 1 ms
        #: display resolution. MTune showed no row number, so every row
        #: association below is INFERRED by nearest time, never verified.
        "mtune_reference_points": [
            {"label": "47.316s", "seconds": "47.316",
             "evidence": "mtune-ref-1_view-end_47.316s.jpg",
             "context": "right edge of the default view at log open"},
            {"label": "10m 36.294s", "seconds": "636.294",
             "evidence": "mtune-ref-2_view-start_10m36.294s.jpg",
             "context": "left edge of a 240 s view near the end"},
            {"label": "14m 33.050s", "seconds": "873.050",
             "evidence": "mtune-ref-3_view-end_14m33.050s.jpg",
             "context": "right edge of the same view before scrolling fully right"},
            {"label": "14m 36.263s", "seconds": "876.263",
             "evidence": "mtune-ref-4_view-end_14m36.263s_end-of-log.jpg",
             "context": "right edge with the view scrolled to the end of the log"},
        ],
        "mtune_supplementary_points": [
            {"label": "0.000s", "seconds": "0.000",
             "evidence": "mtune-sup-a_view-start_0.000s_origin.jpg",
             "context": "left edge with the view scrolled to the start of the log"},
            {"label": "3m 59.984s", "seconds": "239.984",
             "evidence": "mtune-sup-b_view-end_3m59.984s.jpg",
             "context": "right edge of the 240 s view at the start of the log"},
        ],
        "mtune_log_info": {"Downloaded": "2025-04-27 16:26:55",
                           "Average log rate": "25.0 Hz",
                           "source": "MTune 1.162.1 log viewer, Log info tab"},
        "engine": {
            "rpm": "RPM [61]", "trigger_counter": "Trigger counter [36]",
            "home_counter": "Home counter [37]",
            "expected_teeth_per_rev": "58 (60-2 missing-tooth wheel per this "
                                      "source's embedded tune)",
            "expected_crank_revs_per_home_pulse": "2 (cam at half crank speed)",
        },
        "provenance_interpretation": {
            "log member name time": (
                "consistent with the START OF THE DOWNLOAD (MX-04)",
                "inference (ordering argument); not documented by MaxxECU"),
            "embedded tune member name time": (
                "MTune docs (mtune-file_formats.html): for an ECU-internal log the "
                "tune is saved right after the download finishes; for a PC-recorded "
                "log it is the tune when the log started",
                "verified bytes; that this is an ECU-internal log is inference "
                "(MTune labels it 'Downloaded'; the tune has 'Logging Enable' = 1)"),
            "constraint": "a 876.26 s recording cannot have started at the name "
                          "time if the archive was finished 9-10 s later",
        },
    },
}


def _f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


def _role(name: str) -> str:
    n = name.lower()
    if n.endswith(".maxxecu-log"):
        return "log"
    if n.endswith(".maxxecu-save"):
        return "embedded_tune"
    if n.endswith(".logmetadata"):
        return "log_metadata"
    return "other"


def redact(text: str) -> str:
    """Email-/VIN-shaped substrings replaced, as ADEF does for free text."""
    text = EMAIL_LIKE.sub("[REDACTED-EMAIL-LIKE]", text)
    return VIN_LIKE.sub("[REDACTED-VIN-LIKE]", text)


def preserves_value(tok: str, value) -> bool:
    """E3.3-B-F01: does `value` (a double, as the accepted canonical form
    serializes it: repr()) carry exactly the decimal value the token
    states? Exact Decimal comparison - never float(token) == value, which
    is true for "9007199254740993" vs 9007199254740992.0 and for
    "1.00000000000000001" vs 1.0. Ordinary decimal fractions pass (they
    round-trip to the same decimal), trailing zeros are harmless, and a
    non-finite or missing value never passes."""
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, float) and not math.isfinite(value):
        return False
    return D(repr(float(value))) == D(tok) if isinstance(value, float) else D(value) == D(tok)


class Rejected(Exception):
    """A precondition or completeness requirement does not hold. The
    message is written by this tool and carries only counts, indices and
    roles - never a filename, path, member name or channel name."""


# ----------------------------------------------------------------- source
def _parse_logmetadata(data: bytes) -> dict:
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError:
        return {"recognised": {}, "other_keys": None,
                "status": "not ASCII; not interpreted, not emitted"}
    rec, other = {}, 0
    for line in text.splitlines():
        if not line.strip():
            continue
        k, sep, v = line.partition("=")
        k, v = k.strip(), v.strip()
        pat = LOGMETADATA_KEYS.get(k)
        if sep and pat and pat.match(v) and k not in rec:
            rec[k] = v
        else:
            other += 1
    return {"recognised": rec, "other_keys": other,
            "status": "recognised keys validated and emitted; other lines counted only"}


def read_raw(path: pathlib.Path) -> dict:
    """Independent raw read. Every structural requirement is a precondition
    (E3.3-A-F08): a malformed input raises Rejected, it is never repaired."""
    data = path.read_bytes()
    out: dict = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise Rejected("not a readable zip archive") from None
    with z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        if len(names) != len(set(names)):
            raise Rejected("duplicate archive member names")
        roles = collections.Counter(_role(n) for n in names)
        for role in ("log", "embedded_tune", "log_metadata"):
            if roles[role] > 1:
                raise Rejected(f"ambiguous archive: {roles[role]} members with role {role!r}")
        if roles["log"] != 1:
            raise Rejected("expected exactly one log member, found 0")
        try:
            bad = z.testzip()
        except (zipfile.BadZipFile, OSError, EOFError):
            bad = "unreadable"
        if bad is not None:
            raise Rejected("zip CRC/integrity check failed")
        out["testzip"] = None
        # E3.3-A-F10: members are associated by ROLE (an internal identity),
        # never by the (possibly withheld) emitted name.
        by_role, members = {}, []
        for i in infos:
            role = _role(i.filename)
            ok = bool(MEMBER_PATTERNS.get(role) and MEMBER_PATTERNS[role].match(i.filename))
            body = z.read(i)
            rec = {"role": role, "name_matches_documented_pattern": ok,
                   "name": i.filename if ok else WITHHELD,
                   "size": i.file_size, "crc": f"{i.CRC:08x}",
                   "zip_date_time": "%04d-%02d-%02d %02d:%02d:%02d" % i.date_time,
                   "sha256": hashlib.sha256(body).hexdigest()}
            members.append(rec)
            if role != "other":
                by_role[role] = {"public": rec, "_name": i.filename, "_bytes": body}
        out["members"] = members
        out["unrecognised_members"] = roles["other"]
    meta = by_role.get("log_metadata")
    out["logmetadata"] = _parse_logmetadata(meta["_bytes"]) if meta else None
    b = by_role["log"]["_bytes"]

    # ---- record delimiters (F08)
    crlf = b.count(b"\r\n")
    if b.count(b"\r") != crlf or b.count(b"\n") != crlf:
        raise Rejected("record delimiters: bare CR or LF present (CRLF required)")
    if not b.endswith(b"\r\n"):
        raise Rejected("final record is not terminated by CRLF")
    lines = b[:-2].split(b"\r\n")
    empty = sum(1 for ln in lines if ln == b"")
    if empty:
        raise Rejected(f"{empty} empty line(s)")
    no_tab = sum(1 for ln in lines if not ln.endswith(b"\t"))
    if no_tab:
        raise Rejected(f"{no_tab} line(s) without the trailing tab")
    out.update({"crlf": crlf, "ends_with_crlf": True, "empty_lines": 0,
                "lines_without_trailing_tab": 0})

    # ---- header (F08)
    try:
        header = lines[0][:-1].decode("cp1252")
    except UnicodeDecodeError:
        raise Rejected("header is not decodable as cp1252") from None
    heads = header.split("\t")
    m = [HEAD.match(h) for h in heads]
    bad_heads = sum(1 for x in m if not x)
    if bad_heads:
        raise Rejected(f"{bad_heads} malformed channel header(s) (expected 'Name [index]')")
    ids = [int(x.group(2)) for x in m]
    names = [x.group(1) for x in m]
    dup_ids = sum(1 for v in collections.Counter(ids).values() if v > 1)
    if dup_ids:
        raise Rejected(f"{dup_ids} duplicate channel identity/identities")
    dup_names = sum(1 for v in collections.Counter(names).values() if v > 1)
    if dup_names:
        raise Rejected(f"{dup_names} duplicate channel name(s) (would collide in "
                       f"Garage's name-keyed result)")

    # ---- rows (F08)
    rows = lines[1:]
    if not rows:
        raise Rejected("no data rows")
    cols = [[] for _ in heads]
    for r_i, r in enumerate(rows):
        try:
            s = r[:-1].decode("ascii")
        except UnicodeDecodeError:
            raise Rejected(f"non-ASCII bytes in data row {r_i}") from None
        cells = s.split("\t")
        if len(cells) != len(heads):
            raise Rejected(f"data row {r_i} has {len(cells)} fields; the header has "
                           f"{len(heads)}")
        for j, t in enumerate(cells):
            if not NUM.match(t):
                raise Rejected(f"invalid numeric token at data row {r_i}, column {j}")
            cols[j].append(t)
    out.update({"channels": len(heads), "rows": len(rows),
                "cells": len(heads) * len(rows),
                "header_grammar_ok": True, "duplicate_ids": 0, "duplicate_names": 0,
                "row_width_uniform": True, "numeric_tokens_ok": True,
                "trailing_zero_tokens": sum(1 for col in cols for t in col
                                            if "." in t and t.endswith("0"))})
    return {"summary": out, "heads": heads, "ids": ids, "names": names,
            "cols": cols, "roles": by_role}


# ----------------------------------------------------------------- Garage
def run_garage(path: pathlib.Path):
    sys.path.insert(0, str(GARAGE))
    sys.dont_write_bytecode = True
    from parsers import maxxecu_log  # noqa: E402  (pinned, unmodified)
    log, series = maxxecu_log.series(path)
    tune = maxxecu_log.embedded_tune(path)
    return log, series, tune


def reconcile_garage(raw: dict, log: dict, series: dict) -> dict:
    """E3.3-A-F06: completeness is established BEFORE any cell is compared.
    Channel count, identity and order, Garage's row count, every
    per-channel sample count and the total compared cells must all equal
    the raw source's independently established structure; any gap or
    surplus raises Rejected. zip() is never trusted to align sequences."""
    heads, rows = raw["heads"], raw["summary"]["rows"]
    expected_cells = len(heads) * rows
    issues = []
    got_heads = [f"{c['name']} [{c['id']}]" for c in log["channels"]]
    if len(got_heads) != len(heads):
        issues.append(f"Garage reports {len(got_heads)} channels; source has {len(heads)} "
                      f"({'missing' if len(got_heads) < len(heads) else 'surplus'})")
    elif got_heads != heads:
        diff = sum(1 for a, b in zip(got_heads, heads) if a != b)
        issues.append(f"{diff} channel position(s) differ in identity or order")
    if log.get("rows") != rows:
        issues.append(f"Garage reports {log.get('rows')} rows; source has {rows}")
    if len(series) != len(heads):
        issues.append(f"Garage series holds {len(series)} columns; source has "
                      f"{len(heads)} (duplicate names collapse, or columns missing/surplus)")
    elif list(series) != raw["names"]:
        issues.append("Garage series column order or names differ from the source")
    for j, name in enumerate(raw["names"]):
        col = series.get(name)
        if col is None:
            issues.append(f"column {j}: absent from Garage series")
        elif len(col) != rows:
            issues.append(f"column {j}: Garage holds {len(col)} samples; source has {rows} "
                          f"({'missing' if len(col) < rows else 'surplus'})")
    if issues:
        raise Rejected("Garage reconciliation incomplete: " + "; ".join(issues[:6])
                       + (f"; +{len(issues) - 6} more" if len(issues) > 6 else ""))
    mism = cells = nones = lost = 0
    for j, name in enumerate(raw["names"]):
        toks, vals = raw["cols"][j], series[name]
        for i in range(rows):
            cells += 1
            v = vals[i]
            nones += v is None
            # E3.3-B-F01: "mismatched" is judged on the token's exact decimal
            # value, not on float(token) == v; "precision_lost" separately
            # counts tokens no double can carry (even float(token) loses them).
            mism += not preserves_value(toks[i], v)
            lost += not preserves_value(toks[i], float(toks[i]))
    if cells != expected_cells:
        raise Rejected(f"compared {cells} cells; {expected_cells} expected")
    return {"complete": True, "expected_cells": expected_cells, "cells": cells,
            "mismatched": mism, "precision_lost_tokens": lost,
            "mismatch_rule": "exact Decimal value of the token vs Decimal(repr(value)) "
                             "(E3.3-B-F01)",
            "none_cells": nones, "headers_match": True,
            "channels": len(log["channels"]), "rows": log["rows"],
            "every_token_recoverable_from_its_double": lost == 0,
            "garage_rate_s": log["rate_s"], "garage_duration_s": log["duration_s"],
            "garage_date": log["date"], "garage_time": log["time"],
            "embedded_tune_firmware": None}


def reconcile_mtune_csv(raw: dict, csv_path: pathlib.Path) -> dict:
    """E3.3-A-F07: the export must account for every expected source row and
    column - exact row count, exact column count, header identity and order,
    uniform row width, compared cells == rows x columns - before its cells
    are compared. Anything incomplete, surplus or misaligned is Rejected."""
    data = csv_path.read_bytes()
    try:
        text = data.decode("cp1252")
    except UnicodeDecodeError:
        raise Rejected("CSV export is not decodable as cp1252") from None
    if not text.endswith("\r\n"):
        raise Rejected("CSV export's final record is not terminated by CRLF")
    recs = list(csv.reader(io.StringIO(text, newline="")))
    if not recs:
        raise Rejected("CSV export is empty")
    # MTune writes a trailing delimiter on every line (one empty last field).
    trailing = [bool(r) and r[-1] == "" for r in recs]
    if all(trailing):
        recs = [r[:-1] for r in recs]
    elif any(trailing):
        raise Rejected("CSV export's trailing delimiter is not uniform across records")
    header, body = recs[0], recs[1:]
    heads, rows = raw["heads"], raw["summary"]["rows"]
    if len(header) != len(heads):
        raise Rejected(f"CSV header has {len(header)} columns; source has {len(heads)}")
    if header != heads:
        raise Rejected(f"{sum(1 for a, b in zip(header, heads) if a != b)} CSV header "
                       f"position(s) differ in identity or order")
    if len(body) != rows:
        raise Rejected(f"CSV holds {len(body)} data rows; source has {rows} "
                       f"({'missing' if len(body) < rows else 'surplus'})")
    widths = collections.Counter(len(r) for r in body)
    if set(widths) != {len(heads)}:
        raise Rejected(f"CSV row widths {sorted(widths)} differ from the header width "
                       f"{len(heads)}")
    exact = f32 = diff = cells = 0
    for i, r in enumerate(body):
        for j in range(len(heads)):
            try:
                c = float(r[j])
            except ValueError:
                raise Rejected(f"non-numeric CSV cell at data row {i}, column {j}") from None
            t = float(raw["cols"][j][i])
            cells += 1
            if c == t:
                exact += 1
            elif _f32(c) == _f32(t):
                f32 += 1
            else:
                diff += 1
    expected = rows * len(heads)
    if cells != expected:
        raise Rejected(f"compared {cells} CSV cells; {expected} expected")
    return {"complete": True, "export_sha256": hashlib.sha256(data).hexdigest(),
            "export_settings": "CSV-file, 'Save CSV-file with localized units' unticked",
            "header_identical_in_order": True, "rows": len(body), "columns": len(header),
            "expected_cells": expected, "cells_compared": cells,
            "columns_added_by_export": [],
            "cells_exact_as_double": exact, "cells_equal_only_at_float32": f32,
            "cells_different": diff}


# ------------------------------------------------------------- timestamp
def timestamp(raw: dict) -> dict:
    if TS_HEADER not in raw["heads"]:
        raise Rejected(f"{TS_HEADER} absent")
    toks = raw["cols"][raw["heads"].index(TS_HEADER)]
    ticks, decs, float_path_agrees = [], collections.Counter(), True
    for i, t in enumerate(toks):
        d = D(t)
        nd = -d.as_tuple().exponent if d.as_tuple().exponent < 0 else 0
        decs[nd] += 1
        if nd > MAX_TS_DECIMALS:
            raise Rejected(f"Log Timestamp at data row {i} has {nd} decimals; 10 us "
                           f"ticks cannot hold it exactly - rejected, not rounded")
        k = d * TICKS_PER_MS
        if k != k.to_integral_value():
            raise Rejected(f"Log Timestamp at data row {i} is not a whole number of ticks")
        ticks.append(int(k))
        float_path_agrees &= round(float(t) * TICKS_PER_MS) == int(k)
    cum = [0]                      # origin: row 0 is t = 0
    for k in ticks[1:]:            # row i's interval ends at row i (MX-01)
        cum.append(cum[-1] + k)
    nonpos = [i for i, k in enumerate(ticks) if i > 0 and k <= 0]
    return {
        "tokens_checked": len(toks),
        "token_decimal_places": {str(k): v for k, v in sorted(decs.items())},
        "every_token_exact_integer_ticks": True,
        "float_round_path_agrees_on_every_token": float_path_agrees,
        "tick": "10 us (0.01 ms, the definition's own scale for index 498)",
        "basis": "relative",
        "origin": "row 0 = 0 ticks; no absolute instant is known (see provenance)",
        "row0_token": toks[0], "row0_ticks": ticks[0],
        "row0_interpretation": "no predecessor row; preserved as data, excluded "
                               "from the cumulative sum",
        "cumulative_rule": "t[0] = 0; t[i] = t[i-1] + ticks[i] for i >= 1 (integer addition)",
        "interval_ticks_min_max": [min(ticks[1:]), max(ticks[1:])] if len(ticks) > 1 else None,
        "intervals_le_zero_after_row0": len(nonpos),
        "strictly_monotonic": not nonpos,
        "final_row": len(ticks) - 1, "final_ticks": cum[-1],
        "final_seconds_exact": str(D(cum[-1]) / D(TICKS_PER_MS * 1000)),
        "final_ticks_if_row0_were_included": cum[-1] + ticks[0],
        "_cum": cum,
    }


def durations(raw: dict, ts: dict, lograte: str | None) -> dict:
    """E3.3-A-F09: three different quantities, never conflated."""
    rows = raw["summary"]["rows"]
    r = D(lograte) if lograte else None
    return {
        "garage_nominal_duration_s": str(rows * r) if r is not None else None,
        "garage_nominal_duration_rule": "rows x LogRate (what Garage reports as duration_s)",
        "garage_nominal_final_sample_s": str((rows - 1) * r) if r is not None else None,
        "garage_nominal_final_sample_rule": "(rows - 1) x LogRate: the nominal time of "
                                            "the last row on Garage's clock",
        "reconstructed_final_sample_s": ts["final_seconds_exact"],
        "reconstructed_final_sample_rule": "cumulative Log Timestamp ticks at the last row",
    }


def mtune_reference_points(ts: dict, lograte: str | None, points: list) -> list:
    """E3.3-A-F09: keeps three things apart - the label MTune drew
    (independently observed), the row associated with it (INFERRED by
    nearest cumulative time) and row identity (NOT independently verified:
    MTune displayed no row number). This is nearest-time matching, not
    row-by-row native timestamp agreement."""
    cum = ts["_cum"]
    out = []
    for p in points:
        target = D(p["seconds"]) * 1000 * TICKS_PER_MS        # in ticks
        i = min(range(len(cum)), key=lambda k: abs(cum[k] - target))
        t_s = D(cum[i]) / D(TICKS_PER_MS * 1000)
        gap_ms = min((cum[i] - cum[i - 1]) if i > 0 else 10**9,
                     (cum[i + 1] - cum[i]) if i + 1 < len(cum) else 10**9) / TICKS_PER_MS
        row_clock = D(i) * D(lograte) if lograte else None
        diff_ms = (t_s - D(p["seconds"])) * 1000
        out.append({
            "native_observation": {
                **{k: p[k] for k in ("label", "seconds", "evidence", "context")},
                "status": "independently observed (manual reading of MTune's viewer)"},
            "row_association": {
                "method": "nearest cumulative-tick time to the observed label",
                "status": "INFERRED, not observed",
                "inferred_row": i,
                "nearest_neighbour_row_gap_ms": gap_ms,
                "unambiguous": gap_ms / 2 > 0.5},
            "row_identity_independently_verified": False,
            "reconstructed_s_at_inferred_row": str(t_s),
            "difference_ms": float(diff_ms),
            "within_display_rounding_0.5ms": abs(diff_ms) <= D("0.5"),
            "garage_nominal_row_clock_s": str(row_clock) if row_clock is not None else None,
            "garage_nominal_difference_s": float(row_clock - D(p["seconds"]))
            if row_clock is not None else None,
        })
    return out


def timebase_physics(raw: dict, ts: dict, lograte: str | None, engine: dict) -> dict:
    """Source-bound (E3.3-A-F09): the channel names and expectations come
    from the verified source's own bound evidence, never assumed."""
    need = [engine["rpm"], engine["trigger_counter"], engine["home_counter"]]
    if any(h not in raw["heads"] for h in need):
        return {"status": "not applicable: required channels absent"}
    col = {h: [float(x) for x in raw["cols"][raw["heads"].index(h)]] for h in need}
    rpm, tc, hc = col[need[0]], col[need[1]], col[need[2]]
    n = len(rpm)
    iv = [c / TICKS_PER_MS for c in [0] + [b - a for a, b in zip(ts["_cum"], ts["_cum"][1:])]]
    td = [None] + [((tc[i] - tc[i - 1] + 32768) % 65536) - 32768 for i in range(1, n)]

    def ratio(interval_ms):
        e = []
        for i in range(2, n - 2):
            if rpm[i] > 2000 and abs(rpm[i] - rpm[i - 1]) < 0.02 * rpm[i] and td[i] > 0:
                e.append(td[i] / ((rpm[i] + rpm[i - 1]) / 2 / 60 * interval_ms(i) / 1000))
        return ({"mean": round(statistics.mean(e), 4), "sd": round(statistics.pstdev(e), 4),
                 "n": len(e)} if e else {"n": 0})
    nominal_ms = float(lograte) * 1000 if lograte else None
    home_span = hc[-1] - hc[0]
    return {
        "selection": "rows with RPM > 2000, RPM within 2% of previous row, positive tooth delta",
        "trigger_counter_wraps_as": "signed 16-bit",
        "teeth_per_rev_interval_ending_at_row": ratio(lambda i: iv[i]),
        "teeth_per_rev_interval_ending_at_next_row": ratio(lambda i: iv[i + 1]),
        "teeth_per_rev_nominal_lograte": ratio(lambda i: nominal_ms) if nominal_ms else None,
        "expected_teeth_per_rev": engine["expected_teeth_per_rev"],
        "crank_revs_per_home_pulse_timestamp_clock": round(sum(
            rpm[i - 1] / 60 * iv[i] / 1000 for i in range(1, n)) / home_span, 5)
        if home_span else None,
        "crank_revs_per_home_pulse_nominal_clock": round(sum(
            r / 60 * nominal_ms / 1000 for r in rpm[:-1]) / home_span, 5)
        if nominal_ms and home_span else None,
        "expected_crank_revs_per_home_pulse": engine["expected_crank_revs_per_home_pulse"],
    }


# --------------------------------------------------------- status codes
def status_semantics(raw: dict, defs: dict) -> dict:
    out = {}
    for h, i, col in zip(raw["heads"], raw["ids"], raw["cols"]):
        d = defs.get(str(i), {})
        lk = d.get("lookup", "")
        if not lk:
            continue
        key = redact(h)
        scale = d.get("scale", 1)
        if lk.startswith("bitfields") or scale == 1:
            kind = "bitfield" if lk.startswith("bitfields") else "enumeration"
            out[key] = {"kind": kind, "lookup": lk,
                        "treatment": "values are codes by definition; preserved, never "
                                     "decoded into the sample stream",
                        "distinct_values": sorted(set(col), key=float)[:20]}
            continue
        codes = {}
        for part in lk.split(";"):
            k, _, v = part.partition("=")
            if k.strip().lstrip("-").isdigit():
                codes[D(k.strip()) * D(str(scale))] = v.strip()
        lo, hi = d.get("minValue"), d.get("maxValue")
        unambiguous = all(lo is not None and hi is not None and not (lo <= float(c) <= hi)
                          for c in codes)
        per = collections.Counter()
        phys = []
        for t in col:
            dv = D(t)
            if dv in codes:
                per[codes[dv]] += 1
            else:
                phys.append(float(t))
        allv = [float(t) for t in col]

        def stats(v):
            return ({"n": len(v), "min": min(v), "max": max(v),
                     "mean": round(statistics.mean(v), 5)} if v else {"n": 0})
        out[key] = {
            "kind": "status codes inside a scaled measurement column",
            "lookup": lk, "scale": scale, "declared_display_range": [lo, hi],
            "code_values": {str(c): lbl for c, lbl in codes.items()},
            "codes_all_outside_declared_range": unambiguous,
            "rows_holding_each_code": dict(per),
            "rows_holding_a_measurement": len(phys),
            "statistics_all_rows_INCORRECT_mixes_codes": stats(allv),
            "statistics_measurement_rows_only": stats(phys),
        }
    return out


# ------------------------------------------------------- sample-and-hold
def sample_and_hold(raw: dict, ts: dict, tune: dict | None) -> dict:
    s = (tune or {}).get("settings", {})
    slots = [s.get(f"LoggingV2 CH{k}") for k in range(1, 171)]
    listed = [x for x in slots if x]
    list_matches = listed == raw["ids"]
    cum = ts["_cum"]
    per = {}
    violations = 0
    for k, (h, col) in enumerate(zip(raw["heads"], raw["cols"]), 1):
        lim = s.get(f"LoggingV2 RateLimit CH{k}") if list_matches else None
        ch = [r for r in range(1, len(col)) if col[r] != col[r - 1]]
        gaps = [(cum[b] - cum[a]) / TICKS_PER_MS for a, b in zip(ch, ch[1:])]
        mn = min(gaps) if gaps else None
        v = bool(lim) and mn is not None and mn < lim
        violations += v
        per[redact(h)] = {"recorded_rows": len(col), "observed_value_changes": len(ch),
                          "configured_rate_limit_ms": lim,
                          "min_ms_between_observed_changes": mn,
                          "change_sooner_than_limit": v,
                          "actual_acquisitions": "not determinable from the file"}
    return {
        "definitions": {
            "recorded_rows": "rows in the file; every channel has a value on every row",
            "observed_value_changes": "rows whose token differs from the previous row's; "
                                      "not an acquisition count: an update repeating the "
                                      "previous value is invisible",
            "configured_rate_limit_ms": "embedded tune 'LoggingV2 RateLimit CH<n>' (0 = Full), "
                                        "read as a minimum update interval in ms (status: "
                                        "probable); applied only when the tune's channel list "
                                        "equals the header's",
            "actual_acquisitions": "sensor sampling inside the ECU; not recorded in the file",
        },
        "tune_channel_list_equals_header_ids_in_order": list_matches,
        "tune_logging_ch_count": s.get("Logging CH Count"),
        "tune_logging_frequency_hz": s.get("Logging Frequency"),
        "channels_changing_sooner_than_their_limit": violations,
        "limit_histogram": dict(collections.Counter(
            str(p["configured_rate_limit_ms"]) for p in per.values())),
        "per_channel": per,
    }


# ------------------------------------------------------------ provenance
def provenance(raw: dict, bound: dict | None) -> dict:
    """E3.3-A-F10: members are found by ROLE, never by emitted name; a name
    time is parsed only from a name that matched its documented pattern.
    E3.3-A-F09: interpretations are added only for the bound source."""
    roles = raw["roles"]
    log_r, tune_r = roles["log"], roles.get("embedded_tune")
    name_m = (re.search(r"log_(\d{4}-\d{2}-\d{2})_(\d{2})(\d{2})(\d{2})_(\d{3})", log_r["_name"])
              if log_r["public"]["name_matches_documented_pattern"] else None)
    tune_t = (re.search(r"(\d{4}-\d{2}-\d{2})_(\d{2})(\d{2})(\d{2})", tune_r["_name"])
              if tune_r and tune_r["public"]["name_matches_documented_pattern"] else None)
    interp = (bound or {}).get("provenance_interpretation", {})
    na = "not interpreted: no verified evidence is bound to this source"

    def item(what, value, meaning, status):
        return {"what": what, "value": value, "meaning": meaning, "status": status}
    items = [
        item("outer file name", "withheld",
             "host metadata, not part of the source bytes; omitted by reviewer decision "
             "(REPORT.md §38.13)", "policy"),
        item("log member name time",
             f"{name_m.group(1)} {name_m.group(2)}:{name_m.group(3)}:{name_m.group(4)}."
             f"{name_m.group(5)}" if name_m else None,
             interp.get("log member name time", ("written by MTune when it named the "
                                                 "member", na))[0],
             interp.get("log member name time", (None, na))[1]),
        item("zip member timestamps", sorted({m["zip_date_time"]
                                              for m in raw["summary"]["members"]}),
             "time the zip writer stamped each member; DOS format, 2 s resolution, local "
             "time, no zone", "verified bytes; meaning = archive creation"),
        item("embedded tune member name time",
             f"{tune_t.group(1)} {tune_t.group(2)}:{tune_t.group(3)}:{tune_t.group(4)}"
             if tune_t else None,
             interp.get("embedded tune member name time", ("written by MTune", na))[0],
             interp.get("embedded tune member name time", (None, na))[1]),
        item("recording absolute start", None, "not carried by the file", "UNKNOWN"),
        item("time zone", None, "not carried by the file", "UNKNOWN"),
    ]
    if bound:
        items.append(item("MTune 'Downloaded'", bound["mtune_log_info"]["Downloaded"],
                          "MTune's own label for this log",
                          "verified MTune display for the bound source; which file field "
                          "MTune derives it from is not known"))
    return {"items": items, "constraint": interp.get("constraint", na),
            "log_member_zip_date_time": log_r["public"]["zip_date_time"]}


# ----------------------------------------------------------- scope/accept
def accuracy_scope(res: dict) -> list:
    g, mt = res["garage"], res.get("mtune_csv")
    sb = res["source_bound_evidence"]
    refs = sb.get("mtune_reference_points") or []
    coded = {h: v for h, v in res["status_semantics"].items() if "rows_holding_each_code" in v}
    return [
        {"kind": "raw numeric agreement (Garage parser vs raw decimal token)",
         "result": f"{g['cells'] - g['mismatched']}/{g['expected_cells']} expected cells equal "
                   f"as doubles (comparison complete)",
         "does_not_establish": "units, meaning, timing"},
        {"kind": "native application value agreement (MTune CSV vs raw token)",
         "result": (f"{mt['cells_exact_as_double']} exact + {mt['cells_equal_only_at_float32']} "
                    f"equal only at float32, {mt['cells_different']} different, of "
                    f"{mt['expected_cells']} expected (comparison complete)") if mt else "not run",
         "does_not_establish": "that MTune's float32 values are exact; the decimal token is "
                               "more precise"},
        {"kind": "timestamp agreement (cumulative 10 us ticks vs MTune viewer labels)",
         "result": (f"{sum(r['within_display_rounding_0.5ms'] for r in refs)}/{len(refs)} "
                    f"observed labels within 0.5 ms of the reconstructed time at the "
                    f"nearest-time row") if refs else sb.get("status"),
         "does_not_establish": "row-by-row native timestamp agreement (rows are associated "
                               "by nearest time, not verified); absolute time"},
        {"kind": "timestamp physical plausibility (engine physics)",
         "result": (f"teeth/rev {res['timebase_physics']['teeth_per_rev_interval_ending_at_row']}"
                    if isinstance(res.get("timebase_physics"), dict)
                    and "teeth_per_rev_interval_ending_at_row" in res["timebase_physics"]
                    else "not applicable"),
         "does_not_establish": "a calibrated clock; consistency with the bound source's wheel"},
        {"kind": "engineering-unit verification",
         "result": "NOT independently verified: units come from MaxxECU definitions by index; "
                   "unitClass units are probable; user CAN units are user-entered text",
         "does_not_establish": "-"},
        {"kind": "semantic validity",
         "result": "not established for every channel; " + "; ".join(
             f"{h}: {v['rows_holding_each_code']} rows are status codes, not measurements"
             for h, v in coded.items()) + "; rows are fill-forward (sample_and_hold)",
         "does_not_establish": "-"},
    ]


def acceptance(res: dict) -> dict:
    g, mt, ts = res["garage"], res.get("mtune_csv"), res["timestamp"]
    refs = (res["source_bound_evidence"].get("mtune_reference_points") or []) + \
        (res["source_bound_evidence"].get("mtune_supplementary_points") or [])
    cond = [
        ("garage comparison complete", g["complete"]),
        ("garage cells mismatched == 0", g["mismatched"] == 0),
        ("garage None cells == 0", g["none_cells"] == 0),
        ("no token loses its decimal value in the canonical double (E3.3-B-F01)",
         g["precision_lost_tokens"] == 0),
        ("every Log Timestamp token exact in 10 us ticks", ts["every_token_exact_integer_ticks"]),
    ]
    if mt is not None:
        cond += [("MTune CSV comparison complete", mt["complete"]),
                 ("MTune CSV cells different == 0", mt["cells_different"] == 0)]
    if refs:
        cond.append(("every bound MTune label within 0.5 ms at its nearest-time row",
                     all(r["within_display_rounding_0.5ms"] for r in refs)))
    failed = [c for c, ok in cond if not ok]
    return {"accepted": not failed, "conditions": [c for c, _ in cond], "failed": failed,
            "scope": "numeric and timestamp agreement only; see accuracy_scope for what "
                     "this does not establish"}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--mtune-csv")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    p = pathlib.Path(a.log)
    try:
        raw = read_raw(p)
        lm = raw["summary"]["logmetadata"]
        lograte = (lm or {}).get("recognised", {}).get("LogRate")
        log, series, tune = run_garage(p)
        res = {"tool": "tools/maxxecu_log_validation.py", "source": raw["summary"],
               "garage": reconcile_garage(raw, log, series)}
        res["garage"]["embedded_tune_firmware"] = (tune or {}).get("firmware")
        if a.mtune_csv:
            res["mtune_csv"] = reconcile_mtune_csv(raw, pathlib.Path(a.mtune_csv))
        ts = timestamp(raw)
        res["timestamp"] = ts
        res["durations"] = durations(raw, ts, lograte)
        bound = SOURCE_BOUND_EVIDENCE.get(raw["summary"]["sha256"])
        if bound:
            res["source_bound_evidence"] = {
                "status": "applied: input sha256 equals the verified source's",
                "bound_sha256": raw["summary"]["sha256"], "source": bound["source"],
                "mtune_reference_points": mtune_reference_points(
                    ts, lograte, bound["mtune_reference_points"]),
                "mtune_supplementary_points": mtune_reference_points(
                    ts, lograte, bound["mtune_supplementary_points"]),
                "mtune_log_info": bound["mtune_log_info"]}
            res["timebase_physics"] = timebase_physics(raw, ts, lograte, bound["engine"])
        else:
            res["source_bound_evidence"] = {
                "status": "not applicable: no verified native observations are bound to "
                          "this source's sha256"}
            res["timebase_physics"] = {"status": "not applicable: engine expectations are "
                                                 "bound to a different verified source"}
        defs = json.loads((GARAGE / "formats" / "maxxecu_defs.json")
                          .read_text(encoding="utf-8"))["realtime"]
        res["status_semantics"] = status_semantics(raw, defs)
        res["sample_and_hold"] = sample_and_hold(raw, ts, tune)
        res["provenance"] = provenance(raw, bound)
        res["accuracy_scope"] = accuracy_scope(res)
        res["acceptance"] = acceptance(res)
        del ts["_cum"]
    except Rejected as e:
        print(json.dumps({"rejected": str(e)}))
        return 2
    except Exception as e:  # noqa: BLE001 - never echo a message (may carry a path)
        print(json.dumps({"error": type(e).__name__}))
        return 3
    text = json.dumps(res, indent=1, default=str)
    if a.json:
        pathlib.Path(a.json).write_text(text, encoding="utf-8")
    compact = {k: res[k] for k in ("durations", "acceptance")}
    compact["final_ticks"] = res["timestamp"]["final_ticks"]
    compact["status_codes"] = {h: v["rows_holding_each_code"]
                               for h, v in res["status_semantics"].items()
                               if "rows_holding_each_code" in v}
    print(json.dumps(compact, indent=1, default=str))
    return 0 if res["acceptance"]["accepted"] else 1


if __name__ == "__main__":
    sys.exit(main())
