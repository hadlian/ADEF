"""Shim over Garage's parsers/motec_pdm.py (MoTeC PDM .pdm config), unmodified.

Optional fourth adapter (E1 proposal section 3, "Optional fourth"). PDM is
fully-documented structured XML - the clean case, like MaxxECU - so the
"independent" counts here are honest about being weaker evidence than
MaxxECU's: both this adapter and the parser walk the same XML with
`ElementTree.iter`, so a matching count mostly shows internal consistency,
not a second, differently-sourced oracle. Reported as such, not hidden.

The device serial is read by the parser and is NEVER emitted.
"""
from __future__ import annotations

import pathlib
import sys
import xml.etree.ElementTree as ET

_GARAGE = pathlib.Path(__file__).parents[2] / "vendor" / "garage-snapshot"
if str(_GARAGE) not in sys.path:
    sys.path.insert(0, str(_GARAGE))

from parsers import motec_pdm as _pdm  # noqa: E402

from adef.core.envelope import CanonicalItem, build_envelope, sha256_hex
from adef.core.registry import AdapterManifest, register

ADAPTER_ID = "motec-pdm-shim"
ADAPTER_VERSION = "0.1.0"


def detect(path: str) -> bool:
    return pathlib.Path(path).suffix.lower() == ".pdm"


def _independent_counts(path):
    root = ET.parse(path).getroot()
    return {
        "inputs": sum(1 for _ in root.iter("InputPin")),
        "outputs": sum(1 for _ in root.iter("OutputPin")),
        "can-tx": sum(1 for _ in root.find("CANOutputs").iter("CANMessage")),
        "keypads": sum(1 for _ in root.iter("Keypad")),
    }


def extract(path: str):
    parsed = _pdm.parse_pdm(path)
    warnings = ["device serial read by the parser; withheld from every "
                "canonical item, id and warning (T10)"]
    items: list[CanonicalItem] = []

    for p in parsed["inputs"]:
        items.append(CanonicalItem(
            id=f"input/pin{p['pin']}", level="inputs", kind="input-pin",
            provenance="named", value=p["name"]))
    for p in parsed["outputs"]:
        value = {k: v for k, v in p.items() if k != "pin"}
        items.append(CanonicalItem(
            id=f"output/pin{p['pin']}", level="outputs", kind="output-pin",
            provenance="named", value=value))
    for i, c in enumerate(parsed["conditions"]):
        items.append(CanonicalItem(
            id=f"condition/{i}", level="conditions", kind="condition",
            provenance="named", value=c))
    for c in parsed["can_rx_ids"]:
        items.append(CanonicalItem(
            id=f"can-rx-id/{c['slot']}", level="can-rx-ids",
            kind="can-id-slot", provenance="named", value=c))
    for i, c in enumerate(parsed["can_rx"]):
        items.append(CanonicalItem(
            id=f"can-rx/{i}", level="can-rx", kind="can-input",
            provenance="named", value=c))
    for c in parsed["can_tx"]:
        items.append(CanonicalItem(
            id=f"can-tx/{c['name']}", level="can-tx", kind="can-message",
            provenance="named", value=c))
    for i, k in enumerate(parsed["keypads"]):
        items.append(CanonicalItem(
            id=f"keypad/{i}", level="keypads", kind="keypad",
            provenance="named", value=k))
    items.append(CanonicalItem(
        id="can-std/0", level="can-std", kind="standard-messages",
        provenance="named", value=parsed["std"]))
    items.append(CanonicalItem(
        id="device/pdmtype", level="device-info", kind="device-type",
        provenance="named", value=parsed["pdmtype"]))
    items.append(CanonicalItem(
        id="device/used-operators", level="device-info",
        kind="operator-set", provenance="named",
        value=sorted(parsed["used_operators"])))

    indep = _independent_counts(path)
    level_counts = {
        "inputs": {"expected": indep["inputs"], "extracted": len(parsed["inputs"]),
                   "unknown": indep["inputs"] - len(parsed["inputs"])},
        "outputs": {"expected": indep["outputs"], "extracted": len(parsed["outputs"]),
                    "unknown": indep["outputs"] - len(parsed["outputs"])},
        "conditions": {"expected": None, "extracted": len(parsed["conditions"]),
                        "unknown": 0},
        "can-rx-ids": {"expected": None, "extracted": len(parsed["can_rx_ids"]),
                        "unknown": 0},
        "can-rx": {"expected": None, "extracted": len(parsed["can_rx"]), "unknown": 0},
        "can-tx": {"expected": indep["can-tx"], "extracted": len(parsed["can_tx"]),
                   "unknown": indep["can-tx"] - len(parsed["can_tx"])},
        "keypads": {"expected": indep["keypads"], "extracted": len(parsed["keypads"]),
                    "unknown": indep["keypads"] - len(parsed["keypads"])},
        "can-std": {"expected": 1, "extracted": 1, "unknown": 0},
        "device-info": {"expected": 2, "extracted": 2, "unknown": 0},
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
    formats=(".pdm",), method="native-parser", read_only=True,
    detect=detect, extract=extract))
