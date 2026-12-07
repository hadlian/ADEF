"""Shim over Garage's parsers/hp_tuners_htt.py (HP Tuners .htt template),
unmodified.

Deliberately keeps the parser's own refusal to bind the names CSV to
records: a `catalog` level is reported with its structural count (how many
names VCM Editor exported) but `extracted: 0` always, because no name is
ever joined to a parameter_id by this adapter or the parser it wraps. This
is the sharpest case in this slice of "structural coverage" (310 names
exist) versus "actual extraction coverage" (0 of them are bound) - see
REPORT.md.

enumerations/scalars/tables are provenance "typed-unknown": a parameter_id
is a stable numeric identity, never a semantic name, so these are typed and
addressable but not named.
"""
from __future__ import annotations

import pathlib
import sys

_GARAGE = pathlib.Path(__file__).parents[2] / "vendor" / "garage-snapshot"
if str(_GARAGE) not in sys.path:
    sys.path.insert(0, str(_GARAGE))

from parsers import hp_tuners_htt as _htt  # noqa: E402

from adef.core.envelope import CanonicalItem, build_envelope, sha256_hex
from adef.core.registry import AdapterManifest, register

ADAPTER_ID = "hp-tuners-htt-shim"
ADAPTER_VERSION = "0.1.0"


def detect(path: str) -> bool:
    return pathlib.Path(path).suffix.lower() == ".htt"


def _sibling_names_csv(path: pathlib.Path) -> pathlib.Path | None:
    """VCM Editor's convention on this corpus: `<stem>-names.csv` beside the
    `.htt`. Kept inside the adapter (not the orchestrator) so the generic
    registry dispatch (`extract(path)`, one argument) never needs to know
    this format has a companion file at all - see REPORT.md item 5."""
    candidate = path.with_name(path.stem + "-names.csv")
    return candidate if candidate.exists() else None


def extract(path: str):
    path = pathlib.Path(path)
    names_csv = _sibling_names_csv(path)
    parsed = _htt.parse(path, names_csv=str(names_csv) if names_csv else None)
    warnings: list[str] = []
    items: list[CanonicalItem] = []

    for e in parsed["enumerations"]:
        items.append(CanonicalItem(
            id=f"enum/{e['parameter_id']}", level="enumerations",
            kind="enumeration", provenance="typed-unknown", value=e["value"]))
    for s in parsed["scalars"]:
        items.append(CanonicalItem(
            id=f"scalar/{s['parameter_id']}", level="scalars",
            kind="scalar", provenance="typed-unknown", value=s["value"],
            meta={"encodingCode": s["encoding_code"]}))
    for t in parsed["tables"]:
        items.append(CanonicalItem(
            id=f"table/{t['parameter_id']}", level="tables",
            kind="table", provenance="typed-unknown", value=t["rows"],
            meta={"textLength": t["text_length"], "fileOffset": t["file_offset"]}))
        # The exact raw TSV text, alongside the parsed rows: `rows` is a
        # deterministic function of `text`, but keeping both means a round
        # trip can be checked against the parser's un-reinterpreted output,
        # not only against its own parsing of itself.
        items.append(CanonicalItem(
            id=f"table-text/{t['parameter_id']}", level="tables",
            kind="table-raw-text", provenance="typed-unknown", value=t["text"]))

    items.append(CanonicalItem(
        id="file/header", level="file-metadata", kind="header-words",
        provenance="typed-unknown", value=parsed["header_u32le_unknown"],
        meta={"magic": parsed["magic"]}))

    post = parsed["post_table"]
    post_extracted = 1 if post["status"] == "standard" else 0
    items.append(CanonicalItem(
        id="file/trailer", level="file-metadata", kind="trailer",
        provenance="named" if post_extracted else "typed-unknown",
        value=post["raw_hex"],
        meta={k: v for k, v in post.items() if k != "raw_hex"}))
    if post_extracted == 0:
        warnings.append(f"post-table trailer not the standard pattern: "
                         f"{post['status']} ({post['unmapped_entries']} entries)")

    catalog = parsed["parameter_catalog"]
    catalog_count = catalog["count"] if catalog else 0
    if catalog:
        warnings.append(
            f"parameter catalog has {catalog_count} rows; {catalog['binding_status']}"
            f" ({catalog['reason']})")

    level_counts = {
        "enumerations": {"expected": parsed["counts"]["enumerations"],
                          "extracted": len(parsed["enumerations"]), "unknown": 0},
        "scalars": {"expected": parsed["counts"]["scalars"],
                    "extracted": len(parsed["scalars"]), "unknown": 0},
        "tables": {"expected": parsed["counts"]["tables"],
                   "extracted": len(parsed["tables"]), "unknown": 0},
        "post-table": {"expected": 1, "extracted": post_extracted,
                        "unknown": 1 - post_extracted},
        # Structural coverage only: the catalog's own row count. extracted is
        # always 0 here - see module docstring. This level intentionally has
        # no items; a catalog row is not a canonical value, it is an unjoined
        # name string.
        "catalog": {"expected": catalog_count, "extracted": 0,
                    "unknown": catalog_count},
        "file-metadata": {"expected": 2, "extracted": 2, "unknown": 0},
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
    formats=(".htt",), method="native-parser", read_only=True,
    detect=detect, extract=extract))
