# ADEF — engineering backlog

Lightweight, evolving. Not a plan, not a spec — a list of what is actually
unresolved, deferred, or worth trying next, so it isn't re-discovered or
silently dropped between sessions. Delete an item once it's resolved;
REPORT.md keeps the history, this file doesn't need to.

Grouped below into **Active** (the current initiative) and **Deferred**
(genuinely unresolved work for initiatives not presently being worked —
nothing here is completed, closed, or historical; it stays listed until
actually resolved or explicitly dropped). Added 2026-12-09 as a reading
aid only — every item below is unchanged, in its original place and
wording; nothing was deleted, merged, or reclassified as resolved.

# Active — current initiative (E3.x)

## Product integration (started 2026-12-21, owner)

- **Product Integration 01 is ACCEPTED** (2026-12-21, owner; REPORT.md §62):
  `adef/extract.py`, one command for every registered format, and
  `adef/adapters/gm_e92_adapter.py` (`gm-e92-bin` 0.1.3, registered), which
  runs the accepted `tools/gm_e92_extract.py` 0.9.1 unmodified and maps its
  whole document. `adef/core` is unchanged. 0.1.1 corrected F-1 and N-1 of
  Grok's review of 0.1.0; 0.1.2 corrected P-1 of Grok's review of 0.1.1;
  0.1.3 corrected P-2 of Grok's review of 0.1.2 (inherited identities
  require valid evidence). Grok's final review: ACCEPT, no new finding.
  Accepted on one review under an owner exception for PI-01
  (GOVERNANCE.md).
- **Product Integration 02 is ACCEPTED** (2026-12-22, owner; REPORT.md §63):
  `motec-m1-pkg` 0.3.1 is registered with the common command. Its content
  equals the adapter's own `run()` on all 13 accepted packages. `adef/core`,
  the M1 decoding and the standalone tool are unchanged. Grok's review:
  ACCEPT, no blocking finding. Accepted on one review under an owner
  exception for PI-02 (GOVERNANCE.md).
- **Product Integration 03 is ACCEPTED** (2026-12-22, owner; REPORT.md §64):
  `adef_mcp/` 0.1.0, a local MCP server over `adef/extract.py`, with
  `tests/run_mcp_tests.py`. `adef/` and `tools/` are unchanged. Grok's review:
  ACCEPT, no blocking finding. Accepted on one review under an owner
  exception for PI-03 (GOVERNANCE.md).
- **Product Integration 04 is ACCEPTED** (2026-12-22, owner; REPORT.md §65):
  `adef_gui/`, ADEF Desktop 0.1.1, a Windows application over the accepted
  extraction and MCP code, with `tests/run_gui_tests.py`. `adef/`, `adef_mcp/`
  and `tools/` are unchanged. PI04-R01 to R04 of Codex's review are closed.
  Grok's review: ACCEPT, no blocking finding. Accepted under an owner exception
  for PI-04 (GOVERNANCE.md).
- **Owner's next priorities, in this order** (2026-12-22, owner; none is started
  or authorized yet). The aim: the user picks the native file, and ADEF chooses
  the right way to extract it. Reuse existing research and accepted
  implementations wherever possible.
  1. **Vehicle identity.** Complete the acceptance of the VIN publication
     governance, then implement vehicle identity with its provenance.
  2. **The advanced MaxxECU extractor**, `tools/maxxecu_extract.py`, in the
     common interface. The registered `maxxecu-save-shim` 0.1.0 is older and
     simpler. The benchmark below belongs to this.
  3. **The advanced MoTeC M800 extractor**, `tools/motec_m800_extract.py`, in the
     common interface, in place of the simpler `motec-e35-shim` 0.1.0.
  4. **Haltech `.nexmap`**, application-assisted, with the existing Haltech
     research, parsers and NSP automation.
  5. **HP Tuners `.hpt`**, application-assisted, through the licensed VCM Editor
     and the existing GM E92 tools.
  6. **The AiM and MaxxECU telemetry extractors.** Their adapters exist for time
     series, but are not registered with the common interface.
  7. **Stock against modified**, a comparison for every manufacturer.
- **Usability benchmark for priority 2** (2026-12-22, owner): Claude Chat's
  analysis of a MaxxECU calibration, started from ADEF Desktop 0.1.1. The input
  was `maxxecu-save-shim` 0.1.0 with 15,338 items, content hash
  `0e9d90fd2a769bf8544df8ad9012538272cf507b252f9c5f1ed557f7932f0367`. What the
  user met there, and what the advanced extractor must improve or state plainly:
  - units are missing;
  - the identities of table axes are not decoded;
  - selectors of the active source are not resolved;
  - settings appear without a definition;
  - engineering interpretations are unverified.

  The text of the chat is not in the repository. Repeat the same question on the
  same file after the integration and compare on these five points.
- **Open from PI-04** (none started; each needs owner authorization):
  - **Drag and drop from Explorer with the mouse is unverified.** The tests post
    Windows' drop message to the window.
  - If ADEF is killed during an export, a `.adef-unfinished-` file can stay,
    never one with the chosen name.
  - A companion named by its full path is not copied; its folder can be
    authorized.
  - A list of earlier results; a percentage within one file (the common command
    reports none).
  - Windows' own symbolic links are untested, because this account may not
    create them. Linux symbolic links, junctions and hard links are tested.
  - **Codex's and Antigravity's reviews** of 0.1.1 are deferred, not cancelled.
- **Open from PI-03, a conversation in Claude Code** (needs owner
  authorization): register the server with `claude mcp add --scope user` and
  hold a conversation that calls the five tools. Claude Desktop already uses the
  server on Game 1.
- **Open from PI-03** (none started; each needs owner authorization). The first
  six are Grok's observations, none blocking:
  - **Mutation 78 is caught only sometimes.** Explained in REPORT.md §64.4: a
    race in Windows, not a defect of the server or a false result of a test.
    Optional: a test that holds the work folder on purpose, which catches it
    every time.
  - **Hard links.** One in an authorized folder cannot be told from a file and
    is extracted.
  - **No memory limit** for the extraction process.
  - **Symbolic links are untested**, because this Windows account may not create
    one. Junctions, judged by the same code, are refused.
  - **Existence of companion files.** An extraction can learn whether a file
    outside the authorized folders exists. It cannot open it.
  - **Antigravity's review** of PI-03 is deferred, not cancelled.
  - The registry has no field for the limits of a format. The server takes them
    from `adef_mcp/format_notes.json`; a field in the registry would be a core
    change.
  - One accepted adapter gives several items the same id (Haltech scalar
    pages). The server tells them apart by `occurrence`; the ids are unchanged.
  - Not offered: M1 reference files, the time-series adapters, and a list of
    the kept results.
- **Open from PI-02** (none started; each needs owner authorization):
  - **Retiring the holdout locks of H1 and H2.** M1-A's lock still refuses the
    two M1-C packages, in the common command and the standalone tool, although
    M1-C is accepted. The locks are retained (owner, 2026-12-22). Lifting them
    changes accepted M1 behaviour.
  - **Lock description out of date** (Grok's Finding 2):
    `motec_m1_holdout_lock.json` still says a listed package is refused until
    M1-C is authorized. Settle it together with the locks.
  - **Two refusals differ from `run()`** (Grok's Finding 1; no correction
    asked for): a file named like an M1 package that does not begin like one,
    or is empty, is `no-adapter-detected` in the common command and
    `container:container_not_m1` in `run()`.
  - Optional reference files (display units, pin names) are not available
    through the common command; the registry passes a path only.
  - **Antigravity's review** of PI-02 is deferred, not cancelled.
- **Open from PI-01** (none started; each needs owner authorization):
  - **Antigravity's review** of PI-01 is deferred, not cancelled. Any
    finding it brings is handled as new work.
  - The MaxxECU log and AiM adapters publish time-series datasets
    with `build_dataset()`, which the common command does not call.
  - For MaxxECU and M800 files the command gives what the registered Garage
    shims give. The richer standalone tools are not integrated.
  - The command writes JSON only. HTML and CSV come from the standalone tools.
  - `run_slice.py` keeps its own copy of the dispatch steps.

## E3 — time-series engineering (started 2026-12-08; full writeup REPORT.md §33)

- **Accepted and applied**: a generic core correction to
  `adef/core/envelope.py::_extraction_status()` — `"complete"` previously
  required only zero `unknown` against a known `expected` denominator,
  never that a level's `extracted` count actually equalled `expected`.
  Fixed per level (not on totals summed across levels, which would miss
  an equal-and-opposite case — one level +2 over, another -2 under, same
  aggregate totals, neither level actually matching). Independently
  tested (N23, synthetic level-count dicts, no adapter/format involved).
  Verified not to change any currently-registered adapter's result.
  **Full suite: 51/51 passing, 0 skipped**, up from 50/50 at E2 closure.
  E2's own tag and established Haltech behavior are unaffected.
- **Accepted (2026-12-09), subject to safeguards E3-S01–E3-S08**: the
  amended canonical time-series architecture (REPORT.md §33's "Part B",
  recorded accepted at §35) — per-channel coverage arithmetic, versioned
  sample serialization, dataset-level atomic publication, an integrity
  verifier, session-specific clock identity. No AiM or MaxxECU adapter is
  authorized. The generic primitives themselves (E3.2) are built and
  tested (23/23 new tests, 51/51 existing suite unaffected) but **not
  yet committed** — held for independent review of the implementation
  itself, reported in chat, not here, since this file tracks what is
  actually in the repository.
- **E3.2 corrective rounds (2026-12-09), two independent reviews, both
  addressed, still not committed**: ChatGPT's E3.2-F01-F10 (publication
  safety, timestamp precision, sample-value sentinels, string
  serialization, canonical-envelope integrity, comprehensive verification,
  path containment, coverage-semantics disclosure, streaming scalability,
  regression evidence) were all corrected in `adef/core/timeseries.py`. A
  second independent review (Grok Code) then checked that revision and
  raised twelve further findings, GROK-E3.2-F01-F12; the ones requiring
  code changes are done: all six manifest sample-metadata fields (not
  only file+hash) are now bound to the envelope and cross-checked;
  manifest-vs-envelope-claimed extraction counts are reconciled; numeric
  tokens are checked against the canonical serializer, rejecting anything
  `int()`/`float()` would accept but `serialize_value()` would never
  write; an integer too large to convert to `float` exactly
  (`>= 2**53`) is refused rather than silently rounded; the verifier
  rejects a hand-written sentinel/non-finite timestamp the same way the
  writer refuses to produce one; two different path spellings of the
  same physical file are recognised as one ambiguous reference, not two
  distinct files; `clockIdentity` is now mandatory on every published
  channel (the literal string `"unknown"` remains a valid, explicitly
  representable value for a genuinely uncertain origin) alongside an
  optional, validated generic-metadata vocabulary (timestamp unit/basis,
  engineering unit, recorded-vs-calculated derivation) that preserves any
  field it doesn't recognise; an inventory check flags an unaccounted-for
  file in a generation directory; `finalize_generation()`'s returned
  result is now falsy exactly when verification failed, not merely a
  non-empty (and therefore Python-truthy) plain dict regardless of
  content; and structural completeness vs. per-value quality
  (valid/missing/invalid/unspecified) are reported as two independent
  tallies, neither affecting the other. **Combined suite: 55/55
  (timeseries) + 52/52 (existing) = 107/107 passing.** Still held,
  uncommitted, for this round's own independent review.
- **E3.2 FINAL corrective round (2026-12-09), third independent review
  (Grok Code, targeted negative probes), ACCEPTED WITH DOCUMENTED
  LIMITATIONS (full writeup REPORT.md §36)**: eight further genuine
  defects reproduced and fixed — mandatory envelope coverage/
  extraction-status structure before publication; extraction status
  recomputed and cross-checked against the envelope's own coverage;
  channel-count reconciliation against actual manifest channels; an
  unhashable manifest/envelope channel id (e.g. a list) now a
  structured issue instead of an uncaught `TypeError`; hard-linked
  channel artifacts (same inode, different names) now caught via
  `(st_dev, st_ino)` physical identity, not path spelling alone; an
  unexplained extraction shortfall (`extracted < expected`, `unknown ==
  0`) now gets its own limitation line; non-finite (`NaN`/`Infinity`)
  sample values now their own `"nonFinite"` quality category instead of
  counting as `"valid"`; a sample file missing its final record's
  canonical LF terminator now rejected. **Combined suite: 63/63
  (timeseries) + 52/52 (existing) = 115/115 passing.** The independent
  reviewer separately verified all four delivered file hashes and ran
  62/62 applicable tests on Linux (T25 excluded there, Windows-junction
  specific) plus its own symbolic-link containment probe before
  issuing acceptance. **E3.2 is now independently accepted; this work
  is committed** (see git log for the commit) — not a finished
  production framework; see the three defensive-validation items under
  "E3.3" below, explicitly deferred rather than reopening this cycle.
