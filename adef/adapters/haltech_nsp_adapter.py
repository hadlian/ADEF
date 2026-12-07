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
3. CHANNEL IDS ARE PER-TABLE, NOT PER-PHYSICAL-QUANTITY. AxisChannel2 was
   224 for Target Lambda, 385 for Base Fuel, and 407 for Base Ignition
   Angle - three different internal channel ids for what map-ids.json calls
   the same physical axis ("kPa absolute x10, shown in psi gauge") on three
   different tables. A consumer must resolve units from the table's own
   entry in map-ids.json (by name), never by assuming one AxisChannel
   number means one fixed unit across tables.
4. TableUnits IS NOT A FIXED PER-TABLE UNIT. Target Lambda's TableUnits was
   6 while NSP's on-screen display happened to be in AFR (NSP's own
   per-session display-unit choice, "Target Lambda"'s true schema'd unit
   per map-ids.json is dimensionless lambda, divide_by 1000, no `convert`),
   not AFR - this adapter therefore NEVER tries to interpret TableUnits
   itself; it only trusts map-ids.json's divide_by/convert for the table by
   NAME. TableUnits is kept on the item as a raw, unexplained field.
5. CLIPBOARD FORMATS. Windows carries this copy as four equivalent textual
   encodings at once (CF_UNICODETEXT, CF_TEXT, CF_OEMTEXT, and a .NET
   "System.String"-typed duplicate for apps written in WPF/.NET, which NSP
   evidently is) plus boilerplate OLE/DataObject clipboard metadata - no
   richer or more precise manufacturer-specific format was found; all four
   text encodings carry byte-identical decimal text. See REPORT.md.

The psi conversion for a "kPa absolute x10, shown in psi gauge" axis uses
the SAME constants Garage's own haltech_map_xml.CONVERT table already uses
for cell values under that name (101.3 kPa, 6.89476) - but this adapter
still marks every axis conversion "provisional": Haltech's actual baro
reference inside the ECU is not read from any file here, only assumed to be
the standard constant, and this is an AXIS value (map-ids.json's `convert`
field only documents conversions for CELL values).

