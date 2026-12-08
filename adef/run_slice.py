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
This script no longer has a code path that can reproduce that leak. A
parser exception during extract() is caught here too (E1.1 review
follow-up item 3): only the exception's TYPE is recorded, never its
message, because a parser's own ValueError often interpolates the path or
filename it was given.

Output accounting (E1.1 item 7): a file processed more than once, or two
source files that happen to be byte-identical, hash to the same
sourceSha256 and so would write the same out/<adapter>/<hash>.json path.
"files processed" (every candidate path attempted), "unique content
hashes" (distinct sourceSha256 values seen) and "output files written"
(distinct JSON files actually created on disk this run) are three
different numbers, kept distinct in the manifest and the printed summary
rather than collapsed into one "N files" count. "Duplicate" is scoped to
(adapter id, adapter version, sourceSha256) (E1.1 review follow-up item 2),
not sourceSha256 alone - two different adapters, or two versions of one
adapter, that happen to see the same bytes are not the same result and
must not collide on one output path.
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
# Real, application-driven evidence (Haltech NSP clipboard copies / scalar
# pages), not a Garage file: lives under local/haltech-nsp/<car>/ (git-
# ignored, machine-local - see E2's REPORT.md section on how to recreate
# it). Discovered generically by manifest filename pattern, one directory
# per vehicle, rather than a single hardcoded car name (E2.5): adding a
# second Haltech vehicle (or a third, or a tenth) is dropping its own
# manifest under local/haltech-nsp/<new-car>/ - never an edit here. Every
# directory present is optional and independent: skipped, not an error, on
# a machine that has not captured it, exactly as the single hardcoded path
# was before.
HALTECH_NSP_DIR = ROOT / "local" / "haltech-nsp"
# Invented, non-sensitive, committed fixtures mirroring the same two
# manifest shapes - exercised on every machine regardless of whether real
# evidence was captured locally for any vehicle (E2.3 review, finding 6).
HALTECH_NSP_SYNTHETIC_FILE = (ROOT / "fixtures" / "haltech_nsp_synthetic"
                               / "synthetic.nsp-axis-table-copies.json")
HALTECH_NSP_SCALAR_SYNTHETIC_FILE = (ROOT / "fixtures" / "haltech_nsp_scalar_synthetic"
                                      / "synthetic.nsp-scalar-pages.json")
HALTECH_NSP_LISTBOX_SYNTHETIC_FILE = (ROOT / "fixtures" / "haltech_nsp_listbox_synthetic"
                                       / "synthetic.nsp-listbox-pages.json")
# R002-A: definition-driven extraction manifest. Its own schema_metadata/
# unit_types/map_xml companion files are externally-supplied and local
# (never shipped with ADEF - see haltech_definition_adapter.py's own
# docstring), same as the other three Haltech manifests' companions.
HALTECH_NSP_DEFINITION_SYNTHETIC_FILE = (
    ROOT / "fixtures" / "haltech_definition_synthetic"
    / "synthetic.nsp-definition-extraction.json")
# R002-C: a second, independently constructed synthetic fixture (same
# discipline as the one above) exercising the v3 generalized ValueNode/
# BoolNode EnableOn grammar - arithmetic, bitwise, ternary, indexed
# element references and nested conditional-properties trees - none of
# which the v1/v2-shape fixture above covers.
HALTECH_NSP_DEFINITION_SYNTHETIC_V3_FILE = (
    ROOT / "fixtures" / "haltech_definition_synthetic_v3"
    / "synthetic-v3.nsp-definition-extraction.json")


def _haltech_nsp_manifests() -> list[pathlib.Path]:
    """Every real, captured Haltech NSP manifest across every vehicle
    directory under local/haltech-nsp/ - table-copy, scalar-page, listbox
    and definition-extraction manifests alike, found by filename pattern
    (*.nsp-axis-table-copies.json / *.nsp-scalar-pages.json /
    *.nsp-listbox-pages.json / *.nsp-definition-extraction.json), never by
    a hardcoded vehicle name. A vehicle directory with no manifest yet (or
    the whole local/haltech-nsp/ directory, on a machine that has captured
    nothing) simply contributes nothing - sorted so the run order is stable
    regardless of directory listing order."""
    if not HALTECH_NSP_DIR.is_dir():
        return []
    return sorted(
        list(HALTECH_NSP_DIR.glob("*/*.nsp-axis-table-copies.json"))
        + list(HALTECH_NSP_DIR.glob("*/*.nsp-scalar-pages.json"))
        + list(HALTECH_NSP_DIR.glob("*/*.nsp-listbox-pages.json"))
        + list(HALTECH_NSP_DIR.glob("*/*.nsp-definition-extraction.json"))
    )


def _candidate_paths() -> list[pathlib.Path]:
    paths = (sorted(E35_DIR.rglob("*.e35")) + list(MAXX_FILES)
             + [HTT_FILE, PDM_FILE, SYNTH_FILE]
             + _haltech_nsp_manifests()
             + [HALTECH_NSP_SYNTHETIC_FILE, HALTECH_NSP_SCALAR_SYNTHETIC_FILE,
                HALTECH_NSP_LISTBOX_SYNTHETIC_FILE, HALTECH_NSP_DEFINITION_SYNTHETIC_FILE,
                HALTECH_NSP_DEFINITION_SYNTHETIC_V3_FILE])
    return [p for p in paths if p.exists()]


