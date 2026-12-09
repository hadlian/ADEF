"""Generic, manufacturer-blind time-series primitives: E3.2.

Nothing here knows about any manufacturer or file format - exactly the
same discipline envelope.py and registry.py already hold, and T3 greps
every file under adef/core/ (this one included) to confirm it. This
module adds, on top of the unmodified core:

  - channel_sample_coverage()/coverage_warnings()
                                      per-channel completeness arithmetic
                                      that never describes a successfully
                                      extracted sample as "not extracted"
                                      just because its channel lacked an
                                      independent denominator (E3.2-F08),
                                      plus the matching disclosure text
                                      for build_envelope()'s own, existing
                                      `warnings` extension point.
  - serialize_value()/parse_value()  deterministic, type-preserving,
                                      reversible sample encoding - three
                                      value_types ("int", "float",
                                      "string") plus two independent
                                      sentinels, MISSING and INVALID
                                      (E3.2-F03/F04).
  - write_channel_samples()/
    read_channel_samples()           one channel's (timestamp, value)
                                      pairs as a two-column TSV, with the
                                      TIMESTAMP's own type ("int" or
                                      "float") explicit and preserved -
                                      never silently widened to float
                                      (E3.2-F02).
  - write_manifest()/read_manifest() a versioned, self-describing index
                                      of every channel file in one
                                      generation, including each
                                      channel's value/timestamp types.
  - stage_generation()/
    publish_generation()/
    current_generation()/
    finalize_generation()            dataset-level atomicity: a
                                      generation is built complete under
                                      its own directory before a single,
                                      atomically-replaced pointer file
                                      ever names it current - and now the
                                      ONLY way to move that pointer is
                                      through mandatory, non-bypassable
                                      verification (E3.2-F01).
  - verify_dataset()                 reconciles one generation's envelope
                                      (if present), manifest and actual
                                      files, streaming through each
                                      channel file once (E3.2-F09) to
                                      check existence, hash, byte count,
                                      sample count, record structure
                                      (E3.2-F06), duplicate/unexpected
                                      identifiers, unsafe or
                                      symlink-escaping paths (E3.2-F07),
                                      unsupported format/version, and
                                      recomputed canonical content hashes
                                      for both the envelope and any
                                      embedded calibration envelope
                                      (E3.2-F05) - never raising on
                                      malformed JSON or structure, always
                                      returning a structured result
                                      (E3.2-F06).
  - clock_identity()                 a deterministic, session-specific
                                      clock id from (source bytes' own
                                      hash, clock domain name) - recording
                                      date/time alone does not guarantee
                                      uniqueness across runs.

This module creates no envelope and no adapter. A caller (a future,
not-yet-authorized adapter) is responsible for building the envelope
itself via envelope.py's own build_envelope() and writing it, as
"envelope.json", into the same generation directory this module manages
- that is the "its envelope" half of the generation boundary E3-S01
requires; this module verifies that file if present, it does not create
it, keeping this module's own dependency surface limited to
canonical_bytes()/sha256_hex(), reused rather than reimplemented.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import secrets
from pathlib import Path

from .envelope import canonical_bytes, sha256_hex, _extraction_status

SAMPLES_FORMAT = "adef_timeseries_samples_tsv"
SAMPLES_FORMAT_VERSION = 1

#: Three serialization behaviours, not three display categories - an
#: adapter wanting to show a channel as "digital" (vs. a general integer)
#: carries that as its own CanonicalItem.meta tag; it still serializes
#: here as plain "int" identically, since the file format itself does
#: not need a fourth encoding to say the same thing twice.
VALUE_TYPES = ("int", "float", "string")

#: A timestamp is always either an exact integer (a raw tick/row/sample
#: counter - never float-converted, so two adjacent counter values above
#: 2**53 stay distinct; E3.2-F02) or a float (an already-computed
#: seconds-since-something value, where float precision is the caller's
#: own, already-accepted representation). A timestamp is never a string
#: and never missing - every sample has exactly one position in time.
TIMESTAMP_TYPES = ("int", "float")

_GENERATION_ID_RE = re.compile(r"^[0-9a-f]{16}$")

#: Every one of these manifest fields is now bound to the envelope's own
#: channel metadata (GROK-E3.2-F01) - not only file+hash as before. Key
#: is the envelope meta field name, value is the matching manifest
#: channel field name.
_REQUIRED_SAMPLE_META_KEYS = {
    "samplesFile": "file", "samplesSha256": "sha256",
    "samplesLines": "lines", "samplesBytes": "bytes",
    "samplesValueType": "valueType", "samplesTimestampType": "timestampType",
}

#: Generic, OPTIONAL channel-metadata vocabulary this module understands
#: and validates when present (GROK-E3.2-F07) - never required, and
#: deliberately free of any manufacturer- or format-specific vocabulary:
#: "unit" and "clockIdentity" are free-form strings an adapter chooses,
#: not an enum of known formats or known physical units.
_TIMESTAMP_BASIS_VALUES = ("absolute", "relative", "unknown")
_DERIVATION_VALUES = ("recorded", "calculated", "unknown")


class _PublicationResult(dict):
    """The exact dict verify_dataset() returns - every key, every
    existing access pattern (result["allOk"], .get(...),
    json.dumps(dict(result)), equality against a plain dict) unchanged
    - except its OWN truthiness mirrors result["allOk"] rather than
    Python's default "any non-empty dict is truthy" (GROK-E3.2-F10):
    before this type existed, finalize_generation() returned a plain
    dict even on a FAILED verification, and that dict - being
    non-empty - was truthy regardless of allOk's value, so a caller
    who wrote `if finalize_generation(...):` instead of checking
    `result["allOk"]` explicitly would silently treat a refused
    publication as a success. Used only by publish_generation() and
    finalize_generation()'s shared internal path - verify_dataset()
    itself still returns a plain dict, since it is documented as an
    inspection function, not a success/failure gate on its own."""

    def __bool__(self):
        return bool(self.get("allOk"))


class PublicationRefused(Exception):
    """Raised by publish_generation() when the generation fails
    verification and is therefore not published (E3.2-F01). The pointer
    is left exactly as it was - whatever was previously current, if
    anything, remains current."""

    def __init__(self, result: dict):
        self.result = result
        bad = {cid: v["issues"] for cid, v in result["channels"].items()
               if not v["ok"]}
        super().__init__(f"generation failed verification, not published "
                          f"(datasetIssues={result['datasetIssues']}, "
                          f"channels={bad})")


class Missing:
    """Sentinel: no sample exists at this position - a structural
    absence (e.g. an async channel's slot another channel's record
    created, but this channel has nothing there), as opposed to a
    sample that exists but could not be decoded (see Invalid). Kept
    distinct from plain None, which remains available for a caller that
    genuinely cannot tell missing apart from invalid (E3.2-F03)."""
    __slots__ = ()

    def __repr__(self):
        return "MISSING"


class Invalid:
    """Sentinel: a sample exists (a record/row was found) but its value
    could not be decoded or parsed - a decode failure, not an absence.
    See Missing (E3.2-F03)."""
    __slots__ = ()

    def __repr__(self):
        return "INVALID"


MISSING = Missing()
INVALID = Invalid()


# ------------------------------------------------------ per-channel coverage

def channel_sample_coverage(channels: list[dict]) -> dict:
    """{"expected": int|None, "extracted": int, "unknown": int,
    "discovered": int} from a list of {"declared": int|None, "read": int}
    - one entry per channel, no channel identity or format inspected here.

    extracted is the sum of every channel's own `read` count: a sample
    this adapter actually walked and holds a value for (even a
    MISSING/INVALID/null one; value QUALITY is a different question,
    answered in the persisted samples themselves, not here). expected is
    the sum of every channel's `declared` count, but ONLY if every
    channel has one - the instant any channel's denominator is unknown,
    expected is None for the WHOLE level, never a partial sum over only
    the channels that happen to have one: expected and extracted must
    describe the same population, or a silently narrowed "expected"
    could look like a real total when it is not.

    unknown is the sum, per channel, of max(0, declared - read) - a real
    SHORTFALL against that channel's own declared count. A channel with
    NO declared count at all contributes NOTHING to unknown (E3.2-F08,
    correcting the first draft of this module): its full `read` count
    is successfully extracted, full stop, and folding it into `unknown`
    made envelope.py's own _default_limitations() literally render those
    samples as "not extracted", which was never true. The uncertainty an
    unknown-denominator channel represents is carried entirely by
    `expected` becoming None for the level - the core's own, pre-existing
    "we have no confirmed total" signal (_extraction_status() already
    reads an expected of None as "partial") - never duplicated into
    `unknown` too. coverage_warnings() below supplies the plain-language
    disclosure that `unknown` no longer carries for this specific case,
    via build_envelope()'s own, existing `warnings` extension point -
    not a new disclosure channel, and not a change to envelope.py itself.

    Summing shortfalls per channel rather than differences in aggregate
    is what keeps two channels' errors from cancelling: channel A +2
    over its own declared count and channel B -2 under, in the SAME run,
    sum to an unchanged aggregate extracted vs expected, which this
    function's own channel-grained unknown (2, from B's shortfall alone)
    still reports as nonzero - never 0 - regardless of what A's surplus
    does to the totals.

    discovered is reported equal to extracted, deliberately not the
    compute_coverage() default of extracted+unknown: this module never
    models "a structural slot was found but its value could not be
    resolved" (that is what "unknown" would mean in envelope.py's own
    general vocabulary) - every sample this module tracks as `read` IS a
    resolved value (even one that is itself MISSING or INVALID - *that*
    it is, was resolved; *what* it is, was missing/invalid). "unknown"
    here instead measures confidence that the COUNT itself is complete,
    a different question from item resolution.

    Raises ValueError on a negative or non-int `read`/`declared` (bool is
    rejected too - True/False are not sample counts).
    """
    if not channels:
        return {"expected": 0, "extracted": 0, "unknown": 0, "discovered": 0}
    extracted = 0
    shortfall_unknown = 0
    expected_sum = 0
    all_known = True
    for i, ch in enumerate(channels):
        read = ch["read"]
        declared = ch.get("declared")
        if isinstance(read, bool) or not isinstance(read, int) or read < 0:
            raise ValueError(f"channels[{i}]['read'] must be a non-negative "
                              f"int, got {read!r}")
        if declared is not None:
            if (isinstance(declared, bool) or not isinstance(declared, int)
                    or declared < 0):
                raise ValueError(f"channels[{i}]['declared'] must be None or "
                                  f"a non-negative int, got {declared!r}")
        extracted += read
        if declared is None:
            all_known = False
        else:
            expected_sum += declared
            if declared > read:
                shortfall_unknown += declared - read
    return {
        "expected": expected_sum if all_known else None,
        "extracted": extracted,
        "unknown": shortfall_unknown,
        "discovered": extracted,
    }


def coverage_warnings(channels: list[dict]) -> list[str]:
    """Plain-language line(s) for a `samples`-style level's own
    uncertainty that channel_sample_coverage()'s `unknown` count, by
    design (E3.2-F08), no longer carries: a channel with no independent
    declared count is never described as "not extracted" (it was; only
    its completeness, not its presence, is in doubt). Pass the result
    into build_envelope()'s own `warnings` argument - the framework's
    existing, generic extension point (build_envelope() already does
    `limitations = _default_limitations(coverage) + sorted(warnings)`)
    - rather than this module inventing a second disclosure channel or
    this module (or the core) redefining what `unknown` means."""
    without = [ch for ch in channels if ch.get("declared") is None]
    if not without:
        return []
    return [f"{len(without)} channel(s) have no independently declared "
            f"sample count; every sample read from them is a confirmed, "
            f"successfully extracted value - completeness against an "
            f"unknown denominator simply cannot be confirmed either way"]


def value_quality_counts(samples: list[tuple[object, object]]) -> dict:
    """{"valid":, "missing":, "invalid":, "unspecified":} for a
    channel's own VALUES, from an in-memory (timestamp, value) list -
    entirely separate from channel_sample_coverage()'s STRUCTURAL count
    (how many samples exist at all). This is a data QUALITY question,
    never folded into coverage/unknown and never changing what
    _extraction_status() reports (GROK-E3.2-F11): a channel can be
    structurally 100% complete (every declared sample was found) while
    every one of its values is INVALID, and that is not a contradiction
    - the two questions are independent and this module keeps them so.
    "unspecified" counts a generic None (the distinction between missing
    and invalid was not available to whoever wrote this sample).
    "nonFinite" (GROK-E3.2-FINAL-07) counts a float value that is NaN or
    +-Infinity - NEITHER a sentinel nor ordinary numeric data, so
    counting it as "valid" would overstate how much usable data this
    channel actually has; it is NOT rejected or altered on the write
    side (a non-finite VALUE, unlike a non-finite TIMESTAMP, can be a
    genuine sensor-fault reading and is preserved exactly, byte for
    byte, like any other value), only reported in its own category here.
    This never changes structural extraction completeness: a non-finite
    value is still a successfully extracted, present sample as far as
    channel_sample_coverage() is concerned - only its own QUALITY
    category differs from "valid". See _scan_channel_file()'s own
    valueQuality for the streaming/on-disk equivalent verify_dataset()
    uses, which this function mirrors for a caller working directly
    with an in-memory samples list (e.g. before calling
    write_channel_samples(), or in a test)."""
    counts = {"valid": 0, "missing": 0, "invalid": 0, "unspecified": 0,
              "nonFinite": 0}
    for _ts, value in samples:
        if value is MISSING:
            counts["missing"] += 1
        elif value is INVALID:
            counts["invalid"] += 1
        elif value is None:
            counts["unspecified"] += 1
        elif isinstance(value, float) and not math.isfinite(value):
            counts["nonFinite"] += 1
        else:
            counts["valid"] += 1
    return counts


# -------------------------------------------------------------- serialization

def serialize_value(value: object, value_type: str) -> str:
    """One deterministic, reversible text token per sample value.
    `null` for a generic/unspecified absence, `missing` for the MISSING
    sentinel, `invalid` for the INVALID sentinel (E3.2-F03) - three
    distinct tokens, never conflated. A finite or non-finite float is
    Python's own repr() - round-trip safe for a double, and
    repr(float('nan'/'inf'/'-inf')) already produces the exact tokens
    float() parses back, so non-finite values need no separate sentinel.
    An int is never reformatted as a float: "1" stays "1", not "1.0".

    A "string" value is always stored with a literal "s:" prefix, added
    here unconditionally for every string and never for a sentinel, so
    that a real string whose content happens to equal "null", "missing",
    "invalid", or any other token can never be confused with that token
    on the way back out (E3.2-F04) - the prefix, not the content, is
    what parse_value() uses to tell "this is real string data" apart
    from "this is a sentinel", so no string content is excluded."""
    if value_type not in VALUE_TYPES:
        raise ValueError(f"unknown value_type {value_type!r}")
    if value is None:
        return "null"
    if value is MISSING:
        return "missing"
    if value is INVALID:
        return "invalid"
    if value_type == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"value_type 'int' requires an int, got {value!r}")
        return str(value)
    if value_type == "float":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"value_type 'float' requires a float, got {value!r}")
        if isinstance(value, int):
            # GROK-E3.2-F05: an int this large (>= 2**53) cannot be
            # represented exactly as a double - float(value) would
            # silently round to the nearest representable double
            # (float(2**53 + 1) == 9007199254740992.0, not
            # 9007199254740993.0). Converting back the OTHER way and
            # comparing against the original catches exactly that
            # silent loss; an int that DOES survive the round trip
            # (anything that fits exactly, which is every int this
            # module's own adapters pass today) is unaffected.
            converted = float(value)
            if int(converted) != value:
                raise ValueError(
                    f"value_type 'float' cannot represent {value!r} "
                    f"exactly as a double (float(value) would silently "
                    f"round to {converted!r}) - this integer value is "
                    f"too large to convert to float without losing "
                    f"precision")
            return repr(converted)
        return repr(float(value))
    # "string"
    if not isinstance(value, str):
        raise ValueError(f"value_type 'string' requires a str, got {value!r}")
    if "\t" in value or "\n" in value or "\r" in value:
        raise ValueError("a string sample value must not contain a tab or "
                          "newline (it would corrupt the TSV's own line/"
                          "column structure)")
    return "s:" + value


def parse_value(text: str, value_type: str) -> object:
    """Inverse of serialize_value(). Returns None/MISSING/INVALID for
    the three reserved bare tokens, otherwise decodes per value_type -
    for "string", this requires (and strips) the "s:" prefix, so a
    malformed token that is bare text with no prefix and isn't one of
    the three sentinels is correctly rejected rather than silently
    accepted (E3.2-F04).

    The decoded value is then re-encoded via serialize_value() and
    compared byte-for-byte against `text` (GROK-E3.2-F03): Python's own
    int()/float() constructors are deliberately more permissive than
    this format's own canonical form - int() accepts "1_000", "+5",
    "00", or leading/trailing whitespace; float() accepts "Infinity",
    "1e2", or whitespace - and every one of those decodes successfully
    to a value, but is NOT the token serialize_value() would ever
    itself write for that value. A file containing such a token could
    therefore never have been produced by write_channel_samples() in
    the first place, so its presence means the file's provenance is in
    question - this is rejected as malformed, the same as any other
    structurally invalid record, rather than silently accepted because
    it happens to parse. An ordinary value's own canonical token
    (e.g. "1000", "5", "0", "100.0") always round-trips through this
    check unchanged - it costs one extra formatting call, not a second
    pass over the file."""
    if value_type not in VALUE_TYPES:
        raise ValueError(f"unknown value_type {value_type!r}")
    if text == "null":
        return None
    if text == "missing":
        return MISSING
    if text == "invalid":
        return INVALID
    if value_type == "int":
        parsed = int(text)
    elif value_type == "float":
        parsed = float(text)
    else:
        # "string"
        if not text.startswith("s:"):
            raise ValueError(f"malformed string token (missing the 's:' "
                              f"prefix written by serialize_value): {text!r}")
        parsed = text[2:]
    canonical = serialize_value(parsed, value_type)
    if canonical != text:
        raise ValueError(f"non-canonical {value_type!r} token {text!r}: "
                          f"serialize_value() would write {canonical!r} for "
                          f"this value, so this token could not have been "
                          f"produced by write_channel_samples()")
    return parsed


# ------------------------------------------------------------- sample writer

def write_channel_samples(path, samples: list[tuple[object, object]],
                           value_type: str, timestamp_type: str) -> dict:
    """One channel's (timestamp, value) pairs, strictly in the order
    given - never sorted, never deduplicated, so a duplicate or
    non-monotonic timestamp in the source is preserved exactly as found.
    timestamp_type ("int" or "float") is explicit and required, not
    defaulted: a raw integer timestamp (a tick or row counter) is stored
    as an exact integer, never passed through float() (E3.2-F02) - two
    adjacent integers at or above 2**53, which IEEE-754 double precision
    cannot distinguish, stay distinct here because they are never
    converted to float in the first place. A timestamp must not be None,
    MISSING or INVALID, and must be finite (not NaN/Inf) - every sample
    has exactly one, actual position in time (GROK-E3.2-F04); use
    MISSING/INVALID on the VALUE side for an absent or undecodable
    reading.

    UTF-8, LF-only, written in binary mode (never a text-mode open that
    could translate to CRLF on Windows) so two runs on different
    platforms hash identically. Written to a temp file in the same
    directory and moved into place with os.replace() - atomic on both
    POSIX and Windows, unlike os.rename(), which os.replace() is
    documented to behave like even when the destination already exists.
    Returns {"sha256":, "lines":, "bytes":} - the hash is computed
    incrementally while writing, never a second read pass."""
    if timestamp_type not in TIMESTAMP_TYPES:
        raise ValueError(f"timestamp_type must be one of {TIMESTAMP_TYPES}, "
                          f"got {timestamp_type!r}")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.tmp-{secrets.token_hex(4)}"
    h = hashlib.sha256()
    lines = 0
    size = 0
    try:
        with open(tmp, "wb") as f:
            for ts_value, value in samples:
                if ts_value is None or ts_value is MISSING or ts_value is INVALID:
                    raise ValueError("a sample's timestamp must not be "
                                      "None, MISSING or INVALID")
                if isinstance(ts_value, float) and not math.isfinite(ts_value):
                    raise ValueError(f"a sample's timestamp must be finite, "
                                      f"got {ts_value!r}")
                row = (f"{serialize_value(ts_value, timestamp_type)}\t"
                       f"{serialize_value(value, value_type)}\n").encode("utf-8")
                f.write(row)
                h.update(row)
                lines += 1
                size += len(row)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
    return {"sha256": h.hexdigest(), "lines": lines, "bytes": size}


def read_channel_samples(path, value_type: str,
                          timestamp_type: str) -> list[tuple[object, object]]:
    """Inverse of write_channel_samples(), for tests and verification.
    Not used by verify_dataset() itself, which streams through
    _scan_channel_file() instead (E3.2-F09) rather than materializing
    every sample in memory."""
    out = []
    with open(path, "rb") as f:
        for raw in f:
            line = raw.decode("utf-8")
            if line.endswith("\n"):
                line = line[:-1]
            ts_s, sep, val_s = line.partition("\t")
            if sep != "\t":
                raise ValueError(f"malformed record (no tab separator): {line!r}")
            out.append((parse_value(ts_s, timestamp_type),
                        parse_value(val_s, value_type)))
    return out


def _scan_channel_file(fpath: Path, timestamp_type: str, value_type: str) -> dict:
    """One streaming pass over a channel file (E3.2-F09: no whole-file
    read): incremental hash, byte count and line count exactly as
    before, PLUS per-record structural validation (E3.2-F06) AND a
    per-record VALUE QUALITY tally (GROK-E3.2-F11) - each line must
    decode as UTF-8, split on exactly one tab, and have both fields
    parse under the channel's own declared value/timestamp type.
    `for raw in f` on a binary file object is itself a buffered,
    streaming iteration - it does not materialize the whole file as one
    object - so hashing, counting, structural validation and quality
    tallying all happen in the same single pass. Returns {"sha256":,
    "bytes":, "lines":, "malformed":, "valueQuality": {"valid":,
    "missing":, "invalid":, "unspecified":}} - "malformed" is a count
    of structurally invalid records (caller reports "malformedRecord"
    when nonzero); valueQuality is purely informational (GROK-E3.2-F11:
    a STRUCTURAL completeness question - was the right number of
    records found - is answered by channel_sample_coverage()/`unknown`
    alone and is never influenced by this tally; a channel can be 100%
    structurally complete while every one of its values is INVALID, and
    that is not a contradiction) - a malformed record counts toward
    neither "malformed" and "valueQuality" at once; its value quality is
    simply not determinable and is left out of the tally."""
    h = hashlib.sha256()
    byte_count = 0
    line_count = 0
    malformed = 0
    quality = {"valid": 0, "missing": 0, "invalid": 0, "unspecified": 0,
               "nonFinite": 0}
    with open(fpath, "rb") as f:
        for raw in f:
            h.update(raw)
            byte_count += len(raw)
            line_count += 1
            try:
                # GROK-E3.2-FINAL-08: write_channel_samples() terminates
                # EVERY record with "\n", the last one included - a
                # final line lacking it could only come from a
                # hand-crafted or truncated file, never this module's
                # own writer, so it is rejected the same way any other
                # structurally invalid record is, not silently accepted
                # as a valid final record missing only its terminator.
                if not raw.endswith(b"\n"):
                    raise ValueError("record is missing its canonical "
                                      "LF terminator")
                body = raw[:-1]
                text = body.decode("utf-8")
                ts_s, sep, val_s = text.partition("\t")
                if sep != "\t" or "\t" in val_s:
                    raise ValueError("record must be exactly one "
                                      "tab-separated field pair")
                parsed_ts = parse_value(ts_s, timestamp_type)
                parsed_value = parse_value(val_s, value_type)
                # GROK-E3.2-F04: the VERIFIER must reject exactly what
                # the writer refuses to write (None/MISSING/INVALID, or
                # a non-finite float) - a hand-crafted or tampered file
                # could otherwise carry a timestamp write_channel_samples()
                # itself would never have produced, and pass verification
                # anyway because nothing on this side re-checked it.
                if (parsed_ts is None or parsed_ts is MISSING
                        or parsed_ts is INVALID):
                    raise ValueError("timestamp must not be None, MISSING "
                                      "or INVALID")
                if isinstance(parsed_ts, float) and not math.isfinite(parsed_ts):
                    raise ValueError("timestamp must be finite")
            except Exception:
                malformed += 1
                continue
            if parsed_value is MISSING:
                quality["missing"] += 1
            elif parsed_value is INVALID:
                quality["invalid"] += 1
            elif parsed_value is None:
                quality["unspecified"] += 1
            elif isinstance(parsed_value, float) and not math.isfinite(parsed_value):
                # GROK-E3.2-FINAL-07: NaN/Infinity is neither a sentinel
                # nor ordinary numeric data - counting it as "valid"
                # would overstate how much usable data this channel
                # has. Not rejected (a non-finite VALUE, unlike a
                # non-finite TIMESTAMP, is preserved exactly as a
                # legitimate sensor-fault reading); only its own
                # quality category differs. Structural completeness
                # (channel_sample_coverage()/malformed above) is
                # entirely unaffected - this is pure value-quality
                # bookkeeping.
                quality["nonFinite"] += 1
            else:
                quality["valid"] += 1
    return {"sha256": h.hexdigest(), "bytes": byte_count,
            "lines": line_count, "malformed": malformed,
            "valueQuality": quality}


# --------------------------------------------------------------- safe paths

def _is_safe_relative_path(rel) -> bool:
    """A manifest/envelope path reference is always stored forward-slash,
    POSIX-style, regardless of host OS - deliberately not handed to
    pathlib's own is_absolute()/resolve() for this STRING-level check,
    whose answer differs by platform (a bare drive letter is absolute
    on Windows and not even meaningful on POSIX). Rejects a non-string,
    an absolute path, a backslash (which would only be meaningful as a
    Windows separator or escape - neither is ever valid here), a drive
    letter or UNC-style colon, and any ".." or empty segment, so a
    reference can never resolve outside the generation directory it was
    found in BY ITS TEXT ALONE. This is necessary but not sufficient: see
    _resolves_within_generation() for the filesystem-level check that
    also guards against a symlink or junction planted inside the
    generation directory itself (E3.2-F07)."""
    if not isinstance(rel, str) or not rel or rel.startswith("/") \
            or "\\" in rel or ":" in rel:
        return False
    segments = rel.split("/")
    return all(seg not in ("", "..") for seg in segments)


def _resolves_within_generation(generation_dir: Path, rel: str) -> bool:
    """Filesystem-level containment, on top of _is_safe_relative_path()'s
    string-level check: resolves BOTH the generation directory and the
    candidate path through any symlink or Windows junction, then
    confirms the result is still a descendant of the generation
    directory (E3.2-F07). A syntactically safe-looking relative path
    (no "..", no leading "/") can still escape the generation boundary
    if something inside the generation directory is itself a symlink to
    outside it - a string check alone cannot see that; this one does,
    because it asks the filesystem what the path actually resolves to."""
    try:
        base = generation_dir.resolve(strict=True)
    except OSError:
        return False
    try:
        target = (generation_dir / rel).resolve(strict=False)
    except OSError:
        return False
    try:
        target.relative_to(base)
        return True
    except ValueError:
        return False


def _real_path_key(generation_dir: Path, rel: str):
    """A hashable key for a relative path's PHYSICAL identity.

    When the resolved path exists as a real file, the key is
    (st_dev, st_ino) - the operating system's own notion of "same
    physical file" regardless of how many directory entries point to
    it (GROK-E3.2-FINAL-05: exactly what os.path.samefile() compares
    internally). This is required for a HARD link: unlike a symlink, a
    hard link has its own, equally-real directory entry and its own
    path string - resolve() does not follow a hard link back to some
    canonical name, so two differently-named hard links to the same
    inode resolve to two genuinely DIFFERENT path strings and would
    never be recognised as aliases by path/case comparison alone.

    When the file does not exist (or cannot be stat'd), the key falls
    back to the resolved, case-normalized path string, so two
    different SPELLINGS of the same underlying file ("a.tsv" vs
    "./a.tsv", or "A.TSV" vs "a.tsv" on a case-insensitive filesystem)
    are still recognised as the same artifact (GROK-E3.2-F06).
    os.path.normcase() lowercases on Windows (its own filesystem is
    case-insensitive) and is a no-op on POSIX (whose filesystem is
    case-sensitive) - each platform's own notion of identity, not an
    assumption imposed on it. Returns None (never equal to any other
    key) if the path cannot even be resolved."""
    try:
        resolved = (generation_dir / rel).resolve(strict=False)
    except OSError:
        return None
    try:
        st = resolved.stat()
        return ("inode", st.st_dev, st.st_ino)
    except OSError:
        return os.path.normcase(str(resolved))


# ------------------------------------------------------------------ manifest

def write_manifest(generation_dir, channels: list[dict]) -> Path:
    """channels: [{"id":, "file":, "sha256":, "lines":, "bytes":,
    "valueType":, "timestampType":}, ...]. Refuses a duplicate id, an
    unsafe relative `file`, an unrecognised valueType/timestampType, or
    two channels claiming the exact same file (E3.2-F06's "ambiguous
    file reference") at write time - every one of these is a case this
    module itself should never produce, not only a case the verifier
    catches later. Serialized with envelope.py's own canonical_bytes()
    (sorted keys, deterministic) - reused, not reimplemented - and
    channels are sorted by id first so the bytes are the same regardless
    of the caller's own ordering."""
    generation_dir = Path(generation_dir)
    ids = [c["id"] for c in channels]
    if len(ids) != len(set(ids)):
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        raise ValueError(f"duplicate channel id(s) in manifest: {dupes}")
    files_seen: dict = {}
    for c in channels:
        if not _is_safe_relative_path(c.get("file")):
            raise ValueError(f"unsafe relative path for channel {c['id']!r}: "
                              f"{c.get('file')!r}")
        if c.get("valueType") not in VALUE_TYPES:
            raise ValueError(f"channel {c['id']!r}: valueType must be one of "
                              f"{VALUE_TYPES}, got {c.get('valueType')!r}")
        if c.get("timestampType") not in TIMESTAMP_TYPES:
            raise ValueError(f"channel {c['id']!r}: timestampType must be "
                              f"one of {TIMESTAMP_TYPES}, got "
                              f"{c.get('timestampType')!r}")
        key = _real_path_key(generation_dir, c["file"])
        other = files_seen.get(key)
        if other is not None and other != c["id"]:
            raise ValueError(f"channels {other!r} and {c['id']!r} both "
                              f"reference the same physical file "
                              f"({c['file']!r} - ambiguous file reference, "
                              f"checked by physical identity, not just "
                              f"string equality)")
        files_seen[key] = c["id"]
    payload = {
        "format": SAMPLES_FORMAT,
        "formatVersion": SAMPLES_FORMAT_VERSION,
        "channels": sorted(channels, key=lambda c: c["id"]),
    }
    data = canonical_bytes(payload)
    tmp = generation_dir / f".manifest.json.tmp-{secrets.token_hex(4)}"
    final = generation_dir / "manifest.json"
    try:
        tmp.write_bytes(data)
        os.replace(tmp, final)
    finally:
        if tmp.exists():
            tmp.unlink()
    return final


def read_manifest(generation_dir) -> dict:
    return json.loads((Path(generation_dir) / "manifest.json")
                       .read_text(encoding="utf-8"))


# ------------------------------------------------------- dataset generations

def _is_valid_generation_id(gid) -> bool:
    """A generation id must be exactly the 16-hex-character shape
    stage_generation() itself produces (secrets.token_hex(8)). Validated
    wherever a generation id is accepted from outside this module's own
    control - including current_generation()'s own return value, read
    back from a file on disk - so that a corrupted or tampered pointer
    can never be used to build a path that escapes dataset_root
    (E3.2-F07: "validate generation identifiers")."""
    return isinstance(gid, str) and bool(_GENERATION_ID_RE.match(gid))


def stage_generation(dataset_root) -> tuple[str, Path]:
    """Allocate a fresh, uniquely-named generation directory under
    dataset_root and return (generation_id, its path), created but
    empty. Nothing reads an unpublished generation (nothing yet names
    it), so building its contents needs no directory-level atomicity of
    its own - only the per-file writes within it (write_channel_samples,
    write_manifest) need to be atomic, and they already are."""
    dataset_root = Path(dataset_root)
    dataset_root.mkdir(parents=True, exist_ok=True)
    generation_id = secrets.token_hex(8)
    gen_dir = dataset_root / f"samples.{generation_id}"
    gen_dir.mkdir(parents=False, exist_ok=False)
    return generation_id, gen_dir


def generation_dir_for(dataset_root, generation_id: str) -> Path:
    if not _is_valid_generation_id(generation_id):
        raise ValueError(f"invalid generation id: {generation_id!r}")
    return Path(dataset_root) / f"samples.{generation_id}"


def current_generation(dataset_root) -> str | None:
    """None if no generation has ever been published. Raises ValueError
    if the pointer file's content is not a validly-shaped generation id
    (E3.2-F07) - a corrupted or tampered pointer is reported loudly, not
    trusted and fed into a path join."""
    pointer = Path(dataset_root) / "samples.current"
    if not pointer.is_file():
        return None
    gid = pointer.read_text(encoding="utf-8").strip()
    if not _is_valid_generation_id(gid):
        raise ValueError(f"samples.current contains a malformed generation "
                          f"id: {gid!r}")
    return gid


def _write_pointer(dataset_root: Path, generation_id: str) -> None:
    """Private. The ONLY place samples.current is ever written.
    publish_generation() and finalize_generation() are the sole public
    callers, and both verify the generation (with the envelope
    mandatorily required) before reaching this - there is no exported
    function that writes the pointer without that check (E3.2-F01)."""
    tmp = dataset_root / f".samples.current.tmp-{secrets.token_hex(4)}"
    final = dataset_root / "samples.current"
    try:
        tmp.write_text(generation_id, encoding="utf-8")
        os.replace(tmp, final)
    finally:
        if tmp.exists():
            tmp.unlink()


def _verify_and_maybe_publish(dataset_root, generation_id: str) -> dict:
    if not _is_valid_generation_id(generation_id):
        raise ValueError(f"invalid generation id: {generation_id!r}")
    dataset_root = Path(dataset_root)
    gen_dir = generation_dir_for(dataset_root, generation_id)
    result = _PublicationResult(verify_dataset(gen_dir, require_envelope=True))
    if result["allOk"]:
        _write_pointer(dataset_root, generation_id)
    return result


def publish_generation(dataset_root, generation_id: str) -> dict:
    """The only public way to make a generation current (E3.2-F01).
    ALWAYS verifies first, with the envelope mandatorily required - this
    is hardcoded, not a caller-adjustable option on this path (unlike
    verify_dataset()'s own require_envelope parameter, which only
    governs standalone inspection of a generation and never writes the
    pointer, so laxness there is harmless). Raises PublicationRefused -
    rather than returning a falsy result a careless caller could ignore
    - if verification fails; the pointer is left completely untouched
    either way, so whatever was previously published, if anything,
    remains published."""
    result = _verify_and_maybe_publish(dataset_root, generation_id)
    if not result["allOk"]:
        raise PublicationRefused(result)
    return result


def finalize_generation(dataset_root, generation_id: str) -> dict:
    """Same guarantee as publish_generation(), for a caller that wants
    to inspect the verify_dataset() result on a failure instead of
    catching an exception. Goes through the exact same internal
    verify-then-write path - there is only one place the pointer is ever
    written, and it is always preceded by verification with the envelope
    mandatorily required; there is no way to reach _write_pointer() that
    skips this.

    The returned value is a dict (every usual key: "allOk", "channels",
    "datasetIssues", ...) whose own truthiness mirrors "allOk"
    (GROK-E3.2-F10, see _PublicationResult): `if finalize_generation(...):`
    is therefore unambiguous on its own, not only `result["allOk"]`."""
    return _verify_and_maybe_publish(dataset_root, generation_id)


# -------------------------------------------------------------- verification

def _safe_json_load(path: Path):
    """Returns (data, None) on success, (None, error_code) on failure.
    Malformed JSON or an unreadable file must produce a structured
    verification failure, never an uncaught exception propagating out of
    verify_dataset() (E3.2-F06)."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None, "unreadableFile"
    try:
        return json.loads(text), None
    except json.JSONDecodeError:
        return None, "malformedJson"


def validate_channel_metadata(meta: dict) -> dict:
    """Validates the SHAPE of the generic channel-metadata keys this
    module recognises, when present - clockIdentity, timestampUnit,
    timestampBasis, unit, derivation (GROK-E3.2-F07) - and returns the
    dict UNCHANGED: every key this function does not recognise is
    passed through exactly as given, never stripped or rejected merely
    for being unknown ("preserve unknown fields explicitly"). Raises
    ValueError only when a RECOGNISED key's own value is the wrong
    shape, never because of an extra, unrecognised key. No manufacturer
    or format vocabulary appears here: "unit" and "clockIdentity" are
    free-form strings the caller supplies (clockIdentity's own shape is
    produced by clock_identity() above, but that is a convention, not
    an enforced format - this validator does not re-derive or compare
    against it).

    This function alone never requires clockIdentity - None is a valid
    shape for it, same as every other recognised key. verify_dataset()
    is the layer that makes clockIdentity MANDATORY for a published
    channel (its own separate "missingClockIdentity" check, deliberately
    not folded into this shape-only validator): a caller validating a
    metadata dict in isolation, before it is attached to anything, is
    not yet making a publication claim, so it is not yet subject to
    that publication-time requirement."""
    if not isinstance(meta, dict):
        raise ValueError(f"channel metadata must be a dict, got {meta!r}")
    if meta.get("clockIdentity") is not None:
        if not isinstance(meta["clockIdentity"], str) or not meta["clockIdentity"]:
            raise ValueError("clockIdentity must be a non-empty string or "
                              "None")
    if meta.get("timestampUnit") is not None:
        if not isinstance(meta["timestampUnit"], str) or not meta["timestampUnit"]:
            raise ValueError("timestampUnit must be a non-empty string or "
                              "None")
    if meta.get("timestampBasis") is not None:
        if meta["timestampBasis"] not in _TIMESTAMP_BASIS_VALUES:
            raise ValueError(f"timestampBasis must be one of "
                              f"{_TIMESTAMP_BASIS_VALUES} or None")
    if meta.get("unit") is not None:
        if not isinstance(meta["unit"], str) or not meta["unit"]:
            raise ValueError("unit must be a non-empty string or None")
    if meta.get("derivation") is not None:
        if meta["derivation"] not in _DERIVATION_VALUES:
            raise ValueError(f"derivation must be one of "
                              f"{_DERIVATION_VALUES} or None")
    return meta


def _expected_generation_files(generation_dir: Path, manifest_channels: list,
                                 envelope) -> set:
    """The set of POSIX-style relative paths _inventory_check() treats
    as accounted-for within one generation directory (GROK-E3.2-F09):
    manifest.json itself, envelope.json if it exists, every channel
    file the manifest names, and the embedded-calibration envelope path
    if the (outer) envelope references one. A future adapter that
    stores further calibration-associated artifacts under that same
    subtree would need this set extended - documented as a known
    limitation, not silently worked around here."""
    expected = {"manifest.json"}
    if (generation_dir / "envelope.json").is_file():
        expected.add("envelope.json")
    for mc in manifest_channels:
        if isinstance(mc, dict) and isinstance(mc.get("file"), str):
            expected.add(mc["file"])
    if isinstance(envelope, dict):
        embedded = envelope.get("content", {})
        embedded = embedded.get("embeddedCalibration") if isinstance(embedded, dict) else None
        if isinstance(embedded, dict) and isinstance(embedded.get("envelopePath"), str):
            expected.add(embedded["envelopePath"])
    return expected


def _inventory_check(generation_dir: Path, expected: set) -> list:
    """Detects any FILE present under the generation directory that is
    not accounted for by the manifest, the envelope, or an embedded
    calibration reference (GROK-E3.2-F09: "define the allowed dataset
    artifact inventory and detect unexpected files where practical").
    Walks the generation directory's own files only. A stray leftover
    temp file from an interrupted write (there should never be one -
    every writer in this module cleans its own up in a finally block)
    is correctly flagged here too, not specially exempted."""
    issues = []
    for p in generation_dir.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(generation_dir).as_posix()
        if rel not in expected:
            issues.append(f"unexpectedFile:{rel}")
    return sorted(issues)


def _is_well_formed_coverage_level(level) -> bool:
    """True when one coverage level carries what _extraction_status()
    and _default_limitations() index: int "extracted" and "unknown"
    (bool excluded) and an "expected" key holding an int or None."""
    def _count(v):
        return isinstance(v, int) and not isinstance(v, bool)
    return (isinstance(level, dict)
            and _count(level.get("extracted")) and _count(level.get("unknown"))
            and "expected" in level
            and (level["expected"] is None or _count(level["expected"])))


def verify_dataset(generation_dir, require_envelope: bool = False) -> dict:
    """Reconciles, for one generation directory, three independent
    claims - what the manifest says, what the envelope (if present)
    says, and what is actually on disk - rather than checking any pair
    of them and assuming the third agrees. Returns:

      {"formatVersion":, "versionSupported": bool, "allOk": bool,
       "channels": {id: {"ok": bool, "issues": [codes],
                          "valueQuality": {...}|None}},
       "datasetIssues": [codes]}

    Three DIFFERENT completeness-shaped claims, kept explicit and never
    conflated in the issue codes themselves:
      1. "sampleCountMismatch" - the file ON DISK actually holds as
         many records as the MANIFEST claims it does (persisted
         record-count verification, purely internal to this generation).
      2. "extractedCountReconciliationMismatch" - the MANIFEST's total
         persisted line count matches what the ENVELOPE itself reports
         as `coverage.samples.extracted` (does what got written agree
         with what the adapter claims it extracted).
      3. channel_sample_coverage()'s own `expected`/`unknown` - whether
         the SOURCE was believed complete in the first place (an
         adapter's upstream claim, computed entirely before this module
         is ever called, and never re-derived or touched here).
    A dataset can fail exactly one of these while passing the other two;
    nothing here lets passing one stand in for the others.

    "valueQuality" (GROK-E3.2-F11) is purely informational, from the
    same streaming pass as the structural checks: how many of a
    channel's persisted values are valid/missing/invalid/unspecified.
    It never affects `allOk` or "ok" and is never read by any check in
    this function - a channel can be structurally 100% complete while
    every value is INVALID, and that is not a contradiction.

    Every JSON read in this function goes through _safe_json_load() or
    an isinstance() check before use - malformed JSON, a wrong top-level
    type, or a missing required key is always a structured issue in the
    returned result, never an uncaught exception (E3.2-F06).

    require_envelope=False (the default) lets a lower layer (manifest +
    samples alone) be verified on its own; publish_generation() and
    finalize_generation() always call this with require_envelope=True,
    hardcoded, never passed through from their own callers (E3.2-F01).
    """
    generation_dir = Path(generation_dir)
    manifest_path = generation_dir / "manifest.json"
    if not manifest_path.is_file():
        return {"formatVersion": None, "versionSupported": False,
                "allOk": False, "channels": {},
                "datasetIssues": ["missingManifest"]}

    manifest, err = _safe_json_load(manifest_path)
    if err or not isinstance(manifest, dict):
        return {"formatVersion": None, "versionSupported": False,
                "allOk": False, "channels": {},
                "datasetIssues": [err or "malformedManifestStructure"]}

    fmt = manifest.get("format")
    version = manifest.get("formatVersion")
    if fmt != SAMPLES_FORMAT:
        return {"formatVersion": version, "versionSupported": False,
                "allOk": False, "channels": {},
                "datasetIssues": ["unsupportedFormat"]}
    if version != SAMPLES_FORMAT_VERSION:
        return {"formatVersion": version, "versionSupported": False,
                "allOk": False, "channels": {},
                "datasetIssues": ["unsupportedVersion"]}

    manifest_channels = manifest.get("channels")
    if not isinstance(manifest_channels, list):
        return {"formatVersion": version, "versionSupported": True,
                "allOk": False, "channels": {},
                "datasetIssues": ["malformedManifestStructure"]}

    channel_results: dict = {}
    dataset_issues: list = []
    ids_seen: set = set()
    by_id: dict = {}
    files_seen: dict = {}

    for mc in manifest_channels:
        if not isinstance(mc, dict) or "id" not in mc:
            dataset_issues.append("malformedManifestChannelEntry")
            continue
        cid = mc["id"]
        # GROK-E3.2-FINAL-04: `cid` is about to be used as a set/dict
        # key below - an unhashable id (a list, a dict - malformed
        # input, never something write_manifest() itself would ever
        # produce) must be a STRUCTURED verification failure, not an
        # uncaught TypeError propagating out of this function. A bool
        # is excluded too (True/False are technically hashable ints,
        # but not a sane channel identifier).
        if not isinstance(cid, (str, int)) or isinstance(cid, bool):
            dataset_issues.append("invalidChannelIdentifier")
            continue
        issues = []
        if cid in ids_seen:
            issues.append("duplicateIdentifier")
        ids_seen.add(cid)
        by_id[cid] = mc

        rel = mc.get("file")
        value_type = mc.get("valueType")
        timestamp_type = mc.get("timestampType")
        if value_type not in VALUE_TYPES:
            issues.append("invalidValueType")
        if timestamp_type not in TIMESTAMP_TYPES:
            issues.append("invalidTimestampType")

        path_ok = _is_safe_relative_path(rel)
        if path_ok and not _resolves_within_generation(generation_dir, rel):
            path_ok = False
        value_quality = None
        if not path_ok:
            issues.append("unsafeRelativePath")
        else:
            # GROK-E3.2-F06: keyed by PHYSICAL identity, not raw string -
            # "a.tsv" and "./a.tsv", or (on Windows) "A.TSV" and "a.tsv",
            # are the same file and must be caught as the same alias.
            key = _real_path_key(generation_dir, rel)
            other = files_seen.get(key)
            if other is not None and other != cid:
                issues.append("ambiguousFileReference")
            files_seen.setdefault(key, cid)
            fpath = generation_dir / rel
            if not fpath.is_file():
                issues.append("missingFile")
            elif value_type in VALUE_TYPES and timestamp_type in TIMESTAMP_TYPES:
                scan = _scan_channel_file(fpath, timestamp_type, value_type)
                if scan["sha256"] != mc.get("sha256"):
                    issues.append("hashMismatch")
                if scan["bytes"] != mc.get("bytes"):
                    issues.append("byteCountMismatch")
                # This is PERSISTED record-count reconciliation -
                # does the file on disk actually hold
                # as many records as the manifest claims it does - a
                # different, narrower claim than "the source had this
                # many samples" (that is channel_sample_coverage()'s
                # `expected`/`unknown`, computed entirely upstream of
                # this module and never touched here). See
                # "extractedCountReconciliationMismatch" below for the
                # third, separate check this module adds: manifest vs.
                # the envelope's OWN reported extraction count.
                if scan["lines"] != mc.get("lines"):
                    issues.append("sampleCountMismatch")
                if scan["malformed"]:
                    issues.append("malformedRecord")
                value_quality = scan["valueQuality"]

        entry = channel_results.setdefault(
            cid, {"ok": True, "issues": [], "valueQuality": None})
        entry["issues"].extend(issues)
        entry["ok"] = entry["ok"] and not issues
        if value_quality is not None:
            entry["valueQuality"] = value_quality

    envelope = None
    envelope_path = generation_dir / "envelope.json"
    if envelope_path.is_file():
        envelope, eerr = _safe_json_load(envelope_path)
        if eerr or not isinstance(envelope, dict):
            dataset_issues.append("malformedEnvelopeJson")
            envelope = None
    elif require_envelope:
        dataset_issues.append("missingEnvelope")

    if envelope is not None:
        content = envelope.get("content")
        run_meta = envelope.get("runMetadata")
        if not isinstance(content, dict) or not isinstance(run_meta, dict):
            dataset_issues.append("malformedEnvelopeStructure")
        else:
            # E3.2-F05: recompute the envelope's own canonical content
            # hash via the existing framework's own hashing mechanism -
            # previously only the embedded-calibration cross-reference
            # was checked, never the primary envelope's self-consistency.
            recomputed = sha256_hex(canonical_bytes(content))
            if recomputed != run_meta.get("contentHash"):
                dataset_issues.append("envelopeContentHashInvalid")

            coverage = content.get("coverage")
            coverage_ok = isinstance(coverage, dict)
            # GROK-E3.2-FINAL-01: a hand-crafted envelope with a
            # correctly-recomputed content hash can still omit the
            # canonical structure entirely - a matching hash only
            # proves self-consistency with WHATEVER content is there,
            # never that the content is a complete, applicable
            # envelope. Required for PUBLICATION (require_envelope),
            # the same gate "missingEnvelope" already uses - standalone
            # inspection (require_envelope=False) stays as lenient as
            # it already was.
            if require_envelope:
                if not coverage_ok or "samples" not in coverage or \
                        not isinstance(coverage.get("samples"), dict):
                    dataset_issues.append("missingMandatoryCoverage")
                if not isinstance(content.get("extractionStatus"), str):
                    dataset_issues.append("missingExtractionStatus")

            # GROK-E3.2-FINAL-02: the envelope's own claimed
            # extractionStatus must agree with what _extraction_status()
            # - the SAME core function build_envelope() itself calls -
            # computes from the envelope's own coverage. A hand-crafted
            # envelope claiming "complete" while its own counts say
            # otherwise is a direct, internal self-contradiction, not
            # merely an external completeness question - checked
            # whenever coverage is present at all, not only at
            # publication time, the same way envelopeContentHashInvalid
            # already is unconditional.
            # E3.3-B (deferred E3.2 robustness gap 1, REPORT.md §36):
            # every coverage level must be a dict carrying the keys
            # _extraction_status() indexes, with int counts, BEFORE that
            # function is called - an empty or malformed level (e.g.
            # "samples": {}) is a structured issue, never a KeyError or
            # TypeError out of this function.
            if coverage_ok:
                bad_levels = sorted(
                    str(name) for name, lvl in coverage.items()
                    if not _is_well_formed_coverage_level(lvl))
                if bad_levels:
                    dataset_issues.extend(f"malformedCoverageLevel:{n}"
                                          for n in bad_levels)
                    coverage_ok = False
            if coverage_ok:
                recomputed_status = _extraction_status(coverage)
                claimed_status = content.get("extractionStatus")
                if claimed_status != recomputed_status:
                    dataset_issues.append("extractionStatusInconsistent")

                # GROK-E3.2-FINAL-03: if the envelope separately declares
                # a "channels" coverage level (how many channels were
                # extracted, distinct from "samples"'s row count), its
                # own `extracted` must agree with the number of
                # ACTUALLY-PRESENT, validly-identified manifest channels
                # - a persisted-count consistency check, same spirit as
                # "extractedCountReconciliationMismatch" below, and
                # explicitly NOT independent proof that the SOURCE had
                # no more channels than this (that upstream claim is
                # channel_sample_coverage()'s own expected/unknown,
                # never touched here).
                channels_level = coverage.get("channels")
                if isinstance(channels_level, dict) and "extracted" in channels_level:
                    if channels_level["extracted"] != len(ids_seen):
                        dataset_issues.append("channelCountReconciliationMismatch")

            env_items = content.get("items")
            env_channels: dict = {}
            seen_env_ids: set = set()
            for it in env_items if isinstance(env_items, list) else []:
                if not isinstance(it, dict) or it.get("level") != "channels":
                    continue
                eid = it.get("id")
                # Same class of defect as GROK-E3.2-FINAL-04 on the
                # manifest side: an unhashable envelope item id must not
                # crash this function.
                if not isinstance(eid, (str, int)) or isinstance(eid, bool):
                    dataset_issues.append("invalidChannelIdentifierInEnvelope")
                    continue
                if eid in seen_env_ids:
                    dataset_issues.append(f"duplicateIdentifierInEnvelope:{eid}")
                seen_env_ids.add(eid)
                env_channels[eid] = it

            for cid, item in env_channels.items():
                meta = item.get("meta")
                # E3.3-B (deferred E3.2 robustness gap 2): a non-dict
                # "meta" (e.g. an integer, which `or {}` left in place)
                # is treated as missing metadata and reported, never
                # allowed to raise TypeError in the checks below.
                meta_malformed = meta is not None and not isinstance(meta, dict)
                if not isinstance(meta, dict):
                    meta = {}
                if cid not in by_id:
                    dataset_issues.append(f"missingFromManifest:{cid}")
                    continue
                mc = by_id[cid]
                entry = channel_results.setdefault(
                    cid, {"ok": True, "issues": [], "valueQuality": None})
                if meta_malformed:
                    entry["issues"].append("invalidChannelMetadata")
                    entry["ok"] = False
                # GROK-E3.2-F01: bind ALL of the manifest's relevant
                # sample metadata to the envelope, not only file+hash -
                # lines, bytes and both types are now cross-checked too,
                # so a mismatch there (or the envelope simply never
                # declaring one of these fields at all) is caught the
                # same way a hash mismatch always was.
                missing_keys = [k for k in _REQUIRED_SAMPLE_META_KEYS
                                 if k not in meta]
                mismatched_keys = [
                    k for k, mk in _REQUIRED_SAMPLE_META_KEYS.items()
                    if k in meta and meta[k] != mc.get(mk)]
                if missing_keys:
                    entry["issues"].append("envelopeMetadataIncomplete")
                    entry["ok"] = False
                if mismatched_keys:
                    entry["issues"].append("envelopeManifestMismatch")
                    entry["ok"] = False
                # GROK-E3.2-F07: any GENERIC channel metadata the
                # envelope supplies (clockIdentity, timestampUnit,
                # timestampBasis, unit, derivation) is checked for a
                # sane shape; every key this function does not
                # recognise is left untouched (never stripped).
                try:
                    validate_channel_metadata(meta)
                except ValueError:
                    entry["issues"].append("invalidChannelMetadata")
                    entry["ok"] = False
                # clockIdentity is the one field made MANDATORY, not
                # merely shape-checked when present: every published
                # channel must say SOMETHING about its clock origin.
                # An uncertain origin remains explicitly representable
                # - the literal string "unknown" is a valid value here
                # and satisfies this check - only a missing or empty
                # field does not.
                clock_id = meta.get("clockIdentity")
                if not isinstance(clock_id, str) or not clock_id:
                    entry["issues"].append("missingClockIdentity")
                    entry["ok"] = False
            for cid in ids_seen - env_channels.keys():
                dataset_issues.append(f"unexpectedManifestEntry:{cid}")

            # GROK-E3.2-F02: reconcile the envelope's OWN reported
            # extraction count (coverage.samples.extracted, this
            # module's own convention for the level name) against the
            # manifest's persisted line counts, summed across every
            # channel - a THIRD, separate check from sampleCountMismatch
            # (disk vs. manifest, per channel) and from
            # channel_sample_coverage()'s own expected/unknown (claimed
            # source completeness, computed entirely upstream and never
            # touched here). An adapter could otherwise claim a larger
            # `read` count for coverage purposes than what it actually
            # persisted - this catches exactly that disconnect. Skipped
            # (not forced) when the envelope does not use this
            # convention at all.
            samples_coverage = content.get("coverage", {})
            if isinstance(samples_coverage, dict) and "samples" in samples_coverage:
                claimed_extracted = samples_coverage["samples"].get("extracted") \
                    if isinstance(samples_coverage["samples"], dict) else None
                manifest_total_lines = sum(
                    mc.get("lines", 0) for mc in manifest_channels
                    if isinstance(mc, dict) and isinstance(mc.get("lines"), int))
                if claimed_extracted != manifest_total_lines:
                    dataset_issues.append("extractedCountReconciliationMismatch")

            embedded = content.get("embeddedCalibration")
            # E3.3-B (deferred E3.2 robustness gap 3): a present but
            # non-dict embeddedCalibration (e.g. True) is a structured
            # issue, never an AttributeError from .get() below.
            if embedded is not None and not isinstance(embedded, dict):
                dataset_issues.append("malformedEmbeddedCalibrationReference")
                embedded = None
            if embedded:
                ref = embedded.get("envelopePath")
                ref_ok = _is_safe_relative_path(ref)
                if ref_ok and not _resolves_within_generation(generation_dir, ref):
                    ref_ok = False
                if not ref_ok:
                    dataset_issues.append("unsafeEmbeddedCalibrationPath")
                else:
                    ref_path = generation_dir / ref
                    if not ref_path.is_file():
                        dataset_issues.append("missingEmbeddedCalibrationEnvelope")
                    else:
                        nested, nerr = _safe_json_load(ref_path)
                        if nerr or not isinstance(nested, dict):
                            dataset_issues.append(
                                "malformedEmbeddedCalibrationEnvelope")
                        else:
                            nested_content = nested.get("content")
                            nested_meta = nested.get("runMetadata")
                            if (not isinstance(nested_content, dict)
                                    or not isinstance(nested_meta, dict)):
                                dataset_issues.append(
                                    "malformedEmbeddedCalibrationEnvelope")
                            else:
                                # E3.2-F05: recompute the NESTED envelope's
                                # own hash too - previously only the
                                # outer envelope's claim about it was
                                # checked, so content could be modified
                                # while its (also stale) self-hash still
                                # agreed with that stale outer claim.
                                nested_recomputed = sha256_hex(
                                    canonical_bytes(nested_content))
                                nested_hash = nested_meta.get("contentHash")
                                if nested_recomputed != nested_hash:
                                    dataset_issues.append(
                                        "embeddedCalibrationEnvelopeHashInvalid")
                                if nested_hash != embedded.get("canonicalContentHash"):
                                    dataset_issues.append(
                                        "embeddedCalibrationContentHashMismatch")
                                if nested_content.get("sourceSha256") != \
                                        embedded.get("sourceSha256"):
                                    dataset_issues.append(
                                        "embeddedCalibrationSourceMismatch")

    dataset_issues.extend(_inventory_check(
        generation_dir,
        _expected_generation_files(generation_dir, manifest_channels, envelope)))

    all_ok = not dataset_issues and all(c["ok"] for c in channel_results.values())
    return {"formatVersion": version, "versionSupported": True,
            "allOk": all_ok, "channels": channel_results,
            "datasetIssues": dataset_issues}


# --------------------------------------------------------------- clock identity

def clock_identity(source_sha256: str, clock_domain: str) -> str:
    """A clock's identity across runs must not rest on a recorded
    date/time alone (E3-S04) - two different files can legitimately
    carry the same nominal date/time (a clock bug, a duplicate, two
    loggers started together), and a human-readable date string invites
    exactly that confusion. This combines the SOURCE FILE's own content
    identity (its sha256 - already globally unique per distinct bytes,
    computed once at extraction and already carried by the envelope)
    with a short, adapter-chosen name for which clock domain within that
    file this is (e.g. a logger's own free-running millisecond counter
    vs. a per-row time derived from a separately stored interval), so
    the same file can still distinguish two independent clocks it
    might carry, and two different files are never conflated just
    because they happen to share a recorded time. Deterministic: the
    same two inputs always give the same id; different inputs never
    collide by construction (concatenation, not a hash, so no birthday
    risk and no need to trust a digest for uniqueness here)."""
    if not source_sha256 or not clock_domain:
        raise ValueError("source_sha256 and clock_domain must both be "
                          "non-empty")
    if ":" in clock_domain:
        raise ValueError("clock_domain must not itself contain ':'")
    return f"{source_sha256}:{clock_domain}"
