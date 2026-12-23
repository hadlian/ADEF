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

**Identity is not verification** (adopted 2026-12-21 with `gm-e92-bin`
0.1.2, for every later adapter): the identity of a parameter and the check
of one file's values are kept apart. A changed value does not make an
established identity unknown while its definition and identity evidence
still apply, and an established identity never makes an unchecked value
confirmed. Where a configuration setting in the file changes a name or a
unit, the identity is carried only to readings that the evidence covers.
Historical evidence that carries an identity is itself validated first, by
the source's own rules (`gm-e92-bin` 0.1.3: the extractor's evidence digest,
recomputed and matched exactly); a record whose evidence does not validate
carries nothing. Validating that evidence never confirms the current values.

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

Status updated 2026-12-16. The MaxxECU (E3.3) and AiM (E3.4) adapter
designs are accepted; see their sections in this file. The MoTeC M1
package adapter is closed; see its section below. Legacy MoTeC ECU Manager
(M800) extraction is closed as a standalone tool, not an adapter
(`tools/motec_m800_extract.py`). No design exists yet for further
data-logging formats (ENGINEERING_BACKLOG.md). This file gains a new section only once
such a design is accepted.

## MoTeC M1 — package adapter (REPORT.md §55; CLOSED WITH DOCUMENTED LIMITATIONS, 2026-12-15)

`motec-m1-pkg` 0.3.1, `adef/adapters/motec_m1_*`, standard library only,
registered by Product Integration 02 (accepted 2026-12-22, REPORT.md §63). It reads `.m1pkg` and `.m1pkg-archive` files; it never writes
them and never connects to an ECU.

- **Pipeline:** holdout lock → container → TuneConfig dictionary →
  committed calibration store → decoded values → canonical items. Each stage
  is one module: `container`, `dictionary`, `store`, `values`, `adapter`.
- **Stored facts and enrichment stay separate.** Values are in stored units.
  Display units and I/O pin names are separate items, produced only from
  MoTeC reference files the caller names (`reference`).
- **I/O names** are emitted as canonical facts only for a firmware with a
  demonstrated-compatibility record (`motec_m1_compatibility.json`).
- **Registration** uses `detect()` and `extract()` as accepted. The registered
  function adds only what a registry caller would lose: the refusal code as
  `public_message`, and the strict JSON check of `run()`. The registry passes a
  path only, so enrichment is not available there; the registration's `method`
  says so, and the common command shows and stores it. The content is that of
  `run()`, byte for byte.
- **`tools/motec_m1_extract.py`** writes the HTML, CSV and JSON reports and
  compares with an M1 Tune export. `inferredFeatureStatus` is an inference in
  the report only. It is never a canonical fact and hides nothing by default.

## MCP server (Product Integration 03; ACCEPTED, REPORT.md §64)

`adef_mcp/` offers the common extraction command to AI applications over the
Model Context Protocol, stdio only. It is an interface, not an extraction
engine. Usage: `adef_mcp/README.md`.

- **Registry, server, application.** The registry says which formats ADEF
  reads. The server asks it, and is itself registered once with an AI
  application. No adapter is registered with one.
- **Dependencies.** Only `adef_mcp/server.py` uses the official SDK, from an
  environment of its own. `adef/` does not know the server and stays standard
  library only.
- **One process per extraction** (`worker.py`, standard library only). It
  calls `adef.extract.extract_file()` and `save()`. An audit hook checks every
  file it opens, so companion files stay in the authorized folders whatever
  the format, and nothing outside its work folder is changed.
- **Results** are canonical envelopes, unchanged, under an id taken from the
  content hash, which is checked at every load. Views of them (`results.py`)
  are bounded, and mark what they leave out.
- **No judgement.** Identity and verification classes are passed on under the
  adapter's own names, and an absent one is told as not stated.

## Windows application (Product Integration 04; ACCEPTED, REPORT.md §65)

`adef_gui/` is a Tkinter window over the MCP server's own classes. Usage:
`adef_gui/README.md`.

- **One extraction path.** `engine.py` calls `Adef.extract_file` of
  `adef_mcp/server.py`, in a thread beside the window: the same path checks,
  worker, file guard and store. So a file has the same resultId in the window
  and in Claude. The window never opens a calibration file for decoding.
- **One settings file.** The window edits the server's settings and accepts
  only what `access.load_settings` accepts. It also refuses a folder that
  holds the whole user folder or Windows.
- **Importing** (`folders.py`) copies a file with its companions, keeps their
  places relative to each other, and checks every copy by SHA-256. Companions
  are found without knowing a format: files that a JSON source names, and the
  exact names in `companions.json`. Only the chosen file is opened before the
  user agrees; a companion is opened after the user agreed to that file. The
  boundary and the limits stand above `Plan` in `folders.py`.
- **Safe files** (`files.py`). No link is followed on the way to a file that
  another file named. An export writes a new `.json` file under a temporary
  name and gives it its name with a call that fails if the name is taken.
- **Explanations** of the classes are data (`terms.json`), shown beside the
  adapter's own class and never in its place.
- **Claude** gets a question with resultIds only (`claude_link.py`), through
  Claude Desktop's documented link, and reads the result over the MCP server.
- **No format is named in the code.** Formats come from the registry. Only data
  files name any: `unsupported.json`, two that ADEF does not read;
  `companions.json`, one whose companion no file names; `terms.json`, the
  classes of the adapters.