def _process(path: pathlib.Path, manifest: list, seen_outputs: dict) -> None:
    # Reading the candidate file, and asking the registry which adapter (if
    # any) detects it, are both allowed to fail on a malformed real file
    # (E2.3 review, finding 8: this adapter-selection step was wrapped only
    # as far as extract() before - a detect() that reads and mis-parses a
    # companion file, or an unreadable path, raised past here uncaught, with
    # the same filename-in-message risk extract()'s own try/except already
    # guards against below). Neither path has a source hash to report yet,
    # so these are their own manifest status, not "extraction-failed".
    try:
        data = path.read_bytes()
    except OSError as exc:
        manifest.append({"adapter": None, "sourceSha256": None, "outPath": None,
                          "duplicateContent": False, "status": "read-failed",
                          "errorType": type(exc).__name__})
        print(f"{'(none)':20s} (unreadable) -> read failed ({type(exc).__name__})")
        return
    source_sha256 = sha256_hex(data)

    try:
        adapter_manifest = registry.for_path(str(path))
    except Exception as exc:
        manifest.append({"adapter": None, "sourceSha256": source_sha256,
                          "outPath": None, "duplicateContent": False,
                          "status": "detect-failed", "errorType": type(exc).__name__})
        print(f"{'(none)':20s} sha256:{source_sha256[:12]}... -> "
              f"adapter detection failed ({type(exc).__name__})")
        return
    if adapter_manifest is None:
        manifest.append({"adapter": None, "sourceSha256": source_sha256,
                          "outPath": None, "duplicateContent": False,
                          "status": "no-adapter-detected"})
        print(f"{'(none)':20s} sha256:{source_sha256[:12]}... -> no adapter detected")
        return

    # Extraction can fail on a real file (a malformed companion file, an
    # unexpected shape). A parser's own ValueError often interpolates the
    # path or filename it was given (e.g. "{path.name}: not a ... manifest")
    # - propagating that message here would print a real car's filename to
    # the console and into this function's return value (E1.1 review
    # follow-up item 3). Only the exception's TYPE and the source hash are
    # reported; the message itself is discarded, unconditionally, win or lose.
    try:
        items, level_counts, warnings, verification = adapter_manifest.extract(str(path))
    except Exception as exc:
        manifest.append({
            "adapter": adapter_manifest.adapter_id, "sourceSha256": source_sha256,
            "outPath": None, "duplicateContent": False,
            "status": "extraction-failed", "errorType": type(exc).__name__,
        })
        print(f"{adapter_manifest.adapter_id:20s} sha256:{source_sha256[:12]}... -> "
              f"extraction failed ({type(exc).__name__})")
        return

    # Identity (E2.3 review, finding 2): an adapter whose real input spans
    # companion files (e.g. haltech_nsp_adapter.py) supplies its own, richer
    # identity hash here instead of the plain source-bytes hash - called
    # generically (no per-adapter branch), and its own failure is reported
    # the same privacy-safe way as a failed extract() above.
    if adapter_manifest.identity is not None:
        try:
            source_sha256 = adapter_manifest.identity(str(path))
        except Exception as exc:
            manifest.append({
                "adapter": adapter_manifest.adapter_id, "sourceSha256": source_sha256,
                "outPath": None, "duplicateContent": False,
                "status": "identity-failed", "errorType": type(exc).__name__,
            })
            print(f"{adapter_manifest.adapter_id:20s} sha256:{source_sha256[:12]}... -> "
                  f"identity computation failed ({type(exc).__name__})")
            return

    env = build_envelope(adapter_manifest.adapter_id, adapter_manifest.adapter_version,
                          source_sha256, items, level_counts, warnings,
                          verification=verification)

    # "Duplicate" means this exact adapter, at this exact version, already
    # produced output for these exact source bytes - not "some adapter saw
    # these bytes before" (E1.1 review follow-up item 2). Keying on
    # source_sha256 alone let two different adapters, or two versions of the
    # same adapter, collide on a coincidental byte match and silently reuse
    # the wrong file's output path.
    dedup_key = (adapter_manifest.adapter_id, adapter_manifest.adapter_version, source_sha256)
    out_path = OUT / adapter_manifest.adapter_id / (source_sha256[:16] + ".json")
    duplicate = dedup_key in seen_outputs
    if duplicate:
        out_path = seen_outputs[dedup_key]
    else:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(canonical_bytes(env))
        seen_outputs[dedup_key] = out_path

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
    seen_outputs: dict[tuple, pathlib.Path] = {}

    for p in _candidate_paths():
        _process(p, manifest, seen_outputs)

    files_processed = len(manifest)
    unique_hashes = len({m["sourceSha256"] for m in manifest})
    output_files_written = len(seen_outputs)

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
