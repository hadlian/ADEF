"""Shim over Garage's parsers/maxxecu_save.py (MaxxECU .MaxxECU-save), unmodified.

Levels:
  settings - named ECU settings (parser's `settings` dict), provenance
             "named". Independent denominator (E-1): a second, parser-free
             count of <ECUSettingsItem> elements straight off the raw XML,
             NOT the parser's dict size - if settings share a name, the
             dict count is lower than the element count and this adapter
             reports the gap rather than hiding it inside one number.
  tables   - DynamicTable elements, cell-level, provenance "named".
             Independent denominator: a raw count of <DynamicTable> elements.

The unit serial is read by the parser and is NEVER placed in a canonical
item, an id, or a warning string (T10).
"""
from __future__ import annotations

import pathlib
import sys
import xml.etree.ElementTree as ET

_GARAGE = pathlib.Path(__file__).parents[2] / "vendor" / "garage-snapshot"
if str(_GARAGE) not in sys.path:
    sys.path.insert(0, str(_GARAGE))

from parsers import maxxecu_save as _mx  # noqa: E402

from adef.core.envelope import CanonicalItem, build_envelope, sha256_hex
from adef.core.registry import AdapterManifest, register

ADAPTER_ID = "maxxecu-save-shim"
ADAPTER_VERSION = "0.1.0"


def detect(path: str) -> bool:
    return pathlib.Path(path).suffix.lower() == ".maxxecu-save" or \
        pathlib.Path(path).name.lower().endswith(".maxxecu-save")


def _independent_counts(path):
    """Count elements by a second, parser-free walk of the raw XML tree -
    the "generic XML node count made without the parser's mapping" the E1
    proposal calls for (section 4.4 / E-1)."""
    root = ET.fromstring(_mx.read_text(pathlib.Path(path)))
    n_settings = sum(1 for _ in root.iter("ECUSettingsItem"))
    n_tables = sum(1 for _ in root.iter("DynamicTable"))
    return n_settings, n_tables


def extract(path: str):
    parsed = _mx.parse(path)
    warnings: list[str] = []
    items: list[CanonicalItem] = []

    for name, value in parsed["settings"].items():
        items.append(CanonicalItem(
            id=f"setting/{name}", level="settings", kind="setting",
            provenance="named", value=value))
    if parsed["undefined"]:
        warnings.append(
            f"{len(parsed['undefined'])} settings have no current MTune "
            f"definition (read anyway, value preserved): "
            + ", ".join(sorted(parsed["undefined"])[:5]) +
            (" ..." if len(parsed["undefined"]) > 5 else ""))

    ok_tables = 0
    for t in parsed["tables"]:
        if not t["shape_ok"]:
            warnings.append(f"table {t['name']}: declared shape does not "
                             f"match the row data read")
            continue
        ok_tables += 1
        for r, row in enumerate(t["rows"]):
            for c, v in enumerate(row):
                items.append(CanonicalItem(
                    id=f"table/{t['name']}/y{r}/x{c}", level="tables",
                    kind="table-cell", provenance="named", value=v))
        for axis_name, axis in t["axes"].items():
            for i, v in enumerate(axis["values"]):
                items.append(CanonicalItem(
                    id=f"table/{t['name']}/axis/{axis_name}/{i}",
                    level="tables", kind="axis-site", provenance="named",
                    value=v, meta={"source": axis["source"],
                                   "step": axis["step"]}))
        # Table-level metadata no single cell or axis site carries.
        items.append(CanonicalItem(
            id=f"table/{t['name']}/meta", level="tables", kind="table-meta",
            provenance="named", value=None,
            meta={"settingsBits": t["settings_bits"]}))

    n_settings_independent, n_tables_independent = _independent_counts(path)
    n_settings_extracted = len(parsed["settings"])
    if n_settings_independent != n_settings_extracted:
        warnings.append(
            f"independent XML count found {n_settings_independent} "
            f"<ECUSettingsItem> elements but the parser's settings dict "
            f"holds {n_settings_extracted} names (E-1: duplicate names "
            f"collapse in the dict, or the independent count restates the "
            f"parser - see REPORT.md)")

    level_counts = {
        "settings": {
            "expected": n_settings_independent,
            "extracted": n_settings_extracted,
            "unknown": max(0, n_settings_independent - n_settings_extracted),
        },
        "tables": {
            "expected": n_tables_independent,
            "extracted": ok_tables,
            "unknown": n_tables_independent - ok_tables,
        },
    }
    return items, level_counts, warnings, None


def run(path: str) -> dict:
    items, level_counts, warnings, verification = extract(path)
    data = pathlib.Path(path).read_bytes()
    return build_envelope(ADAPTER_ID, ADAPTER_VERSION,
                           sha256_hex(data), items, level_counts, warnings,
                           verification=verification)


register(AdapterManifest(
    adapter_id=ADAPTER_ID, adapter_version=ADAPTER_VERSION,
    formats=(".maxxecu-save",), method="native-parser", read_only=True,
    detect=detect, extract=extract))
