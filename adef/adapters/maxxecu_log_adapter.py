"""maxxecu-log-shim: MaxxECU logged data (.MaxxECU-Zip-log) as a published,
verified time-series dataset (E3.3-B; design REPORT.md §38.9, §38.13).

Values and channel metadata come from Garage's own, unmodified parser
(vendor/garage-snapshot/parsers/maxxecu_log.py: parse_log(), series()).
This adapter adds only what the accepted design assigns to it:

  structural validation  one pass over the log member's raw bytes, before
                         Garage is trusted with anything: one log member,
                         no duplicate/ambiguous members, zip CRC, CRLF
                         records each ending in a tab, no empty line,
                         "Name [index]" headers, no duplicate id or name,
                         every row exactly the header width, every token
                         numeric and ASCII. Any failure REFUSES the source
                         (SourceRefused) - never a silent repair (E3-S06).
  collision detection    Garage's row count, channel identity/order and
                         every column's length must equal the validated
                         structure; Garage's name-keyed result must not
                         have collapsed a column. Any disagreement refuses.
  exact timestamps       "Log Timestamp [498]" token text -> integer 10 us
                         ticks with Decimal (no float): t[0] = 0,
                         t[i] = t[i-1] + ticks[i]. Row 0's own interval is
                         preserved as recorded data and excluded from the
                         sum. More than 2 decimals is refused, not rounded.
                         A non-positive interval after row 0 is preserved
                         and flagged. Without that channel the clock falls
                         back to row index, with a limitation - nominal
                         LogRate is never multiplied in.
  units and provenance   unit plus unitStatus (definition-derived /
                         probable / user-entered / unknown); definition
                         min/max carried as a DISPLAY range, never applied
                         as validity.
  status codes           a scaled channel whose definition lookup names
                         codes that all lie outside its declared range
                         (the lambda channels) keeps every recorded code;
                         a derived "<index>/measurement" channel maps every
                         code row to MISSING (REPORT.md §38.13 decision 1).
                         A code that could also be a reading is not
                         resolved: no derived channel, a limitation.
  coverage               sourceChannels (denominator: the embedded tune's
                         own LoggingV2 channel list), derivedChannels
                         (adapter-determined, disclosed), channels (total),
                         sourceSamples, derivedSamples, samples (total),
                         archiveMembers (zip central directory) - derived
                         channels never inflate source coverage.
  embedded calibration   the archive's tune through the existing
                         maxxecu-save-shim, linked as embeddedCalibration
                         (serial never emitted).
  publication            stage_generation -> write_channel_samples ->
                         write_manifest -> envelope -> finalize_generation:
                         verify_dataset() is mandatory and a failed
                         generation never replaces a published one.

Privacy (REPORT.md §38.13 decision 3): no outer filename or path anywhere;
an archive member name only when it matches MTune's documented pattern;
header names and user-entered units through ADEF's existing email-/VIN-
shaped redaction; LogMetaData only as validated, recognised keys; every
refusal message carries counts, indices and roles only.

This adapter is NOT registered in adef.core.registry: the registry's
extract() contract returns one envelope and no dataset directory, and a
time-series generation cannot be expressed through it without a core
change E3.3-B does not authorize. Call build_dataset() directly.
"""
from __future__ import annotations

import collections
import decimal
import hashlib
import io
import json
import math
import pathlib
import re
import shutil
import sys
import tempfile
import zipfile

_GARAGE = pathlib.Path(__file__).parents[2] / "vendor" / "garage-snapshot"
if str(_GARAGE) not in sys.path:
    sys.path.insert(0, str(_GARAGE))

from parsers import maxxecu_log as _log  # noqa: E402  (pinned, unmodified)
from parsers import maxxecu_save as _save  # noqa: E402

from adef.adapters import maxxecu_adapter as _tune_shim  # noqa: E402
from adef.adapters.haltech_definition_adapter import (  # noqa: E402
    _EMAIL_LIKE_RE, _VIN_LIKE_RE)
from adef.core import timeseries as ts  # noqa: E402
from adef.core.envelope import (  # noqa: E402
    CanonicalItem, build_envelope, canonical_bytes, sha256_hex)

ADAPTER_ID = "maxxecu-log-shim"
ADAPTER_VERSION = "0.1.2"   # E3.3-B-F01 integer boundary (REPORT.md §41)

