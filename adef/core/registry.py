"""Adapter registration. The core stores manifests and calls each adapter
through the same three functions - detect, extract, levels - and never
branches on which adapter it is. Adding adapter 4 (the synthetic one) must
not require a line changed here; that is what T3 in tests/run_tests.py
checks for.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class AdapterManifest:
    adapter_id: str
    adapter_version: str
    formats: tuple  # file extensions this adapter handles
    method: str  # how the adapter got the data, e.g. "native-parser"
    read_only: bool
    detect: Callable[[str], bool]
    # path -> (items, level_counts, warnings, verification). `verification` is
    # None unless the adapter claims independent verification for this exact
    # run (see adef/core/envelope.py build_envelope's `verification` param).
    extract: Callable[[str], tuple]
    # Optional: path -> a richer extraction-identity hash than the source
    # file's own bytes, for an adapter whose real input spans companion
    # files run_slice.py never sees directly (e.g. haltech_nsp_adapter.py's
    # manifest + its per-table clipboard copies + map-ids.json). None (the
    # default) means "identity is just sha256(source bytes)", unchanged from
    # every adapter before this field existed - this is additive, not a
    # per-manufacturer branch in run_slice.py (it calls the hook generically,
    # never checking which adapter supplied it).
    identity: Callable[[str], str] | None = None


_REGISTRY: dict[str, AdapterManifest] = {}


def register(manifest: AdapterManifest) -> None:
    if not manifest.read_only:
        raise ValueError(f"{manifest.adapter_id}: core accepts read-only adapters only")
    _REGISTRY[manifest.adapter_id] = manifest


def adapters() -> list[AdapterManifest]:
    return [_REGISTRY[k] for k in sorted(_REGISTRY)]


def for_path(path: str) -> AdapterManifest | None:
    for m in adapters():
        if m.detect(path):
            return m
    return None
