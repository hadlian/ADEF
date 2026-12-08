"""Haltech NSP, application-driven: tables read out of NSP's own UI via its
right-click "Copy Entire Table (Including Axis Setup)" command, not via any
Garage parser (Garage's parsers/haltech_nsp.py only reads the older,
axis-less Ctrl+A/Ctrl+C grid copy - see that module's own docstring and
formats/haltech_nsp_map.json's "table_copy" section, which explicitly notes
"copying the axis headers was not tried"). This adapter is new parsing code
for a clipboard format Garage does not parse; Garage itself is not modified.

THE NEW COPY FORMAT, confirmed empirically this pass (ADEF E2):

    AxisChannel1: 384
    AxisBehaviour1: 1
    AxisValues1:    0    500    1000   ...  10000
    (blank line)
    AxisChannel2: 224
    AxisBehaviour2: 1
    AxisValues2:    13   213    413    ...  3013
    (blank line)
    TableUnits: 6
    (blank line)
    CellValues:
    (blank line)
    <rows of tab-separated integers>

Findings that shape this adapter, each independently verified against
Garage's OWN existing, already-vendored evidence for this car (the unlocked
`dyno run.e750-3-07-1.map.xml` plus its id list,
`haltech-elite750-3.07.1-map-ids.json`) via parsers/haltech_map_xml.py's
own table()/compare() - not reimplemented here:

1. ROW ORDER. CellValues row 0 is the LOWEST AxisValues1 breakpoint (RPM 0
   here), the opposite of the OLD Ctrl+A/Ctrl+C copy's documented screen
   order (top row, i.e. the HIGHEST breakpoint, first). Confirmed by
   reversing this adapter's rows and finding an EXACT, cell-for-cell match
   against haltech_map_xml.table()'s decode for all three tables captured.
2. PRECISION. The raw integers in CellValues are the ECU's literal stored
   value (before the /divide_by in the car's map-ids.json), which is MORE
   precise than either NSP's on-screen display or the OLD copy method's
   value (both rounded to the table's displayed decimal count - 2dp for
   Target Lambda). Example, Target Lambda row 0 col 0: OLD copy shows
   "0.86"; this copy's raw 857 / divide_by 1000 = 0.857, which is also the
   exact value haltech_map_xml.table() decodes from the unlocked map.
3. CHANNEL IDS ARE GLOBAL, NOT PER-TABLE - CORRECTED (R002-C, 2026-12-08
   instruction priority 4: "complete independently supported engineering
   unit-conversion corrections"; the claim below was wrong in an earlier
   round and is corrected here, not merely disclosed as deferred).
   AxisChannel2 read 224 for Target Lambda, 385 for Base Fuel, and 407 for
   Base Ignition Angle; this was originally read as three different
   PER-TABLE channel ids for the same physical axis. Independent
   re-validation (REPORT.md S28.5, using haltech_definition_adapter.py's
   own freshly-computed extraction of all 258 Maserati tables' RESOLVED
   axis channels - not the schema's raw channel_id setting, a different
   number) shows these are in fact GLOBAL DataIds, each one reused as the
   axis channel of many different tables (384/RPM by 96 tables, 224/
   Manifold Pressure by 48, 385/Fuel-Load by 8, 407/Ignition-Load by 3) -
   what varies per table is only which global channel its axis is
   currently configured to use, not the channel id's own identity. A
   consumer must still resolve a table's OWN unit from its entry in
   map-ids.json by name (never by assuming one AxisChannel number implies
   one fixed unit in every context), but the prior "per-table" wording was
   incorrect.
4. TableUnits IS NOT A FIXED PER-TABLE UNIT. Target Lambda's TableUnits was
   6 while NSP's on-screen display happened to be in AFR (NSP's own
   per-session display-unit choice, "Target Lambda"'s true schema'd unit
   per map-ids.json is dimensionless lambda, divide_by 1000, no `convert`),
   not AFR - this adapter therefore NEVER tries to interpret TableUnits
   itself; it only trusts map-ids.json's divide_by/convert for the table by
   NAME. TableUnits is kept on the item as a raw, unexplained field.
5a. SINGLE-ROW TABLES OMIT THE AXIS1 SECTION ENTIRELY (found live against the
   Maserati's "Fuel Prime Pulse" and "Cranking" tables, both 1x14): the
   AxisChannel1:/AxisBehaviour1:/AxisValues1: lines are not merely empty,
   they are ABSENT from the clipboard text altogether when a table has only
   one row. This matches map-ids.json's own convention for the same two
   tables: their axis_check objects have a "cols" key but no "rows" key at
   all - the schema and the clipboard format agree that a one-row table has
   no row axis, not a degenerate one-value axis. parse_copy_entire_table()
   treats the whole AxisChannel1/AxisBehaviour1/AxisValues1 section as
   optional for this reason, requiring the grid to have exactly one row
   when the section is absent; no axis1 CanonicalItem is emitted for such a
   table (there is nothing to report).
5b. SOME PAGES HAVE NEITHER AXIS - A TRUE SINGLE-VALUE "TABLE" (found live
   against the Maserati's "Fuel Tuning - Stage 1 - Flow Rate" page, a plain
   scalar NSP nonetheless renders in the same custom grid control as a real
   table, and copies via the identical "Copy Entire Table" command): the
   clipboard text has no AxisChannel1/2 section at all, just TableUnits and
   a CellValues section with exactly one row of one value. Mirrors 5a but
   for the column axis - parse_copy_entire_table() treats AxisChannel2/
   AxisBehaviour2/AxisValues2 as optional the same way, requiring exactly
   one column when absent; no axis2 CanonicalItem is emitted either. This
   is a different capability from haltech_nsp_scalar_adapter.py's UI-
   Automation scalar reads (that adapter failed on this exact page - no
   labelled Edit/ComboBox/CheckBox control exists for it, only this custom
   grid), not a redundant one: which mechanism applies depends on how NSP
   happens to have drawn a given page, discovered empirically per page, not
   assumed from its apparent field count.
5. CLIPBOARD FORMATS. Windows carries this copy as four equivalent textual
   encodings at once (CF_UNICODETEXT, CF_TEXT, CF_OEMTEXT, and a .NET
   "System.String"-typed duplicate for apps written in WPF/.NET, which NSP
   evidently is) plus boilerplate OLE/DataObject clipboard metadata - no
   richer or more precise manufacturer-specific format was found; all four
   text encodings carry byte-identical decimal text. See REPORT.md.

AXIS UNITS ARE RESOLVED GENERICALLY (E2.3 review, finding 4), never assumed:
each axis's unit LABEL comes from map-ids.json's own axis_check.rows/cols
.units for the table by name; this adapter does not hardcode "RPM" or any
other physical quantity for axis 1. A label this adapter knows how to turn
into an engineering value (_AXIS_CONVERT, below) gets a converted value
alongside the untouched raw one; an unrecognised or absent label is kept as
"unknown" and left unconverted - the raw value is always preserved either
way. AxisBehaviour1/2 (parsed from the copy, meaning not established by any
evidence seen so far) are preserved on each axis item, unexamined.

CELL CONVERSION (E2.3 review, finding 5) reuses Garage's own
haltech_map_xml.CONVERT dict directly, by the `convert` name map-ids.json
gives for the table - not a private reimplementation, and not limited to
the one "kPa absolute (101.3) to psi gauge" case this adapter happened to
need first. A `convert` name not present in CONVERT is reported as a
warning and left unconverted beyond divide_by, rather than guessed at.
Raw cell integers (`cellsRaw`) are always preserved independently of
`cellsConverted`.

EXACT VERIFICATION (E2.3 review, finding 1): Garage's own compare() rounds
the unlocked map's decoded value HALF-UP to the NSP copy's own decimal
count before comparing - adequate for confirming engineering-unit agreement,
but not as strong as it could be. This adapter also runs its own, stricter
check: the RAW STORED INTEGER this copy reports (before any divide_by) is
compared directly against the raw big-endian int16/int32 Garage's own
unlocked map stores for that cell/axis entry - zero rounding anywhere in
that comparison, because both sides are the same ECU-native integer. Axis
breakpoints are checked the same way (compare() never checks axes at all -
only cells). See `_raw_stored_cells`/`_raw_stored_axis`/`_match_orientation`
and the "exactIntegerCompare" section of this adapter's verification output.

CAPTURE-SET VS. CALIBRATION COMPLETENESS (E2.3 review, finding 3): the
"tables"/"axes" coverage levels below measure this adapter's OWN manifest
(did it parse every file it was told to) - a capture-set completeness, not
a calibration completeness. A separate "calibration" level compares the
captured table names against map-ids.json's full list of LOCATED tables (a
genuinely independent, larger denominator) so an overall COMPLETE status
cannot be produced while only a handful of the actual calibration's tables
have been captured. map-ids.json's own `not_located` list (named tables
whose storage was not found at all) is reported as an informational count,
not folded into that denominator - the true number of tables the firmware
defines is still unknown (the .hdef is encrypted and not opened), so even
`not_located` is itself a lower bound, not a total.

EXTRACTION IDENTITY (E2.3 review, finding 2): see `identity()`, registered
as this adapter's AdapterManifest.identity hook. Companion files actually
read (the per-table clipboard-copy files, map_ids, map_xml, and the legacy
units file if present) are hashed and folded into the identity run_slice.py
uses for dedup and the output path - changing any of them changes the
identity, so two different inputs can never silently share one output file.

The psi conversion for a "kPa absolute x10, shown in psi gauge" axis uses
Haltech's own EXACT piecewise UnitType points (R002-C, 2026-12-08
instruction priority 4: "complete independently supported ... corrections,
including the legacy clipboard adapter's demonstrated inaccuracies" -
REPORT.md S28.4's "justified change, not yet applied" note from the prior
round, now applied). The constant this adapter used before this round -
101.3 kPa / 6.89476 kPa-per-psi, the same pair Garage's own
haltech_map_xml.CONVERT table uses for CELL values under this name - was
independently confirmed measurably (if slightly) off FOR AN AXIS value by
the externally-supplied `adef_haltech_unit_types` schema's own documented
piecewise points (1013 raw -> 0 psi, 2013 raw -> 14.5 psi exactly;
REPORT.md S28.4 table: raw=2013 gave 14.50377 psi under the old formula
vs. the exact 14.50000 psi, a 0.026% error). This adapter still marks
every axis conversion "provisional" (except the trivial "as stored"
identity case): map-ids.json's own `convert` field only documents
conversions for CELL values, never axis ones, so even this corrected
constant is this adapter's own hardcoded axis-only addition, not read live
from any schema file. The temperature-zero-point correction also
confirmed during that same evaluation (273.1 K, not 273.15 K) remains
disclosed but dormant rather than applied: no committed fixture or real
capture to date exercises a temperature-labeled axis, so _AXIS_CONVERT has
no such entry to correct - recorded in ENGINEERING_BACKLOG.md for if/when
one is captured, not invented speculatively here.

The one car that matters for privacy: the car's name, serial, and any
owner-identifying string are NEVER read by this module - everything it
touches is the raw clipboard-copy text, the table NAME (Haltech's, generic
across every Elite 750), and the shared map-ids.json schema. No per-car
identity leaves the manifest's own path, and the manifest itself lives in
`local/` (git-ignored, outside the Garage snapshot), not in a canonical item.
Failure paths (finding 8) are privacy-safe end to end: identity()/extract()
exceptions are allowed to propagate to run_slice.py, which (per its own
docstring) reports only the exception TYPE, never its message - a message
built from `{path}: ...` would otherwise carry a real local file path.
"""
from __future__ import annotations