TS_HEADER_INDEX = 498                 # "Log Timestamp", uint16 x 0.01 ms
TICKS_PER_MS = 100                    # 10 us ticks = the definition's scale
MAX_TS_DECIMALS = 2
CLOCK_DOMAIN = "ecu-log-timestamp"
FALLBACK_CLOCK_DOMAIN = "row-index"
_HEAD = re.compile(r"^(.*) \[(\d+)\]$")
_NUM = re.compile(r"^-?\d+(\.\d+)?$")
_D = decimal.Decimal
_MEMBER_PATTERNS = {
    "log": re.compile(r"^log_\d{4}-\d{2}-\d{2}_\d{6}_\d{3}\.MaxxECU-Log$"),
    "embedded_tune": re.compile(r"^Embedded Tune \d{4}-\d{2}-\d{2}_\d{6}\.MaxxECU-save$"),
    "log_metadata": re.compile(r"^fileinfo\d{2}\.LogMetaData$"),
}
_LOGMETADATA_KEYS = {"LogRate": re.compile(r"^\d+(\.\d+)?$")}
_WITHHELD = "withheld (does not match a documented MTune pattern)"
_ROLE_ITEM = {"log": "archive/log", "embedded_tune": "archive/embedded-tune",
              "log_metadata": "archive/log-metadata"}


def _preserves_value(t: str):
    """E3.3-B-F01: (ok, float) - whether the accepted canonical numeric
    representation (a double, serialized by serialize_value() as repr())
    preserves the DECIMAL value the source token states. Exact Decimal
    comparison of repr(float(t)) against t: an ordinary decimal fraction
    ("0.95", "40.12") need not be exactly binary, only round-trip to the
    same decimal value; trailing zeros ("40.10") are harmless; a token
    whose value a double cannot carry ("9007199254740993",
    "1.00000000000000001"), or that overflows or underflows to a
    non-finite or zero double, is not preserved. A token with at most 15
    significant digits inside the normal double range round-trips by
    construction (DBL_DIG), so only the rest pays for Decimal."""
    f = float(t)
    if not math.isfinite(f):
        return False, f
    digits = len(t.lstrip("-").replace(".", "").strip("0"))
    if digits <= 15 and (f == 0 or 1e-300 < abs(f) < 1e300) and (f != 0 or digits == 0):
        return True, f
    return _D(repr(f)) == _D(t), f


class SourceRefused(Exception):
    """The source fails a structural precondition. Messages carry counts,
    indices and roles only - never a filename, path or member name."""


def detect(path: str) -> bool:
    return pathlib.Path(path).name.lower().endswith(".maxxecu-zip-log")


def _redact(text, warnings, what):
    if not text:
        return text
    out = text
    if _EMAIL_LIKE_RE.search(out):
        warnings.append(f"{what}: email-address-shaped text redacted")
        out = _EMAIL_LIKE_RE.sub("[REDACTED-EMAIL-LIKE]", out)
    if _VIN_LIKE_RE.search(out):
        warnings.append(f"{what}: VIN-shaped text redacted")
        out = _VIN_LIKE_RE.sub("[REDACTED-VIN-LIKE]", out)
    return out


def _role(name: str) -> str:
    n = name.lower()
    if n.endswith(".maxxecu-log"):
        return "log"
    if n.endswith(".maxxecu-save"):
        return "embedded_tune"
    if n.endswith(".logmetadata"):
        return "log_metadata"
    return "other"


# ------------------------------------------------------- structural pass
def _status_code_rule(d: dict):
    """(kind, codes) for a definition. kind: None (no lookup), "bitfield",
    "enumeration", "status-codes" (every scaled code outside the declared
    range: a derived measurement channel is made) or "ambiguous" (a code
    could also be a reading: not resolved)."""
    lk = (d or {}).get("lookup") or ""
    if not lk:
        return None, {}
    scale = d.get("scale", 1)
    if lk.startswith("bitfields"):
        return "bitfield", {}
    if scale == 1:
        return "enumeration", {}
    codes = {}
    for part in lk.split(";"):
        k, _, v = part.partition("=")
        if re.fullmatch(r"-?\d+", k.strip()):
            codes[_D(k.strip()) * _D(str(scale))] = v.strip()
    lo, hi = d.get("minValue"), d.get("maxValue")
    if codes and lo is not None and hi is not None and all(
            not (_D(str(lo)) <= c <= _D(str(hi))) for c in codes):
        return "status-codes", codes
    return "ambiguous", codes


