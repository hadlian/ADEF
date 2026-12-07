"""The core: canonical envelope, deterministic encoding, coverage arithmetic.

Knows nothing about any manufacturer, format, or parser. An adapter hands it
a manifest (declared levels only; names are the adapter's business) and a
flat list of canonical items; this module turns that into an envelope,
computes coverage purely from the counts the adapter reports, and hashes the
deterministic content separately from run metadata (timestamps, duration,
host) so a repeatability check can hash content alone, never a clock.
"""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field, asdict


# ---------------------------------------------------------------- item model

@dataclass(frozen=True)
class CanonicalItem:
    """One extracted value. `id` is the adapter's stable path for this value
    within the file (never a filename, serial, or anything personal).

    provenance is one of:
      "named"          - the adapter resolved both identity and value
      "typed-unknown"  - the adapter knows the shape/type but not the name
      "unknown"        - counted (structural coverage) but not extracted

    `value` must already be lossless and privacy-clean: the adapter decides
    what never leaves its boundary (a serial, a VIN, an owner name) before
    building this item. The core does not inspect values for that; it only
    refuses to accept an item flagged `contains_pii`.
    """
    id: str
    level: str
    kind: str
    provenance: str
    value: object = None
    unit: str | None = None
    warnings: tuple = ()
    meta: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.provenance not in ("named", "typed-unknown", "unknown"):
            raise ValueError(f"{self.id}: bad provenance {self.provenance!r}")


# ------------------------------------------------------------- canonical I/O

def _json_default(o):
    if isinstance(o, (set, frozenset)):
        return sorted(o)
    if isinstance(o, tuple):
        return list(o)
    raise TypeError(f"not JSON-encodable: {type(o)!r}")


def canonical_bytes(payload: dict) -> bytes:
    """Deterministic encoding: sorted keys, fixed separators, UTF-8, LF only.
    No floating value is reformatted here - the adapter already produced its
    final scaled value, and re-rounding in the core would hide a real
    extraction difference as a formatting one.
    """
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, default=_json_default).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# -------------------------------------------------------------------- coverage

def compute_coverage(level_counts: dict) -> dict:
    """level_counts: {level_name: {"expected": int|None, "discovered": int,
    "extracted": int, "unknown": int}}. The core does not name a single level
    itself - every key here came from the adapter's own declaration. A level
    with expected=None means no independent denominator was available for it
    (reported, not hidden; see REPORT.md E-1 for when that happens).
    """
    out = {}
    for name, c in level_counts.items():
        expected = c.get("expected")
        extracted = c["extracted"]
        unknown = c["unknown"]
        discovered = c.get("discovered", extracted + unknown)
        ratio = None
        if expected:
            ratio = round(extracted / expected, 6)
        out[name] = {
            "expected": expected,
            "discovered": discovered,
            "extracted": extracted,
            "unknown": unknown,
            "extractedOfExpected": ratio,
        }
    return out


# ------------------------------------------------------- status / limitations

def _extraction_status(coverage: dict) -> str:
    """Generic, core-only judgement from the adapter's own counts - no level
    name, manufacturer, or format is inspected. "complete": every declared
    level has 0 unknown AND a known independent denominator (expected is not
    None) - zero unknown against an undeclared denominator means "we did not
    check how many there should be", not "we got everything", so it cannot
    be reported as complete (E1.1 review follow-up item 1: an unknown
    completeness denominator must not produce a COMPLETE status). "partial":
    at least one item was extracted but some level has unknown > 0, or has
    no independent denominator at all. "failed": nothing was extracted.
    """
    if not coverage:
        return "failed"
    total_extracted = sum(c["extracted"] for c in coverage.values())
    total_unknown = sum(c["unknown"] for c in coverage.values())
    if total_extracted == 0:
        return "failed"
    if total_unknown == 0 and all(c["expected"] is not None for c in coverage.values()):
        return "complete"
    return "partial"


def _default_limitations(coverage: dict) -> list[str]:
    """One plain-language line per level that has anything unknown, derived
    only from the counts - this is what makes a PARTIAL status legible to a
    consumer without it having to read the adapter's source."""
    out = []
    for name, c in sorted(coverage.items()):
        if c["unknown"] > 0:
            denom = f" of {c['expected']}" if c["expected"] is not None else ""
            out.append(f"{name}: {c['unknown']} item(s){denom} not extracted "
                       f"(unknown)")
    return out


# -------------------------------------------------------------------- envelope

def build_envelope(adapter_id: str, adapter_version: str,
                    source_sha256: str, items: list[CanonicalItem],
                    level_counts: dict, warnings: list[str] | None = None,
                    verification: dict | None = None) -> dict:
    """Assemble one run's canonical content (deterministic) plus run metadata
    (not deterministic, kept separate on purpose - see CanonicalItem docstring
    and REPORT.md's note on the determinism-vs-evidence split).

    Deliberately takes no file path or filename: a source file's own name can
    itself carry a person's name (T10; this corpus has real examples). The
    only source identity this envelope ever carries is the SHA-256 of the
    bytes. A caller that needs to remember which hash came from which local
    file keeps that mapping itself, outside the envelope - see
    run_slice.py's manifest.json and REPORT.md's note on where that mapping
    is allowed to live and where it was found leaking during this slice.

    `verification` is the adapter's own, optional claim about how this
    SPECIFIC run's accuracy was checked (e.g. "matched against a screenshot
    anchor") - the core never invents one; the default below says plainly
    that none was supplied, rather than implying verification happened.
    """
    coverage = compute_coverage(level_counts)
    content = {
        "adapter": adapter_id,
        "adapterVersion": adapter_version,
        "sourceSha256": source_sha256,
        "extractionStatus": _extraction_status(coverage),
        "verification": verification or {
            "scope": "none-supplied",
            "note": "This adapter did not claim independent verification for "
                     "this run; coverage above is parser/structural "
                     "consistency only, not external accuracy proof.",
        },
        "coverage": coverage,
        "items": [asdict(i) for i in sorted(items, key=lambda x: x.id)],
        "warnings": sorted(warnings or []),
        "limitations": _default_limitations(coverage) + sorted(warnings or []),
    }
    content_hash = sha256_hex(canonical_bytes(content))
    run_metadata = {
        "generatedAtUnix": time.time(),
        "contentHash": content_hash,
    }
    return {"content": content, "runMetadata": run_metadata}


def content_hash(envelope: dict) -> str:
    return envelope["runMetadata"]["contentHash"]
