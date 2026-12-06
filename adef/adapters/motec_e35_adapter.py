"""Shim over Garage's parsers/motec_e35.py (MoTeC M800 .e35), unmodified.

Maps the parser's own structures to canonical items at three independent
levels:
  tables          - the 8 named calibration tables (read_tables), cell-level,
                    provenance "named".
  schema-records  - the mined structural schema (load_schema/read_block):
                    typed blocks with no semantic name, provenance
                    "typed-unknown". The 25 conflicts_anchor records are
                    reported as `unknown` at this level and never read:
                    the parser itself refuses them (they describe another
                    firmware's layout at the same offset), so promoting them
                    would be the adapter inventing certainty the parser does
                    not have.
  structure-bytes - the schema's own byte accounting (bytes_described /
                    file size), an independent, file-structure denominator
                    that does not call back into the two levels above.

Adds no table semantics the parser does not already provide; only mapping
and coverage wiring, per ADEF-C section 2.
"""
from __future__ import annotations

import pathlib
import sys

_GARAGE = pathlib.Path(__file__).parents[2] / "vendor" / "garage-snapshot"
if str(_GARAGE) not in sys.path:
    sys.path.insert(0, str(_GARAGE))

from parsers import motec_e35 as _e35  # noqa: E402  (Garage parser, unmodified)

from adef.core.envelope import CanonicalItem, build_envelope, sha256_hex
from adef.core.registry import AdapterManifest, register

ADAPTER_ID = "motec-e35-shim"
ADAPTER_VERSION = "0.1.0"


def detect(path: str) -> bool:
    return pathlib.Path(path).suffix.lower() == ".e35"


def extract(path: str):
    data = pathlib.Path(path).read_bytes()
    warnings: list[str] = []
    items: list[CanonicalItem] = []

    tables = _e35.read_tables(data)
    ok_tables = 0
    for name, t in tables.items():
        if t["rows"] and not t["warnings"]:
            ok_tables += 1
            for r, row in enumerate(t["rows"]):
                for c, v in enumerate(row):
                    items.append(CanonicalItem(
                        id=f"table/{name}/y{r}/x{c}", level="tables",
                        kind="table-cell", provenance="named",
                        value=v, unit=t.get("unit")))
        else:
            warnings.extend(f"table {name}: {w}" for w in t["warnings"])

    all_recs = _e35.load_schema(include_conflicts=True)
    clean_recs = [r for r in all_recs if not r.get("conflicts_anchor")]
    conflict_count = sum(1 for r in all_recs if r.get("conflicts_anchor"))
    bytes_described = 0
    for rec in clean_recs:
        block = _e35.read_block(data, rec)
        items.append(CanonicalItem(
            id=f"schema/0x{rec['e35']:05x}", level="schema-records",
            kind="typed-block", provenance="typed-unknown", value=block,
            unit=rec.get("unit")))
        bytes_described += rec["rows"] * rec["cols"] * rec["size"]

    level_counts = {
        "tables": {"expected": 8, "extracted": ok_tables,
                   "unknown": 8 - ok_tables},
        "schema-records": {"expected": len(all_recs), "extracted": len(clean_recs),
                            "unknown": conflict_count},
        "structure-bytes": {"expected": len(data), "extracted": bytes_described,
                             "unknown": len(data) - bytes_described},
    }
    return items, level_counts, warnings


def run(path: str) -> dict:
    items, level_counts, warnings = extract(path)
    data = pathlib.Path(path).read_bytes()
    return build_envelope(ADAPTER_ID, ADAPTER_VERSION,
                           sha256_hex(data), items, level_counts, warnings)


register(AdapterManifest(
    adapter_id=ADAPTER_ID, adapter_version=ADAPTER_VERSION,
    formats=(".e35",), method="native-parser", read_only=True,
    detect=detect, extract=extract))