def _validate(path: pathlib.Path, defs: dict) -> dict:
    data = path.read_bytes()
    out = {"sha256": hashlib.sha256(data).hexdigest()}
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise SourceRefused("not a readable zip archive") from None
    with z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        if len(names) != len(set(names)):
            raise SourceRefused("duplicate archive member names")
        roles = collections.Counter(_role(n) for n in names)
        for role in ("log", "embedded_tune", "log_metadata"):
            if roles[role] > 1:
                raise SourceRefused(f"ambiguous archive: {roles[role]} members "
                                    f"with role {role!r}")
        if roles["log"] != 1:
            raise SourceRefused("expected exactly one log member, found 0")
        try:
            bad = z.testzip()
        except (zipfile.BadZipFile, OSError, EOFError):
            bad = "unreadable"
        if bad is not None:
            raise SourceRefused("zip CRC/integrity check failed")
        members, by_role = [], {}
        for n, i in enumerate(infos):
            role = _role(i.filename)
            ok = bool(_MEMBER_PATTERNS.get(role) and _MEMBER_PATTERNS[role].match(i.filename))
            body = z.read(i)
            rec = {"role": role, "index": n, "nameOk": ok, "_name": i.filename,
                   "size": i.file_size, "crc": f"{i.CRC:08x}",
                   "zipDateTime": "%04d-%02d-%02d %02d:%02d:%02d" % i.date_time,
                   "sha256": hashlib.sha256(body).hexdigest(), "_bytes": body}
            members.append(rec)
            if role != "other":
                by_role[role] = rec
    out["members"], out["byRole"] = members, by_role
    b = by_role["log"]["_bytes"]

    crlf = b.count(b"\r\n")
    if b.count(b"\r") != crlf or b.count(b"\n") != crlf:
        raise SourceRefused("record delimiters: bare CR or LF present (CRLF required)")
    if not b.endswith(b"\r\n"):
        raise SourceRefused("final record is not terminated by CRLF")
    lines = b[:-2].split(b"\r\n")
    if any(ln == b"" for ln in lines):
        raise SourceRefused(f"{sum(1 for ln in lines if ln == b'')} empty line(s)")
    no_tab = sum(1 for ln in lines if not ln.endswith(b"\t"))
    if no_tab:
        raise SourceRefused(f"{no_tab} line(s) without the trailing tab")
    try:
        heads = lines[0][:-1].decode("cp1252").split("\t")
    except UnicodeDecodeError:
        raise SourceRefused("header is not decodable as cp1252") from None
    m = [_HEAD.match(h) for h in heads]
    if not all(m):
        raise SourceRefused(f"{sum(1 for x in m if not x)} malformed channel header(s)")
    ids = [int(x.group(2)) for x in m]
    names = [x.group(1) for x in m]
    if len(set(ids)) != len(ids):
        raise SourceRefused(f"{len(ids) - len(set(ids))} duplicate channel identity/identities")
    if len(set(names)) != len(names):
        raise SourceRefused(f"{len(names) - len(set(names))} duplicate channel name(s) "
                            f"(would collide in Garage's name-keyed result)")
    rows = lines[1:]
    if not rows:
        raise SourceRefused("no data rows")
    # Token text is kept only where this adapter needs it exactly: the
    # timestamp column and status-code columns. Values come from Garage.
    keep = {j for j, i in enumerate(ids)
            if i == TS_HEADER_INDEX
            or _status_code_rule(defs.get(str(i), {}))[0] in ("status-codes", "ambiguous")}
    kept = {j: [] for j in keep}
    # E3.3-B-F01: every token's value, as the canonical double, checked
    # against its exact decimal meaning; compared with Garage's values below.
    values = [[] for _ in heads]
    # E3.3-B-F01 (round 3): each column's exact integer token values, or
    # None once a token is not integral - the reference an int-typed
    # channel's PUBLISHED integers must equal (a double that round-trips
    # by repr() can still hold a different exact integer: 1e18+100 -> +128).
    exact_ints = [[] for _ in heads]
    # Whether every token of the column passes the float rule (Decimal of
    # the double's repr() == token). A token must pass the rule of at least
    # one canonical type here; the rule of the type actually SELECTED is
    # enforced at publication (below, after Garage's values are checked).
    repr_ok_all = [True] * len(heads)
    for r_i, r in enumerate(rows):
        try:
            cells = r[:-1].decode("ascii").split("\t")
        except UnicodeDecodeError:
            raise SourceRefused(f"non-ASCII bytes in data row {r_i}") from None
        if len(cells) != len(heads):
            raise SourceRefused(f"data row {r_i} has {len(cells)} fields; the header "
                                f"has {len(heads)}")
        for j, t in enumerate(cells):
            if not _NUM.match(t):
                raise SourceRefused(f"invalid numeric token at data row {r_i}, column {j}")
            repr_ok, f = _preserves_value(t)
            if "." not in t:
                ei = int(t)
            else:
                dt = _D(t)
                ei = int(dt) if dt == dt.to_integral_value() else None
            int_ok = ei is not None and math.isfinite(f) and int(f) == ei
            if not (repr_ok or int_ok):
                raise SourceRefused(f"numeric token at data row {r_i}, column {j} cannot be "
                                    f"represented without changing its value (precision "
                                    f"loss, overflow or non-finite conversion)")
            values[j].append(f)
            repr_ok_all[j] = repr_ok_all[j] and repr_ok
            if exact_ints[j] is not None:
                if ei is None:
                    exact_ints[j] = None
                else:
                    exact_ints[j].append(ei)
            if j in kept:
                kept[j].append(t)
    out.update({"heads": heads, "ids": ids, "names": names, "rows": len(rows),
                "tokens": kept, "values": values, "exactInts": exact_ints,
                "reprOk": repr_ok_all})
    return out