import json
import pathlib
import struct
import sys

_GARAGE = pathlib.Path(__file__).parents[2] / "vendor" / "garage-snapshot"
if str(_GARAGE) not in sys.path:
    sys.path.insert(0, str(_GARAGE))

from parsers import haltech_map_xml as _hmx  # noqa: E402

from adef.core.envelope import CanonicalItem, build_envelope, sha256_hex
from adef.core.registry import AdapterManifest, register

ADAPTER_ID = "haltech-nsp-axis-copy-shim"
ADAPTER_VERSION = "0.2.2"

#: axis unit labels (map-ids.json's axis_check.<side>.units) this adapter
#: knows how to convert to an engineering value, and how. "as stored" is the
#: trivial, non-provisional identity case (the raw value already IS the
#: engineering value, per map-ids.json's own documented convention); every
#: other entry here is marked provisional on the item (see module docstring).
#: An axis whose label is not a key here is left unconverted - raw only,
#: never guessed at.
_AXIS_CONVERT = {
    "as stored": lambda raw: raw,
    # R002-C (2026-12-08 instruction priority 4): corrected to Haltech's own
    # exact piecewise UnitType points (1013 raw -> 0 psi, 2013 raw -> 14.5
    # psi), independently confirmed via the externally-supplied
    # adef_haltech_unit_types schema - see module docstring and
    # REPORT.md S28.4. The prior formula, (raw/10 - 101.3) / 6.89476 (the
    # same 101.3/6.89476 pair Garage's own CONVERT table uses for CELL
    # values under this name), was off by ~0.026% for an axis value.
    "kPa absolute x10, shown in psi gauge":
        lambda raw: (raw - 1013) * 0.0145,
    # FP Miata's Base Fuel/Base Ignition Angle column axes (E2.5): a plain
    # raw/10, independently verified against fp-miata.nsptables' own
    # hand-transcribed axis values (not fitted to the same breakpoints -
    # that file was transcribed from NSP's screen directly, separately
    # from this project's clipboard capture) - exact match, 0 abs error,
    # across both tables' full column axes (REPORT.md §25.10).
    "stored x10": lambda raw: raw / 10,
}


