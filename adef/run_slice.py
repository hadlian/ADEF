#!/usr/bin/env python3
"""Orchestrator: dispatch every target file through the generic adapter
registry (adef.core.registry), write canonical JSON + a manifest under out/.
Does not touch any source file; every write goes to out/.

Dispatch is generic (E1.1 item 5): this script never imports or branches on
a specific adapter module, and never calls a per-manufacturer code path.
It walks a flat list of candidate file paths, asks the registry which
adapter (if any) detects each one via registry.for_path(), and calls that
adapter's own extract(path) the same way no matter the format. The only
manufacturer-specific knowledge left here is WHICH files from the test
corpus to look at - that is corpus selection, not adapter dispatch; the
former HP Tuners names-CSV special case moved into the adapter itself
(_sibling_names_csv in hp_tuners_htt_adapter.py) so even that is gone from
here.

Every label this script prints or writes - console, output filename,
manifest.json - is the adapter id plus a SHA-256 prefix, never the source
filename or path. An earlier version printed and stored real paths here,
including two whose filenames carry a real person's name; T10 caught it.
This script no longer has a code path that can reproduce that leak.

Output accounting (E1.1 item 7): a file processed more than once, or two
source files that happen to be byte-identical, hash to the same
sourceSha256 and so would write the same out/<adapter>/<hash>.json path.
"files processed" (every candidate path attempted), "unique content
hashes" (distinct sourceSha256 values seen) and "output files written"
(distinct JSON files actually created on disk this run) are three
different numbers, kept distinct in the manifest and the printed summary
rather than collapsed into one "N files" count.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

import adef.adapters  # noqa: E402,F401  (import-for-side-effect: registers every adapter)
from adef.core import registry  # noqa: E402
from adef.core.envelope import build_envelope, canonical_bytes, sha256_hex  # noqa: E402

GARAGE = ROOT / "vendor" / "garage-snapshot"
OUT = ROOT / "out"

# Corpus selection only - WHICH files exist to feed in, not adapter
# dispatch. Every path below, whatever its format, goes through the same
# _process() call below, which asks the registry what adapter handles it.
E35_DIR = GARAGE / "cars" / "z4" / "source"
MAXX_FILES = [
    GARAGE / "cars" / "porsche-914" / "source" / "2024-5-13.MaxxECU-save",
    GARAGE / "cars" / "porsche-914" / "source" / "tunes" / "2023-4-26 after dyno.MaxxECU-save",
]
HTT_FILE = GARAGE / "cars" / "c7-corvette" / "source" / "c7-corvette-torque-management.htt"
PDM_FILE = GARAGE / "cars" / "z4" / "source" / "BMW_Z4_18_2026_01_01_diff-pump_reverse.pdm"
SYNTH_FILE = ROOT / "fixtures" / "sample.synthwidget"


def _candidate_paths() -> list[pathlib.Path]:
    paths = sorted(E35_DIR.rglob("*.e35")) + list(MAXX_FILES) + [HTT_FILE, PDM_FILE, SYNTH_FILE]
    return [p for p in paths if p.exists()]


def _process(path: pathlib.Path, manifest: list, seen_hashes: dict) -> None:
    data = path.read_bytes()
    source_sha256 = sha256_hex(data)

    adapter_manifest = registry.for_path(str(path))
    if adapter_manifest is None:
        manifest.append({"adapter": None, "sourceSha256": source_sha256,
                          "outPath": None, "duplicateContent": False,
                          "status": "no-adapter-detected"})
        print(f"{'(none)':20s} sha256:{source_sha256[:12]}... -> no adapter detected")
        return

    items, level_counts, warnings, verification = adapter_manifest.extract(str(path))
    env = build_envelope(adapter_manifest.adapter_id, adapter_manifest.adapter_version,
                          source_sha256, items, level_counts, warnings,
                          verification=verification)

    out_path = OUT / adapter_manifest.adapter_id / (source_sha256[:16] + ".json")
    duplicate = source_sha256 in seen_hashes
    if duplicate:
        out_path = seen_hashes[source_sha256]
    else:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(canonical_bytes(env))
        seen_hashes[source_sha256] = out_path

    manifest.append({
        "adapter": adapter_manifest.adapter_id,
        "sourceSha256": source_sha256,
        "outPath": str(out_path.relative_to(ROOT)),
        "duplicateContent": duplicate,
        "status": "ok",
    })
    tag = "duplicate content, output file not rewritten" if duplicate else "written"
    print(f"{adapter_manifest.adapter_id:20s} sha256:{source_sha256[:12]}... -> "
          f"{out_path.relative_to(ROOT)} ({tag})")


def main() -> dict:
    OUT.mkdir(exist_ok=True)
    manifest: list = []
    seen_hashes: dict[str, pathlib.Path] = {}

    for p in _candidate_paths():
        _process(p, manifest, seen_hashes)

    files_processed = len(manifest)
    unique_hashes = len({m["sourceSha256"] for m in manifest})
    output_files_written = len(seen_hashes)

    summary = {
        "filesProcessed": files_processed,
        "uniqueContentHashes": unique_hashes,
        "outputFilesWritten": output_files_written,
        "entries": manifest,
    }
    (OUT / "manifest.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n{files_processed} file(s) processed, {unique_hashes} unique "
          f"content hash(es), {output_files_written} output file(s) written. "
          f"Manifest: {OUT / 'manifest.json'}")
    return summary


if __name__ == "__main__":
    main()