## E3.4-B — AiM .xrk adapter and row alignment (REPORT.md §46, §47; ACCEPTED WITH DOCUMENTED LIMITATIONS)

- `adef/adapters/aim_xrk_adapter.py` (`aim-xrk-shim`) publishes an AiM
  `.xrk` recording as one verified time-series generation through
  `build_dataset(path, dataset_root)`. Unregistered, like
  `maxxecu-log-shim`.
- It reads with `adef/adapters/aim_xrk_reader.py`, the byte reader
  validated in E3.4-A and shared with `tools/aim_xrk_validation.py`. No
  Garage, vendor DLL or third-party code.
- One value channel per source channel at native integer-ms record
  timestamps, plus row-aligned recorded companions (`#record`,
  `#ordinal`, `#label`); raw GPS fix fields; recorded LAP records.
- A channel's canonical unit is the unit of the published (stored)
  number, or unknown; vendor display units and conversions are separate
  metadata (REPORT.md §47.3).
- Core: an optional, generic channel-metadata key `rowAlignedWith`.
  `verify_dataset()` requires the parent to exist, equal record counts,
  identical timestamps row by row and equal clock identity, and refuses
  invalid, self- and circular references. It cannot detect a permutation
  of values among rows sharing a timestamp.

### E3.4-C changes (REPORT.md §48–§54; E3.4 ACCEPTED WITH DOCUMENTED LIMITATIONS 2026-12-10, including F02 and the H4–H7 final holdout evaluation; no architecture change)

- Rounds 1–2 made no architectural change. F02 (§51) adds per-sample
  validity companions to `adef/core/timeseries.py` only (below); the
  envelope, registry, generation protocol and sample-file format are
  unchanged. The adapter (`aim-xrk-shim` 0.5.0) keeps the E3.4-B design
  and adds the validity companion.
- **Decoding rules** are a table in the shared reader (`DECODE_SUPPORT`,
  keyed by record kind, dtype and width). A rule is added only with
  independent reference evidence; there is no inference from width and no
  rule from another record kind. E3.4-C added `(G` 20/2 binary16, `(G`
  4/2 int16 and `(M` 6/4 float32. Everything else stays framed,
  not decoded, and counted as `unknown`.
- **Stored sentinel codes** (binary16 −inf, int16 `0xCFFF`) are
  published as recorded. The vendor's substitutions are disclosed in
  validation evidence, never applied. `0xCFFE` occurs only in the
  undecoded `(G` 11/2 and is not published (§49.11).
- **Per-sample validity (F02 / E3-S06; REPORT.md §51, corrected §52;
  ACCEPTED WITH DOCUMENTED LIMITATIONS 2026-12-10):** a parent channel
  may declare a row-aligned string companion (`channelRole:
  "validity"`, `validityOf`) with classes `unflagged`, `suspected`,
  `confirmedInvalid`, `unassessed`, and rules with disjoint half-open row
  ranges. `verify_dataset()` checks V-01–V-12, excludes companions from
  coverage reconciliation, reports `validityAssessed`/`validMeaning`
  per channel and a validity census. Channels without a companion keep
  the old tally (`valid` = present and finite, not assessed).
  `validityAssessment` states the outcome per channel: `notDeclared`,
  `completed`, `failed` or `auxiliary`. A declared companion that fails
  any check fails the PARENT too: it is not ok, `validityAssessed` is
  false, `valueQuality` is null, the value-level tally is kept as
  `valueLevelQuality`, and a tally whose rules did not reconcile is kept
  only as `validityDiagnosticTally` (REPORT.md §52). Validity companions
  are auxiliary classification channels: summing `valueQuality.valid`
  over all channels is not a measurement census. Use `census` and filter
  on `channelRole`. The core
  verifies aggregates and attribution only; row correctness is checked
  by the adapter's source-identity reconciliation. AiM publishes a
  companion only for SHA-256-bound sources whose own vendor comparison
  shows a substitution (0 or −10); the recorded code is kept.
- **Units (round 2, adapter 0.4.0):** a stored unit is set only from
  value agreement that discriminates one conversion: varying finite
  values, at least one nonzero, a single exact scale. Constant or
  vacuous agreement establishes no unit. `unitBasis` states the method
  (native timestamps, record order, or the vendor's compact-set
  rotation) and the unmatched and non-finite coverage.
- **Provenance** (`aim_xrk_validated_sources.json`) is static data bound
  to 14 source SHA-256 values: the two acceptance recordings and V01–V12.
  Any other source carries no unit and no validation claim. H4–H7 were
  evaluated on the frozen implementation (REPORT.md §53) and are in that
  last group: no validity companion, no stored unit, no new decoding
  rule. `(M` 6/4 was not present in those four recordings and stays
  provisional.
- **Accepted boundary** (REPORT.md §54.8): compatibility is claimed only
  for the recordings tested (the two acceptance recordings, V01–V12,
  H1–H3, H4–H7). The adapter remains unregistered and is reached through
  `build_dataset()` only. The vendor DLL remains an offline validation
  reference outside `adef/`. The limitations of REPORT.md §52.7 and
  §53.13 stand.

## E3.3 — MaxxECU log adapter (REPORT.md §38–§43; ACCEPTED WITH DOCUMENTED LIMITATIONS, closed 2026-12-09)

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
