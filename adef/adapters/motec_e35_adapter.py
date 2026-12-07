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

# Content hashes of the 3 (of 20) committed tunes whose values are pinned
# against an independent source (a human reading ECU Manager's own screen;
# see parsers/test_e35.py and REPORT.md section 4). Identified by hash, not
# filename - one of the three files involved has a filename with a real
# person's name. This is the ONLY place in this slice that claims
# independent verification, and only for these three exact files.
_INDEPENDENTLY_VERIFIED_SHA256 = {
    "04d8db754b04c231a89a3aa4cd343f82428e274c421a687dfd065dd818417997",  # baseline
    "5870ee52549f4bc93f7dfa6f55bc7ce8d8f52bf4a3cfe78750c4cbb4cb552dfd",  # factory (Start.e35)
    "9afdc979e910b47a35ceac0433764fee6fd2c8482bb19c23817e18aeba7365ac",  # 4.0-litre tune
}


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
            # Axis sites: without these, a cell's (row, col) index is
            # meaningless to a consumer - the RPM/load value at each site
            # is itself extracted engineering data, not incidental.
            for axis_label in ("x", "y"):
                axis = t[axis_label]
                for i, v in enumerate(axis["values"]):
                    items.append(CanonicalItem(
                        id=f"table/{name}/axis/{axis_label}/{i}",
                        level="tables", kind="axis-site", provenance="named",
                        value=v, meta={"axisName": axis["name"],
                                       "source": axis["source"]}))
            # Table-level metadata the parser carries but no single cell or
            # axis site does: scale and the map's own confirmed/status flag.
            items.append(CanonicalItem(
                id=f"table/{name}/meta", level="tables", kind="table-meta",
                provenance="named", value=None,
                meta={"scale": t.get("scale"), "status": t.get("status"),
                      "xAxisName": t["x"]["name"], "yAxisName": t["y"]["name"]}))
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
            meta={"scale": rec["scale"], "rows": rec["rows"],
                  "cols": rec["cols"], "cellSizeBytes": rec["size"]}))
        bytes_described += rec["rows"] * rec["cols"] * rec["size"]

    level_counts = {
        "tables": {"expected": 8, "extracted": ok_tables,
                   "unknown": 8 - ok_tables},
        "schema-records": {"expected": len(all_recs), "extracted": len(clean_recs),
                            "unknown": conflict_count},
        "structure-bytes": {"expected": len(data), "extracted": bytes_described,
                             "unknown": len(data) - bytes_described},
    }

    digest = sha256_hex(data)
    verification = None
    if digest in _INDEPENDENTLY_VERIFIED_SHA256:
        verification = {
            "scope": "independently-verified-sample",
            "note": "Specific cell values on this file were checked against "
                    "a human reading ECU Manager's own screen (screenshot "
                    "anchors in parsers/test_e35.py), not just re-derived "
                    "from the same parser code.",
        }
    return items, level_counts, warnings, verification


def run(path: str) -> dict:
    items, level_counts, warnings, verification = extract(path)
    data = pathlib.Path(path).read_bytes()
    return build_envelope(ADAPTER_ID, ADAPTER_VERSION,
                           sha256_hex(data), items, level_counts, warnings,
                           verification=verification)


register(AdapterManifest(
    adapter_id=ADAPTER_ID, adapter_version=ADAPTER_VERSION,
    formats=(".e35",), method="native-parser", read_only=True,
    detect=detect, extract=extract))
