"""Haltech NSP, application-driven: scalar settings, enumerations and
checkboxes read directly off NSP's own UI via Windows UI Automation -
no clipboard copy at all (ADEF E2.3 continuation).

THIS IS A DIFFERENT CAPABILITY FROM haltech_nsp_adapter.py (the table
adapter). That one reads a table's right-click "Copy Entire Table" clipboard
text; tables are the only NSP control this project found a clipboard-copy
command for. A non-table settings page - a plain Edit field, a ComboBox
enumeration, a CheckBox - has no such command, but (REPORT.md sec15.2)
needs none: `Edit.ValuePattern.Value` is the field's current text,
`ComboBox.ValuePattern.Value` is ALREADY the resolved display string (not a
numeric code needing a separate units/legend cross-reference the way a
table's TableUnits/AxisChannel values do), and `CheckBox.TogglePattern`
exposes its boolean state directly. No mouse click, no right-click menu, no
clipboard - this adapter's evidence is a plain UI-Automation property read,
captured by `tools/haltech_nsp_capture/Capture-NspScalarPage.ps1` into a
small JSON snapshot this module parses.

ONE REAL CAVEAT FOUND THIS PASS, NOT PAPERED OVER: NSP's "Lambda
Corrections" page LOOKS like a two-option radio-button choice ("Generic
Correction" / "Fuel Comp Correction", one visibly filled in a screenshot),
but at the UI Automation layer both options report as `ControlType.CheckBox`
with `TogglePattern.ToggleState == Off` - the visual selection is NOT
faithfully exposed via `ToggleState` the way `ComboBox.ValuePattern` DOES
faithfully expose "Engine Type" = "Piston 4 Stroke". This adapter therefore
captures a CheckBox's raw `ToggleState` as read (On/Off/Indeterminate) and
makes no claim that it matches what a screenshot would show - a real,
reported limitation of this control type, not a silent gap. (No table/
config page with fields that appear or disappear based on another value's
state - a genuinely CONDITIONAL page - was found and inspected this pass;
see ENGINEERING_BACKLOG.md.)

NO INDEPENDENT DENOMINATOR EXISTS for how many scalar/enum/checkbox fields
a given NSP page - or the whole calibration - actually has (no F4-equivalent
function list was found for this, unlike haltech_nsp_adapter.py's
"calibration" level, which has map-ids.json to compare against). The
"fields" coverage level below therefore reports `expected: None` honestly
(envelope.py's own convention for "no known total"), not a number invented
to make a percentage look complete.

The one car that matters for privacy: nothing here ever reads the car's
name, serial, VIN field contents, or any owner-identifying string - a
snapshot's "page" text and each field's "label" are Haltech's own generic
UI strings (identical across every Elite 750), and a field's "value" is a
calibration number/enum choice/flag, the same category of data
haltech_nsp_adapter.py already extracts from tables. The manifest and its
snapshot files live in `local/` (git-ignored), same as the table adapter's
evidence, never in a canonical item.
"""
from __future__ import annotations

import json
import pathlib

from adef.core.envelope import CanonicalItem, build_envelope, sha256_hex
from adef.core.registry import AdapterManifest, register

ADAPTER_ID = "haltech-nsp-scalar-page-shim"
ADAPTER_VERSION = "0.1.0"

#: NSP control types this adapter knows how to turn into a CanonicalItem
#: `kind`, and how to read a value out of the field a capture script wrote.
#: An unrecognised controlType is a hard error (refuses to guess), not a
#: silent "unknown" item - Capture-NspScalarPage.ps1 only ever emits these
#: three today.
_KIND_BY_CONTROL_TYPE = {"Edit": "scalar", "ComboBox": "enum", "CheckBox": "checkbox"}


def detect(path: str) -> bool:
    p = pathlib.Path(path)
    if p.suffix.lower() != ".json":
        return False
    try:
        return json.loads(p.read_text(encoding="utf-8-sig")).get("format") \
            == "haltech_nsp_scalar_pages"
    except (OSError, ValueError):
        return False


