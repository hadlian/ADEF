#!/usr/bin/env python3
"""Reconciles ADEF's captured Haltech NSP tables against Garage's own,
pre-existing, independently-read sources of ground truth - for whichever
car's reconciliation config (see CARS below) is asked for. Each car's own
section of CARS names its own Garage source files, its own legacy
.nsptables file (if any) and its own captured-name -> Garage-name mapping;
none of that per-car detail lives in the comparison logic itself (E2.5
section 4: this script was the one place in ADEF that still had fixed
Maserati paths and table-name mappings baked into the code, rather than
configuration).

Garage is read-only here (never written to) and this script does not touch
any Garage file - it is ADEF's own analysis of evidence Garage already
carries, run against the pinned vendor/garage-snapshot checkout.

THE POINT (ADEF E2.3 continuation, round 3; unchanged by E2.5's
generalization): a name match alone is not proof two tables are the same
one. This script requires, before calling a table CONFIRMED:
  1. identical cell-grid shape (rows x cols), independent of either side's
     axis labels, AND
  2. a SINGLE consistent implied divide_by across every non-zero cell
     (raw_integer / garage_engineering_value), tight to 1% - the same kind
     of raw-integer check map-ids.json's own divide_by already gets
     exact-integer-verified against in haltech_nsp_adapter.py, just against
     a second, independent, human-read source instead of map.xml's binary.
A table that merely shares a name but fails either check is reported as a
MISMATCH, not silently accepted - and for the Maserati car, Base Ignition
Angle is reported separately specifically because its true nsp_path
(Ignition Tuning / Base, per the car's own legacy .nsptables "path" field -
a field this project's adapter already reads for units but had never read
for path) means it was never really part of the Fuel Tuning subtree's own
count.

Usage: python -I tools/reconcile_garage_evidence.py [car-key]
       car-key defaults to maserati-biturbo (this project's first car);
       pass fp-miata for the second. Both keys are CARS' own keys below.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
GARAGE = ROOT / "vendor" / "garage-snapshot"

from adef.adapters.haltech_nsp_adapter import parse_copy_entire_table  # noqa: E402
# Importing the adapter above already inserts vendor/garage-snapshot onto
# sys.path (its own _GARAGE setup), so this resolves the same already-
# vendored module the adapter itself reuses unmodified - never a second,
# reimplemented copy of these conversion formulas.
from parsers import haltech_map_xml as _hmx  # noqa: E402


def _load_json(p: pathlib.Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8-sig"))


def _garage_tables_from_pages(pages: list, default_tree: str) -> dict:
    """Flattens a haltech_nsp_engine_config 'pages' list into
    {table_name: {"nsp_path": page path, "rows": n, "cols": n,
    "cells_screen_order": [[...]], "copied": bool}}. Cells are kept exactly
    as Garage wrote them - screen order, engineering units, whatever shape
    they are - no reordering or conversion done here yet."""
    out = {}
    for page in pages:
        path = page.get("nsp_path", default_tree)
        for t in page.get("tables", []):
            rows = t.get("rows")
            cols = t.get("cols")
            nrows = len(rows["values"]) if rows else 1
            ncols = len(cols["values"]) if cols else 1
            out[t["name"]] = {
                "nsp_path": path, "rows": nrows, "cols": ncols,
                "cells_screen_order": t["cells"], "copied": t.get("copied", True),
                "row_axis_name": rows["name"] if rows else None,
                "col_axis_name": cols["name"] if cols else None,
                "row_axis_values": rows["values"] if rows else None,
                "col_axis_values": cols["values"] if cols else None,
            }
    return out


def _garage_pages_from_functions(path: pathlib.Path) -> list:
    """nsp-functions.json's F4 Enable/Disable Functions list isn't itself a
    flat 'pages' list like nsp-fuel-tuning.json etc. - it's a two-column
    list of functions, each optionally carrying its own 'page' (nsp_path +
    settings + tables), only for functions that turned out to have a page
    worth recording. Flattening to just those pages here lets every kind
    of car source - direct 'pages' file or this one - feed the exact same
    _garage_tables_from_pages()/settings-scalar lookup below; no separate
    functions-shaped code path is needed past this point."""
    d = _load_json(path)
    funcs = d["columns"]["col1"] + d["columns"]["col2"]
    return [f["page"] for f in funcs if f.get("page")]


def _load_car_pages(car_dir: pathlib.Path, sources: dict) -> tuple[dict, dict]:
    """Given one car's CARS[...]["sources"] spec, returns (pages_by_kind,
    tables_by_kind): pages_by_kind[kind] is the raw page-dict list for that
    source (consumed by settings-scalar lookups), tables_by_kind[kind] is
    the same flattened into {table_name: {...}} (consumed by the per-table
    shape+ratio check). A car names only the sources it actually has -
    nothing here assumes every car has an Ignition Tuning or Vehicle
    Functions source, for instance."""
    pages_by_kind, tables_by_kind = {}, {}
    for kind, spec in sources.items():
        path = car_dir / "source" / spec["file"]
        if spec["loader"] == "functions":
            pages = _garage_pages_from_functions(path)
        else:
            pages = _load_json(path)["pages"]
        pages_by_kind[kind] = pages
        tables_by_kind[kind] = _garage_tables_from_pages(pages, spec.get("default_tree", "?"))
    return pages_by_kind, tables_by_kind


def _garage_settings_scalar(pages: list, nsp_path: str, key: str) -> float:
    """Finds one page by its exact nsp_path and reads a single named
    'settings' value (e.g. '0.0 % (one cell; copied; limits ...)'),
    returning just the leading number. Used for pages Garage recorded as
    a single scalar setting rather than a 'tables' entry (Corrections -
    Generic 1/2, Lambda Corrections - Generic Correction)."""
    import re
    for page in pages:
        if page.get("nsp_path") == nsp_path:
            raw = page["settings"][key]
            m = re.match(r"\s*([-+]?\d*\.?\d+)", raw)
            if not m:
                raise ValueError(f"Could not parse a leading number out of {raw!r}")
            return float(m.group(1))
    raise KeyError(f"No Garage page found with nsp_path={nsp_path!r}")


def _implied_divide_by(adef_cells_screen: list, garage_cells: list, rounding_tol: float = 0.005) -> tuple:
    """Returns (consistent: bool, divide_by: float|None, max_pct_err: float,
    n_nonzero: int) - the ratio raw/garage across every cell where both
    sides are non-zero.

    Garage's ground truth here is a HUMAN-TRANSCRIBED reading, typically to
    2 decimal places (observed directly on Lambda Fuel Composition
    Correction: engineering values of -0.004, -0.001, -0.003 etc. were all
    written down as '0.0'). So a Garage cell of exactly 0 does not by
    itself prove the true value is 0 - it only proves the true value
    rounds to 0 at whatever precision Garage recorded. This function
    therefore does a SECOND pass: once a candidate divide_by is established
    from the unambiguous (both sides non-zero) cells, a zero-Garage cell is
    only treated as a genuine mismatch if the ADEF raw value, divided by
    that established ratio, implies an engineering value too large to have
    plausibly rounded to 0 (beyond -rounding_tol). This is conservative in
    ADEF's own favour: it can only turn a MISMATCH into a non-mismatch, never
    the reverse, and every table so explained is reported as such rather
    than silently folded into the main cell count."""
    ratios = []
    for ar, gr in zip(adef_cells_screen, garage_cells):
        for a, g in zip(ar, gr):
            if g == 0:
                continue
            ratios.append(a / g)
    if not ratios:
        return False, None, None, 0

    mean_ratio = sum(ratios) / len(ratios)
    max_pct_err = max(abs(r - mean_ratio) / mean_ratio for r in ratios) * 100 if mean_ratio else None
    consistent = max_pct_err is not None and max_pct_err < 1.0
    if not consistent:
        return False, mean_ratio, max_pct_err, len(ratios)

    # Second pass: real mismatches among the zero-Garage cells, using the
    # ratio just established.
    for ar, gr in zip(adef_cells_screen, garage_cells):
        for a, g in zip(ar, gr):
            if g != 0 or a == 0:
                continue
            implied = a / mean_ratio
            if abs(implied) > rounding_tol:
                return False, mean_ratio, max_pct_err, len(ratios)

    return True, mean_ratio, max_pct_err, len(ratios)


# Every per-car reconciliation config lives here, nowhere else in this
# file. Adding a third car is adding a third entry below - never touching
# _load_car_pages, _implied_divide_by, or the comparison dispatch in
# main()'s loop. "sources" names which of this car's own Garage files to
# load under which kind key and loader shape ("pages": a direct top-level
# 'pages' list, e.g. nsp-fuel-tuning.json; "functions": nsp-functions.json's
# per-function 'page' entries) - a car lists only the sources it actually
# has. "legacy_nsptables" is the one car-specific filename
# fp-miata.nsptables/maserati.nsptables that supplies the two NEW-method,
# map-ids-verified tables' own true nsp_path (PATH_ONLY, not a cell check).
MASERATI_NAME_MAP = {
        "Coolant Temp Correction": ("fuel", "Coolant Temp Correction"),
        "Air Temp Correction": ("fuel", "Air Temp Correction"),
        "MAP Correction": ("fuel", "MAP Correction"),
        "Post Start Correction": ("fuel", "Post Start Correction"),
        "RPM Limiter Correction": ("fuel", "RPM Limiter Correction"),
        "O2 Control - Delay": ("func", "O2 Control Delay"),
        "O2 Control - Proportional Gain": ("func", "O2 Control Proportional Gain"),
        "O2 Control - Integral Gain": ("func", "O2 Control Integral Gain"),
        "O2 Control - Derivative Gain": ("func", "O2 Control Derivative Gain"),
        "O2 Control - Long Term Fuel Trim Gain": ("func", "O2 Control Long Term Fuel Trim Gain"),
        "O2 Control - Bank 1 Long Term Fuel Trim": ("func", "O2 Control Bank 1 Long Term Fuel Trim (learned)"),
        "Transient Throttle - Enrich Rate": ("func", "Transient Throttle Fuel Enrichment Rate"),
        "Transient Throttle - Enrich Amount (Sync)": ("func", "Transient Throttle Fuel Enrichment Sync Amount"),
        "Transient Throttle - Enrich Amount (Async)": ("func", "Transient Throttle Fuel Enrichment Async Amount"),
        "Transient Throttle - Ign Corr": ("func", "Transient Throttle Ignition Correction"),
        "Transient Throttle - Coolant Temp Corr": ("func", "Transient Throttle Coolant Temperature Fuel Correction"),
        "Transient Throttle - Stage 1 - Firing Angle BTDC": ("fuel", "Firing Angle BTDC"),
        "Transient Throttle - Stage 1 - Dead Time": ("fuel", "Dead Time"),
        # Target Lambda, Base Fuel, Base Ignition Angle: no axes/cells in
        # maserati.nsptables' OLD copy (that file supplies axes only, for
        # the NEW method's own already-map-ids-verified tables) - path only.
        "Target Lambda": ("legacy_path_only", "Target Lambda"),
        "Base Fuel": ("legacy_path_only", "Base Fuel"),
        "Base Ignition Angle": ("legacy_path_only", "Base Ignition Angle"),
        # No Garage ground truth found for these (checked both sources by
        # name, not present) - reported as NO_GROUND_TRUTH, not skipped
        # silently:
        # "Fuel Prime Pulse", "Cranking" ARE in nsp-fuel-tuning.json by
        # identical names - add them.
        "Fuel Prime Pulse": ("fuel", "Fuel Prime Pulse"),
        "Cranking": ("fuel", "Cranking"),
        # Garage recorded this one as a plain-text engineering reading
        # (3.49, no unit given), not structured JSON - "settings_literal"
        # carries that transcribed value in the mapping itself (not a
        # script-level constant) so a second car needing the same kind
        # supplies its own value the same way, in its own NAME_MAP.
        "Transient Throttle - Stage 1 - Flow Rate": (
            "settings_literal", (3.49, "Fuel Tuning / Stage 1 / Flow Rate"),
        ),
        # Round-3 captures (hidden pages, found via F4 search, same method
        # Garage's own evidence used): Corrections Generic 1/2 are
        # single-scalar 'settings' pages in Garage's source, not a 'tables'
        # entry - handled by the settings_scalar branch below, which reads
        # the named setting directly rather than a table's cell grid.
        "Corrections - Generic 1": (
            "settings_scalar",
            ("fuel", "Fuel Tuning / Corrections / Generic 1", "Fuel Generic 1 Correction"),
        ),
        "Corrections - Generic 2": (
            "settings_scalar",
            ("fuel", "Fuel Tuning / Corrections / Generic 2", "Fuel Generic 2 Correction"),
        ),
        "Lambda Corrections - Generic Correction": (
            "settings_scalar",
            ("fuel", "Fuel Tuning / Lambda Corrections / Generic Correction", "Target Lambda Generic Correction"),
        ),
        "Lambda Corrections - Fuel Composition Corr": ("fuel", "Lambda Fuel Composition Correction"),
        # E2.4 additions: Ignition Tuning, cross-checked against
        # nsp-ignition-tuning.json (hand-transcribed by Garage, same as the
        # Fuel Tuning evidence above).
        "Ignition Tuning - Cranking": ("ignition", "Cranking Ignition Angle"),
        "Ignition Tuning - Zero Demand": ("ignition", "Zero Demand Ignition Angle"),
        "Ignition Tuning - Corrections - Coolant Temp Correction": ("ignition", "Coolant Temperature Ignition Correction"),
        "Ignition Tuning - Corrections - Air Temp Correction": ("ignition", "Air Temperature Ignition Correction"),
        "Ignition Tuning - Corrections - Post Start Correction": ("ignition", "Post Start Ignition Correction"),
        "Ignition Tuning - Corrections - RPM Limiter Correction": ("ignition", "RPM Limiter Ignition Correction"),
        "Ignition Tuning - Corrections - Generic 1": (
            "settings_scalar",
            ("ignition", "Ignition Tuning / Corrections / Generic 1", "Ignition Generic 1 Correction"),
        ),
        "Ignition Tuning - Corrections - Generic 2": (
            "settings_scalar",
            ("ignition", "Ignition Tuning / Corrections / Generic 2", "Ignition Generic 2 Correction"),
        ),
        # E2.4 additions: Engine Configuration, cross-checked against
        # nsp-engine-config.json. Garage does not document the per-injector
        # Injectors/Injector 1-6/Dead Time pages, or Fuel Tuning's hidden
        # Stage 2/Dead Time page, at all - those are intentionally left
        # unmapped so they report honestly as NO_GROUND_TRUTH rather than
        # being forced into a false match.
        "Engine Configuration - Trigger System - Trigger Arming Voltage": ("engconf", "Trigger Arming Voltage"),
        "Engine Configuration - Trigger System - Home Arming Voltage": ("engconf", "Home Arming Voltage"),
        "Engine Configuration - Trigger System - Derivative Filter": (
            "settings_scalar",
            ("engconf", "Engine Configuration / Trigger System / Derivative Filter", "Derivative Filter"),
        ),
        "Engine Configuration - Ignition System - Dwell Time": ("engconf", "Dwell Time"),
        # E2.4 additions: Engine Functions - Idle Control and Main Limiter
        # are both documented as F4 functions in nsp-functions.json (the
        # same source already supplying O2 Control/Transient Throttle
        # above), so they reuse the "func" kind and garage_functions dict -
        # no new loader needed. Decel is not an F4 function Garage ever
        # recorded at all (checked by name across the whole F4 list) - its
        # two tables are intentionally left unmapped, honestly
        # NO_GROUND_TRUTH, the same as the per-injector/Stage 2 tables.
        "Engine Functions - Idle Control - Target RPM": ("func", "Idle Control target RPM"),
        "Engine Functions - Idle Control - Base - Closed Loop": ("func", "Idle Control Base Output (Base - Closed Loop)"),
        "Engine Functions - Idle Control - Long Term Trim - Long Term Trim Gain": ("func", "Idle Control Long Term Trim Gain"),
        "Engine Functions - Idle Control - Long Term Trim - Long Term Trim": ("func", "Idle Control Long Term Trim"),
        "Engine Functions - Idle Control - Start Target Offset": ("func", "Idle Control Start Target Offset"),
        "Engine Functions - Idle Control - Start Base Offset": ("func", "Idle Control Start Base Offset"),
        "Engine Functions - Idle Control - Min Output": ("func", "Idle Control Min Output"),
        "Engine Functions - Idle Control - Proportional Gain": ("func", "Idle Control Proportional Gain"),
        "Engine Functions - Idle Control - Integral Gain": ("func", "Idle Control Integral Gain"),
        "Engine Functions - Idle Control - Derivative Gain": ("func", "Idle Control Derivative Gain"),
        "Engine Functions - Idle Control - Ign Corr": ("func", "Idle Control Ignition Correction"),
        "Engine Functions - Main Limiter - End RPM": ("func", "Main RPM Limiter End RPM"),
        # E2.4 additions: Vehicle Functions - Launch Control, read entirely
        # through the search box since the whole page is greyed/disabled on
        # this vehicle (Vehicle Functions overview: every road/dash/
        # motorsport function off) - cross-checked against
        # nsp-vehicle-functions.json, which Garage read the same way.
        "Vehicle Functions - Launch Control - Fuel Correction": ("vehiclefn", "Launch Control Fuel Correction"),
        "Vehicle Functions - Launch Control - Ignition Advance": ("vehiclefn", "Launch Control Ignition"),
        "Vehicle Functions - Launch Control - End RPM": (
            "settings_scalar",
            ("vehiclefn", "Vehicle Functions / Launch Control / End RPM", "Launch Control End RPM"),
        ),
        # E2.4 additions: Transmission - Flat Shift, another F4 function
        # page (nsp-functions.json), same source as Idle Control/Main
        # Limiter above. Torque Reduction Time is a true table there
        # (reused via the existing "func" kind/garage_functions dict); Cut
        # Percentage, Ignition Retard and Recovery Time are single-value
        # 'settings' entries on that same page, read via the new
        # func_pages/"func" SETTINGS_SOURCE_PAGES entry above.
        "Transmission - Flat Shift - Torque Reduction Time": ("func", "Flat Shift Torque Reduction Time"),
        "Transmission - Flat Shift - Cut Percentage": (
            "settings_scalar",
            ("func", "Transmission / Flat Shift", "Cut Percentage"),
        ),
        "Transmission - Flat Shift - Ignition Retard": (
            "settings_scalar",
            ("func", "Transmission / Flat Shift", "Ignition Retard"),
        ),
        "Transmission - Flat Shift - Recovery Time": (
            "settings_scalar",
            ("func", "Transmission / Flat Shift", "Recovery Time"),
        ),
}


# E2.5: the FP Miata equivalent, against the FP Miata car directory's own
# nsp-fuel-tuning.json/nsp-engine-config.json/nsp-functions.json (richer in
# places than Maserati's - e.g. this car's own nsp-fuel-tuning.json already
# documents Transient Throttle Ignition Correction, the one table map-ids.json
# could never locate at all for this car - see REPORT.md's E2.5 section) and
# its own legacy fp-miata.nsptables for Base Fuel/Base Ignition Angle's true
# path. Every one of this car's 11 captured table names already matches
# Garage's own name exactly - no aliasing needed, unlike Maserati's map above.
FP_MIATA_NAME_MAP = {
    "Base Fuel": ("legacy_path_only", "Base Fuel"),
    "Base Ignition Angle": ("legacy_path_only", "Base Ignition Angle"),
    # Both of these use map-ids.json's own convert="x10 cc/min to US gal/hr"
    # (divide_by 1 and 10 respectively) - a plain ratio check can pass by
    # coincidence close to 1% tolerance here (Transient Throttle Fuel
    # Enrichment Rate's small magnitudes came within 0.88% on a first try),
    # so both use table_known_conversion to apply haltech_map_xml.py's own
    # already-vendored, already-proven conversion function directly instead
    # of trusting a fitted ratio - genuine independent corroboration, not a
    # factor derived from these same cells (E2.5 section 5).
    "Fuel Cranking": ("table_known_conversion", ("fuel", "Fuel Cranking", 1, "x10 cc/min to US gal/hr")),
    "Ignition Dwell Time": ("engconf", "Ignition Dwell Time"),
    "Fuel Coolant Temperature Correction": ("fuel", "Fuel Coolant Temperature Correction"),
    "Fuel Air Temperature Correction": ("fuel", "Fuel Air Temperature Correction"),
    "Transient Throttle Fuel Enrichment Rate": (
        "table_known_conversion", ("fuel", "Transient Throttle Fuel Enrichment Rate", 10, "x10 cc/min to US gal/hr"),
    ),
    "Transient Throttle Fuel Enrichment Sync Amount": ("fuel", "Transient Throttle Fuel Enrichment Sync Amount"),
    "Transient Throttle Fuel Enrichment Async Amount": ("fuel", "Transient Throttle Fuel Enrichment Async Amount"),
    # map-ids.json's own search could never locate this one in the unlocked
    # map at all ("all zeros: its values match 649 entries" - map-ids.json's
    # own stated reason) - but Garage's independently hand-transcribed
    # nsp-fuel-tuning.json documents it anyway, so a real reconciliation IS
    # possible here even though haltech_nsp_adapter.py's own map-ids-driven
    # verification honestly could not attempt one.
    "Transient Throttle Ignition Correction": ("fuel", "Transient Throttle Ignition Correction"),
    # Sensors / Oil Pressure is an F4-enabled sensor function in
    # nsp-functions.json (same "func" loader shape Maserati's O2 Control/
    # Transient Throttle tables use), not a direct Sensors-page table.
    # Garage's own reading is already in engineering psi gauge, but the
    # true relationship to ADEF's raw cells is NOT a plain ratio - it is
    # map-ids.json's own divide_by=10 (-> kPa absolute) followed by its own
    # convert="kPa absolute (101.3) to psi gauge" (an affine, not
    # multiplicative, step: psi = (kPa_abs - 101.3) / 6.89476). A plain
    # implied-divide_by check can never express that, so this reuses the
    # SAME already-vendored conversion function haltech_map_xml.py's own
    # CONVERT dict supplies (not a factor fitted to these cells) - genuine
    # independent corroboration of an existing conversion rule against a
    # second car's data, per E2.5 section 5.
    "Oil Pressure Minimum": ("table_known_conversion", ("func", "Oil Pressure Minimum", 10, "kPa absolute (101.3) to psi gauge")),
}


CARS = {
    "maserati-biturbo": {
        "car_dir": GARAGE / "cars" / "maserati-biturbo",
        "local_manifest": ROOT / "local" / "haltech-nsp" / "maserati" / "maserati.nsp-axis-table-copies.json",
        "legacy_nsptables": "maserati.nsptables",
        "sources": {
            "fuel": {"file": "nsp-fuel-tuning.json", "loader": "pages", "default_tree": "Fuel Tuning"},
            "ignition": {"file": "nsp-ignition-tuning.json", "loader": "pages", "default_tree": "Ignition Tuning"},
            "engconf": {"file": "nsp-engine-config.json", "loader": "pages", "default_tree": "Engine Configuration"},
            "vehiclefn": {"file": "nsp-vehicle-functions.json", "loader": "pages", "default_tree": "Vehicle Functions"},
            "func": {"file": "nsp-functions.json", "loader": "functions", "default_tree": "?"},
        },
        "name_map": MASERATI_NAME_MAP,
    },
    "fp-miata": {
        "car_dir": GARAGE / "cars" / "fp-miata",
        "local_manifest": ROOT / "local" / "haltech-nsp" / "fp-miata" / "fp-miata.nsp-axis-table-copies.json",
        "legacy_nsptables": "fp-miata.nsptables",
        "sources": {
            "fuel": {"file": "nsp-fuel-tuning.json", "loader": "pages", "default_tree": "Fuel Tuning"},
            "engconf": {"file": "nsp-engine-config.json", "loader": "pages", "default_tree": "Engine Configuration"},
            "func": {"file": "nsp-functions.json", "loader": "functions", "default_tree": "?"},
        },
        "name_map": FP_MIATA_NAME_MAP,
    },
}


def main(car_key: str = "maserati-biturbo"):
    car = CARS[car_key]
    car_dir = car["car_dir"]
    pages_by_kind, tables_by_kind = _load_car_pages(car_dir, car["sources"])
    legacy = _load_json(car_dir / "source" / car["legacy_nsptables"])
    legacy_paths = {t["name"]: t["path"] for t in legacy["tables"]}
    SETTINGS_SOURCE_PAGES = pages_by_kind

    manifest = _load_json(car["local_manifest"])
    base = car["local_manifest"].parent
    NAME_MAP = car["name_map"]

    print(f"{'ADEF table':50s} {'Garage match':45s} {'shape':>10s}  verdict")
    print("-" * 130)
    confirmed, mismatch, inconclusive, path_only, no_gt = [], [], [], [], []

    for t in manifest["tables"]:
        name = t["name"]
        text = (base / t["file"]).read_text(encoding="utf-8-sig")
        parsed = parse_copy_entire_table(text)
        adef_rows = len(parsed["cells"])
        adef_cols = len(parsed["cells"][0])
        adef_screen = list(reversed(parsed["cells"])) if parsed["has_axis1"] else parsed["cells"]

        mapping = NAME_MAP.get(name)
        if mapping is None:
            print(f"{name:50s} {'(no mapping attempted)':45s} {adef_rows}x{adef_cols:<6}  NO_GROUND_TRUTH")
            no_gt.append(name)
            continue
        kind, garage_name = mapping

        if kind == "legacy_path_only":
            path = legacy_paths.get(garage_name)
            print(f"{name:50s} {('path: ' + str(path)):45s} {adef_rows}x{adef_cols:<6}  "
                  f"PATH_ONLY ({'CORRECTED' if path and 'Ignition' in path else 'as expected'})")
            path_only.append((name, path))
            continue
        if kind == "settings_literal":
            # A value Garage recorded as a plain-text engineering reading,
            # not structured JSON - still worth an honest ratio check, not
            # silently skipped just because it has no axes. The value
            # itself lives in the mapping (garage_name), not here, so a
            # second car needing this kind supplies its own in its own
            # NAME_MAP rather than a script-level constant.
            garage_value, display_path = garage_name
            raw = parsed["cells"][0][0]
            ratio = raw / garage_value
            clean = any(abs(ratio - d) / d < 0.01 for d in (1, 10, 100, 1000))
            print(f"{name:50s} {('settings-only page: ' + display_path):45s} {adef_rows}x{adef_cols:<6}  "
                  f"{'PATH_ONLY' if clean else 'PATH_ONLY (ratio ' + f'{ratio:.3f}' + ' is not a clean divisor - not reconciled, see note)'}")
            path_only.append((name, display_path))
            continue
        if kind == "settings_scalar":
            source_key, nsp_path, key = garage_name
            source_pages = SETTINGS_SOURCE_PAGES[source_key]
            raw = parsed["cells"][0][0]
            garage_value = _garage_settings_scalar(source_pages, nsp_path, key)
            if garage_value == 0:
                verdict = "CONFIRMED (zero value matches)" if raw == 0 else f"MISMATCH (garage=0.0 but raw={raw})"
                ok = raw == 0
            else:
                ratio = raw / garage_value
                clean = any(abs(ratio - d) / d < 0.01 for d in (1, 10, 100, 1000))
                verdict = f"CONFIRMED (implied divide_by~{ratio:.3f})" if clean else f"MISMATCH (ratio {ratio:.3f} not a clean divisor)"
                ok = clean
            print(f"{name:50s} {(nsp_path + ' / ' + key):45.45s} {adef_rows}x{adef_cols:<6}  {verdict}")
            (confirmed if ok else mismatch).append(
                (name, key, nsp_path, (raw / garage_value if garage_value else 1.0), 1)
                if ok else (name, key, "settings-scalar")
            )
            continue

        if kind == "table_known_conversion":
            source_kind, g_name, divide_by, convert_name = garage_name
            g = tables_by_kind[source_kind].get(g_name)
            if g is None:
                print(f"{name:50s} {('NOT FOUND: ' + g_name):45s} {adef_rows}x{adef_cols:<6}  NO_GROUND_TRUTH")
                no_gt.append(name)
                continue
            shape_match = (adef_rows == g["rows"] and adef_cols == g["cols"])
            if not shape_match:
                print(f"{name:50s} {g_name:45s} {adef_rows}x{adef_cols} vs {g['rows']}x{g['cols']}  "
                      f"MISMATCH (shape)")
                mismatch.append((name, g_name, "shape"))
                continue
            convert_fn = _hmx.CONVERT[convert_name] if convert_name else (lambda v: v)
            diffs = [abs(convert_fn(a / divide_by) - gv)
                     for ar, gr in zip(adef_screen, g["cells_screen_order"])
                     for a, gv in zip(ar, gr)]
            # Tolerance is Garage's own transcription precision for this
            # kind of reading (one decimal place), not a fitted threshold.
            max_err = max(diffs)
            ok = max_err < 0.15
            if ok:
                print(f"{name:50s} {g_name:45s} {adef_rows}x{adef_cols:<6}  "
                      f"CONFIRMED_VIA_KNOWN_CONVERSION (divide_by={divide_by}, convert={convert_name!r} - "
                      f"the same conversion rule map-ids.json/haltech_map_xml.py already supply, applied here "
                      f"against a second, independent source - max abs err {max_err:.3f} over {len(diffs)} cells, "
                      f"nsp_path={g['nsp_path']!r})")
                confirmed.append((name, g_name, g["nsp_path"], float(divide_by), len(diffs)))
            else:
                print(f"{name:50s} {g_name:45s} {adef_rows}x{adef_cols:<6}  "
                      f"MISMATCH (known-conversion max abs err {max_err:.3f} too large)")
                mismatch.append((name, g_name, "known-conversion"))
            continue

        g = tables_by_kind[kind].get(garage_name)
        if g is None:
            print(f"{name:50s} {('NOT FOUND: ' + garage_name):45s} {adef_rows}x{adef_cols:<6}  NO_GROUND_TRUTH")
            no_gt.append(name)
            continue

        shape_match = (adef_rows == g["rows"] and adef_cols == g["cols"])
        if not shape_match:
            print(f"{name:50s} {garage_name:45s} {adef_rows}x{adef_cols} vs {g['rows']}x{g['cols']}  "
                  f"MISMATCH (shape)")
            mismatch.append((name, garage_name, "shape"))
            continue

        consistent, divby, err, n = _implied_divide_by(adef_screen, g["cells_screen_order"])
        if not consistent:
            if divby is None and err is None:
                print(f"{name:50s} {garage_name:45s} {adef_rows}x{adef_cols:<6}  INCONCLUSIVE (all cells zero/no constraint)")
                inconclusive.append((name, garage_name, "ratio"))
                continue
            # The plain ratio-consistency check fails on tables whose
            # engineering magnitudes are small relative to Garage's human
            # rounding precision (observed: Lambda Fuel Composition
            # Correction's true values run -0.001..-0.034 lambda, but
            # Garage recorded only 2 decimal places, so e.g. true -0.0145
            # and -0.011 both get written down as -0.01 - a HUGE relative
            # ratio error despite the two sources plainly agreeing). Before
            # calling this a mismatch, try an exact rounded round-trip:
            # does round(raw / candidate_divide_by, decimals) reproduce
            # EVERY one of Garage's recorded cells exactly, for some common
            # divide_by? This is a different, stricter-in-its-own-way check
            # (100% cell agreement required, not a <1% mean-ratio
            # tolerance), reported as its own distinct verdict rather than
            # folded into the ordinary ratio-based CONFIRMED category.
            rounded_match = None
            for candidate in (1, 10, 100, 1000, 10000):
                for decimals in (1, 2, 3):
                    if all(
                        round(a / candidate, decimals) == gv
                        for ar, gr in zip(adef_screen, g["cells_screen_order"])
                        for a, gv in zip(ar, gr)
                    ):
                        rounded_match = (candidate, decimals)
                        break
                if rounded_match:
                    break
            if rounded_match:
                candidate, decimals = rounded_match
                print(f"{name:50s} {garage_name:45s} {adef_rows}x{adef_cols:<6}  "
                      f"CONFIRMED_VIA_ROUNDING (every cell matches round(raw/{candidate}, {decimals}) exactly - "
                      f"plain ratio check fails only because Garage's {decimals}-decimal rounding dominates at "
                      f"this table's small magnitudes, nsp_path={g['nsp_path']!r})")
                confirmed.append((name, garage_name, g["nsp_path"], float(candidate), adef_rows * adef_cols))
                continue
            print(f"{name:50s} {garage_name:45s} {adef_rows}x{adef_cols:<6}  MISMATCH (raw/value ratio not constant)")
            mismatch.append((name, garage_name, "ratio"))
            continue

        print(f"{name:50s} {garage_name:45s} {adef_rows}x{adef_cols:<6}  "
              f"CONFIRMED (implied divide_by={divby:.4f}, max err {err:.3f}% over {n} cells, "
              f"nsp_path={g['nsp_path']!r})")
        confirmed.append((name, garage_name, g["nsp_path"], divby, n))

    print("\n--- summary ---")
    print(f"CONFIRMED (shape + consistent raw/value ratio against independent Garage evidence): {len(confirmed)}")
    for name, gname, path, divby, n in confirmed:
        print(f"  {name} == {gname!r} ({path}), divide_by~{divby:.3f}, {n} cells")
    print(f"PATH_ONLY (no independent cell data in these sources, path resolved anyway): {len(path_only)}")
    for name, path in path_only:
        print(f"  {name} -> {path}")
    print(f"MISMATCH (shape or value ratio disagrees - needs investigation, not assumed same table): {len(mismatch)}")
    for item in mismatch:
        print(f"  {item}")
    print(f"INCONCLUSIVE (all-zero table; no constraint derivable): {len(inconclusive)}")
    for item in inconclusive:
        print(f"  {item}")
    print(f"NO_GROUND_TRUTH (no matching Garage entry found by the explicit name map above): {len(no_gt)}")
    for item in no_gt:
        print(f"  {item}")

    return {
        "confirmed": confirmed, "mismatch": mismatch, "inconclusive": inconclusive,
        "path_only": path_only, "no_gt": no_gt, "legacy_paths": legacy_paths,
    }


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "maserati-biturbo")