- **Native applications located (2026-12-09, read-only; full inventory
  REPORT.md §34.1-34.2)**: MaxxECU MTune 1.162.1
  (`D:\Program Files (x86)\MaxxECU MTune\MaxxECU.exe`) and AiM
  RaceStudio 3 3.83.50.0
  (`C:\AIM_SPORT\RaceStudio3\64\AiMRS3-64-ReleaseU.exe`) are both
  installed on the engineering computer. Most significant finding: AiM's
  own official XRK access DLL/MATLAB SDK
  (`Documents\AIM DLL MatLab\TestMatLabXRK\TestMatLabXRK\`,
  `MatLabXRK-2022-64-ReleaseU.dll` + `MatLabXRK.h`) exposes
  `get_channel_samples`/`get_lap_info`/`get_date_and_time` and a
  raw-vs-derived GPS split — an independent, vendor-authored reference to
  cross-check Garage's own parser against, not yet linked or used.
  Neither app has a default telemetry-storage folder on this machine;
  both rely on manual log download/import.
- **3 of 4 real telemetry files now available (REPORT.md §34.3)**, each
  independently SHA-256-verified against Garage's own
  `logs/index.json`, under `local/` (git-ignored):
  `local/aim-xrk/e46-canada/e46-canada_watkins-glen_2026-08-18_0265.xrk`,
  `local/aim-xrk/porsche-914/porsche-914_monticello_2026-10-26_0154.xrk`,
  and (2026-12-09)
  `local/maxxecu-log/porsche-914/porsche-914_2025-04-27_162645.MaxxECU-Zip-log`
  — the last one zip-integrity-checked (`testzip()` clean) and confirmed
  to hold exactly the three members `maxxecu_log.py` expects, not yet run
  through the actual parser. **Still missing**: the second e46-canada
  `.xrk` (`3364107a...0eae69`) — no longer blocking either format's
  real-data validation, since each format now has at least one real,
  verified log available.
- **Future validation task, not scheduled, not started**: once a real
  AiM adapter exists (not authorized yet), cross-check Garage's parser
  output against the official AiM XRK DLL (`MatLabXRK-2022-64-ReleaseU.dll`,
  REPORT.md §34.2, flagged high priority) on the two real AiM logs already
  secured, for: channel identities and counts; sample counts; sample
  values; timestamp units, precision and origin; duplicate/non-monotonic
  timestamps; lap boundaries; raw vs. derived GPS data. Constraint: the
  DLL is never an ADEF runtime dependency — any such comparison harness
  stays a separate, standalone tool, outside the manufacturer-independent
  extraction framework, invoked only for this one-off verification, never
  imported by `adef/` itself.

## E3.3 — production integration (complete: E3.3-A, B and C accepted and closed 2026-12-09)

Three narrow defensive-validation gaps in `adef/core/timeseries.py`
were found by independent probing immediately after E3.2's own
acceptance (2026-12-09, full writeup REPORT.md §36), explicitly
deferred to this milestone rather than reopening E3.2's corrective
cycle — per the independent reviewer's own closeout instruction, since
none of the three causes an invalid dataset to actually publish; each
is instead an **uncaught exception** out of `verify_dataset()`/the
publication path, a robustness gap, not a correctness-of-output one.
Each was reproduced directly against the accepted implementation:

- An envelope whose `content.coverage.samples` is present but is an
  **empty dict** makes `_extraction_status()`'s per-level loop raise
  `KeyError: 'extracted'` (reached via FINAL-02's own consistency
  check). Fix: validate a coverage level dict has its required keys
  before indexing them, same discipline as every other malformed-input
  check in this module.
- An envelope channel item whose `"meta"` field is an **integer**
  (not a dict, and not falsy, so `item.get("meta") or {}` leaves the
  integer in place) makes the `k not in meta` membership test raise
  `TypeError: argument of type 'int' is not iterable`. Fix: treat a
  non-dict `"meta"` the same as a missing one.
- An envelope `content.embeddedCalibration` that is a **boolean**
  (`True`) makes `embedded.get("envelopePath")` raise
  `AttributeError: 'bool' object has no attribute 'get'`. Fix: validate
  `embeddedCalibration` is a dict before calling `.get()` on it.

These three were scheduled for **E3.3-B**. They are now corrected there,
awaiting review (REPORT.md §39.3).

### E3.3-A — MaxxECU investigation and adapter design (2026-12-09; submitted for independent review, not accepted; full writeup REPORT.md §38)

Authorized for investigation, validation and design only. No adapter was
built and nothing was committed.

**Validation result.** On the real Porsche 914 log, Garage's unmodified
parser, an independent raw-token reader and MaxxECU MTune 1.162.1's own
CSV export agree on all 1,250,828 cells.

**Open findings:**
- **MX-01**: Garage's `row × LogRate` time base is 1.58% short. The log
  runs 876.26338 s, not 862.64 s. `Log Timestamp [498]` is the per-row
  interval in ms, as confirmed by MTune's help, MTune's own time axis and
  trigger-wheel physics (58.02 teeth/rev).
- **MX-02**: rows are fill-forward at full rate, not independent samples.
  The embedded tune's `LoggingV2 RateLimit` gives each channel's minimum
  update interval in ms, with no violations observed.
- **MX-03**: definition status codes appear as numbers in the lambda
  columns. There are 564 `Warmup` rows each in Lambda and Lambda A, and
  Lambda B is `---` (no sensor) throughout.
- **MX-04**: the name time 16:26:45 is the download start, not the
  recording start. The recording's absolute start is unknown.
- **MX-05**: declared min/max are display ranges, not validity limits.
- **MX-06**: units remain probable for unitClass `temp`.

**Proposed design:**
- `maxxecu-log-shim`, reusing Garage only for channel metadata.
- Its own raw-token reader for samples.
- Exact integer 10 µs cumulative timestamps on a relative clock.
- Status codes annotated, not substituted.

**Review disposition (2026-12-09).** The results are accepted in
principle, subject to E3.3-A-F01 to F05. The reviewer decided:
- preserve the lambda status codes, but exclude them from physical
  statistics;
- refer MX-01 and MX-04 to Garage's owner;
- use integer 10 µs timestamps, verified per token.

**Responses** (REPORT.md §38.7–38.12, resubmitted for independent review,
not accepted):
- **F01**: recorded channel plus a derived `<id>/measurement` channel
  using the accepted `MISSING`/`INVALID` sentinels.
- **F02**: rows, changes, rate limits and acquisitions are kept separate;
  acquisitions are not determinable from the file.
- **F03**: all 21,566 tokens convert exactly to ticks; final tick
  87,626,338; six MTune reference points within 0.5 ms.
- **F04**: provenance table; no absolute start.
- **F05**: agreement split by kind.
- **Design narrowed for proportionality**: values come from Garage's
  `series()`. The adapter adds only a structural validation pass and the
  `Log Timestamp` token extraction.
- **MX-02 correction**: its "about 8 updates per second" wording is
  withdrawn.

Evidence tool: `tools/maxxecu_log_validation.py`. Implementation does not
begin until the review is returned.

**Outcome:** ACCEPTED WITH DOCUMENTED LIMITATIONS (2026-12-09). Further
tool findings F06–F10 were raised and are addressed in E3.3-B.

### E3.3-B — MaxxECU production adapter (2026-12-09; submitted for independent review, not accepted; full writeup REPORT.md §39)

- **Done, awaiting review:**
  - validation-tool corrections F06–F10;
  - the three deferred `timeseries.py` defensive fixes listed above,
    which are now structured failures (tests E33B-01–03);
  - `adef/adapters/maxxecu_log_adapter.py` (`maxxecu-log-shim`);
  - `tests/run_maxxecu_log_tests.py` (30 tests).
- **Real-data results:**
  - 58 + 3 channels;
  - 1,250,828 + 64,698 sample positions;
  - final tick 87,626,338;
  - the published dataset reconciles with 0 mismatches against the raw
    tokens and the MTune CSV.
- **Open items for the reviewer:**
  - the adapter is not reachable through the registry or `run_slice.py`;
  - `User CAN2 (Left Lambda)` status sentinels are not recognised;
  - the remaining limitations are in REPORT.md §39.9.
- **Review round 1:** accepted in principle. Two corrections were made,
  awaiting review (REPORT.md §40):
  - B-F01: precision loss is now refused, by an exact-decimal rule in
    both the tool and the adapter;
  - B-F02: a conflicting `Logging CH Count` now gives no denominator and
    partial status.
- **Review round 2:** B-F02 is accepted and closed. The final B-F01
  correction (integer publication boundary, adapter 0.1.2) followed
  (REPORT.md §41).
- **Outcome:** E3.3-B is ACCEPTED WITH DOCUMENTED LIMITATIONS, and
  B-F01 and B-F02 are closed.

### E3.3-C — final production accuracy validation (2026-12-09; ACCEPTED WITH DOCUMENTED LIMITATIONS; REPORT.md §42, §43)

Validation and closeout only; no code changed.
- Every authorized check passed, as recorded in the git-ignored
  `local/maxxecu-log/porsche-914/e3.3c-evidence/closeout.json`.
- The limitations of §39.9, restated in §42.4, are preserved.
- **Outcome:** E3.3-C is accepted. The E3.3 milestone is closed, and its
  commit and push are authorized. Nothing in E3.3 is open. The
  documented limitations remain (REPORT.md §42.4).

## E3.4 — AiM telemetry integration (ACCEPTED WITH DOCUMENTED LIMITATIONS 2026-12-10; E3.4-A and E3.4-B accepted 2026-12-09; E3.4-C, including F02 and the H4–H7 final holdout evaluation, accepted 2026-12-10; REPORT.md §54)

- **Closeout (REPORT.md §54):** ChatGPT and Grok accepted E3.4-C with
  documented limitations. E3.4 is accepted. The closeout is prepared;
  commit and push await the owner's authorization. No tag, no adapter
  registration. Nothing below is open for engineering under E3.4: the
  "open" items are retained limitations (§52.7, §53.13, §54.5), and any
  further AiM decoding coverage would need a new, separately authorized
  milestone.
- **Pending owner decisions:** commit authorization. The §25.9
  personal-name redaction was authorized and applied (REPORT.md §54.9;
  no history rewrite).

### E3.4-C round 2 — corrective engineering F01–F12 (2026-12-10; accepted with E3.4-C, REPORT.md §49, §54)

- Done: F01 evidence classes and per-rule re-assessment; F03 T-02
  safeguards and negative tests; F04 D-01 kept open; F05 completeness
  wording; F06 Garage summary; F07/F08 stored units only from
  discriminating agreement, with method and coverage in `unitBasis`
  (81 stored units withdrawn across the 14 sources, metadata only);
  F09 holdout status and proposed replacements; F10 tests (A14, A15,
  S26, S27); F11 coverage categories; F12 privacy re-check.
- **F02 / E3-S06 sample validity: implemented and accepted**
  (REPORT.md §51, §52). Proposal v2 accepted for
  implementation 2026-12-10 (V-A01–V-A08 binding, S01–S05). Core
  validity companions (V-01–V-12, measurement mask, census) in
  `adef/core/timeseries.py`; `aim-xrk-shim` 0.5.0 and tool 0.7.0 bind
  suspected codes by source sha256, record offset and ordinal.
  Implementation review: AMEND (a declared but failed validity
  assessment was reported as assessed). Corrected in REPORT.md §52
  (`validityAssessment` notDeclared/completed/failed/auxiliary; a failed
  assessment fails the parent; A-9b tests the vendor-interpretation
  guard itself); 306/306. **F02 ACCEPTED WITH DOCUMENTED LIMITATIONS**
  (2026-12-10, ChatGPT and Grok; Grok reproduced the eight
  counterexamples and the core and AiM adapter suites).
- **Final independent holdout evaluation H4–H7: ACCEPTED WITH
  DOCUMENTED LIMITATIONS** (2026-12-10; REPORT.md §53, §54; package
  `reviews/E3.4-C-final-holdout/`). Original frozen run plus an
  independent audit and reproducibility run (content-identical
  publications). No defect. No rule, provenance or test change.
  Validity stays unassessed. `(G` 20/2, `(G` 4/2 and `(M` 6/4 not
  present; `(M` 6/4 remains provisional. Discrepancies X-1–X-6
  explained (§53.8). 306/306. Accepted by ChatGPT and Grok; the
  overwritten A-12 regression log is a disclosed limitation (§54.4).
  The §25.9 personal-name redaction was later authorized (§54.9).

### E3.4-C — expanded validation and final engineering (2026-12-09; ACCEPTED WITH DOCUMENTED LIMITATIONS 2026-12-10; REPORT.md §48, §54)

- Corpus frozen by sha256 in git-ignored
  `local/aim-xrk/e3.4c/CORPUS-MANIFEST.json`: V01–V12 working, H1–H3
  reserved holdouts (their logger units, identified in the manifest, excluded from
  development). Selection: the archive inventory in the owner's Drive
  (`inventories/AiM-archive-2026-12-09/`, private).
- Baseline: adapter 0.2.0, tool 0.4.0, 214/214; file hashes in
  `local/aim-xrk/e3.4c/baseline/`.
- Phases: C1 unmodified baseline on V01–V12; C2 targeted engineering
  (six unsupported dtype/width combinations, D-01 compact-set timing,
  repeated-tail check on the 914 logger's other recording, units and
  semantics, logger metadata); C3 frozen holdout evaluation.
- Out of scope: XRZ, DRK, GPK, RRK, MoTeC, VBOX, MATLAB; registration;
  core redesign.
- Done (§48):
  - C1 baseline retained;
  - C2: rules `(G` 20/2, `(G` 4/2, `(M` 6/4; tool 0.5.0 (T-01 GPS
    re-read, T-02 lap-consensus origin, T-03 gear-label view); D-01
    tested on V03; no repeated tail on V03; provenance for 14 sources;
    adapter 0.3.0;
  - C3: the holdouts showed no defect;
  - 219/219; acceptance recordings byte-identical.
- Retained limitations after E3.4-C (not open for engineering):
  - undecoded `(S` 1/2, `(S` 3/4, `(S` 0/4, `(G` 1/2, `(G` 13/1, `(G`
    11/2;
  - D-02 sentinel meaning; D-03; D-04 and the unknown-span classes;
  - firmware identification;
  - GPS-derived track identification (future);
  - registration (needs separate authorization).

### E3.4-B — production adapter (2026-12-09; ACCEPTED WITH DOCUMENTED LIMITATIONS; REPORT.md §46, §47)

- `adef/adapters/aim_xrk_adapter.py` (`aim-xrk-shim` 0.2.0), unregistered;
  shared reader `adef/adapters/aim_xrk_reader.py`; sha256-bound
  provenance `adef/adapters/aim_xrk_validated_sources.json`.
- Core: optional `rowAlignedWith` channel metadata, verified by
  `verify_dataset()` (REPORT.md §46.4).
- Tool `tools/aim_xrk_validation.py` 0.4.0 imports the shared reader;
  `provenance` and `reconcile` subcommands.
- Evidence: `local/aim-xrk/<car>/e3.4b-evidence/` (§46),
  `local/aim-xrk/<car>/e3.4b-r2-evidence/` (§47) and
  `local/aim-xrk/<car>/e3.4b-dataset/` (git-ignored).
- Amendments (§47): F01 stored vs vendor units; F02 undecoded-channel
  metadata and unverifiable group widths; F03 compact-set integrity;
  F04 approved source refused when no run is detected; F05 re-read
  scope (uniqueness, order, record completeness, label re-encoding).
- Finding B-01 (compact-set continuation timestamps) found by the
  reconciliation and corrected (REPORT.md §46.6).
- Open, carried to E3.4-C or later: D-01 (vendor timing of irregular
  compact sets), D-02 (sentinel status), D-03 (width-38 records), D-04
  (4-byte unknown span, accepted as a limitation); holdout recordings;
  G-01 to G-06 referred to Garage's owner.

### E3.4-A — investigation, independent validation and adapter design (2026-12-09; ACCEPTED WITH DOCUMENTED LIMITATIONS; REPORT.md §44, §45, §46.1)

- Instructions: revision 3, git-ignored
  `local/aim-xrk/E3.4-A-instructions-rev3.md`.
- Tools: `tools/aim_xrk_validation.py` (raw reader, Garage and DLL
  comparison, verdicts) and `tools/aim_xrk_dll_reference.py` (controlled,
  offline DLL harness). Both are standalone, and neither is used by
  `adef/`.
- Evidence: `local/aim-xrk/<car>/e3.4a-evidence/` (git-ignored).
- Open items carried into E3.4-B design (REPORT.md §44.9):
  - the format grammar is not known for width-38 CAN-diagnostic records
    (914, 3 channels);
  - Drop Link Force has irregular compact sets;
  - Predictive Time and Best Run Diff contain a sentinel value;
  - one 4-byte unknown span exists on the 914;
  - companion-channel row alignment: decided in round 2 (core
    `rowAlignedWith`, implemented in E3.4-B);
  - Garage discrepancies need to be referred to Garage's owner.

## Next — owner-directed (recorded 2026-12-10; M1-B authorized 2026-12-10)

ECU engineering is the priority following AiM XRK closeout.

- **M1-A** (investigation, validation and adapter design) is finally
  reconciled. Grok's G01–G05 are closed or binding, with no blocker
  (`local/motec-m1/work/run-019/`).
- **M1-B and M1-C are CLOSED with documented limitations** (2026-12-15,
  owner). Adapter `motec-m1-pkg` 0.3.1, registered by PI-02. Record: REPORT.md §55.
  - **Corrected in 0.3.1:** M1C-01 (blank connector pins on linked devices)
    and M1C-02 (the report hid items by an inferred feature status).
  - **Retained limitations (not open for engineering):** listed in
    REPORT.md §55.4. The 31 deferred C2–C5 strictness rows stay XFAIL.
  - `tests/m1_c1r2_gate.py` pins 0.2.0 and applies only to `d3b1b06`.
- **GM E92** calibration extraction is **active** (started 2026-12-16, owner).
  Round 6A (work group A) is **accepted** (2026-12-17, owner, after ACCEPT from
  Grok and Antigravity; REPORT.md §56). Work group B is **accepted**
  (2026-12-18, owner, after ACCEPT from Grok and Antigravity; REPORT.md §57).
  Work group C1 is **accepted** (2026-12-19, owner, after ACCEPT from Grok and
  Antigravity; REPORT.md §58). Work group C2 is **accepted** (2026-12-21, owner,
  on Grok's review alone; REPORT.md §59). Work group C3 is **accepted**
  (2026-12-21, owner, on Grok's review alone; REPORT.md §60). Reliability
  closeout 0.9.1 is **accepted** (2026-12-21, owner, on Grok's review alone;
  REPORT.md §61). The planned E92 extractor refinement phase is complete at
  0.9.1; remaining research stays in this backlog. C4 is not started.
  `tools/gm_e92_extract.py` 0.7.0 writes 1,071 calibrations (the counts in the
  bullets below up to "Retained limits of the tool" are those of 0.5.x; for
  0.6.1 and 0.7.0 see the work group B and C1 bullets). 0.5.4 wrote 1,065 calibrations
  from a full E92 flash file (operating system 12678648 only) as a report,
  CSV and JSON, with all 1,133 trouble codes and a list of all 1,143 HP Tuners
  parameters. 162 definitions are new from Antigravity's Round 5 package, whose
  files are kept unchanged.
  - Definitions, flash files, `.hpt` files, reports and the HP Tuners reference
    stay in git-ignored `local/gm-e92/`. The tool needs the definitions file.
  - **Checked** on seven files (stock and tuned LT1 manual, LT1 automatic and
    LT4 automatic, and stock LT4 manual) against the HP Tuners reference
    dataset. Of the 1,065 items, 602 are confirmed; 225 of these hold the same
    data as another setting, so which is which rests on the firmware. Another
    372 agree but are identified only by firmware code, 59 agree without proof
    and 32 are firmware only.
  - **HP Tuners parameters:** of 1,143, 610 are confirmed, 372 identified by
    firmware code, 59 not proven and 102 not extracted, 3 of them operating
    system patches. All 85 parameters changed in the three tuned files are
    extracted.
  - **Round 5 corrections:** eleven of the 171 new IDs are not used because the
    code contradicts the name. Of the 73 names Round 5 raised to
    firmware-verified, the code supports 38; 35 stay not proven. Four names
    accepted in 0.4.0 (12429, 12440, 12587, 12662) are not proven after all.
  - **Axes:** 48 of the 58 that were inferred are now verified in the file; the
    other ten are index numbers. In 27 settings HP Tuners shows other axes than
    the code uses; Round 5 lists five of them. In six of these, 12744, 26410,
    26411, 26412, 26419 and 26463, HP Tuners has rows and columns the other way
    round, and it splits the rows of 33906. The reports give the axes the code
    uses and name those of HP Tuners.
  - **Scale corrected:** 33493 uses 1/32768 as in the code, not 1/32767. No
    other value of 0.4.0 changed.
  - **Round 6A checks (0.5.1):** the tool now refuses or reports as not
    compared what 0.5.0 could pass over: missing or ill-fitting axes, lost
    layers, other units, header shifts, addresses outside the file, results
    without HP Tuners data, and VINs in lower case or in messages. No stored
    value, scaled value, size or address changed in the ten files. The findings
    of Round 6 about addresses, names, scales and axes are not worked in yet.
  - **Corrections after review (0.5.2):** the output files change together or
    not at all; a confirmation taken over from another file is compared again
    with that file's HP Tuners data; every part of a comparison is named.
  - **Confirmation policy (owner, 2026-12-17; 0.5.3 and 0.5.4, accepted):** 460 of the 602 settings are confirmed without
    limitation and 142 "confirmed with limitations" (459 and 151 of the 610 HP
    Tuners IDs). A
    setting is limited if an axis was copied from HP Tuners, is shown
    differently by it, has no names or no stated origin, or lies at a place
    found only through HP Tuners, or if HP Tuners leaves out a unit or axis that
    the owner let stand, or if the definitions mark the use of an axis read
    from the file as not traced (0.5.4). Captions and units of ratios, enumerations and
    cylinder numbers are only named. Places found through HP Tuners stay limited
    until the firmware's use of them is traced. Where sites come from
    (`source`) and whether their use was traced (`trace`) are told apart.
  - **Retained limits of the tool:** a VIN joined to letters of the same case
    or split by spaces is not recognised; axle torque converts to lb·ft like
    any torque; a tool killed while it swaps files leaves them in a folder
    `.unfinished-*`, which the next run names.
  - **Tests:** `tests/run_gm_e92_tests.py`, with the 0.4.0 to 0.5.3
    outputs as baselines and every exception listed; the part that needs
    private files reports NOT RUN without them.
  - **Open:** the 102 parameters not extracted; the 59 not proven, among them
    the order of 2811 to 2815 and a possible mix-up of 12440 and 12447; the
    scales of 33471, 33482, 17567 and 19532, where the code and HP Tuners
    differ; ten index axes (13431 to 13439 and 18160) of unknown meaning; seven
    axes of new tables that were not traced; the 32 firmware-only items,
    including the meaning of 0x07423C and 0x074240; the MAF 2 flag; the meaning
    of the 200 rpm value at 0x07AD6E. The other three files extract but were not
    compared with their `.hpt` files. The corrections and open questions for
    Round 6 are in `local/gm-e92/round5-corrections/`.
  - **Firmware research, axes marked as untraced (done in work group C1,
    0.7.0):** the seven axes of 6970, 6975, 12361, 12541, 17062, 33491 and
    33740 are traced and those settings are confirmed; 19532's axes are
    traced, and it stays limited by SCALED. As recorded before: the Round 3
    definitions read eight stored axes from the file but mark their use by the
    code as not traced: 6970 y and 6975 x (both at 0x045330), 12361 y
    (0x093744), 12541 x (0x083228), 17062 y (0x08763C), 19532 y (0x068254),
    33491 x (0x06E120) and 33740 x (0x066590). Their settings stay "confirmed
    with limitations" until the lookup that uses each axis is traced in the
    code; then the definition can say so and the limitation goes. Not part of
    Round 6A.
  - **Round 6 work group B: accepted** (2026-12-18, owner; extractor 0.6.1;
    REPORT.md §57). It implemented the Group B register with owner decisions
    D-B1 to D-B6, and corrected the findings on 0.6.0 (AG-GB-01 to -03,
    R-GB-01 to -03).
    - **Counts:** 1,069 settings; 457 confirmed without limitation and 145
      with limitations. Of the 1,143 HP Tuners IDs: 610 confirmed (154 with
      limitations), 419 identified by firmware code, 16 unproven, 95 missing,
      3 operating system patches.
    - **Retained limitations of 0.6.1:**
      - **Scales:** 33471, 33482, 17567 and 19532 are confirmed with a
        limitation that names HP Tuners' factor. 19532 has no proven unit.
        12580's pulse scale is shown by the code, not by data.
      - **Tolerance:** the 0.07 kPa exception stands for 7022, 7023 and 7026
        only.
      - **Cited evidence:** 130 names identified by the firmware code rest on
        cited evidence that was not read again here.
      - **Copied axes:** 68 confirmed settings still have an axis copied from
        HP Tuners.
      - **Display axes:** 22 marked settings show HP Tuners' display axes
        beside the firmware's.
      - **12063** keeps HP Tuners' run time axis as its display axis.
      - **Round 5 rejections:** the 11 (AG-R6-09) stay missing.
      - **Uncaptured files:** three files inherit their results and are not
        compared directly.
    - **E92-COMP-01** reads the extractor's outputs. Whether it needs anything
      for the new columns `evidenceKind` and `hpTunersAxisMark` has not been
      examined.
    - **As planned before the work:** identities (36 raised, 7 given up,
    14 of the 36 at another address, 190 moved); 11 found settings; 18 axes and
    the scales of 33471, 33482, 17567, 19532 and 12580; texts of 2452, 9015,
    the 23 general evidence texts and the kind of evidence for the 372;
    firmware-only items (two coolant temperatures, the speed addition, the MAF
    2 flag); marks for swapped axes and other sites. Accepted when the classes
    are those the Round 6 rebuttal projects, all seven files agree with HP
    Tuners apart from the named scales, and every changed identity names an
    instruction. Owner decisions 3 (the unit of 19532) and 4 (the four coolant
    curves that lose their names) of the rebuttal are still open.
  - **Round 6 work group C1: accepted** (2026-12-19, owner; extractor 0.7.0;
    REPORT.md §58). Owner decisions D-C1 to D-C4; specification
    `GM-E92-Group-C-Consolidated-Research` as corrected by SC-1 to SC-16.
    - **Counts:** 1,071 settings; 464 confirmed without limitation and 138
      with limitations. Of the 1,143 HP Tuners IDs: 610 confirmed (463
      without limitation, 147 with limitations), 421 identified by firmware
      code, 16 unproven, 93 missing, 3 operating system patches.
    - **Retained limitations of 0.7.0:**
      - **19532** stays confirmed with SCALED and no proven unit (D-B1); its
        axes are now traced and its four inheritance records were made again.
      - **Identified, not confirmed:** 2139, 2140, 2141 and 2437 rest on the
        firmware code; their values do not identify them. 190 rests on
        elimination and its Turbo B name is inferred; 191 follows from 190;
        5016 and 5017 stay weak (pulses per revolution inferred, the driven
        channel unresolved).
      - **Speed scale:** the km/h unit of 2140 and 2141 rests on the
        comparison with 19003; the sensor origin of the scale is not traced.
      - **2437** is compared with HP Tuners through the dedicated display
        rule (°C difference shown with the absolute °F conversion); it is
        never confirmed by that rule.
      - **0x0A2468** (where 2242 was) is held by no setting.
      - Every limitation of 0.6.1 not named here stands.
    - **Reviewer observations (none blocking):**
      - **Definition evidence texts** of 190, 191, 5016 and 5017 keep the
        wording of earlier rounds; only their `limit` texts were amended
        (Grok N-2, Antigravity AG-C1-02, SC-12). A data-only cleanup needs
        its own authorization.
      - **Schema:** `displayConversion` is a new last column of
        `calibrations.csv`, a new key of every calibration in
        `extraction.json`, and a column after "Unit" on the report's
        Calibrations tab. A consumer that rejects added columns or keys, or
        reads report columns by position, must allow it (Grok N-3,
        Antigravity AG-C1-03). E92-COMP-01 imports the module and was not
        examined for this.
      - **Missing 2437 definition** is refused only for operating system
        12678648 or when the reference names the setting (Grok N-5, SC-8).
      - **Drive sharing** of the original Antigravity Group C research review
        (Grok N-1, Antigravity AG-C1-01) is settled by the privacy revision
        of 2026-12-19 (GOVERNANCE.md A.6); not reopened.
      - Grok worked signed out of Drive (N-6); its package is kept locally.
    - **Defensive programming:** `settle()` called directly did not refuse a
      non-finite extracted value (Grok N-4). Done in 0.8.0 (work group C2):
      one guard in the scalar branch and one in `compare()`, each with its
      own mutation test. Axis values are guarded since 0.9.1 (R-12, below).
  - **Round 6 work group C2: accepted** (2026-12-21, owner; extractor 0.8.1;
    REPORT.md §59). Research `GM-E92-Group-C2-Consolidated-Research`,
    accepted by Grok and Antigravity; owner decisions D-1 to D-7. The
    implementation was accepted by Grok alone, under an owner exception for
    this release (GOVERNANCE.md).
    - 2242 (0x0A2E0C) and 2245 (0x06E1F4) added; 438 moved to 0x0668B4;
      8143 withdrawn (the code uses 0x044F9C as a filter coefficient; label
      "the code contradicts the name", D-1); 5016, 5017, 438 and 2456 (D-2)
      identified by firmware code; 8149 lowered to not proven; 189 and 190
      int16 (D-3); 19532 in N·m of engine torque, SCALED kept (D-B1), its
      four inheritance records regenerated; texts of 190, 191, 9015, 9653
      and 8056 (8056 stays not proven, D-4).
    - Counts: 610 confirmed (463 without limitation, 147 with limitations),
      425 identified by firmware code, 13 not proven, 61 not located, 92
      missing in all, 3 patches; 1,048 IDs extracted by 1,072 definitions
      (464 settings confirmed without limitation, 138 with limitations).
    - Corrected in 0.8.1 (Grok's review of 0.8.0, F-1): the scaling formula
      and the evidence of 19532 still said that its unit is not proven; the
      formula is now "raw * 0.25 N·m", the coverage row carries the label of
      the setting, and the four records are regenerated. No value, class or
      count changes.
    - **Open from C2** (none started; each needs owner authorization):
      - **Antigravity's implementation review** of 0.8.1 is deferred (usage
        limits). Any finding it brings is handled as new work.
      - **RF-1:** settled in C3 and implemented in 0.9.0: 33050 to 33053
        are kW where 0x066B48 is 0. HP Tuners shows no unit.
      - **R-11:** the actuator behind r14+0x35F8; until it is known, 8056
        stays not proven.
      - **R-12:** non-finite axis values are not guarded in `compare()`.
        Done in 0.9.1 (below).
      - **N-1 (Grok, 0.8.0):** when HP Tuners' table has another shape,
        `compare()` reports the size before it looks for a non-finite value.
        Done in 0.9.1 (below).
      - **2241** stays not located (0x0A3720 is a latch threshold, not a
        deadband).
      - **Coolant curves of D-B2** (C2-06 below): places and consumers are
        known, the identities are not.
      - **2456:** `FUN_0035549c` also writes r15+0x1F74 (Grok N-R4); add it
        to the evidence once reproduced. That r15+0x1F74 is the DoD fuel-cut
        state is inferred.
      - **Mutation harness:** the version and default-file mutations name a
        version, so they must be re-anchored before the 285 earlier code
        mutations are run on 0.8.1 or later. Done in 0.9.1 (below).
  - **Work group C3 (0.9.0, accepted 2026-12-21, owner, on Grok's review
    alone; REPORT.md §60):** research package `GM-E92-Group-C3-Research`,
    accepted by the owner and by Grok. The work stopped at the independent
    implementation acceptance gate. Implementation review
    `GM-E92-Group-C3-v090-Final-Acceptance-Grok`, ACCEPT, no blocking
    finding; manifest `b3d91168…`, 47 of 47 files.
    - RF-1, done: 33050 to 33053 are in kW where 0x066B48 is 0 (the four
      manual files) and in N·m at the axle where it is 1. Stored numbers,
      values, addresses and scaling are unchanged; the 16 inheritance
      records are regenerated. The tables stay confirmed with limitations,
      because HP Tuners shows no unit for them.
    - C3-02, done: 2480 at 0x0AE54C (the hysteresis, 2 km/h) and 2481 at
      0x0AE550 (the minimum speed, 8 km/h). HP Tuners' two names stand
      crosswise to the code. Both are "agrees, not proven".
    - C3-01 stays open: whether HP Tuners' 246 is the byte at 0x066668 or at
      0x04B3D1. 246 stays at 0x066668. It needs an experiment with a
      licensed VCM Editor: change 246 alone, save, compare the two bytes.
      This installation cannot save or import segments.
    - Counts: 610 confirmed, 425 identified by firmware code, 15 not proven,
      90 missing in all (60 not located), 3 patches; 1,050 IDs extracted by
      1,074 definitions.
    - Grok's implementation findings F-1 to F-10 are confirmations, not
      defects. Non-blocking observations: N-1, the kept name "DoD Enable,
      Second Copy" overstates the diagnostic-only evidence and is a future
      evidence-wording correction; the accepted implementation is not
      changed for that name. N-2, README described 0.8.1 at the review and
      is updated at this closeout. N-3, Drive was signed out; the review
      package is kept at `local/gm-e92/reviews-c3/grok-v090-acceptance/`.
      N-4, one raw MoTeC J-03 envelope size differed by 1 byte; the E2
      gate is MET.
    - Deferred by the owner: the segment names (HP Tuners' Segment Swapper
      names 3 Fuel system, 4 Speedometer, 5 Engine diagnostic, 6 Engine
      operation; the tool's names stay for now), R-12 (above) and C4.
    - **Open from C3** (none started; each needs owner authorization):
      - **Antigravity's reviews** of the C3 research and of 0.9.0 are
        deferred. Any finding they bring is handled as new work.
      - **C3-01** and ID 246, as above.
      - **"DoD Enable, Second Copy"** wording correction, as above. Done in
        0.9.1 (below).
      - Segment names, deferred. R-12: done in 0.9.1 (below).
  - **Reliability closeout (0.9.1, accepted 2026-12-21, owner, on Grok's
    review alone; REPORT.md §61):** the work stopped at the independent
    implementation acceptance gate. Implementation review
    `GM-E92-v091-Final-Acceptance-Grok`, ACCEPT, no blocking finding;
    manifest `36e44bb1…`, 42 of 42 files.
    - **R-12, done:** `finite_item()` refuses NaN and infinity among the
      sites of the x, y and z axes, whatever the comparison would find.
      Labels and data HP Tuners does not show are treated as before. In
      0.9.0 such a site passed without a word on a z axis with an approved
      exception, and was confirmed with limitations on an axis for which HP
      Tuners shows another one. No flash file could cause this: `extract()`
      refuses such numbers where they are read.
    - **N-1, done:** values and sites are looked at before the size in
      `compare()`, before every branch of `settle()`, and in
      `against_hpt()` before it returns for a setting without HP Tuners
      data.
    - **0x04B3D1** is named "DoD Diagnostic Enable" (was "DoD Enable,
      Second Copy"). Address, type, scale, values and the setting's internal
      ID stay. C3-01 stays open: 246 stays at 0x066668.
    - **Mutation harness, done:** version and default-file mutations take
      their anchors from the tool; a mutation that is not tried, or one that
      survives and is not listed as equivalent, fails the run. 331 code
      mutations: 330 noticed, 1 equivalent. 47 data mutations: 47 noticed.
    - Counts: 610 confirmed, 425 identified by firmware code, 15 not proven,
      90 missing, 3 patches; 1,050 IDs extracted by 1,074 definitions.
      Extracted values, addresses and scaling are those of 0.9.0.
    - The planned E92 extractor refinement phase is complete at 0.9.1.
      Remaining research stays in this backlog.
    - Grok's implementation findings F-1 to F-10 are confirmations, not
      defects. Non-blocking observations: N-1, a size mismatch can report
      only the size and not name an HP Tuners textual `nan` site; the result
      is a difference, not agreement. N-2, README described 0.9.0 at the
      review and is updated at this closeout. N-3, the ordinary HP Tuners
      textual `nan` path refuses the whole run from `keep_shown_sites()`.
      That is retained 0.9.0 behaviour and cannot confirm.
    - **Observed, not changed:** a site that HP Tuners shows as the text
      "nan" is refused, but only reported as not compared where some rows of
      its table are used, and as a difference where the axis here holds
      labels. It never counts as agreement.
    - **Open from 0.9.1** (none started; each needs owner authorization):
      - **Antigravity's implementation review** of 0.9.1 is deferred. Any
        finding it brings is handled as new work.
      - **C3-01** and ID 246, as above.
      - Segment names, deferred. Remaining C2 and C4 research, as listed.
  - **Round 6 work group C4 (not started; needs owner authorization), with
    the rest of the consolidated research register**
    (`GM-E92-Group-C-Consolidated-Research`, 08):
    - **C2, firmware research (static, read-only; done, see above):**
      - C2-01: what 0x0A2468 is, compared with vehicle speed in
        `FUN_00310fac`;
      - C2-02: the real places of 2242 and 2245, near `FUN_00310bcc`;
      - C2-03: the low range of 9015 (writers of r13+0x134,
        `FUN_002882ac`);
      - C2-04: 438, 0x0668B4 and 0x04808E (with C3-03);
      - C2-05: the unit of 19532, through the callers of `FUN_001d5c1c`;
      - C2-06: the four coolant curves of D-B2, at 0x0818A0, 0x0AA24E,
        0x0AA262 and 0x08EDF6 (consumers FUN_0025dc74, FUN_0031e5ec and
        FUN_002a8244); their identity is unresolved;
      - C2-07: the 93 missing and 16 unproven IDs and the rejected Round 5
        places;
      - C2-08: which speed source is active (mode byte 0x04803C,
        `FUN_0036938c`).
    - **C3, controlled application experiments (accepted as 0.9.0, see above):**
      - C3-01: whether 246 is at 0x066668 or 0x04B3D1 (open, see above);
      - C3-02: 2480 and 2481 crosswise (done, see above);
      - C3-03: whether 438 is at 0x04808E or 0x0668B4: closed as a required
        experiment by the C2 firmware trace (D-5); optional corroboration
        only.
    - **C4, corpus expansion:**
      - C4-01: a calibration of this operating system with a transfer case or
        front drive, for 9015 and 438;
      - C4-02: calibrations whose rollback idle, DoD hysteresis or turbo
        actuator values differ, so that values can identify 2139, 2437, 190
        and 191.
  - **Round 6 work group C, as left by work group B (before C1):**
    - the 16 unproven names: 238, 310, 311, 438, 601, 2456, 2739, 5016, 5017,
      8056, 9653, 20217, 20219, 20221, 33200, 33910;
    - the eight axes whose use is not traced (D-B4; see "Firmware research, axes
      marked as untraced" above);
    - the order of 190 and 191, which rests on the code only;
    - the meaning of the four coolant-temperature curves given up under D-B2
      (12429, 12587, 12662, 12741), kept in the research record;
    - 246 and its copy at 0x04B3D1.

    As recorded before work group B: 95 missing
    settings; 16 unproven names (for 9653, a file where 0x075150 and 0x075158
    differ); the order of 190 and 191; which copy of 246 HP Tuners reads; the
    low range of 9015 (needs a transfer-case truck file); the unit of 19532 (the
    source of the driver demand input). The rebuttal and its evidence are in
    `local/gm-e92/rebuttal-r6/`.
  - **Round 6A limitations accepted by the reviewers:** a unit check compares
    quantities, not meaning (axle torque converts to lb·ft like any torque);
    VINs joined to letters of the same case or split by spaces are not
    recognised; the four driver demand tables are named by the flag in the
    file, which replaces a corrected name. 46 settings confirmed without
    limitation have stored axes with no trace flag recorded; only an explicit
    "not traced" limits.
  - **Review archive:** the earlier Grok review of 0.5.2 was never supplied, as
    a package or a transcript, so it is not archived.
  - **Intermittent Garage test failures:** in a full `pytest` run on 2026-12-16
    three tests in the git-ignored Garage copy
    (`vendor/garage-snapshot/render/test_palette.py`) failed:
    `test_every_legend_entry_is_a_valid_colour`,
    `test_the_z4_palette_has_exactly_one_definition` and `test_z4`. The same
    file passes when run alone. The cause was not investigated, and Garage was
    not changed.
- **MaxxECU** configuration and calibration extraction is **CLOSED with
  documented limitations** (2026-12-16, owner; started the same day). No
  further MaxxECU engineering is open. `tools/maxxecu_extract.py` 0.2.0 writes a `.MaxxECU-save` file out
  as a report, CSV and JSON. It uses Garage's unmodified parser and reads
  units, limits and channel names at run time from the user's own MTune.
  - **Labels:** MTune's files do not hold screen names or option meanings, and
    its program code is protected and was not opened. They were recorded from
    MTune 1.162.1's screens with private test copies and are kept only in
    git-ignored `local/`. Without that file the tool still works, with MTune's
    internal names and bare option numbers.
  - **Checked:** the Porsche 914 file of 2024-05-13 against MTune. All 851
    fields that could be compared agree; for 552 of them the label was learned
    without using that file. VE, lambda and ignition tables and the output
    assignments were compared by eye. The 2023-04-26 file was compared on
    2026-12-16 the same way. With 0.2.0 the comparable fields are 884 (2024)
    and 391 (2023), none different; 36 and 5 could not be judged, mostly
    because the option text is not known.
  - **Names (0.2.0):** settings without an MTune name in the 2024 short view
    fell from 167 to 23 (112 named, 32 hidden as GEN2-only or unused log
    slots); tables with data that have a title rose from 36 to 93 of 166. The
    trim tables learned by the ECU are now shown as tables. No value or table
    cell from 0.1.0 changed.
  - **Garage parser gap** (Garage is read-only here; nothing changed):
    thresholds marked `noscalesave` are returned as raw whole numbers, for
    example 1020 for a 102.0 °C coolant warning. The tool converts them.
  - **Retained for later (not open; each needs the owner's authorization):**
    1. Unnamed settings: 23 in the 2024 short view and 22 in the 2023 one,
       mainly uneven-firing cylinder angles, spare gear sensor positions and
       test functions. Overall 2,261 of the 2024 file's 9,699 settings have an
       MTune label; the rest show MTune's internal names.
    2. Table identification: 73 of the 2024 file's 166 tables with data have
       no MTune title, mainly nitrous, torque and power management and some
       boost tables. Three-axis tables are not supported (none has been seen).
    3. Labels-file portability: the labels exist only in git-ignored `local/`
       on the owner's computer. Elsewhere the tool shows internal names.
    4. Broader hardware validation: only two files have been checked, both
       from the same Porsche 914 and the same RACE hardware version (13). No
       other model, GEN2 hardware or add-on module calibration was available.
- **Legacy MoTeC ECU Manager (M800)** configuration and calibration
  extraction is **CLOSED with documented limitations** (2026-12-16, owner;
  started 2026-12-15). No further M800 engineering is open. `tools/motec_m800_extract.py`
  writes an M800 `.e35` file out as a report, CSV and JSON, taking names,
  units and layouts at run time from the user's own ECU Manager 3.5.4.2.
  Version 0.2.0 reads all 4D main-table levels and the battery voltage and
  ECU temperature warning limits.
  - **Validated on genuine files:** compared by eye with ECU Manager on a Z4
    file, an R1 file and MoTeC's own Start.e35 (selected screens, not every
    table). This covers the battery voltage and ECU temperature limits. All
    19 collected files extract; their settings and table values are the same
    as in version 0.1.0.
  - **Validated only on controlled test copies:** the 4D table levels (fuel
    11, ignition 11 or 6, drive-by-wire 6). No collected file uses 4D, so
    copies of the Z4 file were filled with known values and opened in ECU
    Manager; the columns visible on screen matched in every level. This is
    not evidence from a genuine 4D calibration.
  - **File versions:** ECU Manager tells versions apart by extension. Files
    older than `.e35` are refused; convert them first with its File >
    Convert Old Files. Version 0.1.0's "older layout" warning was wrong: the
    value it read is the Logging Start RPM setting.
  - **Retained limitations (not open for engineering):** many smaller tables
    and setup screens not compared; 4D extraction not validated on a genuine
    file; no older-version file was available to try the conversion; only
    ECU Manager 3.5.4.2 is accepted.
  - **Garage M800 parser inaccuracies, for future correction** (Garage is
    read-only here; nothing changed). Identified from ECU Manager's own
    table definitions:
    - 0x469D is labelled Ign MAP Comp; it is Ign Comp 1 (26x11). Ign MAP
      Comp is at 0x47D5 (26x1).
    - 0x2FDE (unknown) is Fuel Comp 1; 0x57B4 (unidentified) is Ign Dwell.
    - Ign Main's axes are at 0xB610 / 0xB67E, not 0xAF5C / 0xAF84, which
      belong to Inj Timing. The values coincide in the Z4 file compared.

  Starting point before this work:
  - `adef/adapters/motec_e35_adapter.py` (`motec-e35-shim` 0.1.0, registered) wraps
    Garage's unmodified M800 `.e35` parser: 8 named tables, plus typed
    blocks without names.
  - Only 3 of Garage's 20 `.e35` files have values checked against ECU
    Manager's own screen.
  - The main gap is therefore names, units and axes for the rest of the
    file, and an independent reference for them. MoTeC ECU Manager is
    installed on the owner's computer and can provide that.

1. MoTeC M1 ECU configuration and calibration extraction (closed 2026-12-15).
2. Legacy MoTeC ECU Manager configuration and calibration extraction (closed
   2026-12-16).
3. Additional data-logging formats afterward.

Both MoTeC ECU families are to be developed toward reliable,
independently validated extraction.

### M1-B C1-r2 — deferred nonblocking findings (recorded 2026-12-14; not scheduled)

Recorded at the C1-r2 implementation exit (final plan r3). None blocks
extraction accuracy, calibration integrity or the C1-r2 gate. Each needs
its own authorization.

- **Public limits digest (OD-P2, deferred).** The effective-configuration
  digest is in test transcripts and exit evidence only. Putting it in the
  canonical output would change content hashes and require baseline
  regeneration.
- **Wall time is not bounded.** Only work and memory are budgeted. At the
  defaults the measured worst cases are about 60–95 s (two stores, display
  tables) and 45 s (scalar items near the cap).
- **No runtime memory guarantee.** The tier-S admission figure (model v2,
  2 GiB) is an estimate from Python-heap measurements (tracemalloc). zlib,
  expat and liblzma internals, allocator fragmentation and the interpreter
  baseline (RSS) are not counted, and phases are summed, not interleaved.
- **Coefficient portability (E-7).** The model coefficients were measured
  on one CPython 3.13 build. Re-measure (Y-41g) on other versions and
  platforms before relying on the estimate there.
- **Recursive container walk.** `Node.walk` is still a recursive
  generator. Y-25b/c pass at the `depth` ceiling (256) from a caller about
  500 frames deep, so no change was made. An iterative walk would remove
  the remaining dependence on the interpreter's recursion limit.
- **Tag-guard semantics.** The start-tag guard is a linear scanner with the
  prototype regex's admit/refuse semantics. The regex form was quadratic on
  unterminated quotes and comments. Y-40j checks it against expat on the
  specified constructs only.
- **Y-40e test dependency.** Y-40e compares the dictionary with C1's parse
  by loading a hash-checked C1 snapshot from `local/` (HARNESS if absent).
  A frozen expected digest would make it self-contained.

### Core serialization: non-finite floats (recorded 2026-12-10, owner decision D-9; not scheduled)

`adef/core/envelope.py` `canonical_bytes()` calls `json.dumps` with
the default `allow_nan=True`. If an adapter passes a NaN or ±infinity
float in a canonical item, the core emits a bare `NaN`, `Infinity` or
`-Infinity` token, which is not RFC 8259 JSON. This was found during
the M1-A Antigravity reconciliation (AG-09;
`local/motec-m1/work/run-017/AG-07-08-05-09-EVIDENCE.txt`).

- **M1-B:** the MoTeC M1 adapter guards this at its own boundary,
  with structured non-finite values and a test that serialization
  succeeds with `allow_nan=False`. `adef/core` is **not** modified
  during M1-B.
- **Open:** whether the core should reject non-finite values, or
  serialize them strictly. That needs its own authorization, a review
  of every existing adapter's output, and a check of the effect on the
  content hashes of accepted adapters.

# Deferred — E2/Haltech research and backlog

Genuinely unresolved engineering work, not currently being worked because
no E2/Haltech initiative is active, preserved here in full rather than
archived as history. Includes still-open research questions (R001) and
confirmed-but-unapplied corrections; do not read anything in this group
as completed or historical.

## Unresolved technical questions

- **`TableUnits` numeric codes are unexplained.** Observed `2` (Base Fuel),
  `6` (Target Lambda), `13` (Base Ignition Angle) — no Haltech-published or
  Garage-held legend maps these to names. Not needed for the current
  adapter (units are resolved from `map-ids.json` by table name instead),
  but would remove the need for that cross-reference if ever decoded.
- **Axis psi conversions are provisional**, not read from any file:
  `(raw/10 - 101.3) / 6.89476` for "kPa absolute x10, shown in psi gauge",
  matching Garage's own `haltech_map_xml.CONVERT` constants for the
  identical units label, and now independently exact-integer-verified
  against the unlocked map for every axis checked (E2.3) — strong
  corroboration, still not proof of the underlying baro constant. Would be
  resolved by a working "Table Axis Setup" dialog (didn't render in E2) or
  a Haltech-published channel reference.
- **The one reproduced "wrong table copied" anomaly** happened once, during
  a confused run of UI troubleshooting, and did not reproduce across 4
  clean controlled trials afterward. E2.3 found a concrete, low-cost way to
  investigate it further (the bottom-left description panel's text is
  readable via UI Automation and names the active page exactly — see
  below) but did not yet run that check against a live copy. Still not
  characterized well enough to say whether it's a genuine intermittent NSP
  bug or an artifact of the troubleshooting state at the time.
- **The RPM (axis-1) column's raw stored values are not exposed via UI
  Automation's `TablePattern.GetRowHeaders()`** (E2.3) — it returns 19
  generic `"Row 1"`.."Row 19"` placeholders, not the RPM breakpoints shown
  on screen in that same column. Where those values actually live in the
  DataGrid's automation tree (a pinned column outside the reported
  `ColumnCount`? a separate sibling control?) was not resolved.
- **A genuinely conditional configuration page was not found or inspected**
  (REPORT.md §17.10) — every candidate examined so far (Transient Throttle
  - Stage 1, Lambda Corrections, and this round's two Corrections -
  Generic N - Conditions pages) turned out NOT to be an example: each is
  either an ordinary collapsed group or a mostly-greyed informational page
  whose own enable toggle happens to be off, not a case of fields
  appearing/disappearing based on another field's value. Still worth a
  deliberate, wider search specifically for enable/disable relationships
  between fields.
- **`Capture-NspScalarPage.ps1`'s label-attribution breaks down on
  composite condition rows** (REPORT.md §17.4) — found capturing
  Corrections - Generic 1/2's Conditions pages: a condition row combines a
  parameter-selector button, a comparison ComboBox and a numeric Edit field
  with no clean per-field UI Automation `Name` to pair as a label, so
  several sub-fields are captured under placeholder-looking labels ("is",
  "50.0", "And") instead of real names. The page-level toggles (Correction
  Type, Number Of Conditions, Conditions Enable) are captured correctly;
  only the condition rows' own sub-fields are affected. Values themselves
  are still correctly read - only their individual labels are unreliable
  for these specific rows. A real fix would need a different,
  page-shape-specific heuristic (e.g. reading each row's controls
  left-to-right by screen position rather than by UI Automation `Name`).
- **"kelvin x10, shown in F" now has two corroborating data points** (Fuel
  Prime Pulse's and Cranking's shared axis-2 breakpoints, both channel 229)
  but no verified `_AXIS_CONVERT` entry was added for it yet — still
  provisional pending a third independent check, per this project's
  practice of not converting until adequately verified.

## Deferred E2 objectives

- **E2.3 — a whole configuration subtree.** Resolved as far as capture goes
  (REPORT.md §17.5, corrected from round 2's §16.6): Fuel Tuning's own tree
  is now fully enumerated at **30 leaves** (24 visible + 6 hidden, found via
  F4/tree search), 30/30 (100%) have captured evidence, 0 deliberately
  uncaptured (Lambda Corrections resolved, §17.4), 0 inaccessible.
  Base Ignition Angle was found to belong to Ignition Tuning, not Fuel
  Tuning (§17.2), and is no longer counted in this subtree. Independent
  verification is now substantially wider: 24/28 captured tables (86%) have
  at least one form of independent corroboration (map.xml exact-integer
  and/or Garage's own OLD-method evidence, §17.6), up from 8/24 before
  round 3. Still open: function states and the relationships *between*
  pages (as opposed to each page's own content) are unstarted; whether NSP
  can enumerate its own expected content (vs. only showing what a human has
  already navigated to) is still unestablished — this inventory came from
  manually expanding every node and reading the tree, not from any such
  enumeration API; and automated navigation (REPORT.md §17.7) can now find
  and fill the search box without a guessed pixel coordinate, but still
  needs one human/computer-use click to select the desired filtered leaf.
- **E2.4 — the full Maserati calibration**, with enabled-vs-disabled vs.
  conditional-page accounting. Needs the F4 function list (already read for
  the OLD copy method, `nsp-functions.json` in Garage) cross-referenced
  against what the new copy method can reach.
- **E2.5 — FP Miata (Elite 1000, firmware 3.01.2), cross-model.** Under
  way (REPORT.md §25). Confirmed generalized with zero adapter code
  change: 47 axis tables + a 74-field scalar page captured and processed
  through the same `adef/run_slice.py`/adapters as Maserati, shape
  agreement and (where a conversion rule is already independently known)
  cell-level agreement confirmed against this car's own Garage evidence
  (**41 confirmed, 0 path-only, 3 inconclusive, 0 mismatch, 8
  no-ground-truth** — §25.5/§25.10/§25.13/§25.20–§25.23/§25.27, revised up
  from an initial 8/2/1/0, then 10/0/1/0, then 22/0/1/0 after the first
  subtree sweep, then 41/0/3/0/3 after the Engine Functions/Vehicle
  Functions/Engine Configuration sweep and the Stage 2 discovery, then
  41/0/3/0/8 after this round's Transmission subtree sweep found 5 more
  genuinely new tables). `tools/reconcile_garage_evidence.py` generalized first to a
  per-car `CARS` registry (§25.4), then fully externalized to
  `tools/reconcile_configs/<car>.json` (§25.12) — both cars' configs are
  tracked in git and neither needs a hardcoded Python name mapping
  (verified directly: `NAME_MAP = car["name_map"]` reads it from the
  per-car JSON at `main()`'s own call site, not from any script-level
  constant). Re-verified not to change Maserati's own result beyond a
  matching improvement (50→**53** confirmed, same investigation applied
  to Maserati's own legacy entries — §25.10). The "stored x10" axis-unit
  label on this car's Base Fuel/Base Ignition Angle column axes is now
  converted (`_AXIS_CONVERT`), independently verified against a second
  source before adding it (§25.11). The first subtree sweep (§25.13)
  added the whole Ignition Tuning tree, the Fuel Tuning remainder, and
  two more Sensors tables; this round's sweep (§25.20) added a
  representative 14 tables across the previously entirely-uncaptured
  Engine Functions subtree, all 5 of Vehicle Functions' single-cell
  settings (completing that subtree), and two more Engine Configuration
  single-cell settings — two new config sources (`engfunc`, `vehfunc`),
  zero Python code change. Still open: the remaining ~13 Engine Functions
  tables (same already-proven shapes, not a new capability), Electrical,
  Transmission, Generics, Haltech CAN System, OBDII CAN System, Datalog
  (settings/wiring-only in Garage's own transcription — no numeric table
  data there to capture, confirmed by checking, not assumed). Fuel
  Tuning Stage 2, confirmed genuinely absent from every FP Miata Garage
  source file (§25.14), was captured this round as new evidence (§25.22)
  — all-zero, consistent with this car's own "Number Of Stages: 1"
  setting — and deliberately left unmapped (NO_GROUND_TRUTH) rather than
  compared against anything that doesn't exist. (Three other live pages
  found via tree search while looking for Stage 2 - Nitrous Controller 1,
  Boost Control Corrections, EVAP Coolant Temp Correction, and this
  round's Cam Control - were checked against `nsp-functions.json` and
  turned out to already be honestly documented there as disabled
  functions, not a gap; see §25.14 for why that check mattered.) Whether
  the row-order and per-table-channel-id findings generalize was not
  specifically re-tested beyond what the captured tables already show (no
  contradiction found). This round's Transmission subtree sweep
  (§25.27) found Garage's "settings/wiring-only" conclusion was NOT
  exhaustive after all for this one subtree: 5 genuine, previously-
  uncaptured calibration tables exist under Transmission Control's own
  child pages (Auto Mode Shift Points, RPM Shift Point, Shift Inhibit,
  Shift Duration, Flat Shift Link Delay) — Garage's own
  `nsp-transmission.json` only ever transcribed the top-level
  Transmission settings page, never walked into any `Function:` toggle's
  own subtree. Electrical and CAN were live re-checked and ARE genuinely
  settings-only, as previously concluded.
- **ListBox extraction** (named open in §25.15) — implemented and tested
  as a diagnostic in the prior round (§25.21); brought to full production
  quality this round (§25.25): `-OutFile`/active-page verification added,
  a canonical `haltech_nsp_listbox_snapshot` format defined, a new Python
  adapter (`adef/adapters/haltech_nsp_listbox_adapter.py`) written
  following the scalar-page adapter's own pattern, and two new regression
  tests (T21/T22) added — **33/33 tests pass**. NSP's Datalog
  channel-selection lists expose `ListItem` elements under an unnamed
  `ControlType.Table` parent, not `ControlType.List` as first assumed (a
  generalizable UI Automation finding for any future NSP page with this
  kind of UI, not specific to Datalog); the production capture reproduced
  Garage's own independently transcribed 8-channel "Group 1" list exactly,
  word-for-word — a genuine blind confirmation. Group labelling (there is
  no UI-Automation-reachable "Available Channels"/"Channels in Group N"
  header text — confirmed by `Probe-NspListLabels.ps1`) is done by
  on-screen position and explicitly marked `labelMethod: "position"`
  rather than presented as an NSP-reported name. The nearest-counter
  cross-check this round caught and fixed a real bug in itself: without a
  distance cutoff, "Available Channels" (327 items) was falsely attached
  to Group 1's own "8 / 20 Channels" counter; fixed with a 50px cutoff.
- **Capture-safety hardening** (named open implicitly by §25.13's
  incident) — a separate, standalone `Confirm-NspFocus.ps1` (§25.19)
  checked OS focus and the composite-overview-page risk pattern in the
  prior round; this round (§25.26) INLINES both checks directly into
  `Capture-NspTable.ps1` and `Capture-NspScalarPage.ps1` themselves, so a
  capture cannot proceed on an unchecked focus assumption rather than
  relying on an operator remembering to run a separate script first.
  `Confirm-NspFocus.ps1` itself is unchanged and still usable standalone.
- **OCR/vision and disabled/hidden-function enumeration** (named in the
  E2.1 objective list) — not investigated; UI Automation (below) was
  investigated instead and answered part of this list more cheaply.
- **A REA/Ghidra research prompt, via Antigravity** — a concrete question
  list now exists (REPORT.md §25.18), grounded in actual gaps this
  project's own tooling cannot close further (the one INCONCLUSIVE
  table's true scale factor, `TableUnits`' numeric-code legend,
  `map-ids.json`'s own unresolved parameter matches, `divide_by`/`convert`
  provenance, firmware-schema differences, FP Miata's missing unlocked
  `map.xml`). This round delivered the actual handoff document,
  `ANTIGRAVITY_RESEARCH_PROMPT.md` (REPORT.md §25.24) — reviews this
  project's own findings first (to avoid duplicating completed research),
  names `NSP.dll` as the primary target, confirms NSP is .NET 9 managed IL
  (a .NET decompiler, not Ghidra's native disassembler, is the directly
  applicable tool) and flags that `NSP.deps.json` lists `Obfuscar/2.2.49`
  — `NSP.dll`'s own symbol names are very likely renamed. Still identified,
  not pursued, by ADEF itself — REA/Ghidra are the car owner's own separate
  tools, run through a different environment than this one.
- **Composite-control extraction, continued** (REPORT.md §25.28) — three
  further composite-control shapes found this round, documented as
  investigation findings rather than force-fit into an existing adapter:
  dynamic condition-builder pages (Shift to First, Spool-up Gear — rows
  share a generic "is" label with no positional disambiguation, and their
  channel-select/value controls aren't reached by the existing Edit/
  ComboBox/CheckBox walk at all), a 2×10 grid-of-ComboBoxes page (Outputs
  For Gear), and button-triggered calibration controls (Paddle Shift
  Inputs' "Calibrate" buttons — out of this project's offline-only scope
  by definition, not a capture gap).
- **Measurement-category taxonomy** (REPORT.md §25.29) — this round
  clarified, in writing, the mapping between the instruction's five terms
  (captured/corroborated/exactly verified/inconclusive/unverified) and
  this project's existing mechanisms: "corroborated" = ratio/shape-
  consistent against Garage's hand transcription (`CONFIRMED` in
  `reconcile_garage_evidence.py`); "exactly verified" = cell-for-cell
  against an unlocked `map.xml`'s binary (Maserati only —
  `haltech_nsp_adapter.py`'s own `verification` block; FP Miata can never
  reach this tier, having no unlocked map); "inconclusive" = compared but
  undecidable (both sides all-zero); "unverified" = captured with no
  ground truth to compare against at all (`NO_GROUND_TRUTH`/`PATH_ONLY`).
  No code changed; this closes a real risk of conflating "corroborated"
  with "exactly verified" when reporting FP Miata's own numbers, since
  that car can only ever reach the former.

## Windows UI Automation (E2.3 / E2.3 continuation) — investigated, partially usable

Probed read-only via PowerShell's built-in `System.Windows.Automation`
against the live, offline Maserati session (no pip install, no click sent
to NSP). Full writeup: REPORT.md §14.2, §15.1–§15.3. Summary:

- **Usable now**: an open table's grid is a real `DataGrid`
  (`GridPattern`/`TablePattern`) — every cell's displayed value and every
  axis-2 column-header breakpoint are readable by (row, col) without pixel
  coordinates. The page tabs (Main/Idle Control/...) are real `TabItem`s,
  selectable via `SelectionItemPattern`. The bottom-left description panel
  reliably names the currently active page via `ValuePattern` — live-tested
  twice as a before/after check around a real "Copy Entire Table" (§15.1),
  confirming page-selection/clipboard synchronization rather than assuming
  it.
- **Also usable now (E2.3 continuation, §15.2)**: scalar settings fields
  (`Edit` controls), dropdown enumerations (`ComboBox`, `ValuePattern`
  already returns the resolved display string, not a numeric code) and
  checkboxes (`CheckBox`/`TogglePattern`) on a non-table settings page are
  all directly readable with no clipboard step at all — a cleaner, simpler
  capability than the table case.
- **Not usable, now confirmed three independent ways (§15.3, §17.7)**: the
  left navigation tree (where every tuning table actually lives) is
  entirely custom-drawn — no `Tree`/`TreeItem` control anywhere in the UI
  Automation tree, no native `TreeView`/`ListView` HWND underneath the
  custom painting (raw Win32 `EnumChildWindows`), AND (checked round 3) no
  UI Automation element anywhere in the window is named after a filtered
  tree leaf even after the search box has narrowed the tree down to it, and
  neither `Tab`+`Down` nor `Down` alone inside the search box moves any
  tree selection. Programmatic, non-pixel tree-item selection is not
  achievable by any method tried for this NSP build. The tree's own
  **search/filter box**, however, IS a real, UIA-addressable `Edit` control
  and filters the tree deterministically by name (§15.1) — and round 3's
  `Search-NspTree.ps1` now locates and fills it via UI Automation alone (no
  guessed pixel coordinate, no `triple_click` select-all failure mode),
  leaving only the final leaf-selection click as a manual step.
- Cell values read via `GridPattern` are at **display precision only** — no
  better than the OLD copy method, and worse than "Copy Entire Table"'s raw
  stored integers. UI Automation is a candidate *complement* (active-table
  verification, structural cross-check, scalar/enum reading) to the
  clipboard method, not a replacement for it on tables.
- **Which mechanism applies to a given page is discovered per page, not
  assumed** (REPORT.md §16.4): a page that visually looks like a single
  scalar value can still be drawn in NSP's custom table grid, with no
  Edit/ComboBox/CheckBox control at all (`Fuel Tuning - Stage 1 - Flow
  Rate` — `Capture-NspScalarPage.ps1` correctly refused it; the table
  adapter's clipboard copy worked instead).

## Capture Reliability and Automation Improvements

Consolidated 2026-12-08: Grok independently reviewed this project's
Windows UI Automation approach; ChatGPT then reviewed Grok's
recommendations against the actual committed capture scripts. Entries
below are de-duplicated against what this backlog and REPORT.md already
said, and marked by status — **DONE** (built and verified this round),
**PARTIAL** (some real progress exists, not the full recommendation), or
no mark (not yet started). A **demonstrated defect** is something that
actually happened and was observed (an incident); a **potential risk** is
a plausible failure mode nobody has yet triggered or confirmed. Preventing
accidental calibration changes is this list's own standing immediate
priority, ahead of every other item here — consistent with why focus
verification (below) was built before anything else on this list.

### High priority

- **Integrate foreground-window and process-identity verification directly
  into scripts that issue mouse or keyboard input.** **DONE** this round
  (REPORT.md §25.26): `Capture-NspTable.ps1` and `Capture-NspScalarPage.ps1`
  now call `GetForegroundWindow`/`GetWindowThreadProcessId` themselves,
  immediately after `SetForegroundWindow`, and abort before any click/key
  if the requested process doesn't actually have OS focus. Demonstrated
  defect this addresses: a second NSP instance was spawned once because the
  first wasn't actually OS-focused when a click was sent (§25.15) — not a
  hypothetical.
- **Replace the fixed `Down ×4` context-menu selection with verified
  identification of the intended command where possible.** Not started.
  `Capture-NspTable.ps1` still sends a fixed `{DOWN 4}{ENTER}` key sequence
  to reach "Copy Entire Table (Including Axis Setup)", relying on that
  menu item's position being structurally stable (confirmed unchanged
  across every table/shape captured so far, including single-row tables —
  not merely assumed). A verified alternative would read the open context
  menu's own items via UI Automation (`MenuItem` controls, if NSP's
  right-click menu exposes any — not yet checked) and select by matched
  Name rather than by position. Potential risk, not yet a demonstrated
  defect: no capture has yet selected the wrong menu item in practice.
- **Strengthen clipboard validation beyond sequence-number freshness**,
  including source ownership where determinable, expected payload
  structure, table identity and axis signatures. **PARTIAL**: sequence-
  number freshness (`GetClipboardSequenceNumber`) and payload-structure
  checks (`AxisValues1`/`AxisValues2` breakpoint counts against
  `-ExpectedAxis1Count`/`-ExpectedAxis2Count`, when supplied) already exist
  in `Capture-NspTable.ps1`. Not yet done: clipboard **source/owner**
  verification (Win32 `GetClipboardOwner` compared against the NSP
  process, so a capture can tell a stale copy from an unrelated
  application's clipboard write from a genuine NSP copy, not just "did the
  sequence number change at all") and a **table-identity/axis-signature**
  check beyond raw breakpoint counts (e.g. the axis values themselves, not
  just how many there are) — this second piece overlaps with `tools/
  reconcile_garage_evidence.py`'s own shape+ratio check, but that runs
  later, in Python, after the fact, not as an immediate PowerShell-side
  gate before the file is even written.
- **Improve composite-control field identity and label attribution.**
  **PARTIAL**: the ListBox case is fully solved this round (position-based
  labelling, explicitly marked as a heuristic, cross-checked against each
  group's own on-screen counter — REPORT.md §25.25). Three further
  composite-control shapes were found and documented this round but not
  yet captured or adapted (REPORT.md §25.28): dynamic condition-builder
  pages (every row's comparison-operator ComboBox shares one generic "is"
  label, with no positional disambiguation, and the per-row channel-select
  control and numeric value field aren't reached by the existing capture
  at all), a grid-of-ComboBoxes page, and button-triggered calibration
  controls (out of scope — they require a live ECU connection). Extending
  capture to the condition-builder shape specifically would need to walk
  rows by position, the same technique the ListBox fix already
  established, rather than relying on control Name alone.
- **Improve enumeration of hidden and dynamically generated configuration
  pages.** **PARTIAL**: this round's live Transmission subtree sweep
  (REPORT.md §25.27) found Garage's own transcription had not walked into
  five `Function:`-toggle child pages that turned out to hold real,
  previously-uncaptured calibration tables — a demonstrated instance of
  exactly this problem, not a hypothetical. The underlying capability gap
  is unchanged, though: there is still no general, automated way to
  enumerate "every child page a `Function:` toggle might expose" short of
  manually opening each one and checking — the nav tree itself remains not
  UI-Automation-addressable (see "Windows UI Automation" above), so this
  stays a live, visual, per-subtree sweep, not a programmatic enumeration.
- **Strengthen active-page identification when NSP displays a focused
  control's tooltip instead of the page title.** Already a known,
  disclosed issue, not new: see "Deferred improvements" below (the
  Ignition Tuning/Ignition System "hybrid" group+content pages finding) —
  a demonstrated defect, worked around pragmatically (matching
  `-ExpectedPageSubstring` against the focused control's own tooltip text
  instead of a fixed page title) but not fixed at the root. Not
  re-investigated this round; consolidated here rather than duplicated.
- **NSP's own unsaved-changes flag is not trustworthy evidence of whether a
  value actually changed, in either direction.** **Demonstrated defect**,
  found this round (REPORT.md §25.30): while navigating FP Miata's
  Generics/Haltech CAN System subtrees, NSP's title bar unexpectedly showed
  an unsaved-changes marker with no corresponding entry in NSP's own Undo
  stack (Edit > Undo was greyed out) — meaning the dirty flag can be set by
  pure navigation/selection (a false positive for "something changed"), and
  conversely an empty Undo stack cannot be fully trusted to prove nothing
  changed either (not every control's edit may be undoable). No source file
  was at risk, since this project's working copies are never saved
  regardless (§25.30's own resolution: File > Exit NSP > Discard), but this
  directly affects the priority on preventing accidental calibration
  changes during live navigation. Not yet investigated: whether the dirty
  flag can be read via UI Automation (e.g. the title bar's own Name
  property) and checked as a precondition/postcondition around navigation
  clicks, the same discipline already applied to focus and active-page
  verification.

### Medium priority

- **Replace fixed delays with bounded, condition-based waits.** Not
  started. Every capture script currently uses fixed `Start-Sleep`
  durations (e.g. 300ms after `SetForegroundWindow`, 400ms after a
  right-click) rather than polling for the actual condition (window
  foregrounded, menu open, clipboard changed) with a timeout. Potential
  risk, not yet a demonstrated defect: no capture has yet failed from a
  slow machine or a slower-than-expected NSP response in practice, but a
  fixed delay is inherently a guess at a system-dependent constant.
- **Retry read-only operations safely without blindly repeating input
  commands.** Not started. Relevant mainly to the diagnostic/probe scripts
  (`Get-NspActivePage.ps1`, `Confirm-NspFocus.ps1`, the `Probe-*.ps1`
  family) which send no input at all and so could safely retry a flaky
  read; the capture scripts themselves (`Capture-NspTable.ps1` etc.) send
  real input (a right-click, keystrokes) and must NOT be blindly retried
  without re-verifying focus/page identity first each time, which the
  existing exit-code-per-failure-reason design already supports (a caller
  can re-run the whole script, which re-checks everything, rather than
  retrying a sub-step) — but no caller currently does this automatically.
- **Standardize PowerShell STA execution where required for clipboard
  operations.** Not started/not yet confirmed necessary. `System.Windows.
  Forms.Clipboard` (used by `Capture-NspTable.ps1`) classically requires
  an STA thread; this project's scripts are invoked via `powershell -File`
  from a interactive console, which defaults to STA, and no clipboard
  failure attributable to apartment state has been observed — but this has
  not been explicitly verified (e.g. `[System.Threading.Thread]::
  CurrentThread.GetApartmentState()`), and a caller invoking these scripts
  a different way (a background job, a non-default host) could hit this
  silently. Potential risk, not a demonstrated defect.
- **Detect process privilege-level mismatches; prefer normal non-elevated
  execution.** Not started. If NSP were ever run elevated while the
  capture script runs as a standard user (or vice versa), Windows UIPI
  would silently block input between the two with no clear error from
  this project's own scripts. Not currently checked. This project's own
  NSP session has always run non-elevated so far; no instance of this
  failure mode has been observed.
- **Investigate DPI awareness and test display scaling at 100%, 125% and
  150%.** Not started. All capture work to date has used whatever scaling
  this project's own development machine happened to be set to at the
  time (not recorded/pinned); UI Automation's `BoundingRectangle` values
  are generally DPI-aware (reported in physical pixels regardless of
  scaling) so the *existing* scripts likely degrade gracefully, but this
  has not been deliberately tested across scaling factors, only assumed
  from how UI Automation is documented to behave.
- **Add negative tests for lost focus, stale clipboard content, incorrect
  page identity, unexpected menu structure and malformed capture data.**
  **PARTIAL**: "malformed capture data" already has real coverage at the
  Python/parser layer — N9/N10/N11 (`tests/run_tests.py`) specifically
  test malformed/edge-case clipboard-text and scalar-snapshot shapes being
  correctly rejected or correctly accepted. "Lost focus," "stale clipboard
  content" (beyond the sequence-number check itself), "incorrect page
  identity" and "unexpected menu structure" have NO automated test
  coverage at all — these are live PowerShell-script behaviors against a
  real NSP window, and this project has no harness for driving or mocking
  a Windows UI Automation target in an automated test (every verification
  of these paths so far has been a manual, live, one-off check during a
  capture session, documented in REPORT.md as it happened — e.g. §25.26's
  live re-test of the focus check). Building such a harness (a fake/mock
  `AutomationElement` tree, or a scripted decoy window) is a real,
  unstarted piece of work, not a small addition.

### Research opportunities

- **Evaluate local open-weight vision models for identifying custom-drawn
  navigation-tree items, menus and composite controls.** Not started.
  Directly relevant to the one capability gap UI Automation itself cannot
  close (the nav tree is entirely custom-drawn with no addressable
  `Tree`/`TreeItem` control — see "Windows UI Automation" above): a vision
  model reading a screenshot could in principle identify and locate a tree
  leaf by its rendered text, where UI Automation's own property tree
  cannot. Unexplored; no local open-weight vision model has been evaluated
  against this project's own NSP screenshots.
- **Evaluate OCR as a complementary extraction method.** Not started as
  its own effort — but see "OCR/vision and disabled/hidden-function
  enumeration" below (Deferred improvements): UI Automation was
  investigated instead and answered a meaningful part of what OCR might
  have been needed for, more cheaply, for the specific problems tackled so
  far. OCR remains genuinely unexplored for the problems UI Automation
  cannot solve (the nav tree, custom-drawn composite controls).
- **Investigate deterministic navigation and batch capture that do not
  require continuous commercial AI assistance.** Not started. Every
  capture to date has been driven interactively, with a human or an AI
  agent choosing which tree leaf to click next and which capture script to
  run. A deterministic batch mode (e.g. a scripted list of tree-search
  queries + expected-page-substrings + output paths, run unattended) is
  possible in principle given what this project's tooling already proves
  works (the search box is UI-Automation-addressable; only the final
  leaf-selection click is not) but has not been built — the remaining
  blocker is specifically the final click-the-filtered-result step, which
  still has no non-pixel addressing method (see "Windows UI Automation"
  above, confirmed three independent ways).

## R001 Definition-Driven Extraction (2026-12-08 research evaluation)

Antigravity's "Haltech Reverse Engineering Research 001" (R001), run in a
separate workspace (`C:\Users\hadal\Documents\nexmap-decoder`, untouched
by ADEF), was independently evaluated this round — reproduced directly
(not just read), not assumed. Full writeup: REPORT.md §27. Summary:

- **Confirmed by independent reproduction, not just R001's own report:**
  `scripts/prototype_extract_map.mjs`, run on this machine, extracted
  258/258 Maserati tables from an unlocked `map.xml` using `.hdef` schema
  metadata alone and matched 68/68 of ADEF's own clipboard captures
  cell-for-cell and axis-for-axis. A standalone demonstration decoder
  ([tools/experimental/definition_driven_unit_decode.py](../tools/experimental/definition_driven_unit_decode.py))
  correctly resolved two of FP Miata's own already-captured tables'
  `TableUnits` codes (13→Angle/÷10, 97→PercentPerRpm/÷100) against R001's
  schema JSON.
- **FP Miata's "334 tables" figure is schema-only, not value-verified**
  (REPORT.md §27.3) — do not treat it as equivalent to Maserati's 258/258
  extraction-and-verification result. Closing that gap needs either an
  independently-unlocked FP Miata `map.xml` (not this project's to
  produce) or direct `.nexmap` decryption (not attempted — out of ADEF's
  own scope, belongs in the research workspace if pursued at all).
- **Deferred, scoped follow-up, NOT applied this round per explicit
  instruction** ("do not immediately rewrite the existing Haltech
  adapters"): `adef/adapters/haltech_nsp_adapter.py` currently uses
  provisional constants independently confirmed stale by this evaluation —
  line 191's `(raw/10 - 101.3) / 6.89476` pressure conversion (Haltech's
  own exact piecewise points: `1013->0, 2013->14.5` psi) and line 43's
  docstring claim that "channel IDs are per-table" (R001 shows `224`/
  `385`/`407` are global `DataId`s that dynamically switch `UnitType` via
  `CondProperties`, not per-table IDs). Also unapplied: the exact
  `273.1 K` (not `273.15 K`) temperature zero point. These are real,
  confirmed corrections, not hypothetical — but applying them is adapter
  surgery with its own regression-test implications, intentionally left
  for a dedicated future round rather than folded into this checkpoint.
- **Architecture, if/when this graduates beyond demonstration:** a
  definition-driven unit decoder would take a locally-held, user-supplied,
  non-repo-tracked schema path (same pattern as `local/haltech-nsp/` and
  the optional `map_xml` input) — ADEF's tracked repository must never
  bundle Haltech's `.hdef` files, `structure.xml`, or any direct
  derivative (Haltech EULA Clauses 8–10, independently confirmed by
  reading `HaltechEULA_v1.0.1.txt` directly this round, not just trusting
  R001's paraphrase — REPORT.md §27.1). Clipboard/UI Automation extraction
  stays as the independent verification path either way (REPORT.md
  §27.5) — this is an addition to ADEF's evidence base, not a planned
  replacement for E2.

**UPDATE — R002-A (2026-12-08, same-day follow-up instruction): graduated
from demonstration to a real, tested production adapter.**
`adef/adapters/haltech_definition_adapter.py` now exists, registered
alongside the other three Haltech adapters, with its own regression tests
(**T23**, synthetic, always runs; **T24**, real Maserati evidence,
SKIPPED without it — both pass on this machine, full writeup REPORT.md
§28). Through this adapter's OWN code (not Antigravity's script),
confirmed independently a second time: 258/258 Maserati tables, 142/142
function enablers, the same 49-unique/19-ambiguous/0-no-match split
against all 68 ADEF clipboard captures, and — newly computed this round,
not merely re-asserted from R001 — that channel `DataId 384` (RPM) is
reused as the axis channel of **96** different tables and `224` (Manifold
Pressure) of **48**, independently confirming the "channels are global,
not per-table" correction with fresh numbers (REPORT.md §28.5). The
pressure/temperature constant corrections now have concrete before/after
numbers (REPORT.md §28.4: `14.50377` vs `14.50000` psi at `raw=2013`;
`99.950` vs `100.000` °C at `raw=3731`) — still **not applied** to
`haltech_nsp_adapter.py` itself, per instruction item 10 ("keep the
existing ... adapters operational") and the standing discipline against
unscoped adapter surgery; this remains the one open, scoped follow-up.
FP Miata's own value-level gap (§27.3) is unchanged — still schema-only,
still a separate Antigravity research task's own scope, not duplicated
here.

**UPDATE — R002-B (2026-12-08, same-day follow-up instruction): FP
Miata's value-level gap is closed; EnableOn generalized; tuner-lock
refusal added.** Full writeup REPORT.md §29. In order:

- **FP Miata now reaches the same value-verified tier as Maserati.** A new
  optional `map_entries` manifest companion (adapter docstring, OPTIONAL
  EXTERNAL INPUT 5) reads a generic, externally-produced `{dataId:
  hexBytes}` JSON sourced directly from the original `.nexmap` — no
  previously-unlocked `map.xml` needed. Through the adapter's own code:
  334/334 tables, 161/161 function enablers, **52/52** ADEF clipboard
  captures exact, `0` no-match (new **T25** regression test, real
  evidence, SKIPPED without it).
- **A real bug caught and fixed in the process**: the first run against
  real FP Miata evidence produced 49/52, not 52/52 — all 3 misses were
  the Transmission Control tables whose row axis is a `structure.xml`
  `FixedValue` constant, not a per-car stored scalar (REPORT.md §29.3).
  Fixed by extending the schema generator and the adapter's axis-reading
  code to fall back to that constant only when the scalar is genuinely
  absent from the map.
- **`EnableOn` generalized from a single OR-block to a full AND/OR/NOT
  tree** (a generic, manufacturer-neutral JSON shape this project defines
  itself, schema_version 2, backward-compatible with the v1 shape).
  Honest, measured coverage reported, not assumed complete: this
  evaluator fully resolves only **48/334** FP Miata tables and **43/258**
  Maserati tables (the rest use arithmetic/ternary/per-element-indexed
  `equ` expressions this project deliberately does not evaluate) — a real
  **~14–17%** resolution rate against the external tool's own claimed
  100%. Implementing full `equ`/`d0` evaluation in Python is explicitly
  deferred, not attempted, per "prioritize demonstrated results over
  speculative implementation." New **N13** regression test covers the
  tree evaluator's AND/OR short-circuiting.
- **Tuner-lock refusal, independently enforced**: a `map_entries` file
  whose own `is_protected` is true is unconditionally refused
  (`ValueError`), mirroring the external tool's own refusal rather than
  trusting it to have already happened upstream. New **N12** regression
  test.
- **Remaining R002 limitations, explicitly disclosed, not implemented
  this round** (2026-12-08 instruction's own list): Nexus and `.hdef2`
  support; multi-slice (`SliceAxis`-driven) table selection — a table's
  true maximum dimensions are reported and flagged `multiSliceUntested`
  when `> 1`, but no slice-walking logic exists, since R002-B's own report
  states every validated real capture on both cars had `activeSlices ==
  1` (nothing to test against yet); display-unit preference selection
  (first `UnitType` variant only, not the user's chosen unit system);
  scalar-setting and enumeration (`ListItem_*`) extraction (schema
  contract remains table/function-enabler-scoped); F4-vs-MenuTree
  function-state scope deltas; IO pinout extraction; sensor
  calibration-curve decoding.
- **Licensing and distribution review — still open, explicitly not
  resolved this round** (REPORT.md §29.6): production *distribution* of
  anything (ADEF, or a build depending on the external research tool) is
  kept as a question separate from local interoperability research, and
  the external report's own `s.47D` argument is not treated as settling
  it. ADEF's own repository/adapter code is unaffected either way (still
  zero Haltech DataIds, zero decryption logic, zero vendored schema) —
  what remains genuinely open is whether, and under what terms, the
  *external* `nexmap-decoder` tool or its output could ever be
  distributed, which needs actual legal review this project cannot
  provide.
- **Test-suite bug found and fixed along the way, unrelated to Haltech**:
  T10's filename-derived privacy-token check matched raw substrings
  (`"MODE"`, from an unrelated real evidence file's name, collided with
  the common word "MODEL" that this round's new evidence legitimately
  contains). Fixed to match on word boundaries instead — still catches a
  real leaked word, no longer flags an unrelated longer word.

**UPDATE — R002-C (2026-12-08, same-day follow-up instruction):
EnableOn resolution gap closed; v3 generalized grammar; unit-conversion
corrections applied; provenance cross-check added.** Full writeup
REPORT.md §30.

- **The "~14-17%" figure above is CORRECTED, not merely superseded**: it
  was never a fundamental limitation of what this project's "never guess"
  evaluator design can resolve. Root cause (confirmed by direct
  inspection, then fixed): the schema generator was blindly emitting
  `equ_unsupported` for every `equ=`-attribute-syntax EnableOn leaf,
  without ever attempting to parse it, even though ~84-85% of those
  leaves (on both real cars) are the exact same semantic shape the
  already-supported `cmp` node already handled — just written via a
  different XML attribute. A generic, manufacturer-neutral expression
  grammar (arithmetic, bitwise, shift, ternary, indexed element
  references — the generalized ValueNode/BoolNode shape now documented in
  `haltech_definition_adapter.py`'s own module docstring, schema_version
  3) now resolves **every** EnableOn condition on both real cars to a
  definite True/False: FP Miata 31 true/303 false/**0 unknown** (334/334
  tables), Maserati 58 true/200 false/**0 unknown** (258/258 tables) —
  verified three independent ways: (1) leaf-by-leaf cross-validation
  against the external research tool's own unmodified evaluator over
  every real table on both cars (334/334 and 258/258 agreement, 0
  disagreements, 0 parse failures), (2) through ADEF's own Python adapter
  code against the regenerated real schemas (new **T26**/**T27**
  regression tests, SKIPPED without local evidence, PASS on this
  machine), and (3) a dedicated, independently-constructed synthetic
  fixture (new **T28**, always runs, no real evidence needed) exercising
  every ValueNode/BoolNode kind individually, including the signed-type
  annotation correctness detail (a byte read as its schema-declared
  signed type, not guessed from byte length alone — proven necessary: a
  real DataId declared type `-8` used in a condition would read 255
  instead of -1 if the signed annotation were dropped) and the
  never-guess discipline around missing data.
- **Unit-conversion corrections from the prior round's "justified change,
  not yet applied" note are now applied**: `haltech_nsp_adapter.py`'s
  pressure-axis conversion (`"kPa absolute x10, shown in psi gauge"`) now
  uses Haltech's own exact piecewise points (`(raw - 1013) * 0.0145`)
  instead of the ~0.026%-off approximation; the docstring's "channel IDs
  are per-table" claim is corrected to "global, dynamically reassigned."
  The temperature-zero-point correction (273.1 K, not 273.15 K) remains
  disclosed but dormant — no committed fixture or real capture exercises
  a temperature-labeled axis, so there is no code path to correct yet;
  inventing one speculatively was deliberately not done.
- **Padding semantics surfaced**: a table's cells outside its active
  (vs. maximum) dimensions are still allocated storage and are not
  guaranteed to read as zero. `haltech_definition_adapter.py` now reports
  `paddingNonZeroCells` per table, independently computed from this
  adapter's own data (not copied from the external tool, whose own
  identical concept was read only to confirm the convention is sound).
  Real finding: 95/334 FP Miata tables and 91/258 Maserati tables have
  nonzero padding.
- **"Stored vs. default value" reviewed, not invented**: neither the
  externally-supplied schema contract nor the external research tool's
  own code expose a distinct "definition default value" separate from
  stored/absent — `"stored": true/false` remains the only such
  distinction this project's evidence actually supports.
- **Provenance/source-integrity review (priority 8) — real gap found and
  closed**: before this round, nothing identified which `.hdef`
  definition a schema or a `map_entries` file came from, so nothing
  stopped pairing a schema for one car/firmware with another car's map
  data — every byte would still parse, silently producing wrong results.
  Both file formats gained an OPTIONAL `source_hdef_md5` field; when both
  are present and disagree, `extract()` now refuses outright
  (`ValueError`), the same unconditional-refusal discipline as the
  tuner-lock case; when one or both are absent (every file produced
  before this round), extraction still proceeds, with a disclosed warning
  that the cross-check could not be made. New **N14** regression test.
- **Ambiguous-match detail, not just a count (priority 5)**: the
  definition-vs-clipboard validation cross-check's `ambiguousDetails`
  field now names exactly which candidate `DataId`s tie for each
  ambiguous capture, not merely a count — making the distinction between
  a DEFINITION identity (unconditional, from the schema's own `DataId`)
  and an AMBIGUOUS VALUE-ONLY clipboard match concrete rather than only
  asserted.
- **New negative tests (priority 7)**: **N14** (mismatched firmware/car
  definition refused), **N15** (malformed `format` string, corrupted
  non-hex map entry, and a schema missing its required `tables` list all
  rejected cleanly at load time, never a crash or a silently-wrong
  result).
- **All prior adapters, tests and fixtures preserved unmodified in scope**
  (priority 9): T1-T25 unchanged in behavior (T25's underlying real
  schema file was regenerated with the richer grammar, which is why
  T26/T27 exist as new, additional assertions rather than edits to T25
  itself); the v1/v2 EnableOn shapes and `_eval_simple_enable_on` remain
  byte-for-byte as committed. Grok's recommendations above and the
  "remaining R002 limitations" list are unchanged by this round except
  where this round's own work directly closed one of them (EnableOn
  resolution; the two unit-conversion corrections now applied).
- **Full suite: 43/43 passing, 0 skipped on this machine** (T1-T28, N1-N15,
  T2), up from 38/38 at the end of R002-B.

**UPDATE — E2.6 (2026-12-08, independent ChatGPT engineering review
corrections, baseline `f296285`): see REPORT.md §31 for the full
finding-by-finding writeup.** Eight findings (F01-F08), all investigated
and addressed:
- **F01 completeness accounting**: a present DataId alone no longer
  establishes complete extraction - `valueComplete`/`incompleteReason`
  added per table/function; `extracted` now requires a full, byte-complete
  read, not merely `stored`. `_read_int_array` previously returned a
  SHORTER list on insufficient bytes instead of `None` - fixed.
- **F02 unknown axis semantics**: axis enablement is now tri-state
  (confirmed enabled / confirmed disabled / undetermined) - an
  undetermined axis was previously indistinguishable from a confirmed-
  disabled one. An out-of-range axis Count is now rejected, not used as-is.
  Every substitution of a table's maximum dimensions for a genuinely
  unknown active count is now explicitly flagged
  (`activeDimensionsSubstituted`).
- **F03 provider provenance**: five new optional `map_entries` fields
  (`source_calibration_sha256`, `provider_id`, `provider_version`,
  `extraction_method`, `verification_scope`) plus three on
  `schema_metadata`; every run now carries an explicit
  `verification.provenance` block stating what is and is not established -
  a matching `source_hdef_md5` is stated literally as proof the two
  SUPPLIED FILES agree with each other, never as proof of original
  calibration identity.
- **F04 conditional evaluator correctness**: three previously-latent gaps
  closed - an unrecognized/missing `group` operator no longer silently
  falls through to "and"; a `ternary` with no `cond` no longer reuses the
  unrelated top-level "no enable_on means true" convention; a `type`-less
  `elem` no longer GUESSES a width from byte length. None of the three was
  exercised by either real schema - T26/T27's 31/303/0 and 58/200/0 are
  unchanged.
- **F05 validation accuracy**: `_run_validation` now shares its per-table
  builder with `extract()` itself (one implementation, not two that could
  drift). Axis-channel-ID comparison added as a candidate filter -
  measured effect: FP Miata's ambiguous/unique split improved from 14/38
  to 13/39 (one capture newly disambiguated), zero regressions. A
  `TableUnits`-code comparison was ALSO tried, per the finding's own
  wording, and REJECTED after breaking 4 real FP Miata matches - the
  capture's `TableUnits` code and the schema's `unit_type` code are
  provably not the same numbering scheme (verified: a genuine "Base Fuel"
  match pairs capture `TableUnits: 92` with schema `unit_type: 2`). This
  negative result is recorded, not silently dropped.
- **F06 regression test strength**: T24 now asserts `extracted`/`unknown`
  counts, not just `expected`. T26/T27 now diff ADEF's own per-DataId
  result against a freshly re-run EXTERNAL per-table reference (re-running
  the Antigravity research workspace's own, unmodified equ-evaluator
  read-only - nothing in that workspace was touched) - all 334 and all 258
  individually agree, not merely the aggregate totals. 5 new negative tests
  (N16-N20).
- **F07 privacy and identity**: a capture's own on-disk FILENAME is no
  longer emitted in `ambiguousDetails` (this project's own corpus has real
  examples of a filename carrying a person's name - T10). `run()` was
  calling `sha256_hex()` of the manifest's own bytes instead of this
  adapter's own companion-aware `identity()` - a real inconsistency
  between direct and orchestrated execution, now fixed. A narrow
  email/VIN-shaped pattern scan was added over externally-supplied schema
  text before canonical emission.
- **F08 provider contract validation**: `schema_version` outside `{1,2,3}`
  is now refused. `is_protected` must now be an explicit JSON boolean - a
  MISSING `is_protected` key previously defaulted to "unprotected", exactly
  the finding's own central warning ("missing protection evidence must not
  be represented as confirmed unprotected status"). Scalar widths outside
  the six documented types are rejected. A malformed table entry (no valid
  `data_id`) is skipped with a warning instead of crashing the whole run.

Full suite: **48/48 passing, 0 skipped** (T1-T28, N1-N20, T2), up from
43/43. Both real cars' headline figures unchanged and re-confirmed: FP
Miata 31/303/0, Maserati 58/200/0 (EnableOn); 334/334/161/161 and
258/258/142/142 (table/function completeness, now under the stricter F01
accounting). E2 still **not** tagged complete - the reviewing instruction's
own next step is an independent review of these corrections.

**UPDATE — E2 FINAL CLOSURE (2026-12-08, independent ChatGPT engineering
review of commit `b74ee5d`): see REPORT.md §32 for the full writeup. E2 is
now CLOSED, tag `v0.2.1-e2`.** Five narrowly scoped corrections, no
additional Haltech research undertaken:
1. **Substituted active dimensions are no longer "complete"**: a table
   whose active row/column count was genuinely UNDETERMINED (axis
   enablement unreadable, no FixedValue) could still be counted as
   `extracted` as long as the byte read at the table's MAXIMUM declared
   size succeeded - `activeDimensionsSubstituted: true` was a side flag
   that never actually downgraded `valueComplete`. Fixed: it now sets
   `valueComplete = False` with a named reason, while the raw grid at
   maximum size is still preserved, not dropped. Real impact: FP Miata and
   the regenerated Maserati schema (T25/T27) are unaffected (0 such
   tables); the OLDER v1 Maserati schema T24 alone still exercises
   genuinely has 5 real tables (DataIds 4040, 8967, 9366, 9456, 9477)
   whose RowAxis enablement this project cannot determine from that
   schema+map alone - T24's own asserted numbers were corrected from an
   incorrect 258/258/0 to the honest **253/258/5** tables
   extracted/unknown (258 stays the correct denominator).
2. (Same fix as above - "ensure canonical complete status requires
   extracted counts to satisfy the declared denominators" was already
   true of the accounting rule itself; the bug was that `valueComplete`
   was wrong for this one case.)
3. **Validation manifest filenames and detected PII no longer reach
   canonical output**: `verification.validationManifest` (the on-disk
   name of the `*.nsp-axis-table-copies.json` file, which a person may
   name however they like) is removed entirely. `_sanitize_pii` (renamed
   from E2.6's warn-only `_scan_text_for_pii`) now REDACTS a detected
   email/VIN-shaped match with a fixed placeholder before that text is
   ever used to build a canonical value, closing a real gap: E2.6's own
   fix only warned while still echoing the matched text unchanged.
4. **T26/T27 now explicitly report when external per-DataId evidence is
   absent**: previously, on a machine without
   `r002c-equ-per-dataid-reference.json`, the report text printed "all
   334/258 agree" regardless of whether that check had run at all. Fixed:
   a separate `per_dataid_verified` flag now makes the report read "NOT
   VERIFIED - no external per-DataId reference evidence on this machine"
   when the file is absent, rather than falsely claiming agreement.
5. **TableUnits discrepancy reframed as unresolved, not a proven different
   numbering scheme**: E2.6's own "REJECTED... NOT the same numbering
   scheme" conclusion overstated what its evidence actually showed. This
   project's own prior work (§27.2: Haltech identifiers can be
   dynamically reassigned via `CondProperties`; §29.8: a single
   `unit_type` code already maps to a FAMILY of variants, of which only
   the first is reported) means the observed mismatch is equally
   consistent with a dynamically-selected unit variant of the SAME
   `unit_type` family as with a genuinely different scheme - this is now
   recorded as an unresolved conditional-unit interpretation question.
   Documentation/output text only; no code behavior changed (`TableUnits`
   remains unused as a match filter, as it already correctly was).

Full suite: **50/50 passing, 0 skipped** (T1-T28, N1-N22, T2), up from
48/48 (new: N21, N22). Both real cars' headline EnableOn figures unchanged
(31/303/0, 58/200/0); FP Miata and the current Maserati schema's
table/function completeness unchanged (334/334/161/161, 258/258/142/142);
T24's own older-schema numbers corrected to 253/258/5 as described above.
**E2 is now closed as a validated engineering research milestone with
documented limitations.** Every remaining limitation and proposed
experiment below is retained unchanged. Haltech development is not to be
reopened without a future engineering requirement. Next engineering
objective: **E3 - AiM and MaxxECU time-series extraction**, not yet begun.

## Proposed experiments, not yet run

- **A deliberate, wider search for a genuinely conditional configuration
  page** (fields that appear/disappear based on another field's or
  enumeration's value) — two candidates examined this round (Stage 1,
  Lambda Corrections) were not examples of this; see above.
- **Where the RPM column actually lives in the DataGrid's automation
  tree** — would complete the "read an open table via UI Automation
  alone" capability (currently missing only the row axis).
- A deliberate controlled-edit pass on a table copied with the NEW method
  (change one cell in NSP, re-copy, diff), mirroring
  `formats/haltech_nsp_map.json`'s existing controlled-edit evidence for
  the OLD method — would add a second, independent confirmation of the new
  format's orientation and resolution beyond the map.xml cross-check
  already done.
- **A third independent data point for "kelvin x10, shown in F"** before
  promoting it into `_AXIS_CONVERT` — two tables' breakpoints agree so far,
  both sharing the same axis channel (229).

## Deferred improvements

- **No independent, per-field denominator exists for scalar/enum/checkbox
  settings** (`haltech_nsp_scalar_adapter.py`'s "fields" coverage level is
  `expected: None`, honestly) — unlike tables, which have map-ids.json.
  Finding or building such a catalog (an F4-equivalent function list?)
  would let that adapter report real completeness instead of just a raw
  count.
- **Whether map-ids.json's 50 calibration-wide located tables include any
  outside Fuel Tuning** is unchecked (REPORT.md §17.5) — needed to relate
  this project's Fuel-Tuning-scoped inventory (30 leaves) to map-ids.json's
  own calibration-wide 50/28 figures; right now they are two separate,
  non-comparable numbers.
- **4 of 28 Fuel-Tuning-scoped tables still have no independent
  corroboration** (REPORT.md §17.6): MAP Correction, O2 Control -
  Derivative Gain and Transient Throttle - Ign Corr are genuinely all-zero
  on both independent sources (no ratio derivable); Flow Rate's single
  Garage reading (3.49) implies a ratio against ADEF's raw value (63.037)
  that isn't a clean divisor, honestly left unreconciled. Most other
  `typed-unknown` tables from round 2 ARE now independently confirmed via
  Garage's OLD-method evidence (§17.6) — this is a much smaller remaining
  gap than before round 3, not the same one.
- **7 E2.4 tables have no Garage evidence at all to reconcile against**
  (REPORT.md §18.2-§18.4): the six per-injector `Dead Time` tables and the
  hidden Fuel Tuning `Stage 2 / Dead Time` table are genuinely new findings
  Garage never documented, so `reconcile_garage_evidence.py` honestly
  reports them `NO_GROUND_TRUTH` rather than a false match. A second,
  independent read of these (e.g. against `map.xml`/`map-ids.json`, if
  located tables exist for them) would close this gap the same way §13.4
  closed it for the original 8 Fuel Tuning tables — not yet attempted.
- **The active-page description panel shows a focused control's own
  tooltip instead of the page title, on "hybrid" group+content pages whose
  first control auto-focuses on load** (found this round on the Ignition
  Tuning and Ignition System group pages, via a new ad hoc
  `Probe-NspDocuments.ps1` script confirming only one `Document` control
  exists and it returns the focused field's own text, not a fixed page
  title). Worked around pragmatically throughout E2.4 by matching
  `-ExpectedPageSubstring` against the focused field's own tooltip (e.g.
  "Lock Mode", "Ignition Mode") instead of the literal page name — a
  disclosed workaround, not a fix. A real fix would need a different way to
  confirm page identity on these pages that doesn't depend on which
  control happens to have focus (e.g. reading the tree's own selected-item
  state instead of the content panel, if that ever becomes addressable).
- **All of E2.4's originally prioritised subtrees have now been captured
  at least once** (REPORT.md §18-§24): Ignition Tuning, Engine
  Configuration, Sensors, Engine Functions, Vehicle Functions, Electrical,
  Transmission, Vehicle Information/Generics/Haltech CAN System/OBDII CAN
  System/Datalog, and a disabled/hidden-function sweep (consolidated
  across subtrees rather than a single separate pass - §24.3). Engine
  Functions' own hidden Generic Idle Up 1-4 pages are captured (§20.1, all
  confirmed off); the earlier-suspected Boost Control/Corrections Generic
  pages turned out not to exist on this vehicle at all - Boost Control
  itself is absent from the live nav tree entirely, consistent with every
  Boost/Turbo-group sensor reading Off on the Sensors overview page
  (§19.1) - so that specific concern is resolved, not merely deferred.
  Not yet done: a second E2.5 cross-model pass (FP Miata), and depth
  beyond each subtree's own overview/group pages where this project
  deliberately deferred to Garage's own already-thorough evidence instead
  of re-capturing it (Generics' 21 hidden child pages, §24.1; Sensors'
  Filter/Diagnostics sub-pages, below).
- **Electrical's own scalar pages have no independent Garage cross-check**
  (REPORT.md §22): Garage's Maserati evidence documents no tables at all
  under this subtree, and its scalar settings were not transcribed either
  - the three captured pages (overview, Battery Voltage, Battery Voltage -
  Diagnostics) are evidence, not yet reconciled against a second source.
- **An unexplained red error-style marker appeared next to Transmission -
  Flat Shift's `Conditional Trigger` and `Flat Shift Input Enable` rows**
  (REPORT.md §23) - both rows themselves read "off"/greyed, consistent
  with this vehicle's configuration, and the marker did not block the
  capture or reappear on a fresh screenshot. Not investigated further; a
  real fix would need to reproduce it deliberately and read whatever
  tooltip or status text NSP attaches to it.
- **Engine Functions' `Decel` has no Garage evidence to reconcile against**
  (REPORT.md §20.2): unlike every other function captured in this subtree,
  `Decel` does not appear anywhere in Garage's F4 function list by name
  (checked across the whole list, not just a name-match attempt) - its
  group settings and two tables are honestly `NO_GROUND_TRUTH`, the same
  disclosed-gap category as the per-injector Dead Time tables.
- **Sensors' own Filter Scale/Derivative Filter and Diagnostics sub-pages
  are not captured** (REPORT.md §19.4) for any of the five enabled sensors
  - a time-boxed choice favouring breadth across the user's full
  prioritised subtree list over exhaustive depth on Sensors alone. Garage's
  own evidence puts these in the F4 function list rather than its Sensors
  file, so they would need `nsp-functions.json` (already partly used for
  O2 Control/Transient Throttle, §17) as their reconciliation source.
- **Maserati's Datalog channel selection list is confirmed by Garage's
  transcription but not independently re-verified by this project's own
  capture** (REPORT.md §24.1) — unchanged by this round's work:
  `Capture-NspScalarPage.ps1` only reads Edit/ComboBox/CheckBox controls,
  so a ListBox-shaped list was outside what it recognised. The capability
  gap itself is now closed in general (`Capture-NspListBoxes.ps1` +
  `haltech_nsp_listbox_adapter.py`, built and independently verified
  against FP Miata's own Datalog list — REPORT.md §25.21/§25.25), but it
  has not yet been run against the Maserati session specifically to
  re-verify this entry's own claim. Re-running it there, and comparing
  against Garage's existing 7-channel transcription, is a small, specific
  follow-up, not a new capability.
- **`Single Wideband Box`, a device listed in the nav tree outside the
  Elite 750 ECU's own root node, was deliberately not captured**
  (REPORT.md §24.2) - it is a separate device's own project page (one
  button, "Disable Device", no settings, per Garage's own
  `nsp-can-system.json`), not part of the Maserati ECU calibration this
  project scopes to.
- **Five sensor calibration curves (Throttle Position, Manifold Pressure,
  Oil Pressure, Intake Air Temperature, Coolant Temperature) are
  screen-read, not clipboard- or UI-Automation-captured** (REPORT.md
  §19.2): their own grid control's right-click menu has no "Copy Entire
  Table" option (`Capture-NspTable.ps1` fails distinctly - exit 5,
  clipboard sequence number unchanged, not the exit-3 "no controls found"
  seen on true scalar pages), and they are not independently cross-checked
  against Garage's evidence this round (Garage doesn't document them
  either). A UI-Automation `GridPattern` read (already known to work at
  display precision only, per the Deferred improvements entry below) is
  the next thing to try here, not yet attempted.
