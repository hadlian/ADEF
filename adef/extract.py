#!/usr/bin/env python3
"""Extract any supported file. The caller does not need to know its format.

    python -I adef/extract.py FILE [FILE ...] --out FOLDER
    python -I adef/extract.py --list

Every file goes through the adapter registry: the first adapter that detects
it extracts it, and the core builds the same envelope whatever the format.
This module names no format and never branches on an adapter.

Each result is written to FOLDER/<adapter>/<first 16 of the source identity>.json,
in the core's canonical encoding, and summarized on the console by
adef.consumer, which reads only the envelope. A later run on the same source
replaces the earlier result. Source files are only read; a file that changes
during the run is refused.

How the adapter got the data, and what it did without, is the `method` of its
registration. It is shown by --list and with each result, and stored in the
run metadata, not in the content.

A source's name or path can hold personal information, so neither is ever
printed or stored: files are numbered in the order given. The text of an
exception can repeat a path, so only its type is told, unless the adapter
marks a text as safe with the attribute `public_message`.

For use from Python: extract_file(path) returns the envelope or raises
ExtractionError; formats() lists what the registry supports.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import sys
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import adef.adapters  # noqa: E402,F401  (import-for-side-effect: registers every adapter)
from adef import consumer  # noqa: E402
from adef.core import registry  # noqa: E402
from adef.core.envelope import build_envelope, canonical_bytes, sha256_hex  # noqa: E402


class ExtractionError(Exception):
    """`status` is one of read-failed, detect-failed, no-adapter-detected,
    extraction-failed, identity-failed or source-changed. The message is safe
    to show."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def _guarded(status, call, *args):
    try:
        return call(*args)
    except Exception as exc:
        raise ExtractionError(status, getattr(exc, "public_message", None) or type(exc).__name__) from None


def extract_file(path) -> dict:
    """The canonical envelope of one source file, whatever its format."""
    path = pathlib.Path(path)
    source = sha256_hex(_guarded("read-failed", path.read_bytes))
    manifest = _guarded("detect-failed", registry.for_path, str(path))
    if manifest is None:
        raise ExtractionError("no-adapter-detected", "no registered adapter recognizes this file; --list shows the supported formats")
    items, levels, warnings, verification = _guarded("extraction-failed", manifest.extract, str(path))
    identity = _guarded("identity-failed", manifest.identity, str(path)) if manifest.identity else source
    if sha256_hex(_guarded("read-failed", path.read_bytes)) != source:
        raise ExtractionError("source-changed", "the file changed while it was read")
    envelope = _guarded("extraction-failed", lambda: build_envelope(manifest.adapter_id, manifest.adapter_version, identity, items, levels,
                                                                    warnings, verification=verification))
    envelope["runMetadata"]["method"] = manifest.method
    return envelope


def formats() -> list:
    return [{"adapter": m.adapter_id, "version": m.adapter_version, "formats": list(m.formats), "method": m.method}
            for m in registry.adapters()]


def save(envelope, folder) -> pathlib.Path:
    """Writes the whole result or leaves the earlier one as it was."""
    content = envelope["content"]
    path = pathlib.Path(folder) / content["adapter"] / (content["sourceSha256"][:16] + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    unfinished = path.with_name(".unfinished-" + uuid.uuid4().hex[:8])
    try:
        unfinished.write_bytes(canonical_bytes(envelope))
        os.replace(unfinished, path)
    finally:
        unfinished.unlink(missing_ok=True)
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Extract any supported automotive file into one common, traceable JSON result.")
    ap.add_argument("files", nargs="*", metavar="FILE")
    ap.add_argument("--out", help="folder for the results")
    ap.add_argument("--list", action="store_true", help="list the supported formats")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")          # a letter the console cannot show must not stop the run
    if a.list:
        for f in formats():
            print("%-32s %-8s %s\n    %s" % (f["adapter"], f["version"], " ".join(f["formats"]), f["method"]))
        return 0
    if not a.files or not a.out:
        ap.error("give at least one FILE and --out FOLDER, or --list")
    failed = 0
    for n, name in enumerate(a.files, 1):
        print("File %d of %d" % (n, len(a.files)))
        try:
            envelope = extract_file(name)
            path = _guarded("write-failed", save, envelope, a.out)
        except ExtractionError as e:
            failed += 1
            print("  not extracted (%s): %s" % (e.status, e))
            continue
        print(consumer.describe(envelope))
        print("  method: %s\n  content hash: %s\n  result: %s" % (envelope["runMetadata"]["method"], envelope["runMetadata"]["contentHash"], path))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
