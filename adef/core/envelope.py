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
    level has a known independent denominator (expected is not None) AND its
    extracted count actually equals that denominator - not merely "0
    unknown" against it. E1.1's own review follow-up already established
    that zero unknown against an undeclared denominator must not read as
    complete (we did not check how many there should be, not we got
    everything); this carries that one step further, per an independent E2
    review's generic framework finding: zero unknown against a KNOWN
    denominator still does not by itself prove extracted == expected, because
    a level's discovered count can fall short of its own declared expected
    without the shortfall ever being counted as unknown - a gap in the
    adapter's own bookkeeping, not evidence of completeness, and the one
    this check now closes at the core rather than trusting every adapter to
    close it itself. The comparison is per level, not on the two totals
    summed across levels - summing first would let one level's shortfall be
    masked by another level's surplus. "partial": at least one item was
    extracted but some level falls short of this (unknown > 0, no
    independent denominator, or extracted != expected). "failed": nothing was
    extracted.
    """
    if not coverage:
        return "failed"
    total_extracted = sum(c["extracted"] for c in coverage.values())
    if total_extracted == 0:
        return "failed"
    for c in coverage.values():
        if c["expected"] is None or c["unknown"] != 0 or c["extracted"] != c["expected"]:
            return "partial"
    return "complete"


def _default_limitations(coverage: dict) -> list[str]:
    """One plain-language line per level whose counts alone do not read as
    unambiguously complete, derived only from those counts - this is what
    makes a non-"complete" status legible to a consumer without it having to
    read the adapter's source.

    Narrowly extended per an independent review's GROK-E3.2-F08 finding:
    previously this fired only when unknown > 0, which silently said nothing
    for two other cases _extraction_status() already treats as not
    "complete" (see N23/N24's own fixtures for both): a level with no
    independent expected count at all (expected is None, unknown == 0 -
    every sample found was genuinely extracted, but completeness cannot be
    confirmed either way), and a level where MORE was extracted than
    declared (extracted > expected, unknown == 0, since nothing was short -
    a pure count surplus). Both are now covered by their own line, each
    using exactly the counts already in `coverage` - no level name,
    manufacturer or format is inspected, and an adapter whose levels never
    reach either edge case gets byte-identical output to before.

    Extended again per an independent review's GROK-E3.2-FINAL-06 finding:
    a FOURTH case was still silent - extracted < expected with unknown == 0
    (e.g. expected=10, extracted=7, unknown=0). _extraction_status() already
    reads this as "partial" (extracted != expected), but nothing explained
    WHY: the shortfall was never counted as unknown by the adapter's own
    bookkeeping, so without this line a "partial" status carried zero
    explanatory text for it, the same silent gap the surplus case had
    before GROK-E3.2-F08."""
    out = []
    for name, c in sorted(coverage.items()):
        if c["unknown"] > 0:
            denom = f" of {c['expected']}" if c["expected"] is not None else ""
            out.append(f"{name}: {c['unknown']} item(s){denom} not extracted "
                       f"(unknown)")
        elif c["expected"] is None:
            out.append(f"{name}: no independent expected count was "
                       f"available; {c['extracted']} item(s) were "
                       f"extracted, but completeness cannot be confirmed")
        elif c["extracted"] > c["expected"]:
            out.append(f"{name}: {c['extracted']} item(s) extracted, "
                       f"{c['extracted'] - c['expected']} more than the "
                       f"{c['expected']} expected (surplus)")
        elif c["extracted"] < c["expected"]:
            out.append(f"{name}: {c['extracted']} item(s) extracted, "
                       f"{c['expected'] - c['extracted']} fewer than the "
                       f"{c['expected']} expected, with none of the "
                       f"shortfall counted as unknown (unexplained "
                       f"shortfall)")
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
