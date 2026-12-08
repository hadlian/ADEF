"""Haltech NSP, definition-driven: table identities, axes, units and F4
function-enabler states resolved from an ECU's own schema definition plus
an unlocked calibration XML, rather than from a clipboard copy of one
table at a time (ADEF R002-A, 2026-12-08 instruction: "Develop a new
definition-driven Haltech extraction adapter conforming to ADEF's
existing manufacturer-independent canonical architecture").

THIS IS A FOURTH, COMPLEMENTARY CAPABILITY, NOT A REPLACEMENT. The other
three Haltech adapters (haltech_nsp_adapter.py for calibration tables,
haltech_nsp_scalar_adapter.py for single-field settings pages,
haltech_nsp_listbox_adapter.py for Datalog channel lists) all read NSP's
own UI live, one page at a time, via clipboard copy or UI Automation -
slow, but immune to any error in a third party's reverse-engineered
schema. This adapter instead reads a complete ECU schema (every table's
DataId, storage type, dimensions, axis structure, EnableOn conditions,
and unit-type code, plus 119 UnitType conversion definitions) and an
unlocked calibration XML (a `<G id="N" attrId="0">...</G>` dump) in one
pass - exhaustive and immediate, but only as correct as the schema it was
given, and only reachable for a car that has (or can produce) an unlocked
XML. Neither method supersedes the other; keeping both, cross-checked
against each other, is the whole point (REPORT.md R001 section, S27.5).

NOTHING HALTECH-PROPRIETARY IS BUNDLED HERE OR EVER WILL BE. This module
contains zero Haltech DataIds, zero `.hdef` parsing or decryption logic,
and zero copies of Haltech's own UnitType table. It is a generic reader
for two externally-supplied, locally-held JSON files (described below) and
an externally-supplied unlocked calibration XML file - all three always
referenced by a manifest living under `local/` (git-ignored, same
discipline as the other three NSP adapters' evidence), resolved relative
to that manifest, exactly like the existing table adapter's own
`map_xml`/`map_ids` fields. Haltech's EULA (`HaltechEULA_v1.0.1.txt`,
Clauses 8-11; read directly and quoted in REPORT.md S27.1, not merely
paraphrased from Antigravity's R001 research) prohibits redistributing or
incorporating Haltech's software, its structure, or its derived schema
into another program; what prevents that here is not merely that the
schema files live outside Git (the 2026-12-08 instruction explicitly
warns against assuming that alone resolves every licensing question), but
that this module's OWN CODE never embeds Haltech's proprietary structure,
constants, or decryption logic at all - it only knows a neutral JSON
shape it defines and documents itself (below), which happens to be
produceable from a `.hdef` file by a user's own, separately-scoped
reverse-engineering effort, but could equally describe any other
manufacturer's table/axis/unit schema. The externally-supplied schema and
unit-type JSON files, and the unlocked map XML, are never read by, copied
into, or distributed with this repository.

REQUIRED EXTERNAL INPUT 1 - "adef_haltech_definition_schema" (the
`schema_metadata` manifest field): a JSON object
  {"format": "adef_haltech_definition_schema", "schema_version": 1,
   "tables": [{"data_id": int, "long_name": str, "path": str,
               "data_type": "-16"|"16"|"-8"|"8"|"-32"|"32" (signed
               bit-width string), "dimensions": "{slices,maxRows,maxCols}",
               "unit_type": int|null,
               "enable_on": [{"conds": [str, ...]}, ...],
               "axes": {"ColumnAxis": {"enabled_id": int|null,
                                        "data_id": int|null,
                                        "data_type": str|null,
                                        "count_id": int|null,
                                        "channel_id": int|null}|null,
                        "RowAxis": {...}|null}}, ...],
   "function_enablers": [{"name": str, "data_id": int,
                           "data_type": str}, ...]}
Known NOT covered by this v1 contract, disclosed rather than guessed at
(2026-12-08 instruction priority 5, "wherever supported by the evidence"):
scalar-setting ComboBox/enum legends (ListItem_* entries) - this adapter
is table- and function-enabler-scoped only, matching the scope of the
independent extraction this project actually verified (REPORT.md S27.1).
An OPTIONAL top-level `"source_hdef_md5": str|null` field (R002-C
priority 8, added this round) names the MD5 of the `.hdef` file this
schema was generated from - the same identifier the external research
tool already uses internally to pair a `.nexmap` with its matching
`.hdef` (`findHdefByMd5`) - purely for this adapter's own provenance
cross-check against `map_entries`' identically-named optional field
(OPTIONAL EXTERNAL INPUT 5, below); absent in any schema produced before
this round, which still extracts exactly as before.

REQUIRED EXTERNAL INPUT 2 - "adef_haltech_unit_types" (the `unit_types`
manifest field): the same shape already used by
tools/experimental/definition_driven_unit_decode.py -
  {"table_units": [{"code": int, "enum_name": str,
                     "variants": [{"display_name": str, "short_unit": str,
                                    "linear_model": {"implied_divide_by":
                                                      int|null}}, ...]},
                    ...]}

OPTIONAL EXTERNAL INPUT 3 - "map_xml" (same field name, same relative-path
convention, as haltech_nsp_adapter.py's own optional `map_xml`): an
unlocked calibration XML containing `<G id="N" attrId="0">HEXBYTES</G>`
entries. Without it, every table/function-enabler is reported
`"stored": null` (schema-only - identity and structure known, no value
read) rather than guessed at; WITH it, this adapter reads every entry
itself via a five-line regex scan, deliberately NOT importing Garage's
own vendor/garage-snapshot/parsers/haltech_map_xml.py (keeping this
adapter's only dependency on Garage's vendored snapshot the SAME
read-only file access the other Haltech adapters already use, never a
code dependency on Garage's own parser module).

OPTIONAL EXTERNAL INPUT 4 - "validation_manifest" (a path to an existing
*.nsp-axis-table-copies.json manifest, same directory convention as
haltech_nsp_adapter.py): when given (and a map source is also given), this
adapter cross-checks its own definition-driven extraction against every
clipboard capture that manifest lists - shape, axis values, and raw cells
all compared - and reports the result as this run's `verification` block,
distinguishing UNIQUELY-identified matches (exactly one candidate DataId)
from AMBIGUOUS ones (multiple DataIds share identical stored values on
this specific car, so value-matching alone cannot disambiguate them -
2026-12-08 instruction priority 6's explicit ask). This is a real,
measured cross-check computed by this adapter's own code against this
project's own prior independent captures, not a restatement of a research
prototype's own console output.

OPTIONAL EXTERNAL INPUT 5 - "map_entries" (R002-B, 2026-12-08 instruction:
"evaluate whether the external research implementation can serve as a
locally-supplied extraction provider" - answer: yes, for exactly this
reason): an alternative to `map_xml` for cars that have no previously
unlocked calibration XML at all - FP Miata's own gap, left open at the end
of R001 (REPORT.md S27.3) and closed by R002-B's direct `.nexmap` + `.hdef`
reader. The externally-supplied file is a generic
  {"format": "adef_haltech_map_entries", "schema_version": 1,
   "is_protected": bool, "source_hdef_md5": str|null,
   "entries": {"<dataId>": "HEXBYTES", ...}}
JSON - already-decrypted, already-authenticated plaintext DataId->bytes
pairs, produced by the user's own separately-scoped tool running its own
AES/WinZip-AE decryption and HMAC verification entirely OUTSIDE this
module and this repository. This adapter reads only the finished JSON; it
contains and will never contain any decryption code, container format
knowledge, or Haltech-derived secret of any kind - exactly the same
boundary `map_xml`'s five-line regex already kept, generalized to a
source that is not itself XML. If both `map_entries` and `map_xml` are
given, `map_entries` takes priority. TUNER-LOCKED REFUSAL: if the supplied
file's own `is_protected` is true, this adapter raises and refuses to
extract ANYTHING from it - mirroring, independently, the research
implementation's own unconditional refusal (2026-12-08 instruction:
"preserve the research implementation's refusal to process tuner-protected
maps") rather than trusting that refusal to have already happened upstream.

PROVENANCE/SOURCE-INTEGRITY REVIEW (R002-C priority 8, 2026-12-08
instruction: "review whether the external provider interface contains
sufficient provenance and source-integrity information to reproduce the
original calibration extraction reliably"). Reviewed this round, answer
BEFORE this round's `source_hdef_md5` addition: NO - nothing in either
contract identified which specific `.hdef` definition a schema or a map
was produced from, so nothing stopped a schema generated from one car's
firmware being paired, by a simple manifest-authoring mistake, with
another car's `map_entries` - every byte would still parse, but every
`stored`/`activeOnThisCar`/axis result would be silently wrong (read
against the wrong table/axis/EnableOn layout entirely, not merely
imprecise). Neither `source_hdef_md5` field authenticates its own file's
CONTENTS (there is still no cryptographic integrity check on the JSON
itself, matching this module's existing decision to trust the external
tool's own HMAC verification, performed before this module ever sees the
data) - it only lets two co-provided files be cross-checked against EACH
OTHER for a firmware/car MISMATCH, the specific failure mode priority 7
asks to test for (see N14 below). Both fields are OPTIONAL and backward-
compatible: a schema or map_entries file produced before this round
(neither carries the field) extracts exactly as it did before, with a
disclosed warning that this particular cross-check could not be made.

BEST-EFFORT EnableOn EVALUATION, DELIBERATELY CONSERVATIVE (priority 4,
"distinguish ... disabled functions and conditional parameters"), THREE
SCHEMA SHAPES SUPPORTED: (a) the v1 shape, `enable_on` as a list with
exactly one block whose every `conds` entry matches `s<id>s OP int` -
unchanged, still evaluated the same way for any already-produced v1
schema file. (b) the v2 shape (schema_version 2, R002-B round): a generic
boolean tree, `{"kind": "group", ...}` / `{"kind": "cmp", "sid": int,
"op": ..., "val": int, "invert": bool}` (a single scalar compared to a
literal) - still accepted for any already-produced v2 file. (c) the v3
shape (schema_version 3, R002-C round, 2026-12-08 instruction priorities
1-3: "investigate the ... 14-17% resolution rate" / "evaluate arithmetic
expressions, comparisons, ternary expressions, indexed parameter
references" / "improve conditional-expression evaluation while retaining
explicit unknown states"): the SAME boolean-tree `group` node, plus a
GENERALIZED `cmp` whose `sid`/`val` become arbitrary ValueNode subtrees -
  BoolNode: {"kind": "group", "op": "and"|"or", "invert": bool,
             "children": [<BoolNode>, ...]}
            {"kind": "cmp", "op": "=="|"!="|">"|"<"|">="|"<=",
             "left": <ValueNode>, "right": <ValueNode>, "invert": bool}
  ValueNode: {"kind": "lit", "val": int}
             {"kind": "elem", "id": int, "idx": int,
              "type": "-32"|"32"|"-16"|"16"|"-8"|"8"|null,
              "fixed": int|null}
             {"kind": "arith", "op": "+"|"-"|"*"|"/"|"%"|"&"|"|"|"^"|
              ">>"|"<<", "left": <ValueNode>, "right": <ValueNode>}
             {"kind": "ternary", "cond": <BoolNode>,
              "then": <ValueNode>, "else": <ValueNode>}
`elem`'s own `type`/`fixed` are baked in once, at schema-GENERATION time,
from Haltech's own settings-type registry and structure.xml FixedValue
declarations (never looked up live by this module, which has no such
registry) - the same FixedValue-fallback convention already used for axis
Enabled/Count/Channel scalars, generalized to every element reference
inside an expression. This generalized grammar and its evaluation
semantics were independently designed and exhaustively cross-validated
(R002-C, 2026-12-08) leaf-by-leaf against the external research tool's own
unmodified evaluator over EVERY real table on two different cars (334/334
and 258/258 agreement, 0 disagreements, 0 parse failures), proving it is
sufficient to resolve the overwhelming majority of EnableOn conditions
this project previously reported as `equ_unsupported` (REPORT.md S30) -
most of those were not genuinely unparseable, they were simply written
via Haltech's `equ=` attribute syntax rather than the narrow `<C sid= if=
const=>` syntax the v2 `cmp` shape alone covered, and this v3 grammar
treats both syntaxes identically. Any `op` outside the sets above (the
.hdef's own undocumented "G" token observed in both real schemas is one -
the external research tool's own evaluator falls back to `null` for it
too, so this is not a gap unique to this project), a division/modulo by
zero, a missing map entry with no known FixedValue, or anything the schema
generator itself could not parse -
  {"kind": "equ_unsupported", "invert": bool}   # v2, deliberately never evaluated
  {"kind": "unparseable", "invert": bool}        # v3, deliberately never evaluated
or `null` for unconditional - always propagates `None` (undetermined),
never a guessed default. An enclosing `and` that already has a `False`
child, or an enclosing `or` that already has a `True` child, still
short-circuits correctly without needing to resolve the rest. Nothing
here is guessed at: any node this evaluator cannot resolve propagates
`None`, and a scalar genuinely absent from the supplied map (as opposed to
one with a known FixedValue) propagates `None` too, rather than assuming
zero - deliberately stricter than the external research tool's own
cross-validation script, which (being a one-off sanity check, not bound by
this project's "never guess" discipline) defaults an absent scalar to
zero; on the two real, fully-populated maps this project has access to,
every referenced scalar is actually present, so this stricter choice does
not change the proven 31/303/0 (FP Miata) / 58/200/0 (Maserati) True/
False/Unknown result - it only matters for a partial or absent map, where
"unknown" is the honest answer.

NOT YET IMPLEMENTED THIS ROUND, DISCLOSED RATHER THAN SILENTLY ABSENT
(2026-12-08 R002-B instruction's own "remaining R002 limitations" list,
ENGINEERING_BACKLOG.md, carried forward unchanged by the R002-C
instruction's priority 10): scalar-setting and enumeration (ListItem_*)
extraction; `SliceAxis`-driven multi-slice table selection (a table whose
`dimensions` max-slices is >1 is reported with that true maximum, but this
adapter has never been run against any real capture where a `SliceAxis`
is actually enabled - R002-B's own report notes all 120 validated captures
on both cars had `activeSlices == 1` - so inventing untested slice-walking
logic here would be exactly the "speculative implementation" priority 10
warns against; `maxDimensions.slices` is reported, `"multiSliceUntested":
true` is added when it is greater than 1, and nothing further is guessed);
Nexus/`.hdef2` support; display-unit preference selection; F4-vs-MenuTree
function-state scope deltas; IO pinout extraction; sensor calibration-
curve decoding.

STORED VS. DEFAULT VALUES, PADDING (R002-C priority 6, 2026-12-08
instruction: "validate stored versus default values, active dimensions,
maximum dimensions, padding and disabled-function semantics"). Checked,
not assumed: neither the externally-supplied schema contract this module
reads nor the external research tool's own code (nexmap-decoder,
read-only, checked directly this round) expose a separate "definition
default value" distinct from stored/absent - `"stored": true/false`
(present in the supplied map vs. genuinely absent) is the only such
distinction this project's evidence actually supports; inventing a
"default value" field with no schema source for it would be exactly the
guessing this module's docstring elsewhere forbids. PADDING is a real,
checkable distinction, now surfaced: a table whose active dimensions
(from its axes' own Enabled/Count scalars) are smaller than its declared
maximum still has its full `maxDimensions` worth of storage allocated:
`"paddingNonZeroCells"` on a table item counts cells OUTSIDE the active
top-left block that are nonzero (stale data from a larger table, or
simply unused memory - never displayed or used by NSP), computed from
this adapter's own flat read, independent of the external tool's own
identical concept (its `padding_nonzero_cells`, read directly this round
to confirm the convention, not copied). `None` when no map is supplied or
the table is unstored - never assumed zero.
"""
from __future__ import annotations