# ------------------------------------------------------------- timestamps
def _timestamps(tokens: list[str]):
    """Exact integer 10 us ticks from the interval tokens (REPORT.md §38.8 F03)."""
    ticks = []
    for i, t in enumerate(tokens):
        d = _D(t)
        exp = d.as_tuple().exponent
        if exp < -MAX_TS_DECIMALS:
            raise SourceRefused(f"Log Timestamp at data row {i} has {-exp} decimals; "
                                f"10 us ticks cannot hold it exactly (refused, not rounded)")
        k = d * TICKS_PER_MS
        if k != k.to_integral_value():
            raise SourceRefused(f"Log Timestamp at data row {i} is not a whole number of ticks")
        ticks.append(int(k))
    cum = [0]
    for k in ticks[1:]:
        cum.append(cum[-1] + k)
    nonpos = [i for i, k in enumerate(ticks) if i > 0 and k <= 0]
    return ticks, cum, nonpos


def _logmetadata(rec) -> dict:
    if rec is None:
        return {"present": False}
    try:
        text = rec["_bytes"].decode("ascii")
    except UnicodeDecodeError:
        return {"present": True, "recognised": {}, "otherLines": None,
                "status": "not ASCII; not interpreted"}
    found, other = {}, 0
    for line in text.splitlines():
        if not line.strip():
            continue
        k, sep, v = line.partition("=")
        pat = _LOGMETADATA_KEYS.get(k.strip())
        if sep and pat and pat.match(v.strip()) and k.strip() not in found:
            found[k.strip()] = v.strip()
        else:
            other += 1
    return {"present": True, "recognised": found, "otherLines": other,
            "status": "recognised keys validated; other lines counted, never emitted"}


# -------------------------------------------------------------- extraction
def _unit(c: dict, d: dict, warnings: list, idx: int):
    """(unit, unitStatus, note). REPORT.md §38 MX-06: units come from the
    definitions by index; nothing here is independently verified."""
    if not d:
        return None, "unknown", "no MaxxECU definition for this index"
    unit = c.get("unit") or None
    if d.get("unit") == "{y}":
        unit = _redact(unit, warnings, f"channel {idx} user-entered unit")
        return (unit, "user-entered", "typed by the tune's author (CANInVal TextUnit); "
                "free text, not validated") if unit else \
            (None, "unknown", "user-entered unit field is empty")
    if d.get("unit"):
        return unit, "definition-derived", "MaxxECU realtime definition"
    if d.get("unitClass"):
        if unit:
            return unit, "probable", (f"unitClass {d['unitClass']!r}: unit the log stores "
                                      f"inferred by Garage (plausibility / CAN chain), not "
                                      f"independently verified by ADEF")
        return None, "unknown", f"unitClass {d['unitClass']!r}: stored unit not established"
    return None, "unknown", "the definition gives no unit"


def _member_item(rec: dict, warnings: list) -> CanonicalItem:
    role = rec["role"]
    meta = {"role": role, "memberName": rec["_name"] if rec["nameOk"] else _WITHHELD,
            "nameMatchesDocumentedPattern": rec["nameOk"], "sha256": rec["sha256"],
            "size": rec["size"], "crc": rec["crc"],
            "zipDateTime": rec["zipDateTime"],
            "zipDateTimeMeaning": "time the zip writer stamped this member: DOS format, "
                                  "2 s resolution, local time, no zone (archive creation)"}
    if not rec["nameOk"]:
        warnings.append(f"archive member {rec['index']} (role {role}): name withheld - it "
                        f"does not match a documented MTune pattern")
    if rec["nameOk"] and role in ("log", "embedded_tune"):
        mt = re.search(r"(\d{4}-\d{2}-\d{2})_(\d{2})(\d{2})(\d{2})", rec["_name"])
        meta["nameDateTime"] = f"{mt.group(1)} {mt.group(2)}:{mt.group(3)}:{mt.group(4)}"
        meta["nameDateTimeMeaning"] = (
            "written by MTune when it named the member; NOT established as the "
            "recording start (for the one verified source it is consistent with the "
            "download start - an inference, REPORT.md §38 MX-04)"
            if role == "log" else
            "written by MTune when it saved the embedded tune (at download for an "
            "ECU-internal log, at log start for a PC log, per MTune's documentation)")
        meta["nameDateTimeStatus"] = "inference"
    item_id = _ROLE_ITEM.get(role, f"archive/other/{rec['index']}")
    return CanonicalItem(id=item_id, level="archiveMembers", kind="archive-member",
                         provenance="named", meta=meta)


