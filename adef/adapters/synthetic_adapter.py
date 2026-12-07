"""A fourth adapter for an INVENTED, non-automotive format, to demonstrate
that the core names no manufacturer and no format (T3). This is the only
adapter in the slice with no Garage parser behind it - the format and its
tiny reader are made up here, on purpose, so adding it costs zero core
changes. See tests/run_tests.py T3 and REPORT.md.

Format (`.synthwidget`, invented): a text file of
    WIDGETS=<n>
    widget <name> <value>        (n lines)
    DIALS=<m>
    dial <id> <value|?>          (m lines; "?" means unresolved)
"""
from __future__ import annotations

import pathlib

from adef.core.envelope import CanonicalItem, build_envelope, sha256_hex
from adef.core.registry import AdapterManifest, register

ADAPTER_ID = "synthetic-widget-shim"
ADAPTER_VERSION = "0.1.0"


def detect(path: str) -> bool:
    return pathlib.Path(path).suffix.lower() == ".synthwidget"


def _read(path):
    lines = pathlib.Path(path).read_text(encoding="utf-8").splitlines()
    i = 0
    n = int(lines[i].split("=")[1]); i += 1
    widgets = []
    for _ in range(n):
        _, name, value = lines[i].split(); widgets.append((name, float(value))); i += 1
    m = int(lines[i].split("=")[1]); i += 1
    dials = []
    for _ in range(m):
        _, did, value = lines[i].split(); dials.append((did, value)); i += 1
    return widgets, dials


def extract(path: str):
    widgets, dials = _read(path)
    items = [CanonicalItem(id=f"widget/{name}", level="widgets",
                            kind="widget-value", provenance="named", value=v)
             for name, v in widgets]
    resolved = [(d, v) for d, v in dials if v != "?"]
    for d, v in resolved:
        items.append(CanonicalItem(id=f"dial/{d}", level="dials",
                                    kind="dial-value", provenance="named",
                                    value=float(v)))
    level_counts = {
        "widgets": {"expected": len(widgets), "extracted": len(widgets), "unknown": 0},
        "dials": {"expected": len(dials), "extracted": len(resolved),
                  "unknown": len(dials) - len(resolved)},
    }
    return items, level_counts, [], None


def run(path: str) -> dict:
    items, level_counts, warnings, verification = extract(path)
    data = pathlib.Path(path).read_bytes()
    return build_envelope(ADAPTER_ID, ADAPTER_VERSION,
                           sha256_hex(data), items, level_counts, warnings,
                           verification=verification)


register(AdapterManifest(
    adapter_id=ADAPTER_ID, adapter_version=ADAPTER_VERSION,
    formats=(".synthwidget",), method="synthetic", read_only=True,
    detect=detect, extract=extract))
