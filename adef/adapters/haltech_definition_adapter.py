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
Supported `schema_version` values are 1, 2 and 3 (see BEST-EFFORT
EnableOn EVALUATION below); any other value is refused outright at load
time (E2.6 F08, see _load_schema) rather than best-effort-parsed against
assumptions that may no longer hold for a schema shape this module has
never seen.
An OPTIONAL top-level `"source_hdef_md5": str|null` field (R002-C
priority 8) names the MD5 of the `.hdef` file this schema was generated
from - the same identifier the external research tool already uses
internally to pair a `.nexmap` with its matching `.hdef` (`findHdefByMd5`)
- purely for this adapter's own provenance cross-check against
`map_entries`' identically-named optional field (OPTIONAL EXTERNAL INPUT
5, below); absent in any schema produced before R002-C, which still
extracts exactly as before.
OPTIONAL top-level provider-identity fields, ALL new this round (E2.6 F03,
"strengthen the provider contract... provider identity and version...
extraction method"): `"provider_id": str|null`, `"provider_version":
str|null`, `"extraction_method": str|null` - free-text, never interpreted,
never required; surfaced verbatim in this run's `verification.provenance`
block (see PROVENANCE/SOURCE-INTEGRITY REVIEW below) purely so a consumer
of this adapter's output can see WHICH external tool, version, and method
produced the schema it is looking at, without this module ever having to
know anything about that tool itself.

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
clipboard capture that manifest lists - shape, axis VALUES, axis CHANNEL
IDs, and raw cells all compared (E2.6 F05 widened this from shape/axis-
values/cells alone to also compare the axis channel identifiers the
capture itself carries, wherever BOTH sides determine one - neither was
previously used to narrow candidates, even though the capture's own
`AxisChannel1`/`AxisChannel2` lines are present in every
`*.copytable.txt` this project has ever captured). A capture's own
`TableUnits:` line was investigated as a second candidate filter (E2.6 F05
asked to compare it "wherever supported by the evidence") and left UNUSED
after checking it directly against real data: on every genuine FP
Miata/Maserati match this round found, the capture's `TableUnits` code did
not equal the schema's own `unit_type` code for the same table (e.g. a
verified Base Fuel match pairs capture `TableUnits: 92` with schema
`unit_type: 2`) - treating them as directly comparable produced FALSE
NON-matches on 4 (FP Miata) and tested-clean on 0 (Maserati) previously-
exact captures before this was caught and reverted. **E2 final closure
correction**: this project's own §29.8 finding records that a single
`unit_type` code maps to a FAMILY of `variants` (e.g. US/Metric display
variants, each its own `short_unit`/`divide_by`), of which `_unit_info()`
reports only `variants[0]` - so the observed numeric mismatch does not by
itself establish that `TableUnits` and `unit_type` are two unrelated
numbering schemes; it is equally consistent with `TableUnits` reflecting a
different, conditionally-selected variant of the SAME `unit_type` family
(R002-B separately demonstrated other Haltech identifiers, e.g. axis
channel IDs, being dynamically reassigned via `CondProperties` - REPORT.md
S27.2/S29.8). Which explanation is correct is an UNRESOLVED conditional-
unit interpretation question, not conclusively established either way,
and is explicitly NOT investigated further this round (E2 closure scope:
no additional Haltech research). `TableUnits`
is still parsed (see `_parse_copytable`) as evidence this project has
available, but is deliberately NOT used to filter candidates, because the
evidence does not support treating it as comparable to `unit_type` without
further, not-yet-done investigation - "do not substitute" an unresolved
relationship for a real comparison is the same "never guess" discipline
this module applies everywhere else. The axis-
channel comparison itself only excludes a candidate when BOTH the
capture and this adapter's own extraction determine a channel id and they
DISAGREE - a channel this adapter itself could not determine (no stored
scalar, no FixedValue fallback: see UNKNOWN AXIS SEMANTICS below) must
not be treated as a mismatch against a capture that DOES carry one. The
result is reported as this run's `verification` block, distinguishing
UNIQUELY-identified matches (exactly one candidate DataId) from AMBIGUOUS
ones (multiple DataIds share identical stored values and axes on this
specific car, so none of this evidence alone can disambiguate them -
2026-12-08 instruction priority 6's explicit ask).
This cross-check is now computed from the SAME per-table canonical records
this adapter's own `extract()` loop already built for its items (E2.6 F05:
"ensure the validation path operates on the actual canonical values
emitted by the adapter rather than a separate extraction implementation
with different fallback behavior") - before this round it was a
structurally similar but separately maintained second pass over the
schema and map, with its own, slightly different axis/count fallback
logic that could silently drift from what `extract()` actually emitted.

OPTIONAL EXTERNAL INPUT 5 - "map_entries" (R002-B, 2026-12-08 instruction:
"evaluate whether the external research implementation can serve as a
locally-supplied extraction provider" - answer: yes, for exactly this
reason): an alternative to `map_xml` for cars that have no previously
unlocked calibration XML at all - FP Miata's own gap, left open at the end
of R001 (REPORT.md S27.3) and closed by R002-B's direct `.nexmap` + `.hdef`
reader. The externally-supplied file is a generic
  {"format": "adef_haltech_map_entries", "schema_version": 1,
   "is_protected": bool, "source_hdef_md5": str|null,
   "source_calibration_sha256": str|null, "provider_id": str|null,
   "provider_version": str|null, "extraction_method": str|null,
   "verification_scope": str|null,
   "entries": {"<dataId>": "HEXBYTES", ...}}
JSON - already-decrypted, already-authenticated plaintext DataId->bytes
pairs, produced by the user's own separately-scoped tool running its own
AES/WinZip-AE decryption and HMAC verification entirely OUTSIDE this
module and this repository. This adapter reads only the finished JSON; it
contains and will never contain any decryption code, container format
knowledge, or Haltech-derived secret of any kind - exactly the same
boundary `map_xml`'s five-line regex already kept, generalized to a
source that is not itself XML. If both `map_entries` and `map_xml` are
given, `map_entries` takes priority. TUNER-LOCKED REFUSAL: `is_protected`
is now REQUIRED to be an explicit JSON boolean (E2.6 F08, see
_load_map_entries_json) - a file that omits it, or gives it as anything
other than `true`/`false` (a string, a number, null), is refused exactly
like a confirmed-protected one, because MISSING protection evidence must
not be represented as CONFIRMED UNPROTECTED status (E2.6 F08's own
wording); before this round, `d.get("is_protected")` silently treated an
absent key the same as `false` - a provider that forgot to set the field
would have been extracted from as if confirmed unlocked. When the field
IS explicitly `true`, this adapter raises and refuses to extract ANYTHING
from it - mirroring, independently, the research implementation's own
unconditional refusal (2026-12-08 instruction: "preserve the research
implementation's refusal to process tuner-protected maps") rather than
trusting that refusal to have already happened upstream. The five new
OPTIONAL fields (`source_calibration_sha256`, `provider_id`,
`provider_version`, `extraction_method`, `verification_scope`, all E2.6
F03) are free-text/hash provenance only, never interpreted as
authorization or authentication of anything - see PROVENANCE/SOURCE-
INTEGRITY REVIEW below for exactly what they do and do not establish.

PROVENANCE/SOURCE-INTEGRITY REVIEW (R002-C priority 8, widened by E2.6
F03, "strengthen the provider contract to establish: original calibration
SHA-256; definition identity; provider identity and version; companion
artifact integrity; extraction method and verification scope... distinguish
unverified provenance from verified compatibility... matching firmware
identifiers must not be represented as proof of original calibration
identity"). This adapter now always computes a `verification.provenance`
block (see _build_provenance_block), whether or not a `validation_manifest`
cross-check also ran, summarizing exactly what the supplied
schema/map_entries DO and DO NOT establish:
  - `source_hdef_md5` cross-check: when BOTH schema and map_entries carry
    this optional field and they DISAGREE, extraction is refused outright
    (same unconditional-refusal discipline as the tuner-lock case). When
    they AGREE, or when one/both are absent, extraction proceeds, but the
    block states plainly which case applies - and, critically, that an
    AGREEING source_hdef_md5 proves only that the two SUPPLIED FILES claim
    the same firmware/`.hdef` as each other, never that either one is
    genuinely the ORIGINAL calibration for this specific car or session
    (that would need a hash of the original encrypted file, independently
    confirmed against a known-good copy this module does not possess) -
    "matching firmware identifiers must not be represented as proof of
    original calibration identity" is taken literally here, not merely as
    a disclaimer elsewhere in prose.
  - `source_calibration_sha256`, `provider_id`, `provider_version`,
    `extraction_method`, `verification_scope`: surfaced verbatim when the
    supplying tool provided them, explicitly marked absent when it did
    not. None of these is cryptographically verified by this module (it
    has no independent copy of the original calibration file to check a
    SHA-256 against) - they are disclosed PROVENANCE CLAIMS from the
    external provider, not re-proven facts.
  - `legacyCompatible`: true when NONE of the five new E2.6 fields nor
    `source_hdef_md5` are present on either file - the exact pre-E2.6/
    pre-R002-C contract shape, which still extracts identically.
Neither `source_hdef_md5` nor any of the five new fields authenticates its
OWN file's CONTENTS (there is still no cryptographic integrity check on
the JSON itself, matching this module's existing decision to trust the
external tool's own HMAC verification, performed before this module ever
sees the data) - `source_hdef_md5` only lets two co-provided files be
cross-checked against EACH OTHER for a firmware/car MISMATCH (see N14).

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
inside an expression. A `type: null` `elem` (E2.6 F04: "missing type
annotations must not silently produce definite results") now propagates
`None` (undetermined), falling back to `fixed` only when one is declared
- before this round, a missing `type` was silently GUESSED from the
referenced DataId's raw byte length (1 byte -> assume 8-bit, 2 bytes ->
assume 16-bit, else -> assume 32-bit signed), which is exactly the kind of
guess this module's own "never guess" discipline forbids everywhere else;
removed, not merely documented as a known gap. This generalized grammar
and its evaluation semantics were independently designed and exhaustively
cross-validated (R002-C, 2026-12-08) leaf-by-leaf against the external
research tool's own unmodified evaluator over EVERY real table on two
different cars (334/334 and 258/258 agreement, 0 disagreements, 0 parse
failures), proving it is sufficient to resolve the overwhelming majority
of EnableOn conditions this project previously reported as
`equ_unsupported` (REPORT.md S30) - most of those were not genuinely
unparseable, they were simply written via Haltech's `equ=` attribute
syntax rather than the narrow `<C sid= if= const=>` syntax the v2 `cmp`
shape alone covered, and this v3 grammar treats both syntaxes identically.
E2.6 F06 re-ran that same external evaluator (read-only; nothing in the
Antigravity research workspace was created or modified to do this) to
capture its per-table, per-DataId `enable_on_active` result for every one
of the 334 (FP Miata) and 258 (Maserati) tables, not merely the aggregate
counts the original cross-validation left on record - T26/T27 now assert
EXACT per-DataId agreement against that evidence, not only matching
True/False/Unknown totals (see tests/run_tests.py).
Any `op` outside the sets above (the .hdef's own undocumented "G" token
observed in both real schemas is one - the external research tool's own
evaluator falls back to `null` for it too, so this is not a gap unique to
this project), a division/modulo by zero, a missing map entry with no
known FixedValue, or anything the schema generator itself could not parse -
  {"kind": "equ_unsupported", "invert": bool}   # v2, deliberately never evaluated
  {"kind": "unparseable", "invert": bool}        # v3, deliberately never evaluated
or `null` for unconditional - always propagates `None` (undetermined),
never a guessed default. An `and`/`or` `group` whose own `op` is anything
other than exactly `"and"` or `"or"` (E2.6 F04: "unknown group operators...
must not silently produce definite results") now ALSO propagates `None`
for the whole group - before this round, any unrecognized or missing `op`
silently fell through to the `and` branch's logic, which happened never to
be exercised by either real schema (both only ever emit `"and"`/`"or"`
literally) but was never actually guarded against. A `ternary` whose own
`cond` key is missing or null (E2.6 F04: "missing ternary conditions must
not silently produce definite results") now ALSO propagates `None` -
before this round, a missing ternary `cond` was passed through
`_eval_enable_on_tree(None, ...)`, which returns `True` for the UNRELATED
top-level convention "no enable_on at all means unconditionally active" -
reusing that convention for a nested ternary's own malformed `cond` field
silently chose the `then` branch every time, which again happened never to
be exercised by either real schema (every real ternary carries a `cond`)
but was a latent, undetected correctness gap. An enclosing `and` that
already has a `False` child, or an enclosing `or` that already has a
`True` child, still short-circuits correctly without needing to resolve
the rest. Nothing here is guessed at: any node this evaluator cannot
resolve propagates `None`, and a scalar genuinely absent from the supplied
map (as opposed to one with a known FixedValue) propagates `None` too,
rather than assuming zero - on the two real, fully-populated maps this
project has access to, every referenced scalar is actually present, so
this stricter choice does not change the proven 31/303/0 (FP Miata) /
58/200/0 (Maserati) True/False/Unknown result - it only matters for a
partial or absent map, where "unknown" is the honest answer.

STRICT SCALAR/ARRAY READS (E2.6 F01/F04/F08, _read_scalar and
_read_int_array): both now reject - returning `None`, never a partial or
mis-sized result - a `data_id` genuinely absent from the map, a type
string outside the six Haltech widths this contract documents
(`-32`/`32`/`-16`/`16`/`-8`/`8`), or a map entry with FEWER bytes than the
requested width/count actually needs. Before this round, `_read_scalar`
computed `t = int(type_str)` with no exception guard at all (a malformed
`type_str` would crash the whole extraction) and `b[:2]`/`b[:4]` slicing
NEVER raises `IndexError` on a too-short `bytes` object - it silently
returns whatever bytes ARE there, so a 1-byte entry read as a declared
16-bit scalar silently produced a WRONG VALUE rather than the `None` the
module's docstring everywhere else promises for missing information.
Likewise `_read_int_array` used to `break` out of its loop early on
insufficient remaining bytes, returning a SHORTER list than the caller
asked for rather than `None` - a caller slicing that shorter list (the
table grid-building loop) would silently build a truncated or misaligned
grid while nothing about the result said anything was wrong. Both are now
strict: a byte-length or type-width shortfall is `None`, always, and
nothing downstream (table completeness accounting, axis evaluation, EnableOn
evaluation) can mistake a partial read for a complete one.

TABLE/FUNCTION COMPLETENESS ACCOUNTING (E2.6 F01, "validate actual scalar
and table byte lengths, supported data types, active dimensions, grid
shape and required axes before classifying an item as extracted... a
present DataId alone must not establish complete value extraction...
ensure the canonical core cannot report complete coverage when extracted
counts do not satisfy the declared denominator"). Before this round, a
table was counted toward `level_counts["tables"]["extracted"]` purely
because its `data_id` was a key in the supplied map (`stored`) - with NO
check that there were actually enough bytes at that DataId for the
table's own declared maximum dimensions, nor that its `data_type` was one
this module actually knows how to decode. Combined with the
`_read_int_array` truncation bug above, a table whose map entry was a few
bytes short of its declared size could previously be reported `"stored":
true` AND counted as `extracted`, with a silently truncated/misaligned
`grid` - exactly the gap this finding names. Each table's `value` dict now
carries an explicit `"valueComplete": true|false|null` (`null` only when
no map was supplied at all, matching `stored`'s own null-when-no-map
convention) and, when `false`, an `"incompleteReason"` string naming
WHICH check failed (not present in the map; dimensions unparseable;
unsupported/unrecognized `data_type`; insufficient bytes for the declared
maximum dimensions; the byte read did not yield the full declared grid).
`level_counts["tables"]["extracted"]` now requires `valueComplete is
True`, not merely `stored is True` - a table that is present in the map
but whose value could not be FULLY, confidently read is counted as
`unknown`, the same bucket as one whose DataId is simply absent, because
from a completeness-accounting standpoint both are "we do not have a
complete reading of this value," even though `stored` (kept, unchanged)
still distinguishes them for anyone inspecting the item directly. Function
enablers get the same `valueComplete`/`incompleteReason` treatment,
reusing the same strict `_read_scalar`.

UNKNOWN AXIS SEMANTICS (E2.6 F02, "distinguish disabled axes from axes
whose enablement or configured count cannot be determined... do not
substitute maximum dimensions for unknown active dimensions without
explicitly identifying that substitution... reject or report out-of-range
axis counts"). Before this round, an axis whose own Enabled scalar was
genuinely UNREADABLE (absent from the map, no FixedValue fallback) fell
through `enabled = enabled_raw if enabled_raw is not None else
ax.get("enabled_fixed")` to `None`, and `bool(None)` is `False` - silently
reporting "disabled" for an axis whose enablement this module actually has
NO EVIDENCE for at all, conflating two genuinely different states this
finding explicitly names. `axis_summary()`'s own `"enabled"` field is now
tri-state: `True` (confirmed enabled), `False` (confirmed disabled - a
real, read or FixedValue-backed zero/false), or `None` (undetermined - no
stored scalar and no known FixedValue), with a `"note"` explaining which.
An ENABLED axis whose own active COUNT cannot be determined (same
missing-scalar-no-fixed-value situation, one level down) no longer falls
through to the table's own declared MAXIMUM silently: `active_count()`
still returns the maximum (there is no other sane value to build a grid
with), but now ALSO returns whether that was a genuine declared size (no
separate per-axis count concept exists at all - the pre-existing,
unproblematic case) or a SUBSTITUTED maximum standing in for a genuinely
unknown count - surfaced on the table's own value as
`"activeDimensionsSubstituted": true`, so a consumer can tell "this grid's
declared shape is its real active size" apart from "this module could not
determine the real active size and is showing the table's full maximum
instead." Finally, a read or FixedValue count that falls OUTSIDE
`[1, max_dim]` (out-of-range - this finding's third, explicit ask) is now
REJECTED rather than used as-is: treated as if genuinely undetermined
(count=None), with the specific out-of-range value named in the axis
summary's own `"note"`, rather than being passed straight into an
array-length argument where it could silently misalign a read against
neighboring DataIds' bytes.

VALIDATION ACCURACY AND SHARED CANONICAL VALUES (E2.6 F05, see OPTIONAL
EXTERNAL INPUT 4 above for the channel-ID widening and the TableUnits
investigation/rejection). The cross-check (`_run_validation`) now builds
its own comparison records by calling the SAME per-table builder
(`_build_table_record`) `extract()` itself calls to build each table's
canonical `value` - previously it re-derived axis enablement/count/
channel/grid independently, with its own copies of the same fallback
logic that could (and, for the FixedValue axis convention specifically,
once did, before being caught during this adapter's own testing) drift
from what `extract()` actually emits. The `note` field already
distinguished a VALUE match (`uniquelyIdentified`/
`ambiguousSiblingMatches`) from a true DEFINITION identity (the schema's
own DataId, independent of this cross-check); E2.6 added the axis-channel
comparison as additional VALUE-level narrowing, not as a new form of
identity proof - the distinction the finding asks for remains exactly
where it was, stated in that same field. On real evidence, this one
addition moved exactly 1 of FP Miata's 52 captures from ambiguous to
uniquely-identified (38/14/0 -> 39/13/0; Maserati's 49/19/0 split was
unaffected, 0 regressions on either car - see REPORT.md E2.6 F05).

NOT YET IMPLEMENTED THIS ROUND, DISCLOSED RATHER THAN SILENTLY ABSENT
(2026-12-08 R002-B instruction's own "remaining R002 limitations" list,
ENGINEERING_BACKLOG.md, carried forward unchanged by the R002-C
instruction's priority 10, and again by E2.6's own scope note: "do not
expand into Nexus, multi-slice extraction, IO pinouts, sensor curves or
additional vehicle research during this round"): scalar-setting and
enumeration (ListItem_*) extraction; `SliceAxis`-driven multi-slice table
selection (a table whose `dimensions` max-slices is >1 is reported with
that true maximum, but this adapter has never been run against any real
capture where a `SliceAxis` is actually enabled - R002-B's own report
notes all 120 validated captures on both cars had `activeSlices == 1` - so
inventing untested slice-walking logic here would be exactly the
"speculative implementation" priority 10 warns against; `maxDimensions.
slices` is reported, `"multiSliceUntested": true` is added when it is
greater than 1, and nothing further is guessed); Nexus/`.hdef2` support;
display-unit preference selection; F4-vs-MenuTree function-state scope
deltas; IO pinout extraction; sensor calibration-curve decoding.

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
to confirm the convention, not copied). `None` when no map is supplied,
the table is unstored, or the value is not fully complete (see TABLE/
FUNCTION COMPLETENESS ACCOUNTING above) - never assumed zero.

PRIVACY (E2.6 F07, "remove potentially identifying capture filenames from
canonical output... ensure direct adapter execution and orchestrated
execution use consistent companion-aware source identities... review
external schema text for potential private information before canonical
emission"). `_run_validation`'s own `ambiguousDetails` no longer carries
the capture's on-disk FILE NAME (`entry["file"]`) - only `capturedAs`
(the NSP UI table name a person gave the capture, a project-internal
label, not a filesystem path) and the tying candidate DataIds; this
project's own corpus has real examples of a captured file's NAME
(distinct from its contents) carrying a person's name (see T10), and a
capture filename has no legitimate reason to appear in canonical,
shareable output at all. `run()` now computes its `sourceSha256` via this
module's OWN `identity()` (the companion-aware hash covering the schema,
unit-type, map, and validation-capture files this adapter actually reads)
instead of hashing only the manifest JSON's own bytes - before this
round, running this adapter directly (`run(path)`, never exercised by this
project's own test suite, which always goes through run_slice.py's
orchestration) silently produced an envelope whose `sourceSha256` did NOT
change when the externally-supplied schema or map_entries changed, while
running the SAME manifest through run_slice.py produced a DIFFERENT,
correctly companion-aware hash - the exact "direct vs. orchestrated
inconsistency" this finding names (see N16). Finally, `extract()` scans
every table's own `long_name`/`path` text (and the schema's own
`source_description`) for an email-address-shaped or VIN-shaped pattern
(the two identifier shapes this project already treats as sensitive
elsewhere) before using them to build any canonical value - this is a
pattern scan over externally-supplied, Haltech-factory-authored schema
text, not a guarantee that no other kind of private information could
ever appear there, and is disclosed as exactly that.

**E2 final closure, finding 3** ("remove potentially identifying
validation manifest filenames and prevent detected private information
from entering canonical output") widens both of these: `_run_validation`'s
own returned dict no longer carries `"validationManifest": vm_path.name` -
that on-disk FILENAME (the `*.nsp-axis-table-copies.json` manifest a
person may have named however they like) had no legitimate reason to
appear in canonical, shareable output either, the same reasoning already
applied to a capture's own filename above. And `_sanitize_pii` (renamed
from E2.6's `_scan_text_for_pii`) now REDACTS a detected match with a
fixed placeholder (`[REDACTED-EMAIL-LIKE]`/`[REDACTED-VIN-LIKE]`) before
the sanitized text is used anywhere downstream, rather than only warning
while still echoing the matched text unchanged into canonical output as
E2.6 did - a real gap in E2.6's own privacy fix this finding closes (N22).
"""
from __future__ import annotations

import json
import pathlib
import re

from adef.core.envelope import CanonicalItem, build_envelope, sha256_hex
from adef.core.registry import AdapterManifest, register

ADAPTER_ID = "haltech-nsp-definition-shim"
ADAPTER_VERSION = "0.4.0"

_DIMS_RE = re.compile(r"\{(\d+),\s*(\d+),\s*(\d+)\}")
_G_ENTRY_RE = re.compile(r'<G id="(\d+)" attrId="(\d+)">([0-9A-Fa-f]*)</G>')
_SIMPLE_COND_RE = re.compile(r"^\s*s(\d+)s\s*(==|!=|>=|<=|>|<)\s*(-?\d+)\s*$")
_SUPPORTED_SCHEMA_VERSIONS = (1, 2, 3)
_SUPPORTED_TYPES = (8, -8, 16, -16, 32, -32)
_EMAIL_LIKE_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_VIN_LIKE_RE = re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b")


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
    manifest's own bytes might not. E2.6 F07: run() below now calls this
    too, so a direct call and an orchestrated run of the SAME manifest
    produce the SAME sourceSha256 (see N16)."""
    p = pathlib.Path(path)
    m = _load_manifest(p)
    parts = [("manifest", sha256_hex(p.read_bytes()))]
    for label, cp in _companion_paths(p, m):
        if cp.exists():
            parts.append((label, sha256_hex(cp.read_bytes())))
    parts.sort()
    combined = "\n".join(f"{label}:{digest}" for label, digest in parts)
    return sha256_hex(combined.encode("utf-8"))


def _sanitize_pii(label: str, text: str | None, warnings: list[str]) -> str | None:
    """A narrow, disclosed pattern scan (email-shaped, VIN-shaped) over
    externally-supplied schema text before it is echoed into canonical
    output - not a general PII detector, and not a guarantee nothing else
    sensitive could appear in factory-authored schema text.

    E2.6 F07 introduced this scan but only WARNED - the matched text was
    still echoed into canonical output unchanged. E2 final closure finding
    3 ('prevent detected private information from entering canonical
    output') supersedes that: a detected match is now REPLACED with a
    fixed placeholder before the caller ever uses the returned value, not
    merely flagged after the fact. Still narrow and still disclosed (not
    silently dropped without a trace) - a coincidental false positive
    (e.g. a 17-character alphanumeric path segment that happens to look
    VIN-shaped) is redacted and warned about rather than risk the quieter
    failure mode of private data reaching output undetected."""
    if not text:
        return text
    redacted = text
    if _EMAIL_LIKE_RE.search(redacted):
        warnings.append(f"schema {label} text matched an email-address-shaped "
                         f"pattern - redacted before canonical emission")
        redacted = _EMAIL_LIKE_RE.sub("[REDACTED-EMAIL-LIKE]", redacted)
    if _VIN_LIKE_RE.search(redacted):
        warnings.append(f"schema {label} text matched a VIN-shaped pattern - "
                         f"redacted before canonical emission")
        redacted = _VIN_LIKE_RE.sub("[REDACTED-VIN-LIKE]", redacted)
    return redacted


def _load_schema(path: pathlib.Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    if d.get("format") != "adef_haltech_definition_schema":
        raise ValueError("not an adef_haltech_definition_schema file")
    if "tables" not in d or not isinstance(d["tables"], list):
        raise ValueError("schema missing 'tables' list")
    schema_version = d.get("schema_version")
    if schema_version not in _SUPPORTED_SCHEMA_VERSIONS:
        raise ValueError(
            f"unsupported adef_haltech_definition_schema schema_version "
            f"{schema_version!r} - this adapter supports "
            f"{_SUPPORTED_SCHEMA_VERSIONS!r} only (E2.6 F08)")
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


def _load_map_entries_json(path: pathlib.Path) -> tuple[dict[int, bytes], dict]:
    """Loads the "adef_haltech_map_entries" external-provider JSON (see
    module docstring, OPTIONAL EXTERNAL INPUT 5). Refuses unconditionally
    if `is_protected` is not an explicit JSON boolean, or is `true` -
    this adapter never attempts to read a tuner-locked calibration, nor a
    calibration whose protection status it cannot actually confirm, (E2.6
    F08: "missing protection evidence must not be represented as confirmed
    unprotected status"), independent of whatever the upstream tool that
    produced the file may already have done. Returns (entries, provenance)
    where `provenance` is a dict of every OPTIONAL provenance field this
    file carried (E2.6 F03): source_hdef_md5, source_calibration_sha256,
    provider_id, provider_version, extraction_method, verification_scope -
    each `None` if the supplying tool did not provide it."""
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    if d.get("format") != "adef_haltech_map_entries":
        raise ValueError("not an adef_haltech_map_entries file")
    is_protected = d.get("is_protected")
    if not isinstance(is_protected, bool):
        raise ValueError(
            "refusing to extract: supplied map_entries does not carry an "
            "explicit boolean 'is_protected' field - protection status is "
            "unknown, and missing protection evidence must not be treated "
            "as confirmed-unprotected (E2.6 F08)")
    if is_protected:
        raise ValueError(
            "refusing to extract: supplied map_entries is tuner password-"
            "protected (is_protected=true)")
    entries = {int(k): bytes.fromhex(v) for k, v in (d.get("entries") or {}).items()}
    provenance = {
        "sourceHdefMd5": d.get("source_hdef_md5"),
        "sourceCalibrationSha256": d.get("source_calibration_sha256"),
        "providerId": d.get("provider_id"),
        "providerVersion": d.get("provider_version"),
        "extractionMethod": d.get("extraction_method"),
        "verificationScope": d.get("verification_scope"),
    }
    return entries, provenance


def _build_provenance_block(schema: dict, map_provenance: dict | None,
                             have_map: bool, warnings: list[str]) -> dict:
    """E2.6 F03: always-present, honest summary of what the supplied
    schema/map_entries contract actually establishes about this run's
    source material - never represented as more than it is (see module
    docstring, PROVENANCE/SOURCE-INTEGRITY REVIEW)."""
    schema_md5 = schema.get("source_hdef_md5")
    map_md5 = (map_provenance or {}).get("sourceHdefMd5")
    if schema_md5 and map_md5:
        cross_check = "matched" if schema_md5 == map_md5 else "mismatched"
    else:
        cross_check = "not-possible (one or both files omit source_hdef_md5)"
    block = {
        "schemaProviderId": schema.get("provider_id"),
        "schemaProviderVersion": schema.get("provider_version"),
        "schemaExtractionMethod": schema.get("extraction_method"),
        "schemaSourceHdefMd5": schema_md5,
        "mapEntriesProvenance": map_provenance if have_map else None,
        "firmwareDefinitionCrossCheck": cross_check,
        "note": "a 'matched' firmwareDefinitionCrossCheck means only that "
                "the schema_metadata and map_entries files CLAIM the same "
                "source .hdef as each other - it is NOT independent proof "
                "that either file is the genuine original calibration for "
                "this car or session, and none of these fields is "
                "cryptographically verified by this adapter (E2.6 F03).",
    }
    new_fields_present = any([
        schema_md5, schema.get("provider_id"), schema.get("provider_version"),
        schema.get("extraction_method"),
        (map_provenance or {}).get("sourceHdefMd5"),
        (map_provenance or {}).get("sourceCalibrationSha256"),
        (map_provenance or {}).get("providerId"),
        (map_provenance or {}).get("providerVersion"),
        (map_provenance or {}).get("extractionMethod"),
        (map_provenance or {}).get("verificationScope"),
    ])
    block["legacyCompatible"] = not new_fields_present
    return block


def _read_scalar(entries: dict[int, bytes], data_id: int | None, type_str) -> int | None:
    """Strict (E2.6 F01/F04/F08): None whenever the DataId is absent, the
    type string is not one of the six documented Haltech widths, or the
    stored entry has fewer bytes than that width needs - never a crash on
    a malformed type_str, and never a value silently read from a too-short
    entry (see module docstring, STRICT SCALAR/ARRAY READS)."""
    if data_id is None or data_id not in entries or type_str is None:
        return None
    try:
        t = int(type_str)
    except (TypeError, ValueError):
        return None
    if t not in _SUPPORTED_TYPES:
        return None
    sz = abs(t) // 8
    b = entries[data_id]
    if len(b) < sz:
        return None
    return int.from_bytes(b[:sz], "big", signed=(t < 0))


def _read_int_array(entries: dict[int, bytes], data_id: int | None,
                     type_str, count: int | None) -> list[int] | None:
    """Strict (E2.6 F01/F04/F08): None whenever the DataId is absent, the
    type string is unrecognized, count is missing/negative, or the stored
    entry has fewer bytes than `count` values of that width need - never a
    SHORTER-than-requested list silently returned (the previous behavior,
    which let a too-short entry produce a truncated/misaligned grid or
    axis-values array with nothing marking it incomplete)."""
    if data_id is None or data_id not in entries or type_str is None or count is None or count < 0:
        return None
    try:
        t = int(type_str)
    except (TypeError, ValueError):
        return None
    if t not in _SUPPORTED_TYPES:
        return None
    sz = abs(t) // 8
    b = entries[data_id]
    if len(b) < count * sz:
        return None
    signed = t < 0
    return [int.from_bytes(b[i * sz:(i + 1) * sz], "big", signed=signed) for i in range(count)]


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
    map, or its `type` is missing (E2.6 F04 - see module docstring, this no
    longer guesses a width from the raw byte length), this propagates the
    declared `fixed` fallback when one exists and idx==0, else `None`."""
    if node is None:
        return None
    kind = node.get("kind")
    if kind == "lit":
        return node.get("val")
    if kind == "elem":
        data_id = node.get("id")
        idx = node.get("idx") or 0
        fixed = node.get("fixed")
        type_str = node.get("type")
        if data_id is None or data_id not in entries or not entries[data_id] or not type_str:
            return fixed if (fixed is not None and idx == 0) else None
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
        cond_node = node.get("cond")
        if cond_node is None:
            # E2.6 F04: a ternary missing its own 'cond' is malformed, not
            # "unconditionally true" - that convention belongs only to the
            # top-level enable_on dispatch (_eval_enable_on), never to a
            # nested ternary's own required condition.
            return None
        cond = _eval_enable_on_tree(cond_node, entries)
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
    unresolved child (an `equ_unsupported`/`unparseable` leaf, a scalar this
    manifest's map source does not have and has no known FixedValue
    fallback for, or a `group` whose own `op` is not exactly `"and"`/`"or"`
    - E2.6 F04) propagates `None` upward unless an `and` already saw a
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
        op = node.get("op")
        if op not in ("and", "or"):
            # E2.6 F04: an unrecognized or missing group operator must not
            # silently fall through to either branch's logic.
            res = None
        elif not children:
            res = True
        else:
            vals = [_eval_enable_on_tree(c, entries) for c in children]
            if op == "or":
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


def _axis_summary(ax: dict | None, max_dim: int | None, entries: dict[int, bytes],
                   have_map: bool) -> dict | None:
    """E2.6 F02: tri-state enablement (True/False/None - see module
    docstring, UNKNOWN AXIS SEMANTICS) and an out-of-range-count guard.
    `ax is None` (no separate axis object in the schema at all) still
    returns None here - the caller's own `_active_count` handles that case
    as "no separate concept", never as "undetermined"."""
    if not ax:
        return None
    if not have_map:
        return {"enabled": None, "activeCount": None, "channel": None,
                "values": None, "note": "no map supplied"}
    enabled_raw = _read_scalar(entries, ax.get("enabled_id"), "8")
    enabled_fixed = ax.get("enabled_fixed")
    if enabled_raw is not None:
        enabled, enabled_determined = bool(enabled_raw), True
    elif enabled_fixed is not None:
        enabled, enabled_determined = bool(enabled_fixed), True
    else:
        enabled, enabled_determined = None, False

    if not enabled_determined:
        return {"enabled": None, "activeCount": None, "channel": None, "values": None,
                "note": "axis enablement undetermined: no stored Enabled scalar "
                        "and no known FixedValue fallback - not assumed disabled "
                        "(E2.6 F02)"}
    if not enabled:
        return {"enabled": False, "activeCount": 1, "channel": None, "values": None}

    count_raw = _read_scalar(entries, ax.get("count_id"), "8")
    count_fixed = ax.get("count_fixed")
    if count_raw is not None:
        count, count_determined = count_raw, True
    elif count_fixed is not None:
        count, count_determined = count_fixed, True
    else:
        count, count_determined = None, False

    out_of_range_value = None
    if count_determined and max_dim is not None and (count < 1 or count > max_dim):
        out_of_range_value = count
        count, count_determined = None, False

    channel_raw = _read_scalar(entries, ax.get("channel_id"), "16")
    channel_fixed = ax.get("channel_fixed")
    channel = channel_raw if channel_raw is not None else channel_fixed

    values = (_read_int_array(entries, ax.get("data_id"), ax.get("data_type") or "-32", count)
              if count_determined else None)
    result = {"enabled": True, "activeCount": count if count_determined else None,
              "channel": channel, "values": values}
    if not count_determined:
        note = ("axis is enabled but its active count could not be determined: "
                "no stored Count scalar and no known FixedValue fallback")
        if out_of_range_value is not None:
            note = (f"axis Count scalar read {out_of_range_value}, outside the "
                    f"declared maximum of {max_dim} - rejected as out-of-range, "
                    f"not used (E2.6 F02)")
        result["note"] = note
    return result


def _active_count(ax: dict | None, ax_summary: dict | None, max_dim: int) -> tuple[int, bool]:
    """Returns (count, substituted). `substituted` is True only when
    max_dim stands in for a genuinely UNDETERMINED active count (E2.6 F02)
    - never True for the pre-existing, unproblematic "no separate axis
    object at all" case (ax is None), nor for a CONFIRMED-disabled axis
    (collapses to 1, a real, known value, not a substitution)."""
    if ax is None:
        return max_dim, False
    if ax_summary is None:
        return max_dim, True
    enabled = ax_summary.get("enabled")
    if enabled is False:
        return 1, False
    if enabled is True:
        count = ax_summary.get("activeCount")
        if count is not None:
            return count, False
        return max_dim, True
    return max_dim, True


def _build_table_record(t: dict, entries: dict[int, bytes], have_map: bool,
                         units_by_code: dict) -> dict:
    """Builds the full canonical record for one schema table - used BOTH
    for extract()'s own CanonicalItem.value AND, unchanged, for
    _run_validation's cross-check (E2.6 F05: "ensure the validation path
    operates on the actual canonical values emitted by the adapter rather
    than a separate extraction implementation with different fallback
    behavior") - there is now exactly one place this logic lives."""
    data_id = t.get("data_id")
    dm = _DIMS_RE.match(t.get("dimensions") or "")
    max_slices, max_rows, max_cols = (int(x) for x in dm.groups()) if dm else (None, None, None)
    unit_info = _unit_info(t.get("unit_type"), units_by_code)
    active_determination = _eval_enable_on(t.get("enable_on"), entries)

    col_ax = (t.get("axes") or {}).get("ColumnAxis")
    row_ax = (t.get("axes") or {}).get("RowAxis")
    col_summary = _axis_summary(col_ax, max_cols, entries, have_map)
    row_summary = _axis_summary(row_ax, max_rows, entries, have_map)

    stored = (data_id in entries) if have_map else None
    data_type = t.get("data_type")
    grid = None
    padding_nonzero = None
    n_rows = n_cols = None
    rows_substituted = cols_substituted = False
    value_complete = None
    incomplete_reason = None

    if have_map:
        if not stored:
            value_complete = False
            incomplete_reason = "dataId not present in the supplied map"
        elif max_rows is None or max_cols is None:
            value_complete = False
            incomplete_reason = "table dimensions not parsed from schema"
        else:
            n_rows, rows_substituted = _active_count(row_ax, row_summary, max_rows)
            n_cols, cols_substituted = _active_count(col_ax, col_summary, max_cols)
            flat = _read_int_array(entries, data_id, data_type, max_rows * max_cols)
            if flat is None:
                value_complete = False
                incomplete_reason = ("unsupported/unrecognized data_type or "
                                      "insufficient bytes for the declared "
                                      "maximum dimensions")
            else:
                grid = [flat[r * max_cols:r * max_cols + n_cols] for r in range(n_rows)]
                active_idx = {r * max_cols + c for r in range(n_rows) for c in range(n_cols)}
                padding_nonzero = sum(
                    1 for i, v in enumerate(flat) if i not in active_idx and v != 0)
                if rows_substituted or cols_substituted:
                    # E2 final closure finding 1: a SUBSTITUTED active
                    # dimension (genuinely unknown, not a confirmed
                    # maximum - see UNKNOWN AXIS SEMANTICS above) must not
                    # be represented as a complete table extraction, even
                    # though the full byte read at the table's maximum
                    # declared size succeeded. The raw values read at that
                    # maximum size are still preserved in `grid` below
                    # (never dropped or nulled out) - only the completeness
                    # claim is downgraded.
                    value_complete = False
                    incomplete_reason = (
                        "active row/column count could not be determined for "
                        "one or more axes (see activeDimensionsSubstituted); "
                        "raw values read at the table's maximum declared "
                        "dimensions are preserved in this record but not "
                        "confirmed to be the table's true active grid")
                else:
                    value_complete = True

    record = {
        "dataId": data_id, "longName": t.get("long_name"), "path": t.get("path"),
        "maxDimensions": {"slices": max_slices, "rows": max_rows, "cols": max_cols},
        "unitType": t.get("unit_type"), **unit_info,
        "stored": stored, "activeOnThisCar": active_determination,
        "enableOn": t.get("enable_on"),
        "columnAxis": col_summary, "rowAxis": row_summary,
        "grid": grid, "paddingNonZeroCells": padding_nonzero,
        "valueComplete": value_complete, "incompleteReason": incomplete_reason,
        "nRows": n_rows, "nCols": n_cols,
        "rowChannel": (row_summary or {}).get("channel"),
        "colChannel": (col_summary or {}).get("channel"),
        "rowValues": (row_summary or {}).get("values"),
        "colValues": (col_summary or {}).get("values"),
    }
    if rows_substituted or cols_substituted:
        record["activeDimensionsSubstituted"] = True
    if max_slices and max_slices > 1:
        record["multiSliceUntested"] = True
    return record


def extract(path: str):
    path = pathlib.Path(path)
    m = _load_manifest(path)
    base = path.parent

    warnings: list[str] = []
    schema = _load_schema(_resolve(base, m["schema_metadata"]))
    units_by_code = _load_unit_types(_resolve(base, m["unit_types"]))
    # E2 final closure finding 3: redact (not merely warn about) detected
    # PII-shaped text BEFORE it is used to build any canonical value below
    # - mutates `schema` in place so _build_table_record (used both here
    # and in _run_validation) only ever sees the sanitized text.
    if "source_description" in schema:
        schema["source_description"] = _sanitize_pii(
            "source_description", schema.get("source_description"), warnings)
    for t in schema.get("tables", []):
        if isinstance(t, dict):
            if "long_name" in t:
                t["long_name"] = _sanitize_pii(
                    f"table {t.get('data_id')} long_name", t.get("long_name"), warnings)
            if "path" in t:
                t["path"] = _sanitize_pii(
                    f"table {t.get('data_id')} path", t.get("path"), warnings)

    entries: dict[int, bytes] = {}
    have_map = False
    map_provenance: dict | None = None
    if m.get("map_entries"):
        me_path = _resolve(base, m["map_entries"])
        if me_path.exists():
            entries, map_provenance = _load_map_entries_json(me_path)
            have_map = True
            # R002-C priorities 7+8, widened by E2.6 F03 (see module
            # docstring, PROVENANCE/SOURCE-INTEGRITY REVIEW): when BOTH
            # schema and map_entries carry source_hdef_md5 and DISAGREE,
            # extraction is refused outright - the same unconditional-
            # refusal discipline already used for a tuner-protected map.
            # When one or both are absent, extraction proceeds, with a
            # disclosed warning that this particular cross-check could not
            # be made - never silently assumed to match. A full provenance
            # block (both this and the new E2.6 F03 fields) is always
            # attached to this run's verification, below.
            schema_hdef_md5 = schema.get("source_hdef_md5")
            map_hdef_md5 = map_provenance.get("sourceHdefMd5")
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
        if not isinstance(t, dict) or not isinstance(t.get("data_id"), int):
            # E2.6 F01/F08: a malformed table entry (no valid data_id) must
            # not crash extraction of every OTHER table in the schema, but
            # it still counts toward the declared denominator as unknown -
            # silently excluding it from both counts would let a schema
            # with malformed entries report a falsely "complete" coverage.
            warnings.append(f"skipping malformed table entry (no valid data_id): "
                             f"{t!r}"[:200])
            level_counts["tables"]["unknown"] += 1
            continue
        record = _build_table_record(t, entries, have_map, units_by_code)
        data_id = record["dataId"]
        value = {k: v for k, v in record.items()
                 if k not in ("nRows", "nCols", "rowChannel", "colChannel",
                              "rowValues", "colValues")}
        provenance = "named" if record["valueComplete"] else "typed-unknown"
        items.append(CanonicalItem(
            id=f"definition/table/{data_id}", level="tables", kind="table",
            provenance=provenance, value=value,
        ))
        if record["valueComplete"] is True:
            level_counts["tables"]["extracted"] += 1
        else:
            level_counts["tables"]["unknown"] += 1

    for fn in schema.get("function_enablers", []):
        data_id = fn.get("data_id")
        data_type = fn.get("data_type", "8")
        raw = _read_scalar(entries, data_id, data_type) if have_map else None
        value_complete = None
        incomplete_reason = None
        if have_map:
            if data_id not in entries:
                value_complete, incomplete_reason = False, "dataId not present in the supplied map"
            elif raw is None:
                value_complete = False
                incomplete_reason = ("unsupported/unrecognized data_type or "
                                      "insufficient bytes for this scalar's width")
            else:
                value_complete = True
        value = {"name": fn.get("name"), "dataId": data_id,
                 "rawValue": raw, "enabled": (bool(raw) if raw is not None else None),
                 "valueComplete": value_complete, "incompleteReason": incomplete_reason}
        provenance = "named" if value_complete else "typed-unknown"
        items.append(CanonicalItem(
            id=f"definition/function/{data_id}", level="functions", kind="toggle",
            provenance=provenance, value=value,
        ))
        if value_complete:
            level_counts["functions"]["extracted"] += 1
        else:
            level_counts["functions"]["unknown"] += 1

    provenance_block = _build_provenance_block(schema, map_provenance, have_map, warnings)
    verification = None
    if m.get("validation_manifest") and have_map:
        verification = _run_validation(base, m, schema, entries, units_by_code, warnings)
    if verification is None:
        verification = {"scope": "provenance-only (no validation_manifest cross-"
                                  "check supplied for this run)"}
    verification["provenance"] = provenance_block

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
    units = get_val("TableUnits:")
    return {
        "a1Chan": int(a1) if a1 is not None else None,
        "a1Vals": get_tabs("AxisValues1:"),
        "a2Chan": int(a2) if a2 is not None else None,
        "a2Vals": get_tabs("AxisValues2:"),
        "tableUnits": int(units) if units is not None else None,
        "cells": cells,
    }


def _run_validation(base, m, schema, entries, units_by_code, warnings) -> dict:
    """Cross-checks this adapter's own definition-driven extraction against
    every capture in an existing *.nsp-axis-table-copies.json manifest -
    shape, axis VALUES, axis CHANNEL IDs, and raw cells all compared (E2.6
    F05 widened this from shape/axis-values/cells alone to also compare
    axis channel IDs; a capture's own TableUnits was investigated too and
    deliberately NOT used as a filter - see module docstring, OPTIONAL
    EXTERNAL INPUT 4, for why). Built from the SAME per-table records
    `extract()` itself produces (_build_table_record), not a separately
    maintained second extraction pass (E2.6 F05's other half). Returns the
    same unique-vs-ambiguous breakdown independently found in REPORT.md
    S27.1, but computed here, by this adapter's own code, against ADEF's
    own captures - not a restatement of Antigravity's prototype's console
    output (2026-12-08 instruction priority 6)."""
    vm_path = _resolve(base, m["validation_manifest"])
    vm = json.loads(vm_path.read_text(encoding="utf-8-sig"))

    extracted = []
    for t in schema["tables"]:
        if not isinstance(t, dict) or not isinstance(t.get("data_id"), int):
            continue
        record = _build_table_record(t, entries, True, units_by_code)
        if record["grid"] is None:
            continue
        extracted.append(record)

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
                 and (not cp["a1Vals"] or et["rowValues"] == cp["a1Vals"])
                 and (not cp["a2Vals"] or et["colValues"] == cp["a2Vals"])
                 and (cp["a1Chan"] is None or et["rowChannel"] is None or et["rowChannel"] == cp["a1Chan"])
                 and (cp["a2Chan"] is None or et["colChannel"] is None or et["colChannel"] == cp["a2Chan"])
                 and et["grid"] == cp["cells"]]
        if len(cands) == 1:
            unique_matches += 1
        elif len(cands) > 1:
            ambiguous_matches += 1
            # R002-C priority 5 ("distinguish definition-based parameter
            # identity from ambiguous value-only clipboard matches"): a
            # clipboard capture carries no DataId at all, only the NSP UI
            # name the person captured it under (`entry["name"]`) plus a
            # shape+axis+units+cell VALUE match against the schema -
            # record exactly WHICH candidate DataIds tie for this capture,
            # not merely that more than one did. E2.6 F07: the capture's
            # own on-disk FILE NAME is deliberately NOT included here (see
            # module docstring, PRIVACY) - only its project-internal name.
            ambiguous_details.append({
                "capturedAs": entry.get("name"),
                "candidateDataIds": [et["dataId"] for et in cands],
                "candidateLongNames": [et["longName"] for et in cands],
            })
        else:
            no_matches += 1

    total = len(vm.get("tables", []))
    return {
        "scope": "cross-check against this project's own prior independent "
                 "clipboard captures (definition-driven extraction vs. "
                 "live UI Automation capture)",
        "totalCaptures": total,
        "exactMatches": unique_matches + ambiguous_matches,
        "uniquelyIdentified": unique_matches,
        "ambiguousSiblingMatches": ambiguous_matches,
        "ambiguousDetails": ambiguous_details,
        "noMatch": no_matches,
        "note": "'uniquelyIdentified' means exactly one schema table shares "
                "this capture's exact shape/axis-values/axis-channels/cells "
                "- a VALUE match, still distinct from a true DEFINITION "
                "identity (the schema's own DataId, which every extract() "
                "item already carries unconditionally via its 'dataId' "
                "field and 'definition/table/<id>' item id, independent of "
                "this cross-check entirely). 'ambiguousSiblingMatches' means "
                "more than one schema table shares a capture's exact values/"
                "axes (e.g. identical factory-default sibling tables on this "
                "specific car) - none of this evidence alone can tell them "
                "apart, and 'ambiguousDetails' names exactly which candidate "
                "DataIds tie for each such capture, rather than only "
                "counting them. A capture's own TableUnits code is parsed "
                "but deliberately not compared here: checked against real "
                "data, it does not equal the schema's own unit_type code "
                "for the same table, but whether that reflects a different "
                "numbering scheme or a dynamically-selected unit variant of "
                "the SAME unit_type family (this schema format's own "
                "unit_type codes map to multiple variants, of which only "
                "the first is reported - see module docstring) is an "
                "unresolved conditional-unit interpretation question, not "
                "conclusively established either way.",
    }


def run(path: str) -> dict:
    items, level_counts, warnings, verification = extract(path)
    # E2.6 F07: use this adapter's own companion-aware identity(), not a
    # plain hash of the manifest file's bytes alone, so a direct call here
    # and an orchestrated run through run_slice.py (which always calls
    # identity() when an adapter supplies one) agree on sourceSha256 for
    # the same input - see module docstring, PRIVACY, and N16.
    source_sha256 = identity(path)
    return build_envelope(ADAPTER_ID, ADAPTER_VERSION,
                           source_sha256, items, level_counts, warnings,
                           verification=verification)


register(AdapterManifest(
    adapter_id=ADAPTER_ID, adapter_version=ADAPTER_VERSION,
    formats=(".json",),
    method="definition-driven (externally-supplied schema + unlocked map XML "
           "or externally-decoded map entries, no NSP UI interaction)",
    read_only=True, detect=detect, extract=extract, identity=identity))