def extract(path) -> dict:
    """Everything except writing: validated, reconciled, in memory. Raises
    SourceRefused on any structural or collision failure."""
    path = pathlib.Path(path)
    defs = _save._defs()["realtime"]
    v = _validate(path, defs)
    warnings: list[str] = []
    rows, heads, ids = v["rows"], v["heads"], v["ids"]

    # ---- Garage, then collision detection against the validated structure
    try:
        glog, series = _log.series(path)
    except Exception as e:  # noqa: BLE001 - type only; a message can carry a path
        raise SourceRefused(f"Garage parser raised {type(e).__name__}") from None
    chans = glog["channels"]
    if len(chans) != len(heads) or any(
            (c["name"], c["id"]) != (n, i) for c, n, i in zip(chans, v["names"], ids)):
        raise SourceRefused("Garage channel list differs from the validated header "
                            "(count, identity or order)")
    if glog["rows"] != rows:
        raise SourceRefused(f"Garage reports {glog['rows']} rows; the validated structure "
                            f"has {rows}")
    if len(series) != len(heads) or list(series) != v["names"]:
        raise SourceRefused("Garage's name-keyed series collapsed or reordered a column")
    for j, n in enumerate(v["names"]):
        col = series[n]
        if len(col) != rows or any(x is None for x in col):
            raise SourceRefused(f"Garage column {j} holds {len(col)} samples "
                                f"(or non-numeric cells); {rows} expected")
        if col != v["values"][j]:
            raise SourceRefused(f"Garage column {j}: value(s) differ from the source "
                                f"tokens' exact decimal values")

    # ---- clock
    sha = v["sha256"]
    if TS_HEADER_INDEX in ids:
        tj = ids.index(TS_HEADER_INDEX)
        ticks, cum, nonpos = _timestamps(v["tokens"][tj])
        clock = {"clockIdentity": ts.clock_identity(sha, CLOCK_DOMAIN),
                 "timestampUnit": "10us", "timestampBasis": "relative"}
        clock_info = {
            "domain": CLOCK_DOMAIN, "tickSeconds": "0.00001",
            "rule": "t[0] = 0; t[i] = t[i-1] + round-free ticks of Log Timestamp[i]",
            "row0IntervalTicks": ticks[0],
            "row0Interpretation": "no predecessor row; preserved as recorded data, "
                                  "excluded from the cumulative time",
            "finalTicks": cum[-1],
            "nonPositiveIntervalsAfterRow0": len(nonpos),
            "nonPositiveIntervalRows": nonpos[:20],
        }
        if ticks[0] >= 0:
            warnings.append("time: row 0's Log Timestamp is not negative; treating it as "
                            "'no predecessor' (excluded from the sum) is an inference here")
        if nonpos:
            warnings.append(f"time: {len(nonpos)} non-positive interval(s) after row 0 are "
                            f"preserved as found; timestamps are not strictly increasing")
    else:
        cum = list(range(rows))
        clock = {"clockIdentity": ts.clock_identity(sha, FALLBACK_CLOCK_DOMAIN),
                 "timestampUnit": "row", "timestampBasis": "relative"}
        clock_info = {"domain": FALLBACK_CLOCK_DOMAIN,
                      "rule": "timestamp = row index; no Log Timestamp channel"}
        warnings.append("time: no 'Log Timestamp [498]' channel - timestamps are row "
                        "indices, real elapsed time is unknown; nominal LogRate is NOT "
                        "applied")

    # ---- embedded tune: channel list (coverage denominator) and rate limits
    tune_rec = v["byRole"].get("embedded_tune")
    tune = None
    if tune_rec is not None:
        try:
            tune = _log.embedded_tune(path)
        except Exception as e:  # noqa: BLE001
            warnings.append(f"embedded tune could not be parsed ({type(e).__name__}); "
                            f"no calibration linked, no source-channel denominator")
    settings = (tune or {}).get("settings", {})
    listed = [x for x in (settings.get(f"LoggingV2 CH{k}") for k in range(1, 171)) if x]
    list_matches = bool(listed) and listed == ids
    if tune is not None and not list_matches:
        warnings.append(f"embedded tune lists {len(listed)} logged channel(s); the header "
                        f"holds {len(heads)} - they differ in count, identity or order")
    ch_count = settings.get("Logging CH Count")
    # E3.3-B-F02: the tune declares its channel count twice. If the two
    # declarations disagree, neither is an established denominator: the
    # source-channel level gets NO expected count (the existing contract
    # for "no independent denominator" - partial, with the core's own
    # limitation line) rather than the list being picked silently.
    count_conflict = (tune is not None and ch_count is not None
                      and ch_count != len(listed))
    if count_conflict:
        warnings.append(f"embedded tune 'Logging CH Count' ({ch_count}) differs from its "
                        f"own LoggingV2 channel list ({len(listed)}); the tune does not "
                        f"establish how many channels were logged, so no source-channel "
                        f"denominator is used")

    # ---- channels
    channels = []           # (id, origin, value_type, samples, item_meta, unit)
    status_channels, ambiguous = [], []
    for j, (c, idx) in enumerate(zip(chans, ids)):
        d = defs.get(str(idx), {})
        vals = series[c["name"]]
        scale = d.get("scale", 1) if d else None
        is_int = (scale is not None and float(scale).is_integer() and scale >= 1
                  and v["exactInts"][j] is not None)
        values = [int(x) for x in vals] if is_int else [float(x) for x in vals]
        # E3.3-B-F01: validate the value actually published, in its selected
        # canonical type, against the exact source token. Float channels were
        # validated in the structural pass (Decimal(repr(value)) == token)
        # and Garage's values must equal those exactly; an int channel's
        # integers must equal the tokens' exact integer values.
        if is_int and values != v["exactInts"][j]:
            raise SourceRefused(f"integer channel at column {j}: a value cannot be "
                                f"published as its exact source integer (unsupported "
                                f"conversion)")
        if not is_int and not v["reprOk"][j]:
            raise SourceRefused(f"float channel at column {j}: a value cannot be "
                                f"published with its exact source decimal value "
                                f"(unsupported conversion)")
        unit, unit_status, unit_note = _unit(c, d, warnings, idx)
        changes = sum(1 for r in range(1, rows) if vals[r] != vals[r - 1])
        lim = settings.get(f"LoggingV2 RateLimit CH{j + 1}") if list_matches else None
        meta = {
            **clock, "derivation": "recorded", "channelOrigin": "source",
            "sourceIndex": idx, "name": _redact(c["name"], warnings, f"channel {idx} name"),
            "definitionGroup": d.get("group") or None,
            "unit": unit, "unitStatus": unit_status, "unitNote": unit_note,
            "unitClass": d.get("unitClass") or None,
            "definitionScale": scale,
            "definitionDisplayRange": [d.get("minValue"), d.get("maxValue")] if d else None,
            "definitionDisplayRangeNote": "MTune display/gauge range from the definition; "
                                          "NOT a physical validity limit and never applied",
            "recordedRows": rows, "observedValueChanges": changes,
            "observedValueChangesNote": "rows whose value differs from the previous row; "
                                        "not an acquisition count",
            "logRateLimitMs": lim,
            "logRateLimitStatus": ("probable: embedded tune 'LoggingV2 RateLimit CH<n>' "
                                   "read as a minimum update interval (0 = full rate)")
            if lim is not None else "not available (no embedded tune channel list "
                                    "matching the header)",
            "acquisitionCount": None,
            "acquisitionCountStatus": "not determinable from the file",
        }
        if idx == TS_HEADER_INDEX:
            meta["timestampRole"] = ("per-row elapsed interval in ms (uint16 x 0.01) from "
                                     "the previous row; the basis of this dataset's clock")
        kind, codes = _status_code_rule(d)
        if kind:
            meta["lookup"] = d.get("lookup")
            meta["lookupKind"] = kind
        if kind in ("bitfield", "enumeration"):
            meta["lookupNote"] = "values are codes by definition; preserved, never decoded"
        if kind in ("status-codes", "ambiguous"):
            toks = v["tokens"][j]
            per = collections.Counter(codes[_D(t)] for t in toks if _D(t) in codes)
            meta["statusCodes"] = {str(k): lbl for k, lbl in codes.items()}
            meta["statusCodeRows"] = dict(sorted(per.items()))
            meta["measurementRange"] = [d.get("minValue"), d.get("maxValue")]
        if kind == "status-codes":
            did = f"{idx}/measurement"
            meta["measurementValidity"] = ("mixed: rows equal to a statusCodes value are "
                                           "status, not measurement - use " + did)
            meta["derivedMeasurementChannel"] = did
            status_channels.append(idx)
            dvals = [ts.MISSING if _D(t) in codes else val
                     for t, val in zip(v["tokens"][j], [float(x) for x in vals])]
            dmeta = {
                **clock, "derivation": "calculated", "channelOrigin": "derived",
                "derivedFrom": str(idx), "name": meta["name"] + " (measurement)",
                "unit": unit, "unitStatus": unit_status, "unitNote": unit_note,
                "derivationRule": "the recorded value where it is a measurement; MISSING "
                                  "where it equals a definition status code (every code: "
                                  + ", ".join(sorted(codes.values())) + ")",
                "statusCodesMappedToMissing": sorted(codes.values()),
                "missingPositions": sum(1 for x in dvals if x is ts.MISSING),
                "measurementPositions": sum(1 for x in dvals if x is not ts.MISSING),
            }
            channels.append((str(idx), "source", "int" if is_int else "float",
                             list(zip(cum, values)), meta, unit))
            channels.append((did, "derived", "float", list(zip(cum, dvals)), dmeta, unit))
            continue
        if kind == "ambiguous":
            meta["measurementValidity"] = ("ambiguous: a status code value lies inside the "
                                           "declared range; codes and readings cannot be "
                                           "told apart - not resolved, no derived channel")
            ambiguous.append(idx)
        channels.append((str(idx), "source", "int" if is_int else "float",
                         list(zip(cum, values)), meta, unit))

    n_src = len(heads)
    n_der = len(channels) - n_src
    if status_channels:
        warnings.append(f"status codes: channel(s) {status_channels} keep their recorded "
                        f"codes; derived '<index>/measurement' channels hold MISSING at "
                        f"every code row - physical statistics use those only")
    if ambiguous:
        warnings.append(f"status codes: channel(s) {ambiguous} carry definition codes that "
                        f"could also be readings; not resolved, no derived channel")
    warnings.append(f"derivedChannels: expected count ({n_der}) is determined by this "
                    f"adapter's own status-code rule, not by an independent source")
    warnings.append("rows are fill-forward at the logger's row rate, not independent "
                    "sensor acquisitions; acquisition counts are not determinable")
    warnings.append("time: relative clock from row 0; the file carries no absolute "
                    "recording start and no time zone")
    warnings.append("units: from MaxxECU definitions by index; none independently "
                    "verified (see each channel's unitStatus)")
    gps = [i for i in ids if "gps" in (defs.get(str(i), {}).get("name", "") + " "
                                       + defs.get(str(i), {}).get("group", "")).lower()]
    warnings.append(f"GPS: {len(gps)} GPS channel(s) present" + (
        f" ({gps}), preserved as recorded channels" if gps else "; GPS data is absent "
                                                                 "from this log"))

    # ---- archive members
    member_items = [_member_item(rec, warnings) for rec in v["members"]]
    lm = _logmetadata(v["byRole"].get("log_metadata"))
    for it in member_items:
        if it.meta["role"] == "log_metadata":
            it.meta["logMetaData"] = lm
            it.meta["logRateNote"] = ("nominal seconds per row; NOT used for time "
                                      "(Log Timestamp is)")
        if it.meta["role"] == "log":
            it.meta["clock"] = clock_info
    if sum(1 for m in v["members"] if m["role"] == "other"):
        warnings.append(f"{sum(1 for m in v['members'] if m['role'] == 'other')} "
                        f"unrecognised archive member(s): described, not interpreted")

    return {"sha256": sha, "rows": rows, "channels": channels, "nSource": n_src,
            "nDerived": n_der,
            "tuneList": listed if tune is not None and not count_conflict else None,
            "listMatches": list_matches, "memberItems": member_items,
            "nMembers": len(v["members"]), "warnings": warnings, "clock": clock_info,
            "tuneMember": tune_rec, "tuneSerial": (tune or {}).get("serial") or None}


