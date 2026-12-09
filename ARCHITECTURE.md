# ADEF — accepted architecture

This file summarizes the architecture ADEF currently runs on, as
independently accepted. It is a pointer and summary, not a new
specification: every claim below cites the REPORT.md section that is
its authoritative source. If this file and REPORT.md ever disagree,
REPORT.md governs — this file should be corrected, not the other way
around. Nothing here introduces a requirement that wasn't already
accepted, and nothing here reinterprets an existing acceptance.

## Core layout (REPORT.md §1)

```
adef/core/envelope.py    canonical item, deterministic encoding, coverage math — no manufacturer/format name (mechanically checked, T3)
adef/core/registry.py    adapter registration, nothing manufacturer-specific
adef/core/timeseries.py  generic time-series primitives (added E3.2)
adef/adapters/           one shim per format/application; all manufacturer-specific logic lives here, not in core
```

A format-specific adapter talks to `adef/core/` through the canonical
envelope contract only; the core has zero knowledge of any manufacturer
or file format.

## Canonical envelope contract (REPORT.md §1, §33)

- `CanonicalItem`, `canonical_bytes()`, `sha256_hex()` — deterministic,
  manufacturer-independent encoding of an extracted value.
- `compute_coverage()` / `_extraction_status()` — per-level coverage
  arithmetic (`expected`/`extracted`/`unknown`), with `"complete"`
  requiring `extracted == expected` at **each level independently**,
  not merely zero `unknown` against the total (the E3.1 correction,
  REPORT.md §33) — this closes an equal-and-opposite undercount/
  overcount case an aggregate-only comparison would miss.
- `_default_limitations()` — surfaces unexplained surplus or shortfall
  against `expected` as an explicit limitation string rather than
  silently reporting a bare status.
- `build_envelope()` / `content_hash()` — assembles and hashes the
  canonical output a `verify_dataset()`-style check can reconcile
  against disk.

## Time-series architecture — E3.1 Part B (REPORT.md §35, ACCEPTED)

Accepted design for any time-series dataset, independent of
manufacturer:

- Per-channel coverage arithmetic, safe against channel-grain
  equal-and-opposite discrepancies.
- Source-block-scoped channel identity (a channel id is unique within
  its declaring source block, not assumed globally unique).
- Type-preserving serialization — a value's declared type
  (int/float/string) round-trips through canonical encoding exactly,
  or is rejected.
- Dataset-level, not file-level, publication atomicity — a dataset
  either publishes completely and verifiably, or not at all.
- An integrity verifier reconciling envelope, manifest, and disk
  against each other.
- Session-specific clock identity — never inferred from recorded
  date/time alone.

This acceptance carries eight mandatory safeguards for implementation,
**E3-S01 through E3-S08**: dataset generation integrity, comprehensive
integrity verification, publication safety, clock identity, GPS data
preservation, sample validity, coverage correctness, and integrated
(not siloed) infrastructure testing (REPORT.md §35). `adef/core/envelope.py`
and `adef/core/registry.py` are unchanged by this acceptance beyond
§33's own fix.

## E3.2 — generic time-series implementation (REPORT.md §36, ACCEPTED WITH DOCUMENTED LIMITATIONS)

`adef/core/timeseries.py` implements the Part B design against the
E3-S01–E3-S08 safeguards, generically (no manufacturer adapter):

- `_scan_channel_file()` — single streaming pass: hash, byte/line
  count, structural validation, and value-quality tally together.
- `verify_dataset()` — full envelope/manifest/disk reconciliation,
  including physical-file identity (`(st_dev, st_ino)`, catching hard
  links, not just path-string aliases), mandatory coverage structure,
  extraction-status/channel-count cross-checks, and canonical LF
  record termination.
- `serialize_value()` / `parse_value()` — type-preserving encode/decode
  that rejects non-canonical numeric tokens and lossy int→float
  conversions.
- `validate_channel_metadata()` — optional generic metadata vocabulary
  (clock identity, timestamp unit/basis, engineering unit, derivation);
  clock identity itself is mandatory per channel, with `"unknown"`
  remaining explicitly representable.
- `_PublicationResult` — an unambiguous, falsy-on-failure result from
  both public publication entry points.

Independently accepted after three corrective review rounds (ChatGPT,
then Grok Code twice); combined suite 115/115 passing. Three narrow
defensive-validation gaps (empty `coverage.samples`, non-dict channel
`meta`, non-dict `embeddedCalibration`) remain, tracked as E3.3 backlog
items (ENGINEERING_BACKLOG.md) — each produces an uncaught exception,
never an invalid publication, and none is authorized to be fixed by
reopening E3.2 itself.

## Not yet designed or accepted

No AiM or MaxxECU adapter design has been proposed or accepted. E3.3
(production integration) has its own, not-yet-issued engineering
instructions to come — this file will gain a new section once that
design is accepted, not have this one rewritten.

## E3.3 — MaxxECU log adapter (REPORT.md §38 design ACCEPTED; §39 implementation awaiting review)

`adef/adapters/maxxecu_log_adapter.py` (`maxxecu-log-shim`) publishes a
`.MaxxECU-Zip-log` as one verified time-series generation, through
`build_dataset(path, dataset_root)`. It is not registered in the
single-envelope registry (REPORT.md §39.4, item 1).
- **Values and channel metadata** come from Garage's unmodified parser.
- **The adapter adds only these steps:**
  - a refusing structural pass;
  - Garage collision checks;
  - exact 10 µs timestamps from the `Log Timestamp` tokens;
  - unit status;
  - status-code handling: recorded codes are preserved, and a derived
    `<index>/measurement` channel holds MISSING at each code row;
  - separate source, derived and total coverage levels;
  - archive-member provenance;
  - the embedded tune linked via `maxxecu-save-shim`.
- **The independent reference** is `tools/maxxecu_log_validation.py`. It
  is standalone, and `adef/` never imports it.
