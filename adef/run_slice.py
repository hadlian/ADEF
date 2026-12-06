#!/usr/bin/env python3
"""Orchestrator: run every adapter on every target file, write canonical
JSON + run record under out/, and print a short line per file. Does not
touch any source file; every write goes to out/.

Every label this script prints or writes - console, output filename,
manifest.json - is the adapter id plus a SHA-256 prefix, never the source
filename or path. An earlier version printed and stored real paths here,
including two whose filenames carry a real person's name; T10 caught it.
This script no longer has a code path that can reproduce that leak.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

from adef.adapters import motec_e35_adapter as e35_a
from adef.adapters import maxxecu_adapter as mx_a
from adef.adapters import hp_tuners_htt_adapter as htt_a
from adef.adapters import motec_pdm_adapter as pdm_a
from adef.adapters import synthetic_adapter as syn_a
from adef.core.envelope import canonical_bytes

GARAGE = ROOT / "vendor" / "garage-snapshot"
OUT = ROOT / "out"

E35_DIR = GARAGE / "cars" / "z4" / "source"
MAXX_FILES = [
    GARAGE / "cars" / "porsche-914" / "source" / "2024-5-13.MaxxECU-save",
    GARAGE / "cars" / "porsche-914" / "source" / "tunes" / "2023-4-26 after dyno.MaxxECU-save",
]
HTT_FILE = GARAGE / "cars" / "c7-corvette" / "source" / "c7-corvette-torque-management.htt"
HTT_NAMES = GARAGE / "cars" / "c7-corvette" / "source" / "c7-corvette-torque-management-names.csv"
PDM_FILE = GARAGE / "cars" / "z4" / "source" / "BMW_Z4_18_2026_01_01_diff-pump_reverse.pdm"
SYNTH_FILE = ROOT / "fixtures" / "sample.synthwidget"


def _label(adapter_tag: str, path: pathlib.Path) -> tuple[str, str]:
    """(output stem, short sha prefix) - never the source filename."""
    h = hashlib.sha256(path.read_bytes()).hexdigest()
    return h[:16], h


def _write(envelope: dict, out_path: pathlib.Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(canonical_bytes(envelope))


def _process(adapter_tag: str, mod, path: pathlib.Path, manifest: list, **kw):
    stem, full_hash = _label(adapter_tag, path)
    env = mod.run(str(path), **kw)
    out_path = OUT / adapter_tag / (stem + ".json")
    _write(env, out_path)
    manifest.append({"adapter": adapter_tag, "sourceSha256": full_hash,
                      "outPath": str(out_path.relative_to(ROOT))})
    print(f"{adapter_tag:16s} sha256:{full_hash[:12]}... -> "
          f"{out_path.relative_to(ROOT)}")


def main():
    OUT.mkdir(exist_ok=True)
    manifest: list = []

    for p in sorted(E35_DIR.rglob("*.e35")):
        _process("motec-e35", e35_a, p, manifest)

    for p in MAXX_FILES:
        _process("maxxecu-save", mx_a, p, manifest)

    _process("hp-tuners-htt", htt_a, HTT_FILE, manifest, names_csv=str(HTT_NAMES))

    if PDM_FILE.exists():
        _process("motec-pdm", pdm_a, PDM_FILE, manifest)

    _process("synthetic", syn_a, SYNTH_FILE, manifest)

    (OUT / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\n{len(manifest)} files processed. Manifest: {OUT/'manifest.json'}")


if __name__ == "__main__":
    main()
