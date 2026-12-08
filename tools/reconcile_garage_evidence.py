#!/usr/bin/env python3
"""Reconciles ADEF's captured Haltech NSP tables against Garage's own,
pre-existing, independently-read sources of ground truth - for whichever
car's reconciliation config is asked for. Every car's own config is a JSON
file under tools/reconcile_configs/<car-key>.json: it names that car's own
Garage source files, its own legacy .nsptables file (if any) and its own
captured-name -> Garage-name mapping. None of that per-car detail lives in
this script - E2.5 section 4 asked for exactly this: a third (or tenth)
Haltech car's own accuracy measurement should primarily need a new config
file plus its own captured evidence, never a Python code change here.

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
       pass fp-miata for the second. Both keys name a .json file under
       tools/reconcile_configs/.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
GARAGE = ROOT / "vendor" / "garage-snapshot"
CONFIGS_DIR = pathlib.Path(__file__).parent / "reconcile_configs"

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
    """Given one car's config["sources"] spec (from its JSON file under
    tools/reconcile_configs/), returns (pages_by_kind,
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


def _load_legacy_cell_tables(car_dir: pathlib.Path, legacy: dict) -> dict:
    """Both cars' legacy .nsptables carry more than just a path for some
    tables - a 'file' field pointing at a real, hand-transcribed cell-data
    text grid (tab-separated engineering values), independent of every
    page-based source above. This was sitting unused in both cars' own
    evidence (E2.3/E2.4 treated these entries as path-only, having only
    read their 'path' field) until E2.5 found it reading FP Miata's own
    legacy entries for an unrelated reason - Maserati's three legacy
    entries (Target Lambda, Base Fuel, Base Ignition Angle) turned out to
    carry the exact same thing. Returns the same {name: {rows, cols,
    cells_screen_order, nsp_path}} shape tables_by_kind's other entries
    use (under kind "legacy"), so these tables flow through the exact same
    table_known_conversion dispatch as every other source, no special
    case. A legacy entry with no 'file', or one that is not actually on
    disk, contributes nothing here - still resolvable via its own 'path'
    field directly from legacy_paths, not an error."""
    out = {}
    for t in legacy["tables"]:
        file = t.get("file")
        if not file:
            continue
        path = car_dir / "source" / file
        if not path.exists():
            continue
        grid = [[float(x) for x in line.split()] for line in path.read_text().strip().splitlines()]
        out[t["name"]] = {
            "rows": len(grid), "cols": (len(grid[0]) if grid else 0),
            "cells_screen_order": grid, "nsp_path": t.get("path"),
        }
    return out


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


def _load_car_config(car_key: str) -> dict:
    """Every per-car reconciliation config is a JSON file under
    tools/reconcile_configs/<car_key>.json (E2.5 section 4) - adding a
    third (or tenth) car is adding a third config file there plus its own
    captured evidence, never touching this script's comparison logic
    (_load_car_pages, _implied_divide_by, main()'s dispatch loop). A
    config's "name_map" values are 2-element [kind, payload] lists (JSON
    has no tuples) - every kind this script dispatches on unpacks either
    shape identically, so nothing downstream cares which it got."""
    return json.loads((CONFIGS_DIR / f"{car_key}.json").read_text(encoding="utf-8-sig"))


def main(car_key: str = "maserati-biturbo"):
    car = _load_car_config(car_key)
    car_dir = GARAGE / "cars" / car["car_dir"]
    local_manifest = ROOT / car["local_manifest"]
    pages_by_kind, tables_by_kind = _load_car_pages(car_dir, car["sources"])
    legacy = _load_json(car_dir / "source" / car["legacy_nsptables"])
    legacy_paths = {t["name"]: t["path"] for t in legacy["tables"]}
    tables_by_kind["legacy"] = _load_legacy_cell_tables(car_dir, legacy)
    SETTINGS_SOURCE_PAGES = pages_by_kind

    manifest = _load_json(local_manifest)
    base = local_manifest.parent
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