def _level_counts(x: dict) -> dict:
    src = [c for c in x["channels"] if c[1] == "source"]
    der = [c for c in x["channels"] if c[1] == "derived"]
    rows = x["rows"]
    listed = x["tuneList"]
    if listed is None:
        src_level = {"expected": None, "extracted": len(src), "unknown": 0}
    else:
        header_ids = {c[4]["sourceIndex"] for c in src}
        src_level = {"expected": len(listed), "extracted": len(src),
                     "unknown": sum(1 for i in listed if i not in header_ids)}
    der_level = {"expected": x["nDerived"], "extracted": len(der), "unknown": 0}
    total = {"expected": (None if src_level["expected"] is None
                          else src_level["expected"] + der_level["expected"]),
             "extracted": len(src) + len(der),
             "unknown": src_level["unknown"]}

    def samples(chs):
        return ts.channel_sample_coverage([{"declared": rows, "read": len(c[3])} for c in chs])
    return {
        "sourceChannels": src_level, "derivedChannels": der_level, "channels": total,
        "sourceSamples": samples(src), "derivedSamples": samples(der),
        "samples": samples(src + der),
        "archiveMembers": {"expected": x["nMembers"], "extracted": len(x["memberItems"]),
                           "unknown": 0},
    }


# ------------------------------------------------------------- publication
def _file_for(cid: str) -> str:
    return "channels/" + cid.replace("/", ".") + ".tsv"