def detect(path: str) -> bool:
    p = pathlib.Path(path)
    if p.suffix.lower() != ".json":
        return False
    try:
        return json.loads(p.read_text(encoding="utf-8-sig")).get("format") \
            == "haltech_nsp_axis_table_copies"
    except (OSError, ValueError):
        return False


def parse_copy_entire_table(text: str) -> dict:
    """NSP's 'Copy Entire Table (Including Axis Setup)' clipboard text.
    Refuses a grid that does not match its own declared axis lengths, a
    ragged row, or a non-numeric cell, rather than guessing at it."""
    lines = [l for l in text.replace("\r\n", "\n").split("\n")]

    def _value_line(prefix):
        for l in lines:
            if l.startswith(prefix):
                return l[len(prefix):].strip()
        raise ValueError(f"missing {prefix!r} line")

    def _tab_values(prefix):
        for l in lines:
            if l.startswith(prefix):
                return [float(t) for t in l[len(prefix):].split("\t") if t.strip()]
        raise ValueError(f"missing {prefix!r} line")

    has_axis1 = any(l.startswith("AxisChannel1:") for l in lines)
    if has_axis1:
        axis1_channel = int(_value_line("AxisChannel1:"))
        axis1_behaviour = int(_value_line("AxisBehaviour1:"))
        axis1_values = _tab_values("AxisValues1:")
    else:
        axis1_channel = None
        axis1_behaviour = None
        axis1_values = []
    has_axis2 = any(l.startswith("AxisChannel2:") for l in lines)
    if has_axis2:
        axis2_channel = int(_value_line("AxisChannel2:"))
        axis2_behaviour = int(_value_line("AxisBehaviour2:"))
        axis2_values = _tab_values("AxisValues2:")
    else:
        axis2_channel = None
        axis2_behaviour = None
        axis2_values = []
    table_units = int(_value_line("TableUnits:"))

    try:
        start = next(i for i, l in enumerate(lines) if l.strip() == "CellValues:")
    except StopIteration:
        raise ValueError("missing 'CellValues:' section") from None
    grid_lines = [l for l in lines[start + 1:] if l.strip()]
    if not grid_lines:
        raise ValueError("CellValues section is empty")
    cells = []
    for r, line in enumerate(grid_lines):
        row = []
        for c, tok in enumerate(line.split("\t")):
            tok = tok.strip()
            try:
                row.append(float(tok))
            except ValueError:
                raise ValueError(f"CellValues row {r + 1}, column {c + 1}: "
                                  f"{tok!r} is not a number") from None
        cells.append(row)
    widths = {len(r) for r in cells}
    if len(widths) != 1:
        raise ValueError(f"ragged CellValues grid: row widths {sorted(widths)}")
    if has_axis1:
        if len(cells) != len(axis1_values):
            raise ValueError(f"CellValues has {len(cells)} rows but AxisValues1 "
                              f"has {len(axis1_values)} breakpoints")
    elif len(cells) != 1:
        raise ValueError(f"CellValues has {len(cells)} rows but no AxisValues1 "
                          f"section was present (a table with no row axis "
                          f"must have exactly 1 row)")
    if has_axis2:
        if next(iter(widths)) != len(axis2_values):
            raise ValueError(f"CellValues has {next(iter(widths))} columns but "
                              f"AxisValues2 has {len(axis2_values)} breakpoints")
    elif next(iter(widths)) != 1:
        raise ValueError(f"CellValues has {next(iter(widths))} columns but no "
                          f"AxisValues2 section was present (a table with no "
                          f"column axis must have exactly 1 column)")
    return {
        "has_axis1": has_axis1,
        "axis1_channel": axis1_channel, "axis1_behaviour": axis1_behaviour,
        "axis1_values": axis1_values,
        "has_axis2": has_axis2,
        "axis2_channel": axis2_channel, "axis2_behaviour": axis2_behaviour,
        "axis2_values": axis2_values,
        "table_units": table_units,
        "cells": cells,  # row 0 = axis1_values[0] (ascending; see module docstring point 1)
    }