The one car that matters for privacy: the car's name, serial, and any
owner-identifying string are NEVER read by this module - everything it
touches is the raw clipboard-copy text, the table NAME (Haltech's, generic
across every Elite 750), and the shared map-ids.json schema. No per-car
identity leaves the manifest's own path, and the manifest itself lives in
`local/` (git-ignored, outside the Garage snapshot), not in a canonical item.
"""
from __future__ import annotations

import json
import pathlib
import sys

_GARAGE = pathlib.Path(__file__).parents[2] / "vendor" / "garage-snapshot"
if str(_GARAGE) not in sys.path:
    sys.path.insert(0, str(_GARAGE))

from parsers import haltech_map_xml as _hmx  # noqa: E402

from adef.core.envelope import CanonicalItem, build_envelope, sha256_hex
from adef.core.registry import AdapterManifest, register

ADAPTER_ID = "haltech-nsp-axis-copy-shim"
ADAPTER_VERSION = "0.1.0"

#: axis-2 unit labels (map-ids.json's axis_check.cols.units) this adapter
#: knows how to convert, and how. Never applied to a cell value - only to
#: an axis breakpoint - and always reported alongside the untouched raw
#: value, flagged provisional (see module docstring, point above).
_AXIS_CONVERT = {
    "kPa absolute x10, shown in psi gauge":
        lambda raw: (raw / 10 - 101.3) / 6.89476,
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

    axis1_channel = int(_value_line("AxisChannel1:"))
    axis1_behaviour = int(_value_line("AxisBehaviour1:"))
    axis1_values = _tab_values("AxisValues1:")
    axis2_channel = int(_value_line("AxisChannel2:"))
    axis2_behaviour = int(_value_line("AxisBehaviour2:"))
    axis2_values = _tab_values("AxisValues2:")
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
    if len(cells) != len(axis1_values):
        raise ValueError(f"CellValues has {len(cells)} rows but AxisValues1 "
                          f"has {len(axis1_values)} breakpoints")
    if next(iter(widths)) != len(axis2_values):
        raise ValueError(f"CellValues has {next(iter(widths))} columns but "
                          f"AxisValues2 has {len(axis2_values)} breakpoints")
    return {
        "axis1_channel": axis1_channel, "axis1_behaviour": axis1_behaviour,
        "axis1_values": axis1_values,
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


def extract(path: str):
    path = pathlib.Path(path)
    m = _load_manifest(path)
    base = path.parent

    map_ids = _hmx.read_ids(_resolve(base, m["map_ids"])) if m.get("map_ids") else None
    specs_by_name = {t["name"]: t for t in map_ids["tables"]} if map_ids else {}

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
        "axes": {"expected": len(m["tables"]) * 2, "extracted": 0, "unknown": 0},
    }
    verified_cells = 0
    checked_cells = 0
    verified_tables = []

    nsp_for_compare = {}  # name -> cells in SCREEN order, for hm.compare() reuse
    parsed_by_name = {}

    for t in m["tables"]:
        name = t["name"]
        text = (base / t["file"]).read_text(encoding="utf-8-sig")
        try:
            parsed = parse_copy_entire_table(text)
        except ValueError as e:
            warnings.append(f"{name}: could not parse copy ({e})")
            level_counts["tables"]["unknown"] += 1
            continue
        parsed_by_name[name] = parsed

        spec = specs_by_name.get(name)
        divide_by = spec["divide_by"] if spec else None
        shape_agrees = (spec is not None and spec["rows"] == len(parsed["cells"])
                         and spec["cols"] == len(parsed["axis2_values"]))
        if spec is not None and not shape_agrees:
            warnings.append(f"{name}: shape {len(parsed['cells'])}x"
                             f"{len(parsed['axis2_values'])} does not match "
                             f"map-ids.json's {spec['rows']}x{spec['cols']}")

        converted_cells = ([[c / divide_by for c in row] for row in parsed["cells"]]
                            if divide_by else None)
        if converted_cells is not None:
            # hm.compare() expects the "NSP copy" in engineering units, in
            # screen order (top row first) - the same shape the OLD
            # Ctrl+A/Ctrl+C copy's nsp_copies() would have supplied.
            nsp_for_compare[name] = list(reversed(converted_cells))

        col_unit_label = ((spec.get("axis_check") or {}).get("cols") or {}).get("units") \
            if spec else None
        axis2_convert = _AXIS_CONVERT.get(col_unit_label)
        axis2_converted = ([axis2_convert(v) for v in parsed["axis2_values"]]
                            if axis2_convert else None)

        value = {
            "axisChannel1": parsed["axis1_channel"],
            "axisValues1Raw": parsed["axis1_values"],
            "axisChannel2": parsed["axis2_channel"],
            "axisValues2Raw": parsed["axis2_values"],
            "axisValues2ConvertedPsiGaugeProvisional": axis2_converted,
            "tableUnitsRaw": parsed["table_units"],
            "cellsRaw": parsed["cells"],
            "cellsConverted": converted_cells,
            "divideBy": divide_by,
            "rowOrder": "ascending (axisValues1[0] first); see adapter module docstring",
            "shapeAgreesWithMapIds": shape_agrees if spec else None,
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
        items.append(CanonicalItem(
            id=f"table/{name}/axis1", level="axes", kind="axis",
            provenance="named", value={"channel": parsed["axis1_channel"],
                                        "values": parsed["axis1_values"],
                                        "unit": "RPM (as stored)"}))
        items.append(CanonicalItem(
            id=f"table/{name}/axis2", level="axes", kind="axis",
            provenance="named" if axis2_convert else "typed-unknown",
            value={"channel": parsed["axis2_channel"],
                   "valuesRaw": parsed["axis2_values"],
                   "valuesConvertedPsiGaugeProvisional": axis2_converted,
                   "sourceUnitLabel": col_unit_label}))
        level_counts["axes"]["extracted"] += 2

    verification = None
    if unlocked_map is not None and map_ids is not None and nsp_for_compare:
        check = _hmx.compare(unlocked_map, map_ids, nsp_for_compare)
        relevant = [r for r in check if r["name"] in nsp_for_compare]
        checked_cells = sum(r["cells"] for r in relevant)
        verified_cells = sum(r["agree"] or 0 for r in relevant)
        verified_tables = [r["name"] for r in relevant if r["agree"] == r["cells"]]
        verification = {
            "scope": "cell-for-cell against the unlocked map.xml already "
                     "vendored in Garage for this car (parsers/"
                     "haltech_map_xml.table()/compare(), reused unmodified)",
            "note": f"{verified_cells}/{checked_cells} cells from this "
                    f"adapter's clipboard-copy extraction, converted via "
                    f"map-ids.json's own divide_by, match the unlocked "
                    f"map's decode exactly - an independent oracle this "
                    f"adapter did not itself decode the binary for.",
            "tablesChecked": [r["name"] for r in relevant],
            "cellsAgree": verified_cells,
            "cellsChecked": checked_cells,
            "fullyVerifiedTables": verified_tables,
        }
        if verified_cells < checked_cells:
            warnings.append(f"{checked_cells - verified_cells} cell(s) did not "
                             f"match the unlocked map.xml decode")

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
    read_only=True, detect=detect, extract=extract))