import json
import pathlib
import re

from adef.core.envelope import CanonicalItem, build_envelope, sha256_hex
from adef.core.registry import AdapterManifest, register

ADAPTER_ID = "haltech-nsp-definition-shim"
ADAPTER_VERSION = "0.3.1"

_DIMS_RE = re.compile(r"\{(\d+),\s*(\d+),\s*(\d+)\}")
_G_ENTRY_RE = re.compile(r'<G id="(\d+)" attrId="(\d+)">([0-9A-Fa-f]*)</G>')
_SIMPLE_COND_RE = re.compile(r"^\s*s(\d+)s\s*(==|!=|>=|<=|>|<)\s*(-?\d+)\s*$")


def detect(path: str) -> bool:
    p = pathlib.Path(path)
    if p.suffix.lower() != ".json":
        return False
    try:
        return json.loads(p.read_text(encoding="utf-8-sig")).get("format") \
            == "haltech_definition_extraction_manifest"
    except (OSError, ValueError):
        return False


def _load_manifest(path: pathlib.Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    if d.get("format") != "haltech_definition_extraction_manifest":
        raise ValueError("not a haltech_definition_extraction_manifest")
    for key in ("schema_metadata", "unit_types"):
        if key not in d:
            raise ValueError(f"manifest missing required {key!r}")
    return d


def _resolve(base: pathlib.Path, rel: str) -> pathlib.Path:
    return (base / rel).resolve()


def _companion_paths(path: pathlib.Path, m: dict) -> list[tuple[str, pathlib.Path]]:
    base = path.parent
    paths = [("schema_metadata", _resolve(base, m["schema_metadata"])),
             ("unit_types", _resolve(base, m["unit_types"]))]
    for key in ("map_xml", "map_entries", "validation_manifest"):
        if m.get(key):
            paths.append((key, _resolve(base, m[key])))
    if m.get("validation_manifest"):
        vm_path = _resolve(base, m["validation_manifest"])
        if vm_path.exists():
            vm = json.loads(vm_path.read_text(encoding="utf-8-sig"))
            for entry in vm.get("tables", []):
                paths.append((f"validation:{entry['name']}",
                               _resolve(vm_path.parent, entry["file"])))
    return paths


def identity(path: str) -> str:
    """Same rationale as every other NSP adapter's identity(): the manifest
    bytes plus every companion file it points at, so run_slice.py's
    dedup/output path changes if the externally-supplied schema, unit
    table, map XML, or validation captures change, even though the
    manifest's own bytes might not."""
    p = pathlib.Path(path)
    m = _load_manifest(p)
    parts = [("manifest", sha256_hex(p.read_bytes()))]
    for label, cp in _companion_paths(p, m):
        if cp.exists():
            parts.append((label, sha256_hex(cp.read_bytes())))
    parts.sort()
    combined = "\n".join(f"{label}:{digest}" for label, digest in parts)
    return sha256_hex(combined.encode("utf-8"))


def _load_schema(path: pathlib.Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    if d.get("format") != "adef_haltech_definition_schema":
        raise ValueError("not an adef_haltech_definition_schema file")
    if "tables" not in d or not isinstance(d["tables"], list):
        raise ValueError("schema missing 'tables' list")
    return d


def _load_unit_types(path: pathlib.Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    if "table_units" not in d or not isinstance(d["table_units"], list):
        raise ValueError("not an adef_haltech_unit_types file (missing 'table_units')")
    return {u["code"]: u for u in d["table_units"]}


def _load_map_entries(path: pathlib.Path) -> dict[int, bytes]:
    text = path.read_text(encoding="utf-8", errors="replace")
    entries: dict[int, bytes] = {}
    for m in _G_ENTRY_RE.finditer(text):
        if m.group(2) == "0":
            entries[int(m.group(1))] = bytes.fromhex(m.group(3))
    return entries


def _load_map_entries_json(path: pathlib.Path) -> dict[int, bytes]:
    """Loads the "adef_haltech_map_entries" external-provider JSON (see
    module docstring, OPTIONAL EXTERNAL INPUT 5). Refuses unconditionally
    if the file's own `is_protected` is true - this adapter never attempts
    to read a tuner-locked calibration, independent of whatever the
    upstream tool that produced the file may already have done. Returns
    (entries, source_hdef_md5) - the second element is the OPTIONAL
    provenance field (R002-C priority 8, see module docstring) identifying
    which `.hdef` definition this map was decoded against, `None` if the
    supplying tool did not provide one."""
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    if d.get("format") != "adef_haltech_map_entries":
        raise ValueError("not an adef_haltech_map_entries file")
    if d.get("is_protected"):
        raise ValueError(
            "refusing to extract: supplied map_entries is tuner password-"
            "protected (is_protected=true)")
    entries = {int(k): bytes.fromhex(v) for k, v in (d.get("entries") or {}).items()}
    return entries, d.get("source_hdef_md5")


def _read_scalar(entries: dict[int, bytes], data_id: int | None, type_str: str) -> int | None:
    if data_id is None or data_id not in entries:
        return None
    b = entries[data_id]
    t = int(type_str)
    try:
        if t == 8:
            return b[0]
        if t == -8:
            return b[0] - 256 if b[0] >= 128 else b[0]
        if t == 16:
            return int.from_bytes(b[:2], "big", signed=False)
        if t == -16:
            return int.from_bytes(b[:2], "big", signed=True)
        if t == 32:
            return int.from_bytes(b[:4], "big", signed=False)
        if t == -32:
            return int.from_bytes(b[:4], "big", signed=True)
    except (IndexError, ValueError):
        return None
    return None


def _read_int_array(entries: dict[int, bytes], data_id: int | None,
                     type_str: str | None, count: int) -> list[int] | None:
    if data_id is None or data_id not in entries or not type_str:
        return None
    b = entries[data_id]
    t = int(type_str)
    sz = abs(t) // 8
    out = []
    for i in range(count):
        off = i * sz
        if off + sz > len(b):
            break
        chunk = b[off:off + sz]
        signed = t < 0
        out.append(int.from_bytes(chunk, "big", signed=signed))
    return out


def _unit_info(unit_type: int | None, units_by_code: dict) -> dict:
    if unit_type is None or unit_type not in units_by_code:
        return {"unitTypeName": None, "divideBy": None, "displayUnit": None}
    entry = units_by_code[unit_type]
    variant = entry["variants"][0] if entry.get("variants") else {}
    lm = variant.get("linear_model", {})
    return {
        "unitTypeName": entry.get("enum_name"),
        "divideBy": lm.get("implied_divide_by"),
        "displayUnit": variant.get("short_unit"),
    }


def _eval_simple_enable_on(enable_on: list, entries: dict[int, bytes]) -> bool | None:
    """Conservative, documented in the module docstring: only a single
    OR-block whose every condition is 'sNNNs OP int' is evaluated. Anything
    else returns None (undetermined), never a guess. No enable_on at all
    means the table/function is unconditionally active - that is a known
    True, not an unknown, and must not be conflated with "too complex to
    evaluate" (both used to collapse to None here, which hid a real
    distinction - caught during this adapter's own fixture testing)."""
    if not enable_on:
        return True
    if len(enable_on) != 1:
        return None
    conds = enable_on[0].get("conds", [])
    if not conds:
        return None
    ops = {"==": lambda a, b: a == b, "!=": lambda a, b: a != b,
           ">": lambda a, b: a > b, "<": lambda a, b: a < b,
           ">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b}
    for cond in conds:
        m = _SIMPLE_COND_RE.match(cond)
        if not m:
            return None
        data_id, op, literal = int(m.group(1)), m.group(2), int(m.group(3))
        val = _read_scalar(entries, data_id, "8")
        if val is None:
            return None
        if not ops[op](val, literal):
            return False
    return True


def _to_int32(x: int) -> int:
    """Reproduces JS's 32-bit two's-complement bitwise semantics, so the
    v3 arith evaluator matches the external cross-validation script's
    verified JS reference implementation bit-for-bit (equ_parser.mjs)."""
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x >= 0x80000000 else x


def _trunc_div(a: int, b: int) -> int:
    """Truncating (toward-zero) integer division, matching JS's
    Math.trunc(a / b) rather than Python's floor-division `//`."""
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q


def _trunc_mod(a: int, b: int) -> int:
    """Truncating remainder, matching JS's `%` (sign follows the
    dividend) rather than Python's floored `%` (sign follows the divisor)."""
    return a - _trunc_div(a, b) * b


_ARITH_OPS = {
    "+": lambda a, b: a + b,
    "-": lambda a, b: a - b,
    "*": lambda a, b: a * b,
    "/": lambda a, b: None if b == 0 else _trunc_div(a, b),
    "%": lambda a, b: None if b == 0 else _trunc_mod(a, b),
    "&": lambda a, b: _to_int32(_to_int32(a) & _to_int32(b)),
    "|": lambda a, b: _to_int32(_to_int32(a) | _to_int32(b)),
    "^": lambda a, b: _to_int32(_to_int32(a) ^ _to_int32(b)),
    ">>": lambda a, b: _to_int32(_to_int32(a) >> (_to_int32(b) & 31)),
    "<<": lambda a, b: _to_int32(_to_int32(a) << (_to_int32(b) & 31)),
}

_CMP_OPS = {"==": lambda a, b: a == b, "!=": lambda a, b: a != b,
            ">": lambda a, b: a > b, "<": lambda a, b: a < b,
            ">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b}


def _eval_value_node(node: dict | None, entries: dict[int, bytes]) -> int | None:
    """Evaluates a v3 generic ValueNode (lit/elem/arith/ternary/cmp-as-
    value) to an int, or `None` if any required input is itself `None` -
    never a guessed default. `elem` reads the referenced DataId at the
    annotated index/type (both baked in at schema-generation time, see
    module docstring); if the DataId is genuinely absent from the supplied
    map AND has no known `fixed` (FixedValue) fallback, this propagates
    `None` rather than assuming zero (deliberately stricter than the
    external cross-validation script - see module docstring)."""
    if node is None:
        return None
    kind = node.get("kind")
    if kind == "lit":
        return node.get("val")
    if kind == "elem":
        data_id = node.get("id")
        idx = node.get("idx") or 0
        fixed = node.get("fixed")
        if data_id is None or data_id not in entries or not entries[data_id]:
            return fixed if (fixed is not None and idx == 0) else None
        type_str = node.get("type")
        if not type_str:
            b = entries[data_id]
            type_str = "8" if len(b) == 1 else "16" if len(b) == 2 else "-32"
        arr = _read_int_array(entries, data_id, type_str, idx + 1)
        if arr is not None and idx < len(arr):
            return arr[idx]
        return None
    if kind == "arith":
        left = _eval_value_node(node.get("left"), entries)
        right = _eval_value_node(node.get("right"), entries)
        if left is None or right is None:
            return None
        op_fn = _ARITH_OPS.get(node.get("op"))
        return None if op_fn is None else op_fn(left, right)
    if kind == "ternary":
        cond = _eval_enable_on_tree(node.get("cond"), entries)
        if cond is None:
            return None
        return _eval_value_node(node.get("then") if cond else node.get("else"), entries)
    if kind == "cmp":
        res = _eval_enable_on_tree(node, entries)
        return None if res is None else (1 if res else 0)
    return None


def _eval_enable_on_tree(node: dict | None, entries: dict[int, bytes]) -> bool | None:
    """Evaluates the v2/v3 generic boolean-tree enable_on shape (see module
    docstring). Returns True/False only when fully determined; any
    unresolved child (an `equ_unsupported`/`unparseable` leaf, or a scalar
    this manifest's map source does not have and has no known FixedValue
    fallback for) propagates `None` upward unless an `and` already saw a
    False child or an `or` already saw a True child, in which case the
    short-circuited result still stands - never a guess."""
    if node is None:
        return True
    kind = node.get("kind")
    if kind == "cmp":
        if "sid" in node:
            # v2 narrow shape: a bare scalar compared to a literal.
            val = _read_scalar(entries, node.get("sid"), "8")
            right = node.get("val")
        else:
            # v3 generalized shape: either side may be any ValueNode.
            val = _eval_value_node(node.get("left"), entries)
            right = _eval_value_node(node.get("right"), entries)
        op_fn = _CMP_OPS.get(node.get("op"))
        if val is None or right is None or op_fn is None:
            # Unresolved operand, or an unrecognized comparison code (e.g.
            # the .hdef's own undocumented "G" token - the external
            # research tool's own evaluator falls back to `null` for it
            # too, never a guess) - propagates undetermined, exactly like
            # an equ_unsupported/unparseable leaf.
            res = None
        else:
            res = op_fn(val, right)
    elif kind == "group":
        children = node.get("children") or []
        if not children:
            res = True
        else:
            vals = [_eval_enable_on_tree(c, entries) for c in children]
            if node.get("op") == "or":
                if any(v is True for v in vals):
                    res = True
                elif any(v is None for v in vals):
                    res = None
                else:
                    res = False
            else:
                if any(v is False for v in vals):
                    res = False
                elif any(v is None for v in vals):
                    res = None
                else:
                    res = True
    elif kind in ("lit", "elem", "arith", "ternary"):
        # A bare ValueNode used directly as a boolean condition (observed
        # nowhere in either real schema this project has access to, but
        # the grammar permits it) - C-like: nonzero is true, zero is
        # false, unresolved stays unresolved.
        v = _eval_value_node(node, entries)
        res = None if v is None else (v != 0)
    else:
        res = None  # "equ_unsupported"/"unparseable" or any unrecognized node kind
    if res is None:
        return None
    return (not res) if node.get("invert") else res


def _eval_enable_on(enable_on, entries: dict[int, bytes]) -> bool | None:
    """Dispatches on the schema's own `enable_on` shape: a list is the v1
    single-OR-block form (_eval_simple_enable_on, unchanged); a dict or
    None is the v2 generic boolean tree (_eval_enable_on_tree)."""
    if isinstance(enable_on, list):
        return _eval_simple_enable_on(enable_on, entries)
    return _eval_enable_on_tree(enable_on, entries)


def extract(path: str):
    path = pathlib.Path(path)
    m = _load_manifest(path)
    base = path.parent

    warnings: list[str] = []
    schema = _load_schema(_resolve(base, m["schema_metadata"]))
    units_by_code = _load_unit_types(_resolve(base, m["unit_types"]))

    entries: dict[int, bytes] = {}
    have_map = False
    if m.get("map_entries"):
        me_path = _resolve(base, m["map_entries"])
        if me_path.exists():
            entries, map_hdef_md5 = _load_map_entries_json(me_path)
            have_map = True
            # R002-C priorities 7+8 ("negative tests for mismatched firmware
            # definitions" / "review whether the external provider
            # interface contains sufficient provenance ... information to
            # reproduce the original calibration extraction reliably"):
            # reviewed, this project's own answer is NO by default - neither
            # the schema nor map_entries contract required a source
            # identifier before this round, so nothing stopped a schema
            # generated from one car/firmware being paired with another
            # car's map_entries, silently producing wrong stored/
            # activeOnThisCar results (the raw bytes would be read back
            # against the wrong table/axis/EnableOn layout). Both fields
            # are OPTIONAL (an older, already-produced file without one is
            # not retroactively broken), but when BOTH are present and
            # DISAGREE, this is refused outright - the same unconditional-
            # refusal discipline already used for a tuner-protected map,
            # never a silent best-effort extraction against a known-wrong
            # definition. When one or both are absent, extraction proceeds
            # (as it always has) but a warning discloses that this
            # particular cross-check could not be made - never silently
            # assumed to match.
            schema_hdef_md5 = schema.get("source_hdef_md5")
            if map_hdef_md5 and schema_hdef_md5 and map_hdef_md5 != schema_hdef_md5:
                raise ValueError(
                    "refusing to extract: schema_metadata's source_hdef_md5 "
                    "does not match map_entries' source_hdef_md5 - mismatched "
                    "firmware/car definition")
            if not (map_hdef_md5 and schema_hdef_md5):
                warnings.append(
                    "schema_metadata/map_entries provenance cross-check "
                    "skipped: one or both is missing its optional "
                    "source_hdef_md5 - firmware/car match is assumed, not "
                    "verified")
        else:
            warnings.append("map_entries given but file not found")
    elif m.get("map_xml"):
        map_path = _resolve(base, m["map_xml"])
        if map_path.exists():
            entries = _load_map_entries(map_path)
            have_map = True
        else:
            warnings.append("map_xml given but file not found")
    else:
        warnings.append("no map_xml or map_entries supplied: table/function "
                         "identities and schema reported, stored values not read")

    items: list[CanonicalItem] = []
    level_counts = {
        "tables": {"expected": len(schema["tables"]), "extracted": 0, "unknown": 0},
        "functions": {"expected": len(schema.get("function_enablers", [])),
                       "extracted": 0, "unknown": 0},
    }

    for t in schema["tables"]:
        data_id = t["data_id"]
        dm = _DIMS_RE.match(t.get("dimensions") or "")
        max_slices, max_rows, max_cols = (int(x) for x in dm.groups()) if dm else (None, None, None)
        unit_info = _unit_info(t.get("unit_type"), units_by_code)
        active_determination = _eval_enable_on(t.get("enable_on"), entries)

        col_ax = (t.get("axes") or {}).get("ColumnAxis")
        row_ax = (t.get("axes") or {}).get("RowAxis")

        def axis_summary(ax):
            if not ax:
                return None
            if not have_map:
                return {"maxCount": None, "activeCount": None, "channel": None,
                         "values": None, "note": "no map.xml supplied"}
            # FixedValue fallback (R002-B S3.1.4): a handful of tables lock
            # their axis's Enabled/Count/Channel to a structure.xml-declared
            # constant instead of storing them per-car (e.g. FP Miata's
            # Transmission Control Auto/RPM Shift Point and Shift Inhibit
            # tables) - fall back to that constant only when the id is not
            # itself present in the map, never overriding a stored value.
            enabled_raw = _read_scalar(entries, ax.get("enabled_id"), "8")
            enabled = enabled_raw if enabled_raw is not None else ax.get("enabled_fixed")
            count_raw = _read_scalar(entries, ax.get("count_id"), "8") if enabled else None
            count = (count_raw if count_raw is not None else ax.get("count_fixed")) if enabled else None
            channel_raw = _read_scalar(entries, ax.get("channel_id"), "16") if enabled else None
            channel = (channel_raw if channel_raw is not None else ax.get("channel_fixed")) if enabled else None
            values = (_read_int_array(entries, ax.get("data_id"), ax.get("data_type") or "-32",
                                       count) if enabled and count else None)
            return {"enabled": bool(enabled), "activeCount": count,
                    "channel": channel, "values": values}

        col_summary = axis_summary(col_ax)
        row_summary = axis_summary(row_ax)

        def active_count(ax, ax_summary, max_dim):
            """No axis object at all -> this dimension has no separate
            enable/count scalar, so it is simply the table's own declared
            size (falling to 1 silently truncated a real 1x2 fixture table
            to 1x1 during this adapter's own testing, before this case was
            split out). Axis object present but its own 'enabled' scalar
            reads false -> the dimension genuinely collapses to 1, matching
            Antigravity's own prototype's convention (REPORT.md S27.1) for a
            disabled axis. Axis enabled but its count could not be read
            (should not happen once have_map is true, kept as a safe
            fallback rather than an exception) -> fall back to the
            table's max, never silently to 1."""
            if ax is None:
                return max_dim
            if ax_summary and ax_summary.get("enabled"):
                return ax_summary.get("activeCount") or max_dim
            return 1

        stored = (data_id in entries) if have_map else None
        grid = None
        padding_nonzero = None
        if have_map and stored and max_rows and max_cols:
            n_rows = active_count(row_ax, row_summary, max_rows)
            n_cols = active_count(col_ax, col_summary, max_cols)
            flat = _read_int_array(entries, data_id, t.get("data_type"), max_rows * max_cols)
            if flat is not None:
                grid = [flat[r * max_cols:r * max_cols + n_cols] for r in range(n_rows)]
                # R002-C priority 6 ("padding ... semantics"): a table whose
                # ACTIVE dimensions (n_rows x n_cols) are smaller than its
                # declared MAXIMUM (max_rows x max_cols) still has its full
                # max_rows*max_cols worth of storage allocated - the cells
                # outside the active top-left block are padding, never
                # displayed or used by NSP, but not guaranteed to read as
                # zero (stale data from a larger table, or simply unused
                # memory). Counting nonzero padding cells, rather than
                # assuming they are always zero, is the same generic
                # concept the external research tool's own evaluator
                # already surfaces (padding_nonzero_cells) - computed here
                # independently, from this adapter's own flat/grid data.
                active_idx = {r * max_cols + c for r in range(n_rows) for c in range(n_cols)}
                padding_nonzero = sum(
                    1 for i, v in enumerate(flat) if i not in active_idx and v != 0)

        value = {
            "longName": t.get("long_name"),
            "path": t.get("path"),
            "dataId": data_id,
            "maxDimensions": {"slices": max_slices, "rows": max_rows, "cols": max_cols},
            "unitType": t.get("unit_type"),
            **unit_info,
            "stored": stored,
            "activeOnThisCar": active_determination,
            "enableOn": t.get("enable_on"),
            "columnAxis": col_summary,
            "rowAxis": row_summary,
            "grid": grid,
            "paddingNonZeroCells": padding_nonzero,
        }
        if max_slices and max_slices > 1:
            value["multiSliceUntested"] = True
        provenance = "named" if (have_map and stored) else "typed-unknown"
        items.append(CanonicalItem(
            id=f"definition/table/{data_id}", level="tables", kind="table",
            provenance=provenance, value=value,
        ))
        if have_map and stored:
            level_counts["tables"]["extracted"] += 1
        else:
            level_counts["tables"]["unknown"] += 1

    for fn in schema.get("function_enablers", []):
        data_id = fn["data_id"]
        raw = _read_scalar(entries, data_id, fn.get("data_type", "8")) if have_map else None
        value = {"name": fn.get("name"), "dataId": data_id,
                 "rawValue": raw, "enabled": (bool(raw) if raw is not None else None)}
        provenance = "named" if have_map and raw is not None else "typed-unknown"
        items.append(CanonicalItem(
            id=f"definition/function/{data_id}", level="functions", kind="toggle",
            provenance=provenance, value=value,
        ))
        if have_map and raw is not None:
            level_counts["functions"]["extracted"] += 1
        else:
            level_counts["functions"]["unknown"] += 1

    verification = None
    if m.get("validation_manifest") and have_map:
        verification = _run_validation(base, m, schema, entries, units_by_code, warnings)

    return items, level_counts, warnings, verification


def _parse_copytable(text: str) -> dict:
    lines = text.replace("\r\n", "\n").split("\n")

    def get_val(prefix):
        for line in lines:
            if line.startswith(prefix):
                return line[len(prefix):].strip()
        return None

    def get_tabs(prefix):
        v = get_val(prefix)
        return [int(x) for x in v.split("\t") if x.strip()] if v else []

    idx = next((i for i, l in enumerate(lines) if l.strip() == "CellValues:"), None)
    cells = []
    if idx is not None:
        for line in lines[idx + 1:]:
            if line.strip():
                cells.append([int(x.strip()) for x in line.split("\t") if x.strip() != ""])
    a1 = get_val("AxisChannel1:")
    a2 = get_val("AxisChannel2:")
    return {
        "a1Chan": int(a1) if a1 is not None else None,
        "a1Vals": get_tabs("AxisValues1:"),
        "a2Chan": int(a2) if a2 is not None else None,
        "a2Vals": get_tabs("AxisValues2:"),
        "cells": cells,
    }


def _run_validation(base, m, schema, entries, units_by_code, warnings) -> dict:
    """Cross-checks this adapter's own definition-driven extraction against
    every capture in an existing *.nsp-axis-table-copies.json manifest -
    shape, axis values, and raw cells all compared. Returns the same
    unique-vs-ambiguous breakdown independently found in REPORT.md S27.1,
    but computed here, by this adapter's own code, against ADEF's own
    captures - not a restatement of Antigravity's prototype's console
    output (2026-12-08 instruction priority 6)."""
    vm_path = _resolve(base, m["validation_manifest"])
    vm = json.loads(vm_path.read_text(encoding="utf-8-sig"))

    extracted = []
    for t in schema["tables"]:
        dm = _DIMS_RE.match(t.get("dimensions") or "")
        if not dm or t["data_id"] not in entries:
            continue
        _, max_rows, max_cols = (int(x) for x in dm.groups())
        col_ax = (t.get("axes") or {}).get("ColumnAxis")
        row_ax = (t.get("axes") or {}).get("RowAxis")
        def _en(ax):
            if not ax:
                return 0
            v = _read_scalar(entries, ax.get("enabled_id"), "8")
            return v if v is not None else (ax.get("enabled_fixed") or 0)
        col_enabled = _en(col_ax)
        row_enabled = _en(row_ax)
        def _cnt(ax, enabled):
            if not enabled:
                return 1
            v = _read_scalar(entries, ax.get("count_id"), "8")
            return (v if v is not None else ax.get("count_fixed")) or 1
        n_cols = _cnt(col_ax, col_enabled)
        n_rows = _cnt(row_ax, row_enabled)
        def _chan(ax, enabled):
            if not enabled:
                return None
            v = _read_scalar(entries, ax.get("channel_id"), "16")
            return v if v is not None else ax.get("channel_fixed")
        col_chan = _chan(col_ax, col_enabled)
        row_chan = _chan(row_ax, row_enabled)
        col_vals = (_read_int_array(entries, col_ax.get("data_id"), col_ax.get("data_type") or "-32",
                                     n_cols) if col_enabled else []) or []
        row_vals = (_read_int_array(entries, row_ax.get("data_id"), row_ax.get("data_type") or "-32",
                                     n_rows) if row_enabled else []) or []
        flat = _read_int_array(entries, t["data_id"], t.get("data_type"), max_rows * max_cols)
        if flat is None:
            continue
        grid = [flat[r * max_cols:r * max_cols + n_cols] for r in range(n_rows)]
        extracted.append({"dataId": t["data_id"], "longName": t.get("long_name"),
                           "nRows": n_rows, "nCols": n_cols,
                           "rowChan": row_chan, "colChan": col_chan,
                           "rowVals": row_vals, "colVals": col_vals, "grid": grid})

    unique_matches = ambiguous_matches = no_matches = 0
    ambiguous_details = []
    for entry in vm.get("tables", []):
        cp_path = _resolve(vm_path.parent, entry["file"])
        if not cp_path.exists():
            no_matches += 1
            continue
        cp = _parse_copytable(cp_path.read_text(encoding="utf-8-sig"))
        if not cp["cells"]:
            no_matches += 1
            continue
        r, c = len(cp["cells"]), len(cp["cells"][0])
        cands = [et for et in extracted if et["nRows"] == r and et["nCols"] == c
                 and (not cp["a1Vals"] or et["rowVals"] == cp["a1Vals"])
                 and (not cp["a2Vals"] or et["colVals"] == cp["a2Vals"])
                 and et["grid"] == cp["cells"]]
        if len(cands) == 1:
            unique_matches += 1
        elif len(cands) > 1:
            ambiguous_matches += 1
            # R002-C priority 5 ("distinguish definition-based parameter
            # identity from ambiguous value-only clipboard matches"): a
            # clipboard capture carries no DataId at all, only the NSP UI
            # name the person captured it under (`entry["name"]`, itself
            # not a schema identity) plus a shape+axis+cell VALUE match
            # against the schema - record exactly WHICH candidate DataIds
            # tie for this capture, not merely that more than one did, so a
            # consumer can see the ambiguity itself rather than only its
            # count.
            ambiguous_details.append({
                "capturedAs": entry.get("name"), "file": entry["file"],
                "candidateDataIds": [c["dataId"] for c in cands],
                "candidateLongNames": [c["longName"] for c in cands],
            })
        else:
            no_matches += 1

    total = len(vm.get("tables", []))
    return {
        "scope": "cross-check against this project's own prior independent "
                 "clipboard captures (definition-driven extraction vs. "
                 "live UI Automation capture)",
        "validationManifest": str(vm_path.name),
        "totalCaptures": total,
        "exactMatches": unique_matches + ambiguous_matches,
        "uniquelyIdentified": unique_matches,
        "ambiguousSiblingMatches": ambiguous_matches,
        "ambiguousDetails": ambiguous_details,
        "noMatch": no_matches,
        "note": "'uniquelyIdentified' means exactly one schema table shares "
                "this capture's exact shape/axis-values/cells - a VALUE "
                "match, still distinct from a true DEFINITION identity "
                "(the schema's own DataId, which every extract() item "
                "already carries unconditionally via its 'dataId' field "
                "and 'definition/table/<id>' item id, independent of this "
                "cross-check entirely). 'ambiguousSiblingMatches' means "
                "more than one schema table shares a capture's exact "
                "values (e.g. identical factory-default values across "
                "sibling tables on this specific car) - value-matching "
                "alone cannot tell them apart, and 'ambiguousDetails' "
                "names exactly which candidate DataIds tie for each such "
                "capture, rather than only counting them.",
    }


def run(path: str) -> dict:
    items, level_counts, warnings, verification = extract(path)
    data = pathlib.Path(path).read_bytes()
    return build_envelope(ADAPTER_ID, ADAPTER_VERSION,
                           sha256_hex(data), items, level_counts, warnings,
                           verification=verification)


register(AdapterManifest(
    adapter_id=ADAPTER_ID, adapter_version=ADAPTER_VERSION,
    formats=(".json",),
    method="definition-driven (externally-supplied schema + unlocked map XML "
           "or externally-decoded map entries, no NSP UI interaction)",
    read_only=True, detect=detect, extract=extract, identity=identity))