def _resolve(base: pathlib.Path, rel: str) -> pathlib.Path:
    return (base / rel).resolve()


def _load_manifest(path: pathlib.Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    if d.get("format") != "haltech_nsp_axis_table_copies":
        raise ValueError("not a haltech_nsp_axis_table_copies manifest")
    return d


def _companion_paths(path: pathlib.Path, m: dict) -> list[tuple[str, pathlib.Path]]:
    """Every file this adapter actually reads for this manifest, besides the
    manifest itself, each with a label that comes from the MANIFEST's own
    text (a table's declared "file" name, or the fixed key it was named
    under) rather than from path arithmetic - the real local/ evidence
    points at companion files OUTSIDE its own directory (Garage's vendored
    map_ids/map_xml, three "../" up), so a relative-to-the-manifest label
    would fail there; labelling by manifest text instead sidesteps that
    entirely and needs no assumption about where a companion file lives.
    Used by both extract() and identity() so the two never drift apart
    about what counts as "this run's input"."""
    base = path.parent
    paths = [(t["file"], base / t["file"]) for t in m["tables"]]
    for key in ("map_ids", "map_xml", "legacy_nsptables_for_units"):
        rel = m.get(key)
        if rel:
            paths.append((key, _resolve(base, rel)))
    return paths


def identity(path: str) -> str:
    """This run's extraction identity (E2.3 review, finding 2): the manifest
    bytes PLUS the bytes of every companion file it points at (the per-table
    clipboard copies, map_ids, map_xml, and the legacy units file if given).
    Changing any one of those changes this hash, so run_slice.py's dedup and
    output path can never silently collapse two different inputs - a bare
    content hash of the manifest alone would miss a companion file changing
    underneath an unchanged manifest. A companion file that does not exist
    is simply left out (extract() will warn or fail on that separately -
    identity() does not duplicate that judgement)."""
    p = pathlib.Path(path)
    m = _load_manifest(p)
    parts = [("manifest", sha256_hex(p.read_bytes()))]
    for label, cp in _companion_paths(p, m):
        if cp.exists():
            parts.append((label, sha256_hex(cp.read_bytes())))
    parts.sort()
    combined = "\n".join(f"{label}:{digest}" for label, digest in parts)
    return sha256_hex(combined.encode("utf-8"))


def _axis_label(spec: dict | None, side: str) -> str | None:
    if spec is None:
        return None
    axis_check = spec.get("axis_check") or {}
    entry = axis_check.get(side)
    return entry.get("units") if entry else None


def _axis_entry_id(spec: dict | None, side: str) -> int | None:
    if spec is None:
        return None
    axis_check = spec.get("axis_check") or {}
    entry = axis_check.get(side)
    return entry.get("entry") if entry else None


def _raw_stored_cells(m: dict, spec: dict) -> list | None:
    """The table's RAW stored integers (no divide_by, no convert), in NSP's
    screen orientation (first row on screen first) - the same orientation
    haltech_map_xml.table() returns, deliberately NOT reusing table() itself
    (which always applies divide_by/convert) so this stays an independent,
    unrounded check (E2.3 review, finding 1)."""
    b = m["entries"].get((spec["id"], 0))
    if b is None:
        return None
    fmt, size = {"int16": ("h", 2), "int32": ("i", 4)}[spec["type"]]
    R, C, s = spec["rows"], spec["cols"], spec["row_stride"]
    if ((R - 1) * s + C) * size > len(b):
        return None
    stored = [[struct.unpack_from(">" + fmt, b, (r * s + c) * size)[0]
               for c in range(C)] for r in range(R)]
    return stored[::-1] if spec["rows_stored"] == "reversed" else stored


def _raw_stored_axis(m: dict, entry_id: int | None, count: int) -> list | None:
    """An axis's RAW stored int32 breakpoints from the entry map-ids.json's
    axis_check names - no existing Garage function decodes an axis at all
    (table() only ever handles cells); this is new, ADEF-side code reading
    the same already-vendored m["entries"] dict unlocked_map.read() returns.
    Order relative to the clipboard copy's own order is NOT assumed -
    _match_orientation tries both."""
    if entry_id is None:
        return None
    b = m["entries"].get((entry_id, 0))
    if b is None or len(b) < count * 4:
        return None
    return [struct.unpack_from(">i", b, i * 4)[0] for i in range(count)]


def _match_orientation(mine: list, raw: list | None) -> str | None:
    """Whether this adapter's own (float, but integer-valued) axis
    breakpoints equal the map's raw stored int32 breakpoints directly,
    ascending as given or reversed - never assumed, always checked both
    ways, because no Garage function establishes axis storage order."""
    if raw is None:
        return None
    try:
        mine_i = [int(v) for v in mine]
    except (TypeError, ValueError):
        return "not-integer"
    if any(float(i) != v for i, v in zip(mine_i, mine)):
        return "not-integer"
    if mine_i == raw:
        return "ascending"
    if mine_i == list(reversed(raw)):
        return "reversed-relative-to-clipboard"
    return "no-exact-match"


def extract(path: str):
    path = pathlib.Path(path)
    m = _load_manifest(path)
    base = path.parent

    map_ids = _hmx.read_ids(_resolve(base, m["map_ids"])) if m.get("map_ids") else None
    specs_by_name = {t["name"]: t for t in map_ids["tables"]} if map_ids else {}
    not_located_count = len(map_ids.get("not_located", [])) if map_ids else None

    # Only a unit NAME ("lambda", "%", BTDC degree sign) - map-ids.json itself
    # has no such field (it names kPa/kelvin/stored-code axis units, not a
    # cell's engineering unit). The car's OLD .nsptables manifest already
    # names one per table (read off NSP's own help pane) - read as plain
    # JSON here, not through Garage's full parse_tables() (which also wants
    # the F4 function list etc., none of which this adapter needs).
    legacy_units = {}
    if m.get("legacy_nsptables_for_units"):
        legacy_path = _resolve(base, m["legacy_nsptables_for_units"])
        if legacy_path.exists():
            legacy = json.loads(legacy_path.read_text(encoding="utf-8-sig"))
            legacy_units = {t["name"]: t.get("unit") for t in legacy.get("tables", [])}

    unlocked_map = None
    if m.get("map_xml"):
        map_xml_path = _resolve(base, m["map_xml"])
        if map_xml_path.exists():
            unlocked_map = _hmx.read(map_xml_path)

    items: list[CanonicalItem] = []
    warnings: list[str] = []
    level_counts = {
        "tables": {"expected": len(m["tables"]), "extracted": 0, "unknown": 0},
        # "expected" accumulates per table below, as 1 or 2 depending on
        # whether that table's own copy carries an axis1 section (E2.3
        # continuation: a 1-row table has no row axis at all - see module
        # docstring point 5a) - not assumed to be 2 for every table upfront.
        "axes": {"expected": 0, "extracted": 0, "unknown": 0},
        # Capture-set completeness (above) vs. calibration completeness
        # (below) are DIFFERENT questions (E2.3 review, finding 3): this one
        # is measured against map-ids.json's own independent list of every
        # table it has located in the unlocked map, not against this
        # manifest's own table list (which would be circular - "did I get
        # everything I set out to get" is not "how much of the calibration
        # exists"). None when map_ids itself is unavailable - that is a
        # missing denominator, not a complete one (see envelope.py).
        "calibration": {
            "expected": len(map_ids["tables"]) if map_ids else None,
            "extracted": 0, "unknown": 0,
        },
    }

    nsp_for_compare = {}  # name -> cells in SCREEN order, for hm.compare() reuse
    exact_cell_results = []   # per table: dict for the exactIntegerCompare section
    exact_axis_results = []
    rounded_max_extra = {}    # name -> max_stored_extra from hm.compare()

    for t in m["tables"]:
        name = t["name"]
        text = (base / t["file"]).read_text(encoding="utf-8-sig")
        try:
            parsed = parse_copy_entire_table(text)
        except ValueError as e:
            warnings.append(f"{name}: could not parse copy ({e})")
            level_counts["tables"]["unknown"] += 1
            # Whether a table that failed to parse would have had one axis or
            # two is unknown; 2 is the conservative (never-undercounting)
            # assumption, matching this level's pre-E2.3-continuation default.
            level_counts["axes"]["expected"] += 2
            level_counts["axes"]["unknown"] += 2
            continue

        spec = specs_by_name.get(name)
        divide_by = spec["divide_by"] if spec else None
        actual_cols = len(parsed["cells"][0]) if parsed["cells"] else 0
        shape_agrees = (spec is not None and spec["rows"] == len(parsed["cells"])
                         and spec["cols"] == actual_cols)
        if spec is not None and not shape_agrees:
            warnings.append(f"{name}: shape {len(parsed['cells'])}x"
                             f"{actual_cols} does not match "
                             f"map-ids.json's {spec['rows']}x{spec['cols']}")

        # Cell conversion (E2.3 review, finding 5): reuse Garage's own
        # CONVERT dict by the name map-ids.json gives, not a private
        # reimplementation limited to the one case this adapter met first.
        convert_name = spec.get("convert") if spec else None
        if spec is None:
            conv_fn = None
        elif convert_name in _hmx.CONVERT:
            conv_fn = _hmx.CONVERT[convert_name]
        else:
            conv_fn = lambda v: v  # noqa: E731
            warnings.append(f"{name}: convert name {convert_name!r} is not in "
                             f"Garage's CONVERT table; cells left at divide_by "
                             f"only, not fully converted")
        converted_cells = ([[conv_fn(c / divide_by) for c in row] for row in parsed["cells"]]
                            if divide_by else None)
        if converted_cells is not None:
            # hm.compare() expects the "NSP copy" in engineering units, in
            # screen order (top row first) - the same shape the OLD
            # Ctrl+A/Ctrl+C copy's nsp_copies() would have supplied.
            nsp_for_compare[name] = list(reversed(converted_cells))

        # Axis unit resolution (E2.3 review, finding 4): both axes resolved
        # generically from map-ids.json's own axis_check labels, never
        # assumed. An unrecognised or absent label stays "unknown" / raw-only.
        has_axis2 = parsed["has_axis2"]
        axis1_label = _axis_label(spec, "rows")
        axis2_label = _axis_label(spec, "cols") if has_axis2 else None
        axis1_conv = _AXIS_CONVERT.get(axis1_label)
        axis2_conv = _AXIS_CONVERT.get(axis2_label) if has_axis2 else None
        axis1_converted = [axis1_conv(v) for v in parsed["axis1_values"]] if axis1_conv else None
        axis2_converted = [axis2_conv(v) for v in parsed["axis2_values"]] if axis2_conv else None

        # Exact, unrounded verification against the unlocked map's raw
        # stored integers (E2.3 review, finding 1) - independent of, and
        # stricter than, hm.compare()'s HALF-UP rounded check further below.
        cell_exact = None
        if unlocked_map is not None and spec is not None and shape_agrees:
            raw_screen = _raw_stored_cells(unlocked_map, spec)
            if raw_screen is not None:
                mine_screen = list(reversed(parsed["cells"]))
                try:
                    mine_screen_i = [[int(v) for v in row] for row in mine_screen]
                    exact_integers = all(float(v) == i for row, irow in
                                          zip(mine_screen, mine_screen_i)
                                          for v, i in zip(row, irow))
                except (TypeError, ValueError):
                    mine_screen_i, exact_integers = None, False
                if exact_integers:
                    total = spec["rows"] * spec["cols"]
                    matched = sum(1 for i in range(spec["rows"]) for j in range(spec["cols"])
                                  if mine_screen_i[i][j] == raw_screen[i][j])
                    cell_exact = {"name": name, "cellsChecked": total, "cellsExactMatch": matched}
                    exact_cell_results.append(cell_exact)

        axis1_entry = _axis_entry_id(spec, "rows")
        axis2_entry = _axis_entry_id(spec, "cols") if has_axis2 else None
        axis1_orientation = axis2_orientation = None
        if unlocked_map is not None and spec is not None:
            raw_axis1 = _raw_stored_axis(unlocked_map, axis1_entry, len(parsed["axis1_values"]))
            axis1_orientation = _match_orientation(parsed["axis1_values"], raw_axis1)
            if has_axis2:
                raw_axis2 = _raw_stored_axis(unlocked_map, axis2_entry, len(parsed["axis2_values"]))
                axis2_orientation = _match_orientation(parsed["axis2_values"], raw_axis2)
            if axis1_orientation is not None or axis2_orientation is not None:
                exact_axis_results.append({"name": name, "axis1ExactMatch": axis1_orientation,
                                            "axis2ExactMatch": axis2_orientation})

        has_axis1 = parsed["has_axis1"]
        value = {
            "axisChannel1": parsed["axis1_channel"],
            "axisValues1Raw": parsed["axis1_values"],
            "axisChannel2": parsed["axis2_channel"],
            "axisValues2Raw": parsed["axis2_values"],
            "tableUnitsRaw": parsed["table_units"],
            "cellsRaw": parsed["cells"],
            "cellsConverted": converted_cells,
            "divideBy": divide_by,
            "convertName": convert_name,
            "rowOrder": ("ascending (axisValues1[0] first); see adapter module docstring"
                         if has_axis1 else
                         "single row; table has no row axis (see module docstring point 5a)"),
            "colOrder": ("left-to-right (axisValues2[0] first)" if has_axis2 else
                         "single column; table has no column axis either (see "
                         "module docstring point 5b)"),
            "shapeAgreesWithMapIds": shape_agrees if spec else None,
            "exactCellVerification": cell_exact,
        }
        items.append(CanonicalItem(
            id=f"table/{name}", level="tables", kind="axis-table",
            provenance="named" if spec is not None else "typed-unknown",
            value=value,
            unit=legacy_units.get(name),
            warnings=() if shape_agrees or spec is None else
                     (f"shape mismatch against map-ids.json",),
        ))
        level_counts["tables"]["extracted"] += 1
        if spec is not None:
            level_counts["calibration"]["extracted"] += 1
        level_counts["axes"]["expected"] += (1 if has_axis1 else 0) + (1 if has_axis2 else 0)
        if has_axis1:
            items.append(CanonicalItem(
                id=f"table/{name}/axis1", level="axes", kind="axis",
                provenance="named" if axis1_conv else "typed-unknown",
                value={"channel": parsed["axis1_channel"],
                       "behaviourRaw": parsed["axis1_behaviour"],
                       "valuesRaw": parsed["axis1_values"],
                       "valuesConvertedProvisional": (axis1_converted if axis1_label != "as stored" else None),
                       "sourceUnitLabel": axis1_label,
                       "exactMatchAgainstMap": axis1_orientation}))
            level_counts["axes"]["extracted"] += 1
        if has_axis2:
            items.append(CanonicalItem(
                id=f"table/{name}/axis2", level="axes", kind="axis",
                provenance="named" if axis2_conv else "typed-unknown",
                value={"channel": parsed["axis2_channel"],
                       "behaviourRaw": parsed["axis2_behaviour"],
                       "valuesRaw": parsed["axis2_values"],
                       "valuesConvertedProvisional": (axis2_converted if axis2_label != "as stored" else None),
                       "sourceUnitLabel": axis2_label,
                       "exactMatchAgainstMap": axis2_orientation}))
            level_counts["axes"]["extracted"] += 1

    level_counts["calibration"]["unknown"] = (
        level_counts["calibration"]["expected"] - level_counts["calibration"]["extracted"]
        if level_counts["calibration"]["expected"] is not None else 0)
    if not_located_count:
        warnings.append(f"map-ids.json also lists {not_located_count} table(s) "
                         f"its own search never located in the unlocked map at "
                         f"all; the true size of the full calibration is still "
                         f"unknown (the .hdef table list was not opened), so "
                         f"even that count is a lower bound, not a total")

    verification = None
    if unlocked_map is not None and map_ids is not None and nsp_for_compare:
        check = _hmx.compare(unlocked_map, map_ids, nsp_for_compare)
        relevant = [r for r in check if r["name"] in nsp_for_compare]
        checked_cells = sum(r["cells"] for r in relevant)
        verified_cells = sum(r["agree"] or 0 for r in relevant)
        verified_tables = [r["name"] for r in relevant if r["agree"] == r["cells"]]
        rounded_max_extra = {r["name"]: r["max_stored_extra"] for r in relevant}
        exact_cells_checked = sum(r["cellsChecked"] for r in exact_cell_results)
        exact_cells_match = sum(r["cellsExactMatch"] for r in exact_cell_results)
        verification = {
            "scope": "cell-for-cell against the unlocked map.xml already "
                     "vendored in Garage for this car (parsers/"
                     "haltech_map_xml.table()/compare(), reused unmodified)",
            "note": f"{verified_cells}/{checked_cells} cells from this "
                    f"adapter's clipboard-copy extraction, converted via "
                    f"map-ids.json's own divide_by, match the unlocked "
                    f"map's decode exactly after HALF-UP rounding to the "
                    f"copy's own decimals - an independent oracle this "
                    f"adapter did not itself decode the binary for.",
            "roundedCompare": {
                "tablesChecked": [r["name"] for r in relevant],
                "cellsAgree": verified_cells,
                "cellsChecked": checked_cells,
                "fullyVerifiedTables": verified_tables,
                "maxStoredExtraByTable": rounded_max_extra,
            },
            "exactIntegerCompare": {
                "note": "Raw stored integers (no divide_by, no rounding "
                        "anywhere) compared directly against this adapter's "
                        "raw CellValues/AxisValues - the stricter check "
                        "E2.3's review asked for, independent of "
                        "roundedCompare above.",
                "cellsChecked": exact_cells_checked,
                "cellsExactMatch": exact_cells_match,
                "perTable": exact_cell_results,
                "axesChecked": exact_axis_results,
            },
        }
        if verified_cells < checked_cells:
            warnings.append(f"{checked_cells - verified_cells} cell(s) did not "
                             f"match the unlocked map.xml decode (rounded compare)")
        if exact_cells_checked and exact_cells_match < exact_cells_checked:
            warnings.append(f"{exact_cells_checked - exact_cells_match} cell(s) "
                             f"did not match the unlocked map.xml decode exactly "
                             f"(raw integer compare)")
        bad_axes = [r for r in exact_axis_results
                    if r["axis1ExactMatch"] not in (None, "ascending", "reversed-relative-to-clipboard")
                    or r["axis2ExactMatch"] not in (None, "ascending", "reversed-relative-to-clipboard")]
        if bad_axes:
            warnings.append(f"{len(bad_axes)} table(s) had an axis breakpoint "
                             f"that did not exactly match the unlocked map in "
                             f"either orientation: "
                             f"{[r['name'] for r in bad_axes]}")

    return items, level_counts, warnings, verification


def run(path: str) -> dict:
    items, level_counts, warnings, verification = extract(path)
    data = pathlib.Path(path).read_bytes()
    return build_envelope(ADAPTER_ID, ADAPTER_VERSION,
                           sha256_hex(data), items, level_counts, warnings,
                           verification=verification)


register(AdapterManifest(
    adapter_id=ADAPTER_ID, adapter_version=ADAPTER_VERSION,
    formats=(".json",), method="application-driven (NSP clipboard copy)",
    read_only=True, detect=detect, extract=extract, identity=identity))