def _load_manifest(path: pathlib.Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    if d.get("format") != "haltech_nsp_scalar_pages":
        raise ValueError("not a haltech_nsp_scalar_pages manifest")
    return d


def _companion_paths(path: pathlib.Path, m: dict) -> list[tuple[str, pathlib.Path]]:
    """Mirrors haltech_nsp_adapter.py's own _companion_paths: every snapshot
    file this manifest names, labelled by its own declared "file" text, not
    by path arithmetic (kept consistent with the table adapter's identity()
    rationale, even though every snapshot here happens to be co-located with
    its manifest so far)."""
    base = path.parent
    return [(p["file"], base / p["file"]) for p in m["pages"]]


def identity(path: str) -> str:
    """Same rationale as haltech_nsp_adapter.identity(): the manifest bytes
    PLUS every snapshot file it points at, so run_slice.py's dedup/output
    path changes if a page is re-captured, even though the manifest's own
    bytes might not change."""
    p = pathlib.Path(path)
    m = _load_manifest(p)
    parts = [("manifest", sha256_hex(p.read_bytes()))]
    for label, cp in _companion_paths(p, m):
        if cp.exists():
            parts.append((label, sha256_hex(cp.read_bytes())))
    parts.sort()
    combined = "\n".join(f"{label}:{digest}" for label, digest in parts)
    return sha256_hex(combined.encode("utf-8"))


def _parse_snapshot(text: str) -> dict:
    d = json.loads(text)
    if d.get("format") != "haltech_nsp_scalar_page_snapshot":
        raise ValueError("not a haltech_nsp_scalar_page_snapshot file")
    if "page" not in d or "fields" not in d:
        raise ValueError("snapshot missing 'page' or 'fields'")
    for f in d["fields"]:
        if "label" not in f or not f["label"].strip():
            raise ValueError("a field is missing a non-empty 'label'")
        if f.get("controlType") not in _KIND_BY_CONTROL_TYPE:
            raise ValueError(f"field {f.get('label')!r}: unrecognised "
                              f"controlType {f.get('controlType')!r}")
    return d


def extract(path: str):
    path = pathlib.Path(path)
    m = _load_manifest(path)
    base = path.parent

    items: list[CanonicalItem] = []
    warnings: list[str] = []
    level_counts = {
        "pages": {"expected": len(m["pages"]), "extracted": 0, "unknown": 0},
        # No independent catalog of NSP's scalar/enum/checkbox fields exists
        # (unlike haltech_nsp_adapter.py's map-ids.json-backed "calibration"
        # level) - expected=None is the honest "no known denominator",
        # envelope.py's own convention, not an invented total.
        "fields": {"expected": None, "extracted": 0, "unknown": 0},
    }

    for page_entry in m["pages"]:
        name = page_entry["name"]
        snap_path = base / page_entry["file"]
        try:
            snapshot = _parse_snapshot(snap_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            warnings.append(f"{name}: could not read snapshot ({e})")
            level_counts["pages"]["unknown"] += 1
            continue

        level_counts["pages"]["extracted"] += 1
        for f in snapshot["fields"]:
            control_type = f["controlType"]
            kind = _KIND_BY_CONTROL_TYPE[control_type]
            if control_type == "CheckBox":
                value = {"controlType": control_type, "toggleStateRaw": f.get("toggleState"),
                          "note": "ToggleState is not confirmed to faithfully reflect a "
                                  "custom-drawn radio-style control's visual selection - "
                                  "see this module's docstring (Lambda Corrections finding)."}
            else:
                raw = f.get("value")
                numeric = None
                if raw is not None:
                    try:
                        numeric = float(raw)
                    except (TypeError, ValueError):
                        numeric = None
                value = {"controlType": control_type, "valueRaw": raw, "valueNumeric": numeric}
            items.append(CanonicalItem(
                id=f"scalarpage/{name}/{f['label']}", level="fields", kind=kind,
                provenance="named", value=value,
            ))
            level_counts["fields"]["extracted"] += 1

    return items, level_counts, warnings, None


def run(path: str) -> dict:
    items, level_counts, warnings, verification = extract(path)
    data = pathlib.Path(path).read_bytes()
    return build_envelope(ADAPTER_ID, ADAPTER_VERSION,
                           sha256_hex(data), items, level_counts, warnings,
                           verification=verification)


register(AdapterManifest(
    adapter_id=ADAPTER_ID, adapter_version=ADAPTER_VERSION,
    formats=(".json",), method="application-driven (NSP UI Automation, no clipboard)",
    read_only=True, detect=detect, extract=extract, identity=identity))
