"""Haltech NSP, application-driven: channel-list ("ListBox"/ListItem-in-
Table) pages read directly off NSP's own UI via Windows UI Automation - no
clipboard copy, same approach as haltech_nsp_scalar_adapter.py (ADEF E2.5,
2026-12-08 instruction, priority 1: "Integrate the new ListBox extraction
capability into the production capture workflow and canonical output, with
regression tests").

THIS IS A DIFFERENT CAPABILITY FROM BOTH OTHER NSP ADAPTERS. The table
adapter (haltech_nsp_adapter.py) reads a calibration table's right-click
"Copy Entire Table" clipboard text. The scalar adapter
(haltech_nsp_scalar_adapter.py) reads a single Edit/ComboBox/CheckBox
field's current value. Neither applies to NSP's Datalog page: its channel
lists (e.g. "Available Channels" / "Channels in Group 1/2/3") have no
right-click copy command and are not single-value fields - they are
multi-item selections, and (per Capture-NspListBoxes.ps1's own docstring
and the probes that preceded it - Probe-NspControlTypes.ps1,
Probe-NspListItemParents.ps1, Probe-NspListLabels.ps1, none superseded or
removed) NSP exposes no `ControlType.List` anywhere in its automation tree:
each selectable row is a bare `ControlType.ListItem` whose real parent is
an UNNAMED `ControlType.Table`. This adapter's evidence is therefore a
group of ListItem names, as captured by Capture-NspListBoxes.ps1 into a
small JSON snapshot this module parses - the production counterpart to the
diagnostic-only script of the same name from the prior pass.

LABELLING IS A DOCUMENTED HEURISTIC, NOT A DISCOVERED NAME. NSP's own
on-screen group headers ("Available Channels", "Channels in Group N") are
NOT independently reachable as named UI Automation Text elements
(Probe-NspListLabels.ps1 found only the "N / 20 Channels" counters and an
unrelated note string - never the header text itself). Capture-
NspListBoxes.ps1 labels each group by on-screen left-to-right POSITION
(leftmost = "Available Channels", the rest "Channels in Group 1", "Channels
in Group 2", ... in X order) and records this as `labelMethod: "position"`
in its own output. This adapter carries that label and labelMethod straight
through into each CanonicalItem's value, rather than presenting a
positional guess as if NSP itself had named the group - a caller doing
field-label attribution (E2.5 priority 4) should treat `label` as this
project's own inference, cross-checked (not proven) by `countLabel`, the
nearest on-screen "N / M Channels" counter text, which is independently
reachable and should agree with `count` for the same group.

NO INDEPENDENT DENOMINATOR EXISTS for how many list-group pages a given NSP
calibration has (same honest gap as the scalar adapter's "fields" level,
for the same reason - no F4-equivalent catalog of ListBox-bearing pages was
found). The "groups" coverage level below therefore reports `expected:
None`, envelope.py's own convention for "no known total", not an invented
number.

A group with zero items (e.g. NSP's own "Group 2"/"Group 3", each reported
on-screen as "0 / 20 Channels") produces no ListItem at all and so cannot
appear in a capture - Capture-NspListBoxes.ps1's own docstring says so, and
this adapter does not invent an empty group to paper over that; a caller
wanting to assert an expected channel COUNT of zero should compare against
NSP's own "N / M Channels" settings text (already captured in Garage's
plain `nsp-datalog.json` transcription for FP Miata), not against this
adapter's item list, which only ever lists what has at least one member.

The one car that matters for privacy: nothing here ever reads the car's
name, serial, VIN field contents, or any owner-identifying string - a
snapshot's "page" text and each group's `label`/`items` are Haltech's own
generic channel names (identical across every Elite 1000/750 running the
same firmware), the same category of data the other two NSP adapters
already extract. The manifest and its snapshot files live in `local/`
(git-ignored), same as the other two adapters' evidence, never in a
canonical item.
"""
from __future__ import annotations

import json
import pathlib

from adef.core.envelope import CanonicalItem, build_envelope, sha256_hex
from adef.core.registry import AdapterManifest, register

ADAPTER_ID = "haltech-nsp-listbox-shim"
ADAPTER_VERSION = "0.1.0"


def detect(path: str) -> bool:
    p = pathlib.Path(path)
    if p.suffix.lower() != ".json":
        return False
    try:
        return json.loads(p.read_text(encoding="utf-8-sig")).get("format") \
            == "haltech_nsp_listbox_pages"
    except (OSError, ValueError):
        return False


def _load_manifest(path: pathlib.Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    if d.get("format") != "haltech_nsp_listbox_pages":
        raise ValueError("not a haltech_nsp_listbox_pages manifest")
    return d


def _companion_paths(path: pathlib.Path, m: dict) -> list[tuple[str, pathlib.Path]]:
    """Mirrors haltech_nsp_scalar_adapter.py's own _companion_paths: every
    snapshot file this manifest names, labelled by its own declared "file"
    text, not by path arithmetic."""
    base = path.parent
    return [(p["file"], base / p["file"]) for p in m["pages"]]


def identity(path: str) -> str:
    """Same rationale as the other two NSP adapters' identity(): the
    manifest bytes PLUS every snapshot file it points at, so run_slice.py's
    dedup/output path changes if a page is re-captured, even though the
    manifest's own bytes might not change."""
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
    if d.get("format") != "haltech_nsp_listbox_snapshot":
        raise ValueError("not a haltech_nsp_listbox_snapshot file")
    if "page" not in d or "groups" not in d:
        raise ValueError("snapshot missing 'page' or 'groups'")
    for g in d["groups"]:
        if "label" not in g or not g["label"].strip():
            raise ValueError("a group is missing a non-empty 'label'")
        if "items" not in g or not isinstance(g["items"], list) or not g["items"]:
            raise ValueError(f"group {g.get('label')!r}: missing or empty 'items'")
        for it in g["items"]:
            if not isinstance(it, str) or not it.strip():
                raise ValueError(f"group {g.get('label')!r}: an item name is empty")
    return d


def extract(path: str):
    path = pathlib.Path(path)
    m = _load_manifest(path)
    base = path.parent

    items: list[CanonicalItem] = []
    warnings: list[str] = []
    level_counts = {
        "pages": {"expected": len(m["pages"]), "extracted": 0, "unknown": 0},
        # No independent catalog of NSP's ListBox-bearing pages exists
        # (same honest gap as the scalar adapter's "fields" level) -
        # expected=None is the known convention for "no known denominator".
        "groups": {"expected": None, "extracted": 0, "unknown": 0},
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
        for g in snapshot["groups"]:
            count = len(g["items"])
            count_label = g.get("countLabel")
            count_label_agrees = None
            if count_label:
                try:
                    reported = int(count_label.split("/")[0].strip())
                    count_label_agrees = (reported == count)
                except (ValueError, IndexError):
                    count_label_agrees = None
            value = {
                "label": g["label"],
                "labelMethod": g.get("labelMethod", "unknown"),
                "x": g.get("x"),
                "count": count,
                "countLabel": count_label,
                "countLabelAgrees": count_label_agrees,
                "items": g["items"],
            }
            items.append(CanonicalItem(
                id=f"listboxpage/{name}/{g['label']}", level="groups", kind="list",
                provenance="named", value=value,
            ))
            level_counts["groups"]["extracted"] += 1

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