def _calibration(x: dict, gen_dir: pathlib.Path):
    rec = x["tuneMember"]
    if rec is None:
        return None
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="adef-maxxecu-tune-"))
    try:
        p = tmp / "embedded.MaxxECU-save"
        p.write_bytes(rec["_bytes"])
        try:
            env = _tune_shim.run(str(p))
        except Exception as e:  # noqa: BLE001
            x["warnings"].append(f"embedded tune not extracted by maxxecu-save-shim "
                                 f"({type(e).__name__}); no calibration linked")
            return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    text = json.dumps(env, sort_keys=True, ensure_ascii=False)
    if x["tuneSerial"] and x["tuneSerial"] in text:
        raise SourceRefused("embedded calibration output would contain the ECU serial")
    if env["content"]["sourceSha256"] != rec["sha256"]:
        raise SourceRefused("embedded calibration identity mismatch")
    rel = "embedded-calibration/envelope.json"
    (gen_dir / "embedded-calibration").mkdir()
    (gen_dir / rel).write_text(text, encoding="utf-8")
    return {"sourceSha256": rec["sha256"],
            "canonicalContentHash": env["runMetadata"]["contentHash"],
            "envelopePath": rel, "extractedBy": _tune_shim.ADAPTER_ID,
            "extractedByVersion": _tune_shim.ADAPTER_VERSION,
            "archiveMemberItem": "archive/embedded-tune",
            "relationship": "the calibration MTune stored inside this log archive (at "
                            "download for an ECU-internal log, at log start for a PC log, "
                            "per MTune's documentation); NOT established that it was "
                            "unchanged throughout the recording"}


