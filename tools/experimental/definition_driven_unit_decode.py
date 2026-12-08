#!/usr/bin/env python3
"""EXPERIMENTAL, NOT PRODUCTION. See tools/experimental/README.md.

Demonstrates decoding a .copytable.txt capture's TableUnits code directly
from an externally-supplied NSP.UnitConversion.UnitType schema JSON (the
shape produced by Antigravity's R001 research, results/haltech_table_units.json
in its own separate workspace - never bundled with ADEF; see README.md in
this directory and REPORT.md's R001 section for why).

This script does not import, call, or modify adef/adapters/haltech_nsp_adapter.py.
It is a standalone proof of concept, not wired into run_slice.py or tests/run_tests.py.
"""
import argparse
import json
import re
import sys


def load_schema(schema_path):
    with open(schema_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    by_code = {}
    for entry in data["table_units"]:
        by_code[entry["code"]] = entry
    return by_code


def parse_table_units(copytable_path):
    with open(copytable_path, "r", encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"^TableUnits:\s*(-?\d+)\s*$", text, re.MULTILINE)
    if not m:
        raise ValueError(f"No 'TableUnits:' line found in {copytable_path}")
    return int(m.group(1))


def describe(entry):
    lines = [f"UnitType {entry['code']} = {entry['enum_name']!r} "
             f"(UnitsGroup: {entry['units_group_name']})"]
    for variant in entry["variants"]:
        lm = variant["linear_model"]
        divide_by = lm.get("implied_divide_by")
        divide_str = f"divide_by={divide_by}" if divide_by else \
            f"raw->eng via slope={lm['slope']}, intercept={lm['intercept']}"
        lines.append(
            f"  display '{variant['display_name']}' ({variant['short_unit']}): "
            f"{divide_str}"
        )
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--schema-path", required=True,
                     help="Path to a locally-held NSP.UnitConversion.UnitType "
                          "schema JSON (not shipped with ADEF - see README.md)")
    ap.add_argument("--copytable", required=True,
                     help="Path to an ADEF .copytable.txt capture to decode")
    args = ap.parse_args()

    by_code = load_schema(args.schema_path)
    table_units = parse_table_units(args.copytable)

    entry = by_code.get(table_units)
    if entry is None:
        print(f"TableUnits={table_units}: no matching UnitType in schema "
              f"(unexpected - schema should cover codes 0-120)", file=sys.stderr)
        sys.exit(1)

    print(f"Capture:     {args.copytable}")
    print(f"TableUnits:  {table_units}")
    print(describe(entry))


if __name__ == "__main__":
    main()