def build_dataset(path, dataset_root) -> dict:
    """Refuse-or-stage: validates and extracts in memory first (nothing is
    written for a refused source), then stages one generation and runs the
    accepted, mandatory verification. Returns {"generationId", "published",
    "verification", "contentHash"}; a failed verification leaves any
    previously published generation current."""
    x = extract(path)
    gen_id, gen_dir = ts.stage_generation(dataset_root)
    manifest, items = [], []
    for cid, origin, vtype, samples, meta, unit in x["channels"]:
        rel = _file_for(cid)
        wm = ts.write_channel_samples(gen_dir / rel, samples, vtype, "int")
        manifest.append({"id": cid, "file": rel, "valueType": vtype,
                         "timestampType": "int", **wm})
        full = {**meta, "samplesFile": rel, "samplesSha256": wm["sha256"],
                "samplesLines": wm["lines"], "samplesBytes": wm["bytes"],
                "samplesValueType": vtype, "samplesTimestampType": "int"}
        ts.validate_channel_metadata(full)
        items.append(CanonicalItem(id=cid, level="channels", kind="timeseries-channel",
                                   provenance="named", unit=unit, meta=full))
    ts.write_manifest(gen_dir, manifest)
    embedded = _calibration(x, gen_dir)
    if embedded is None:
        x["warnings"].append("no embedded calibration linked")
    env = build_envelope(ADAPTER_ID, ADAPTER_VERSION, x["sha256"],
                         items + x["memberItems"], _level_counts(x), x["warnings"])
    if embedded is not None:
        env["content"]["embeddedCalibration"] = embedded
        env["runMetadata"]["contentHash"] = sha256_hex(canonical_bytes(env["content"]))
    (gen_dir / "envelope.json").write_text(
        json.dumps(env, sort_keys=True, ensure_ascii=False), encoding="utf-8")
    result = ts.finalize_generation(dataset_root, gen_id)
    return {"generationId": gen_id, "published": bool(result), "verification": dict(result),
            "contentHash": env["runMetadata"]["contentHash"]}
