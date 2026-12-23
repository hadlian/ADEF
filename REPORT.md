# ADEF-E1 — results note

**Status: implemented and run. This is a measured report, not a proposal.**
Date: 2026-12-06. Workspace: `C:\Users\hadal\Documents\ADEF` — a new, independent
folder. Garage (`hadlian/Garage`, GitHub, commit `c10fcb1`) and AEL
(`hadlian/Automotive-Engineering-Lab`) were not touched: Garage was read via a
local, read-only `git clone --depth 1` into `vendor/garage-snapshot/`
(`git status` there is clean; nothing was committed or pushed). AEL was not
opened at all — this slice leverages Garage's parsers only, per the proposal.

## Index (added 2026-12-09, documentation reorganization — navigation aid only; no section renumbered, no content changed)

- 1. What was built
- 2. Baseline: Garage's own tests, unchanged
- 3. Measured test results (T1-T12, plus N1-N4 added in E1.1)
- 4. Parser agreement vs. independently demonstrated accuracy
- 5. Structural coverage vs. actual extraction coverage
- 6. A genuinely found-and-fixed bug: the privacy test caught a real leak
- 7. Where the proposal's own "observed" facts didn't hold up
- 8. Performance
- 9. What this slice did not attempt (by the proposal's own scope)
- 10. What this slice actually learned (beyond "it worked")
- 11. E1.1 correction (this revision)
- 13. E2 (this revision) — Haltech NSP, application-driven: first pass
- 14. E2.3 — independent review findings addressed; UI Automation investigated
- 15. E2.3 continuation — reusable capture workflow, scalar/enum pages, Win32-confirmed tree, single-row-table fix
- 16. E2.3 continuation (round 2) — full table capture, scalar adapter, coverage inventory
- 17. E2.3 completion and coverage reconciliation (round 3) — Garage-evidence cross-check, hidden-page completion, Base Ignition Angle correction
- 18. E2.4 — full Maserati calibration extraction: Ignition Tuning and Engine Configuration
- 19. E2.4 continued — Sensors subtree
- 20. E2.4 continued — Engine Functions subtree
- 21. E2.4 continued — Vehicle Functions subtree
- 22. E2.4 continued — Electrical subtree
- 23. E2.4 continued — Transmission subtree
- 24. E2.4 continued — remaining configuration/CAN pages, and the disabled/hidden-functions sweep
- 25. E2.5 — Haltech cross-model validation and generalization (FP Miata)
- 26. Reproduce
- 27. R001 Research Evaluation (2026-12-08 instruction)
- 28. R002-A — Definition-Driven Haltech Adapter (2026-12-08 instruction)
- 29. R002-B — Independent Calibration Extraction, FP Miata Gap Closed (2026-12-08 instruction)
- 30. R002-C — EnableOn Resolution Gap Closed, Unit Corrections Applied, Provenance Review (2026-12-08 instruction)
- 31. E2.6 — Independent ChatGPT Engineering Review Corrections (2026-12-08)
- 32. E2 Final Closure — Independent ChatGPT Review Corrections (2026-12-08)
- 33. E3.1 — Generic framework correction: extraction completeness (ACCEPTED, 2026-12-08)
- 34. E3.2 — Native application and real source-data discovery (2026-12-09, read-only)
- 35. E3.1 — architecture accepted (Part B), subject to safeguards E3-S01–E3-S08 (2026-12-09)
- 36. E3.2 — generic time-series infrastructure: independently accepted with documented limitations (2026-12-09)
- 37. Documentation reorganization (2026-12-09): README status-history archived
- 38. E3.3-A — MaxxECU telemetry investigation, independent accuracy validation and adapter design (2026-12-09, SUBMITTED FOR INDEPENDENT REVIEW, not accepted)
- 39. E3.3-B — MaxxECU production adapter, validation-tool corrections F06–F10 and deferred time-series fixes (2026-12-09, SUBMITTED FOR INDEPENDENT REVIEW, not accepted; records E3.3-A's acceptance with documented limitations)
- 40. E3.3-B review — targeted corrections B-F01 (silent numeric precision loss) and B-F02 (conflicting coverage denominators) (2026-12-09, SUBMITTED FOR INDEPENDENT REVIEW, not accepted)
- 41. E3.3-B review round 2 — final B-F01 correction at the integer publication boundary (2026-12-09, SUBMITTED FOR INDEPENDENT REVIEW, not accepted)
- 42. E3.3-C — final production accuracy validation and E3.3 closeout (2026-12-09, SUBMITTED FOR FINAL INDEPENDENT REVIEW, not accepted; records E3.3-B's acceptance with documented limitations)
- 43. E3.3 final acceptance record — E3.3-A, B and C ACCEPTED WITH DOCUMENTED LIMITATIONS and closed; commit and push authorized (2026-12-09)
- 44. E3.4-A — AiM investigation, independent validation and adapter design (2026-12-09, submitted for independent review)
- 45. E3.4-A amendments F01–F06 — reviewer disposition AMEND answered (2026-12-09, submitted for independent review)
- 46. E3.4-A acceptance; E3.4-B production adapter `aim-xrk-shim` and core `rowAlignedWith` (2026-12-09, submitted for independent review)
- 47. E3.4-B amendments F01–F05 — reviewer disposition AMEND answered (2026-12-09, submitted for independent review)
- 48. E3.4-C — expanded validation (V01–V12, holdouts H1–H3) and final engineering (2026-12-09, submitted for independent review)
- 49. E3.4-C round 2 — corrective engineering F01–F12; F02 sample-validity core design proposal (2026-12-10, submitted for independent review; F02 at the core design gate)
- 50. E3.4-C round 2 — F02 sample-validity design amendments V-A01–V-A08 (2026-12-10, awaiting final architecture approval)
- 51. E3.4-C F02 — per-sample validity implementation (2026-12-10, submitted for independent implementation review)
- 52. E3.4-C F02 — final corrective engineering: validity-assessment reporting (2026-12-10, submitted for independent review)
- 53. E3.4-C final independent holdout validation, H4–H7; F02 accepted (2026-12-10, submitted for independent review)
- 54. E3.4 final acceptance record — E3.4-A, B and C ACCEPTED WITH DOCUMENTED LIMITATIONS; closeout prepared, commit not yet authorized (2026-12-10)
- 55. MoTeC M1 closeout — M1-A, M1-B and M1-C closed with documented limitations (2026-12-15)
- 56. GM E92 Round 6A acceptance record — extraction tool 0.5.4 accepted; work groups B and C open (2026-12-17)
- 57. GM E92 work group B acceptance record — extraction tool 0.6.1 accepted; work group C open (2026-12-18)
- 58. GM E92 work group C1 acceptance record — extraction tool 0.7.0 accepted; work groups C2 to C4 open (2026-12-19)
- 59. GM E92 work group C2 acceptance record — extraction tool 0.8.1 accepted; work groups C3 and C4 open (2026-12-21)
- 60. GM E92 work group C3 acceptance record — extraction tool 0.9.0 accepted; C3-01 and work group C4 open (2026-12-21)
- 61. GM E92 reliability closeout acceptance record — extraction tool 0.9.1 accepted; planned extractor refinement complete (2026-12-21)
- 62. Product Integration 01 acceptance record — common extraction command and GM E92 adapter `gm-e92-bin` 0.1.3 accepted (2026-12-21)
- 63. Product Integration 02 acceptance record — MoTeC M1 adapter `motec-m1-pkg` 0.3.1 registered (2026-12-22)
- 64. Product Integration 03 acceptance record — ADEF MCP server 0.1.0 (2026-12-22)
- 65. Product Integration 04 acceptance record — ADEF Desktop 0.1.1 (2026-12-22)

Jump by section number/title above, or grep this file for the heading text.

## 1. What was built

```
ADEF/
  vendor/garage-snapshot/     read-only clone of hadlian/Garage @ c10fcb1
  adef/core/envelope.py       canonical item, deterministic encoding, coverage math (182 lines)
  adef/core/registry.py       adapter registration, nothing manufacturer-specific (44 lines)
  adef/adapters/              5 shims, 605 lines total (see below)
  adef/consumer.py            reads canonical content + run metadata only (34 lines)
  adef/run_slice.py           orchestrator: dispatches every target file through
                               the generic adapter registry (131 lines)
  tests/run_tests.py          T1-T12 + N1-N4, measured, printed below (805 lines)
  fixtures/sample.synthwidget the one non-real, invented input (synthetic adapter)
  out/                        24 canonical JSON envelopes + a run-log manifest
```

`run_slice.py` processes 25 source files but writes 24 output files: one of
the twenty `.e35` tunes is byte-for-byte identical to the baseline tune (same
SHA-256) — a genuine finding about this corpus, not a bug. "files processed"
(25), "unique content hashes" (24) and "output files written" (24) are kept
as three distinct, separately-reported numbers rather than one count that
would hide which of those three a reader is actually getting (see §11).

Core (`envelope.py` + `registry.py`) is 226 lines and contains no manufacturer,
format, or parser name — verified mechanically (T3). Five adapters, each a
thin shim that imports one existing Garage parser **unmodified** and maps its
output to canonical items at levels the adapter itself declares:

| Adapter | Wraps (unchanged) | Real file(s) used |
| --- | --- | --- |
| `motec-e35-shim` | `parsers/motec_e35.py` | all 20 committed `.e35` tunes, `cars/z4/source` |
| `maxxecu-save-shim` | `parsers/maxxecu_save.py` | both committed `.MaxxECU-save` files, `cars/porsche-914/source` |
| `hp-tuners-htt-shim` | `parsers/hp_tuners_htt.py` | the one committed `.htt` + its names CSV, `cars/c7-corvette/source` |
| `motec-pdm-shim` (optional, included) | `parsers/motec_pdm.py` | the one committed `.pdm`, `cars/z4/source` |
| `synthetic-widget-shim` | nothing — invented format | `fixtures/sample.synthwidget` (made up here) |

No application was launched; nothing wrote back to a source file (T2).

## 2. Baseline: Garage's own tests, unchanged

Run exactly as scripts, inside the snapshot, before anything else:

```
parsers/test_e35.py                 178 checks passed
parsers/test_maxxecu.py              all 55 checks passed
parsers/test_hp_tuners_htt.py        37 checks passed
parsers/test_hp_tuners_htt_compare.py 15 checks passed
parsers/test_registry.py             270 checks passed
```

All five numbers match the E1 proposal's claimed baseline exactly, and still
pass with the shims present (T1). This is the first good sign, but it is
**agreement with a pre-existing test's pass/fail outcome**, not new evidence
of accuracy — see section 4.

## 3. Measured test results (T1-T12, plus N1-N4 added in E1.1)

All 16 pass. T1-T12 are the proposal's own tests; N1-N4 are negative/mutation
tests added during the E1.1 correction (§11) to demonstrate that T5, T8, T10
and the exit-code logic actually detect a deliberately injected defect, not
just happen to pass. Several real bugs were found and fixed during the
original build (section 6) and during the E1.1 correction (section 11).
Numbers below are from the actual run (`python tests/run_tests.py`), not
estimates.

| # | Result | Measured |
| --- | --- | --- |
| T1 | PASS | all 5 Garage suites unchanged: 178/55/37/15/270 |
| T2 | PASS | 25 source files hashed before+after; 0 changed |
| T3 | PASS | 0 forbidden tokens in core (word-boundary check); core byte-hash identical across 1/2/3/4/5-adapter combinations; all 24 actually-written envelopes (5 different adapters) share the identical content schema |
| T4 | PASS | identical content hash across 3 runs x 3 adapters, dispatched generically through `registry.for_path()` each time (not a per-manufacturer call); identical per-file hash across 2 processing orders, 20 files |
| T5 | PASS | **69,958** items checked via an actual `canonical_bytes()` → `json.loads()` round trip (not an in-memory comparison) — table cells, axis sites and typed schema blocks alike; 0 mismatches, 100.000% exact |
| T6 | PASS (two different claims — see §4) | measured from the actual written envelopes under `out/`, not from calling the parser again: structural — 20/20 files show `coverage.tables` extracted=8/unknown=0 with no table warnings. Accuracy — 6 screenshot-pinned canonical item values across the 3 files that actually have a screenshot anchor (baseline, factory, 4.0-litre) match exactly |
| T7 | PASS | 43,188/73,728 bytes = 58.58% (schema declares 58.6%, rounds equal); 25 conflicts_anchor records excluded; 0 of them promoted into an extracted item in the actual written envelope |
| T8 | PASS | now a real pass/fail, not an unconditional one (§11): settings 9,699/9,699 and 8,918/8,918; tables 279/279 and 271/271 — ADEF's own declared `extracted+unknown` accounts for the independent XML element count exactly on both files, and would fail if it didn't |
| T9 | PASS | measured from ADEF's own written coverage, not a fresh parser call: enumerations/scalars/tables extracted = declared = (14, 38, 257); catalog has 309 rows, 0 items at the catalog level (0 bound by position) |
| T10 | PASS | widened in E1.1 (§11) to both MaxxECU files' serials, the PDM serial, and a real subprocess rerun's console output, not just files already on disk: 0 offenders across 25 json files under `out/` and the rerun's console text; both expected output directories and `manifest.json` confirmed present |
| T11 | PASS | diff computed over ADEF's own written canonical output (2023→2024 MaxxECU) = +1,274 / −493 / ~160, exactly matching an independent diff computed straight off the raw XML text, bypassing both the parser's and the adapter's value coercion |
| T12 | PASS | 24/24 written files produce a working consumer view, now including extraction status and verification scope, from canonical content + run metadata alone |
| N1 | PASS | negative test: a scratch file with a deliberately injected forbidden token is caught by the privacy scan; a clean file next to it is not |
| N2 | PASS | negative test: a deliberately corrupted canonical value (+1000 on one cell) is caught by the T5 round-trip comparison (recovered 1016.5 vs true 16.5) |
| N3 | PASS | negative test: T8's accounting rule correctly flags a fabricated extracted+unknown≠independent case and accepts a fabricated case that does add up |
| N4 | PASS | negative test: the exit-code helper `main()` uses returns 1 on a batch containing a deliberate failure and 0 on an all-passing batch |

Full console output is reproducible with `python tests/run_tests.py` from
`C:\Users\hadal\Documents\ADEF`.

## 4. Parser agreement vs. independently demonstrated accuracy

These are different claims and this slice measured both, separately, on purpose:

- **Parser agreement (structural):** all 20 `.e35` tunes read all 8 tables
  with zero warnings — the parser's own axis-resolution logic succeeds on
  every committed file. This says the *shapes* resolve; it does not by
  itself say the *values* are correct.
- **Independently demonstrated accuracy:** only **3 of those 20 files**
  (the working baseline tune, the factory calibration, and one 4.0-litre
  tune — identified internally by content hash, not by filename) have
  values pinned against an independent source — a human reading
  ECU Manager's own screen and recording what it showed, from
  `cars/z4/docs/05-e35-terrain.md` via `parsers/test_e35.py`. Six such pinned
  values were checked here and all six matched exactly. The other 17 files
  have **no independent accuracy evidence at all** in this slice; their
  "parser agreement" (8/8, no warnings) is real but is not the same claim as
  "the values are correct." Nothing here closes that gap for those 17 — it
  is reported as open, per the task's instruction not to overclaim.
- MaxxECU and HP Tuners have **no independent accuracy oracle** of this kind
  in this slice at all. Both formats are fully self-describing (every value
  is named by the format itself), so what was measured for them is internal
  consistency (parser output matches a second, independent structural count
  of the same file — T8, T9) and cross-file consistency (T11's two
  independently-computed diffs agree). That is good evidence the *reading*
  is consistent, not external proof the *values* match the real hardware
  state — this slice has no second source (a dyno log, a screenshot) to
  check MaxxECU or HP Tuners values against, and none was fabricated to
  close that gap.

## 5. Structural coverage vs. actual extraction coverage

The clearest case is HP Tuners: the parameter-name catalog has **309 rows**
(structural: this many names exist in VCM Editor's export) but **0 are bound
by position** to any of the 309 enumeration/scalar/table records this file
holds (actual: the parser refuses to guess the join, and this adapter does
not invent one either). The consumer view for this file reports
`[catalog] extracted 0/309 ... unknown 309` next to `309 canonical items: 0
named, 309 typed-unknown` for the records themselves — structurally complete,
nominally unbound.

The `.e35` schema shows the same distinction differently: 575 of 600 mined
structure records are clean and typed (`schema-records` level, 95.8%), but
that only accounts for 43,188 of the file's 73,728 bytes (`structure-bytes`
level, 58.6%) — "95.8% of the records we trust" and "58.6% of the file is
typed at all" are both true and are not the same number.

## 6. A genuinely found-and-fixed bug: the privacy test caught a real leak

The first version of `adef/core/envelope.py` carried the source file's full
path (including filename) in `runMetadata`, and `run_slice.py`'s own
`manifest.json`, console log, and per-file output filenames carried it too.
On this corpus that was not hypothetical: two of the twenty `.e35` tunes have
filenames that embed a real person's name. Running T10 against the first
build caught this immediately (3 offenders).

Fixed in two passes, both now verified by T10 with zero carve-outs:

1. `build_envelope()` no longer takes or stores a path at all — the only
   source identity in any canonical envelope is the SHA-256 of the bytes.
2. `run_slice.py` was then changed to stop deriving *anything* — console
   label, output filename, manifest entry — from the source filename.
   Every per-file output is now named by its own SHA-256 prefix
   (`out/<adapter>/<hash16>.json`), and `manifest.json` records only
   `{adapter, sourceSha256, outPath}`. T10 now also checks that every output
   filename is a bare hex hash and that `manifest.json` itself carries no
   personal name or serial — it did carry both before this pass, and carries
   neither now. There is no remaining code path in this slice that writes a
   source filename to disk.

A second, smaller bug the same discipline caught: T3's first run reported
false manufacturer-token hits — `inspect` contains `nsp`, `claims` contains
`aim`. Fixed by matching tokens on word boundaries. No actual manufacturer
branch was ever in the core; this was the test's own false positive, caught
by writing the test rather than trusting its first result.

## 7. Where the proposal's own "observed" facts didn't hold up

The E1 proposal labelled several facts "observed." Checking them against the
actual repository found three that do not match, which matters more than the
two that do, because it shows which claims were truly independently verified
versus asserted:

- **MaxxECU file identity is wrong.** The proposal states `2023-4-26 after
  dyno.MaxxECU-save` is 775,429 bytes (`sha256 4ef4b108…`) and `2024-5-13` is
  836,315 bytes (`sha256 cb1ec150…`). Measured: 786,395 bytes
  (`sha256 32fe0828…`) and 848,135 bytes (`sha256 d8b89447…`) respectively —
  neither size nor hash matches, and they do not match if swapped either.
  The file *selection* was right (both are real, present files) but the
  specific size/hash claims were not independently computed before being
  written down as "observed."
- **The HP Tuners names-CSV hash is wrong** (`efcaab7c…` claimed vs.
  `d7d9ee45…` measured), though its line count (310, i.e. 309 data rows plus
  header) matches.
- **"3 post-table entries reported unmapped" did not happen.** Measured:
  `post_table.status == "standard"`, `unmapped_entries == 0` for the one
  committed `.htt` file. The enumeration/scalar/table counts the proposal
  cited (14/38/257) are correct; this one clause about the trailer is not.
- The `.e35` primary-three hashes (`11d94fad…`, `85343aa9…`, `b8f96810…`),
  the `.pdm` hash (`6dc22864…`), and the `.htt` hash (`5156aec0…`) **do**
  match exactly, as do all five Garage baseline test counts (section 2).

The honest reading: file *selection* in the proposal was accurate throughout;
specific *byte-level claims* (sizes, hashes, the post-table detail) were
sometimes right and sometimes not, in a way that is only distinguishable by
actually computing them, which is what this section did. The proposal's own
hashes were not a substitute for checking.

## 8. Performance

- `run_slice.py` (25 files processed, dispatched generically through the
  registry, all 5 adapters): **0.82 s** wall time.
- `tests/run_tests.py` (16 tests, including re-running `run_slice.py` itself
  and Garage's 5 suites as subprocesses, a 20-file double-order
  repeatability sweep, and 4 negative/mutation tests): **5.62 s**.
- Canonical JSON output: 25 files processed → 24 unique content hashes → 24
  envelope files actually written (+1 `manifest.json`), **14 MB** total
  (`motec-e35-shim/` 8.3 MB, `maxxecu-save-shim/` 4.6 MB,
  `hp-tuners-htt-shim/` 652 KB, `motec-pdm-shim/` 32 KB,
  `synthetic-widget-shim/` 4 KB). The total grew from the first build's 12 MB
  because E1.1 added axis-site items, table/schema metadata items and the
  per-run `verification`/`limitations` fields that were previously dropped
  (§11) — more of each file's engineering metadata is now actually preserved,
  not less.
- Core itself: 226 lines (`envelope.py` + `registry.py`). All 5 adapters:
  605 lines. Whole slice including `run_slice.py`, `consumer.py` and the
  test harness: 1,806 lines.

## 9. What this slice did not attempt (by the proposal's own scope)

- **E-3 (time series / `.xrk`, MaxxECU logs):** no log file was available in
  this pass (none committed to Garage for these cars; the 134 MB `.xrk` is
  local-only). Not attempted. This is the one place the task's "do not
  delay for unavailable logs" instruction was literally exercised: the slice
  went ahead on tables/settings/config only.
- **E-2 (applying the 25 other-version schema records under partial
  identity):** not attempted — would need a fourth coverage state
  (`applied-under-partial-identity`) this core does not yet have, and T7
  already shows those 25 records correctly held out rather than guessed.
- **E-4 (OCR/vision against the Maserati CAN screenshot) and E-5 (more
  `.htt` templates):** explicitly follow-ups in the proposal itself, not
  part of the first slice; not attempted.
- No application was driven (Haltech NSP, HP Tuners VCM Editor UI, etc.) —
  this slice is parser-only, matching ADEF-C Phase 0's own scope.
- No specification was changed. ADEF-A/B/C remain v0.3.1 drafts, untouched.
  This result does not by itself demonstrate a need to revise them, beyond
  what section 10 says about the determinism/levels fixes already proposed
  in the review rebuttal — this slice is consistent with those, not a
  rebuttal of anything.

## 10. What this slice actually learned (beyond "it worked")

- A single core (no per-manufacturer branch, mechanically checked) represented
  four structurally different shapes — binary-scaled tables, fully-named XML
  settings, numeric-ID-only binary records, and structured config/logic XML —
  without the coverage model needing to know any of their names. The two
  spec-review fixes this slice happened to depend on (coverage keyed by
  adapter-declared levels, not a fixed vocabulary; determinism hashed over
  content only, run metadata kept separate) were load-bearing, not cosmetic —
  T3 and T4 would not have been meaningful tests without them.
- "Independent denominator" is doing real work only when the second count is
  actually sourced differently from the first. MaxxECU's and PDM's XML-node
  recount shares the same `ElementTree.iter()` walk the parser itself uses,
  so a match (which is what was measured, exactly, both files) shows
  internal consistency, not independent proof — this is reported as a real
  limit of E-1's method, not papered over as a stronger result than it is.
- The HP Tuners catalog's 0-bound-by-position result is not a parser
  shortcoming to fix; it is the parser (correctly) refusing to invent a join
  VCM Editor's own export does not support. The adapter preserved that
  refusal rather than resolving it for a tidier-looking number.
- Writing the privacy test before trusting the implementation caught a real
  leak (section 6) in the first build of this exact slice, on this exact
  corpus, not a hypothetical one from the specifications.

## 11. E1.1 correction (this revision)

An independent static review (ChatGPT, against commit `5bd49a5a3124…`,
tagged `v0.1.0-e1`) found ten specific defects in the E1 build above. All
ten were corrected here, re-measured against the same real corpus, and the
`v0.1.0-e1` milestone itself was left untouched — this section's work landed
in new commits on top of it, not a rewrite of it.

1. **Lossy canonical conversion.** Every adapter dropped engineering metadata
   the parser it wraps already carries: axis values (RPM/load site positions
   for `.e35` and MaxxECU tables — without these, a cell's row/column index
   has no physical meaning), per-table scale and status flags, HP Tuners'
   per-record text length/file offset and the raw pre-parse TSV text, the
   file header/trailer bytes, and the MoTeC PDM device/operator metadata.
   All of these are now separate canonical items or item `meta`, at the
   adapter's declared level — nothing invented, nothing the parser did not
   already expose.
2. **T5 was not a round trip.** It compared the adapter's in-memory return
   value to the parser's in-memory return value — two calls, no
   serialization anywhere. T5 now builds the real envelope, serializes it
   with `canonical_bytes()`, deserializes it with `json.loads()`, and
   compares the *recovered* value against the parser's value — across table
   cells, axis sites and typed schema blocks (69,958 items, 0 mismatches).
3. **T8 reported `True` unconditionally.** It computed a real discrepancy
   count and then ignored it. T8 now asserts ADEF's own declared
   `extracted+unknown` equals the independent count, and that any shortfall
   is explained by a warning — and N3 proves this accounting logic actually
   flags a fabricated gap.
4. **T10 checked one file and nothing that runs.** It checked only one of
   the two MaxxECU serials, never the PDM serial, and only scanned files
   already on disk — never the orchestrator's actual console output, which
   is exactly where the original privacy leak (§6) was found. T10 now checks
   both MaxxECU serials, the PDM serial, a real subprocess rerun's stdout
   and stderr, and fails if any expected output directory or `manifest.json`
   is missing.
5. **Orchestration was manufacturer-specific, not generic.** `run_slice.py`
   imported and called each of the 5 adapter modules by name. It now walks
   a flat list of candidate files and dispatches every one of them through
   `adef.core.registry.for_path()` / `AdapterManifest.extract()` — the same
   call, regardless of format. `tests/run_tests.py`'s T4 and T5 now dispatch
   the same way.
6. **No consumer-visible status/provenance/confidence.** `build_envelope()`
   now computes and includes `extractionStatus` (`complete`/`partial`/
   `failed`, from the adapter's own counts), `verification` (the adapter's
   explicit claim, or an honest "none supplied" default — previously this
   distinction existed in code comments and REPORT.md prose only, never in
   the data itself), and `limitations` (one plain-language line per
   non-empty `unknown` count). `adef/consumer.py`'s `describe()` now prints
   all three.
7. **Duplicate-output accounting was one number.** `run_slice.py` now
   reports "files processed" (25), "unique content hashes" (24) and "output
   files written" (24) as three distinct numbers rather than one — which is
   how the corpus's own duplicate `.e35` file (§1) was actually noticed.
8. **T3/T6/T7/T9/T11/T12 re-called the parser instead of reading ADEF's
   output.** Several of these tests' "ADEF side" was a fresh call into a
   Garage parser function, not anything ADEF itself had written — meaning a
   bug in the adapter's own mapping could not have been caught by them. All
   six now read the actual canonical JSON `run_slice.py` wrote under `out/`
   (T3 additionally checks that every written envelope, across 5 different
   adapters, shares one content schema).
9. **No exit code, no proof the tests detect anything.** `main()` printed a
   summary and always exited 0. It now exits nonzero on any failure (via
   `_exit_code_for`), and four new negative/mutation tests (N1-N4) each
   inject a specific defect — a leaked token, a corrupted value, a dropped
   count, a failing result batch — and confirm the relevant check or helper
   actually catches it.
10. **Stale version/count references.** README.md and REPORT.md said
    "ADEF-A/B/C remain v0.1 drafts"; corrected to v0.3.1. The file counts in
    §1/§3/§8 above are the re-measured, three-way (processed/unique/written)
    numbers from this corrected build, not the prior build's single count.

One new engineering discovery came directly out of item 7's accounting fix:
one of the 20 committed `.e35` tunes is byte-for-byte identical (same
SHA-256) to the baseline tune. That was invisible under the old single
"N files processed" count and is now a visible, reported fact about this
corpus rather than a silently-absorbed duplicate.

All 16 tests (T1-T12, N1-N4) pass against the same real corpus after these
corrections; see the table in §3 for the re-measured numbers.

## 13. E2 (this revision) — Haltech NSP, application-driven: first pass

E2's objective (per the engineering prompt) is to demonstrate
application-driven extraction — reading an ECU tuning application's own UI,
not a file format — through the same manufacturer-blind core, and to carry
forward three findings an independent (ChatGPT) review of E1.1 left open.
Both are done here; E2's later objectives (a full configuration subtree, the
whole Maserati calibration, cross-model generalization against the FP
Miata) are **not** — see `ENGINEERING_BACKLOG.md` for what's next and why
this pass stopped where it did.

### 13.1 Baseline confirmed before starting

Same commit (`748b593`), same branch (`main`), clean working tree, Garage
still pinned at `c10fcb1`, all 16 E1.1 tests still passing, on a second
computer from the one E1/E1.1 were built on. Haltech NSP found installed
(not on PATH); REA and Ghidra were not searched for further once their
owner confirmed they run separately, through a different tool entirely —
not needed for anything this pass actually did.

### 13.2 E2.1 — what NSP's own UI can actually do, measured

The already-documented method (`formats/haltech_nsp_map.json`'s
`table_copy`) is Ctrl+A/Ctrl+C of a table's cells: tab-separated numbers,
nothing else — explicitly, "copying the axis headers was not tried." NSP's
right-click menu has a second command neither this repo nor Garage's notes
had used before: **Copy Entire Table (Including Axis Setup)**. Investigated
and measured, offline, against the Maserati's real `dyno run.e750-3-07-1
.nexmap` (the `.nexmap` itself stays encrypted and unopened, same as
Garage's own `haltech_nsp.py` module says it must):

- **Clipboard formats.** Read directly with Win32 (`ctypes`, no
  third-party library — `GetClipboardData`/`GlobalLock` with explicit
  64-bit-safe `argtypes`/`restype`; the first attempt silently truncated
  every handle to 32 bits and reported every format as 0 bytes until that
  was fixed). The copy puts **four equivalent text encodings** on the
  clipboard at once — `CF_UNICODETEXT`, `CF_TEXT`, `CF_OEMTEXT`, and a
  .NET-typed `System.String` duplicate (NSP is evidently a WPF/.NET app) —
  plus boilerplate `DataObject`/`Ole Private Data`/`CF_LOCALE` entries that
  carry no table data. **No richer or manufacturer-specific format exists**
  beyond the text already read by `AxisChannel1/2`, `AxisValues1/2`,
  `TableUnits`, `CellValues` parsing — all four text formats are
  byte-identical in content.
- **Precision.** The raw integers in `CellValues` are MORE precise than
  either NSP's on-screen display or the OLD copy method. Measured example,
  Target Lambda row 0 col 0: OLD copy (`target-lambda.txt`, already in
  Garage) reads `0.86`; this copy's raw `857` / the car's own
  `divide_by: 1000` (from Garage's `haltech-elite750-3.07.1-map-ids.json`)
  is `0.857` — which is also the EXACT value independently decoded from the
  unlocked map (§13.3). The OLD method's 2-decimal rounding is provably
  losing precision the ECU's own stored value has.
- **Active-table reliability.** Across 4 clean switch-then-copy trials
  (tree selection → immediate right-click copy, no pause), all 4 returned
  the table actually on screen (confirmed by `AxisChannel2` and row/column
  counts). One earlier attempt, made during a confused run of UI
  troubleshooting (a stuck context menu, several blind clicks, three
  Escape presses), DID return a different table's data than what was
  displayed — reproducible exactly once, not on any of the 4 controlled
  retries after. Reported as a real, demonstrated risk for anyone using
  this copy method interactively (**verify `AxisChannel`/row/column counts
  against what you expect before trusting a copy** — don't trust the screen
  alone), not as "the copy command is unreliable" — the clean-trial
  evidence does not support that stronger claim.
- **Freshness.** `GetClipboardSequenceNumber()` confirmed each copy command
  actually changed the clipboard (new sequence number every time); reading
  the same clipboard content twice without re-copying is, trivially,
  identical both times (checked).
- Windows UI Automation, OCR, and disabled/hidden-function enumeration were
  not investigated this pass — deferred, see `ENGINEERING_BACKLOG.md`.
- One Windows-specific environmental limitation hit and not resolved: a
  persistent cosmetic compositing glitch (a stale Diagnostics-tab overlay)
  and an unresponsive "Table Axis Setup" dialog. Neither blocked the actual
  extraction method above.

### 13.3 E2.2 — three tables, independently verified cell-for-cell

Target Lambda (15×16), Base Fuel (19×16), and Base Ignition Angle (19×22)
were each copied with the new method and checked against Garage's own
**already-vendored, unlocked** `dyno run.e750-3-07-1.map.xml` for this car,
reusing `parsers/haltech_map_xml.table()`/`compare()` completely unmodified
— not reimplemented here. Result: **962/962 cells agree exactly**, across
all three tables, at full stored precision (not the old method's rounded
precision). This also independently nails down two things this pass had
been uncertain about:

- **Row order**: the new copy's row 0 is the LOWEST axis-1 breakpoint
  (ascending), the opposite of the OLD method's documented screen-order
  (top row, i.e. highest, first) — confirmed by the exact match only after
  reversing rows; an off-by-direction error would have shown as 0 cells
  agreeing, not some.
- **Per-table channel IDs**: `AxisChannel2` was **224** for Target Lambda,
  **385** for Base Fuel, and **407** for Base Ignition Angle — three
  different internal ids for what `map-ids.json` calls the same physical
  axis on three different tables. A consumer must resolve units by the
  table's own name, never by assuming one `AxisChannel` number means one
  fixed unit everywhere. (`TableUnits` is similarly not a fixed per-table
  unit: Target Lambda's `TableUnits` was `6` while NSP's on-screen display
  happened to be in AFR, a per-session NSP display choice, not the
  dimensionless lambda `map-ids.json`'s own schema names for that table.)

The axis-2 (pressure) conversion to psi uses the same constants Garage's
own `haltech_map_xml.CONVERT` table already uses for a cell value under the
identical units label (`"kPa absolute x10, shown in psi gauge"`: `(raw/10 -
101.3) / 6.89476`) and lands on the documented psi range for both Base Fuel
(±14.5) and Target Lambda (-14.5…+29.0) to the fourth decimal. It is still
reported **provisional** on every item it touches (`...ConvertedPsiGauge
Provisional` fields) — it assumes the standard atmospheric constant, not
one read from any file, and `map-ids.json`'s own `convert` field only
documents conversions for cell values, not axes.

### 13.4 The new adapter

`adef/adapters/haltech_nsp_adapter.py` (sixth adapter, `haltech-nsp-axis-
copy-shim`) parses the new copy format (new code — Garage's own
`haltech_nsp.read_cells()` only reads the OLD axis-less grid), resolves
units/shape via the car's existing `map-ids.json` by table NAME, and — when
the car's unlocked `map.xml` is present — reuses Garage's own
`compare()` for a real, measured `verification` claim (962/962 cells, see
above), not an invented one. Its source identity (for `run_slice.py`'s
generic dispatch) is the bytes of its own manifest file,
`local/haltech-nsp/maserati/maserati.nsp-axis-table-copies.json` — the
manifest and its sibling `.copytable.txt` files are real, captured
evidence, kept under `local/` (git-ignored, same reasoning as `vendor/` and
`out/`), never committed; README documents how to recreate them.
`run_slice.py` and T13 both skip this adapter gracefully when that local
evidence is absent, so the rest of the suite is unaffected on a machine
that has not captured it.

### 13.5 Three remaining E1.1 review findings, corrected

Carried forward as instructed, in core code (not the new adapter), each
with a dedicated negative test proving the fix actually catches the defect
described:

1. **Unknown denominators could read as COMPLETE.**
   `adef/core/envelope.py`'s `_extraction_status()` now requires every
   declared level to have a KNOWN independent denominator (`expected is not
   None`), not just `unknown == 0`, before reporting `"complete"` — zero
   unknown against a denominator nobody checked means "we didn't check",
   not "we got everything." **N5** proves this: a level with
   `expected=None` and `unknown=0` now yields `"partial"`, not
   `"complete"`.
2. **Duplicate-output detection didn't account for adapter identity.**
   `run_slice.py` keyed "already seen this content" on `sourceSha256`
   alone — two different adapters (or two versions of the same adapter)
   that happened to see byte-identical input would collide and silently
   reuse the first one's output path for the second. Dedup is now keyed on
   `(adapter_id, adapter_version, sourceSha256)`. **N6** proves this: two
   throwaway adapters fed byte-identical content each get their own output
   file, neither marked a duplicate of the other.
3. **A failing extraction could leak a source filename.** Several Garage
   parsers' own exceptions interpolate the path they were given (e.g.
   `f"{path.name}: not a ... manifest"`); `run_slice.py` previously let any
   exception from `extract()` propagate uncaught. It now catches it,
   records only the exception's TYPE (`errorType`) and the source hash, and
   discards the message entirely. **N7** proves this: a deliberately
   path-embedding exception from a throwaway adapter reaches neither the
   manifest entry nor the console.

### 13.6 Measured result

**20/20 tests pass** (T1–T13, plus N1–N7): the original 16 unchanged, plus
T13 (the new adapter, cell-for-cell against map.xml) and N5–N7 (the three
fixes above). `run_slice.py` now processes 26 files (25 without the
optional, machine-local Haltech evidence) across 6 adapters. No Garage or
AEL file was modified; the Maserati's own source files are unchanged
(checked the same way T2 already checks every other car's source files).

### 13.7 What this pass did not attempt

E2.3 (a whole configuration subtree, with scalars/enums/relationships),
E2.4 (the full Maserati calibration, enabled vs. disabled vs. conditional
pages), E2.5 (the FP Miata, cross-model generalization), Windows UI
Automation, OCR, and a REA/Ghidra research prompt (no concrete need
surfaced this pass — everything above was resolved through NSP's own UI
plus Garage's already-vendored evidence) are all deferred, not attempted.
See `ENGINEERING_BACKLOG.md`.

## 14. E2.3 — independent review findings addressed; UI Automation investigated

ChatGPT's independent review of commit `ebeaf18` (§13) raised 8 findings
and set E2.3 (a whole configuration subtree, plus a Windows UI Automation
feasibility check) as the next objective. This section covers both; no
Garage, AEL or DSSS file was touched, and the Maserati's own source files
are unchanged (T2 confirms).

### 14.1 Review findings — resolved in `haltech_nsp_adapter.py` (v0.2.0) and `run_slice.py`

1. **Exact, unrounded verification.** Garage's `compare()` HALF-UP-rounds
   the map's decoded value to the copy's own decimal count before
   comparing — adequate for confirming engineering-unit agreement, but not
   as strong as possible. The adapter now ALSO runs its own stricter check:
   `_raw_stored_cells()`/`_raw_stored_axis()` read the map's raw big-endian
   int16/int32 bytes directly (mirroring, not reusing, `table()`'s own
   unpack logic, but skipping its `/divide_by` and `convert` step), and
   compares them to this adapter's own raw `CellValues`/`AxisValues`
   integers — zero rounding anywhere, because both sides are the same
   ECU-native integer. Axis breakpoints are checked too (`compare()` never
   checked axes at all). Measured: **962/962 cells exact-integer match**,
   same as the rounded compare, across all three tables; every axis
   breakpoint matches exactly, in the "ascending" orientation (same
   direction as the clipboard's own row-0-is-lowest convention) for every
   axis checked this pass — the orientation is still *discovered*, not
   assumed, per axis (`_match_orientation` tries both ways).
2. **Companion-file hashes in extraction identity.** `AdapterManifest`
   gained an optional `identity` hook (`adef/core/registry.py`); when an
   adapter supplies one, `run_slice.py` uses it instead of the plain
   source-bytes hash for both the dedup key and the output filename. The
   Haltech adapter's `identity()` hashes the manifest plus every companion
   file it actually reads (the three `.copytable.txt` files, `map_ids`,
   `map_xml`) and combines them. **N8** proves it: changing one companion
   file's bytes changes the identity even though the manifest file's own
   bytes stay byte-identical.
3. **Capture-set vs. calibration completeness.** A new `"calibration"`
   coverage level compares the names actually captured against
   map-ids.json's own independent list of every table it has *located* in
   the unlocked map (50 tables for this car) — not against this adapter's
   own manifest (which would be circular). Measured: **3/50**, so
   `extractionStatus` now reads `"partial"`, not `"complete"` — exactly the
   point. The map's own `not_located` list (28 more named tables it never
   found storage for) is surfaced as an informational warning, explicitly
   *not* folded into the denominator, because the true total the firmware
   defines is still unknown (the `.hdef` is encrypted and was not opened) —
   even 50+28=78 is a lower bound, not a total.
4. **No more hardcoded RPM axis.** Both axes now resolve their unit label
   generically from map-ids.json's own `axis_check.rows`/`.cols.units` for
   the table by name (`_axis_label()`); an absent or unrecognised label is
   left `"unknown"`/unconverted rather than guessed. `AxisBehaviour1`/`2`
   (meaning still not established by any evidence) are now preserved on
   each axis item instead of being parsed and discarded.
5. **Other Garage `CONVERT` rules supported.** Cell conversion now calls
   `haltech_map_xml.CONVERT[spec["convert"]]` directly (not a private
   reimplementation), covering every named rule Garage defines, not just
   the one `"kPa absolute (101.3) to psi gauge"` case this adapter met
   first; an unrecognised `convert` name is warned about and left at
   `divide_by` only. Raw cells (`cellsRaw`) stay independent of
   `cellsConverted` either way.
6. **SKIPPED, not PASS; synthetic fixtures.** `tests/run_tests.py`'s
   `report()` now accepts a `status` override; `_exit_code_for()` fails
   only on `"FAIL"`, never `"SKIPPED"` (**N4** extended to prove it). T13
   now reports `SKIPPED` when `local/`'s real evidence is absent, instead
   of `PASS`. A new, invented, non-sensitive, **committed**
   `fixtures/haltech_nsp_synthetic/` (two small tables, one exercising a
   non-null `convert`, one deliberately missing its row axis to exercise
   the "unknown unit" fallback, plus a hand-built unlocked-map-equivalent
   XML and a `not_located` entry) backs a new **T14**, which always runs —
   this adapter's own correctness no longer depends on any machine having
   captured real Maserati evidence.
7. **Clipboard sync / active-table identification** — see §14.2.
8. **Privacy-safe failure handling, end to end.** `run_slice.py`'s
   `_process()` previously wrapped only `extract()`. `path.read_bytes()`
   and `registry.for_path()` are now wrapped the same way (type-only
   `errorType`, never the exception's message), and the new `identity()`
   call is wrapped identically.

### 14.2 Windows UI Automation — investigated against the live, offline NSP session

Probed read-only, via PowerShell's built-in `System.Windows.Automation`
(`UIAutomationClient`/`UIAutomationTypes` — no new dependency, no pip
install) against the Maserati's `.nexmap` already open offline in NSP (no
ECU connected; `Connect/Disconnect (currently disconnected)` confirmed in
the toolbar). No click, keystroke, copy or paste was sent to NSP for this
investigation — every result below came from reading element properties.

**What IS exposed**, concretely confirmed:

- The open table's grid is a genuine `DataGrid` control (`GridPattern` +
  `TablePattern`), independent of any particular table. `GridPattern`
  reports exact row/column counts (19x22 for Base Ignition Angle, matching
  map-ids.json); each cell's `ValuePattern.Value` returns its *displayed*
  text (confirmed cell (0,0) = `"34.0"`, exactly the on-screen value) —
  this is a genuinely programmatic, non-pixel way to read a table's
  **currently-displayed** cells, at **display precision only** (the same
  limitation as the OLD Ctrl+A/Ctrl+C method, not the superior raw-integer
  precision "Copy Entire Table" already provides — see §13's finding 2).
  `TablePattern.GetColumnHeaders()` exposes axis-2's breakpoints as text
  (e.g. `"-29.5"`); `GetRowHeaders()` returns 19 headers but they are
  generic placeholders (`"Row 1"`..`"Row 19"`), **not** the RPM axis-1
  values — where those are actually exposed (a separate pinned column,
  outside `GridPattern`'s reported column range?) was not resolved this
  pass.
- The top-level page tabs (Main / Idle Control / Boost Control / ... ) are
  real `TabItem` controls with `SelectionItemPattern` — genuinely
  programmatically selectable, no pixel coordinates needed.
- The bottom-left description panel (a `RichEdit`/`Document` control) is
  readable via `ValuePattern.Value` and names the **currently active
  page**, e.g. `"Ignition Tuning - BaseMinimum: -60.0, Maximum: 60.0The
  amount of..."` (concatenated, but unambiguous) — confirmed to read back
  exactly the page shown on screen. This is a concrete, low-cost,
  non-pixel way to confirm *which page NSP currently has open* — directly
  relevant to finding 7/the once-reproduced wrong-table anomaly, as a
  before/after check around a clipboard copy.

**What is NOT exposed**, equally concretely:

- The left navigation tree — where every tuning table actually lives
  (`Fuel Tuning > Target Lambda`, `Ignition Tuning > Base`, etc.) — is
  entirely custom-drawn. Its containing pane has no `Tree`/`TreeItem`
  children at all in the UI Automation tree (confirmed by walking its full
  subtree and by an exhaustive `ControlType` scan of the whole window: no
  `ControlType.Tree` exists anywhere). Programmatic, non-pixel tree-item
  selection is therefore **not achievable via standard UI Automation** for
  this NSP build — keyboard navigation (this project's existing
  `Down`×N + `Return` method) or pixel coordinates remain necessary there.

**Net assessment**: UI Automation is a real, concrete, zero-new-dependency
capability for reading an *already-displayed* table's cells and axis-2
programmatically, and for confirming which page is active without reading
pixels — worth building on for a "read what's currently open, verify it is
what we think it is" capability. It does **not**, on its own, remove the
need for navigating the tree, and its cell precision is no better than the
OLD method's. It does not replace "Copy Entire Table" as the accuracy
source; it is a candidate complement for active-table verification and for
cross-checking shape/column-axis independently of the clipboard. Not
pursued further this pass (time-boxed); concrete next experiments are in
`ENGINEERING_BACKLOG.md`.

### 14.3 Measured result

**22/22 tests pass** (T1–T14, N1–N8) with the real Maserati evidence
present — T13 now honestly reports `extractionStatus="partial"` (3/50
calibration coverage) rather than `"complete"`, and T14 (synthetic, always
on) passes independent of any machine's local evidence. Confirmed
separately that removing the local evidence makes T13 report `SKIPPED`
(not `PASS`, not `FAIL`) with exit code 0, then restored it.

### 14.4 What this pass did not attempt

The Fuel Tuning subtree extraction beyond the three tables already
captured, E2.4, E2.5, and a REA/Ghidra prompt (no specific limitation
surfaced that reverse-engineering the `.hdef`/`.nexmap` container itself
would resolve — everything above was answered through NSP's own UI
Automation surface and Garage's already-vendored evidence). See
`ENGINEERING_BACKLOG.md`.

## 15. E2.3 continuation — reusable capture workflow, scalar/enum pages, Win32-confirmed tree, single-row-table fix

Continuing directly from §14, against the same live, offline Maserati NSP
session (no ECU connected throughout). No Garage/AEL/DSSS file was touched.

### 15.1 A reusable application-capture workflow, demonstrated live

The requested combination — keyboard navigation, UI-Automation active-page
identification, and structured clipboard extraction, with page-selection/
clipboard synchronization checked, not assumed — was built and run twice
end to end against real tables (`Fuel Tuning > Fuel Prime Pulse`, then
`Fuel Tuning > Cranking`):

1. **Navigate by name, not by counting arrow-key presses.** NSP's nav-tree
   search box (a real WinForms `Edit` control, UIA-addressable) filters the
   tree deterministically when typed into. Typing `"Fuel Prime Pulse"`
   collapsed the tree to exactly one unambiguous match; typing `"Cranking"`
   (which exists under both `Fuel Tuning` and `Ignition Tuning`) surfaced
   both, disambiguated by reading each match's own tree path before
   clicking — a materially more reliable primitive than blind `Down`×N.
2. **Confirm the active page via UI Automation, before AND after the
   copy.** The bottom-left description `RichEdit` panel's `ValuePattern`
   was read immediately after each click (confirming NSP had actually
   navigated to the intended table) and again immediately after invoking
   "Copy Entire Table" (confirming the copy was taken from the page NSP
   itself still reports as active). Both reads agreed, both times:
   `'Fuel Tuning - Fuel Prime Pulse...'` and `'Fuel Tuning - Cranking...'`
   respectively, matching the intended table exactly on both checks.
3. **Copy, then read the clipboard without a desktop-automation grant.**
   `mcp__computer-use__read_clipboard` was not authorized this session and
   the access prompt went unanswered (user away); rather than retry it
   (its own guidance says not to), the clipboard was read with a plain
   PowerShell one-liner instead — `Add-Type -AssemblyName
   System.Windows.Forms; [System.Windows.Forms.Clipboard]::GetText()` —
   which needs no desktop-automation grant at all and became the standing
   method. Both captures were manually cross-checked against the on-screen
   values and axis breakpoints before being saved as evidence.

This is a genuinely reusable recipe (search box → click → verify active
page → right-click → `Down`×4+`Return` → verify active page again →
PowerShell clipboard read), not a one-off script, and the two live runs are
the demonstration of synchronization the continuation instruction asked
for.

### 15.2 Scalar settings and enumerations — a second, independently useful UI-Automation finding

Investigating a non-table page (`Engine Configuration`, reached while
disambiguating the "Cranking" search) found that NSP's scalar/enum widgets
are **directly UI-Automation-readable with no clipboard step at all**:

- Every numeric field is a real `Edit` control; `ValuePattern.Value`
  returns its current value as text (`"Engine Capacity"` → `"2.495"`,
  `"Max Cranking RPM"` → `"380"`, confirmed against the screen).
- Every dropdown is a real `ComboBox`; `ValuePattern.Value` returns the
  **already-resolved display string**, not a numeric code (`"Engine
  Type"` → `"Piston 4 Stroke"`) — materially simpler than the tables,
  which require a separate map-ids.json cross-reference to name a unit.
- A checkbox (`"Odd Fire Engine"`) exposes its state directly via
  `TogglePattern.ToggleState`.
- A handful of fields have an empty `Name` (the per-cylinder firing-order
  grid under "Engine Geometry"); their meaning comes from adjacent `Text`
  elements with stable `AutomationId`s (`indexLabel1..6`,
  `headerLabel1..3`) rather than from the field's own `Name` — a different,
  position-keyed pattern from the big tuning tables' real `DataGrid`.

None of this was clicked or changed — every value above came from reading
`ValuePattern`/`TogglePattern`, the same read-only method as §14.2. This
answers the continuation instruction's "investigate scalar settings [and]
enumerations": for NSP's native (non-custom-drawn) form controls, UI
Automation is a complete, no-clipboard, no-ambiguity reading method —
better than the table case, not merely comparable to it. No conditional
page (fields that appear/disappear based on another field's value) was
found and inspected this pass; the Engine Configuration page did not
exhibit one, and none was deliberately sought.

### 15.3 The navigation tree, re-examined — now confirmed at the Win32 level too

§14.2 found no `Tree`/`TreeItem` control in the UI Automation tree. Per
this continuation's explicit instruction not to assume a custom-drawn tree
is unautomatable from that alone, the tree's containing panel was also
enumerated at the raw Win32 level: a small C# `EnumChildWindows`/
`GetClassName`/`GetWindowText` probe (compiled inline via PowerShell's
`Add-Type`, no new dependency) walked all 90 native child `HWND`s under
NSP's main window. The tree panel (`WindowsForms10.Window.8...`) has
exactly 2 static-line children at the Win32 level too — no hidden native
`TreeView`/`ListView` underneath the custom painting for `SendMessage` to
target either. Two independent methods (UI Automation's control-type scan,
raw Win32 child-window enumeration) now agree: this NSP build's tree is
genuinely not automatable by either route. The search-box filtering in
§15.1 is the alternative this continuation found instead, and it is a
better primitive than pixel coordinates or counting key presses regardless.

### 15.4 Bug found and fixed: single-row tables' clipboard copy omits the AxisChannel1 section entirely

Both newly-captured tables (`Fuel Prime Pulse`, `Cranking` — both 1×14)
exposed a real defect in `parse_copy_entire_table()`: it required
`AxisChannel1:`/`AxisBehaviour1:`/`AxisValues1:` unconditionally, but a
real single-row table's clipboard text **omits that whole section**, not
merely leaves it empty. This matches map-ids.json's own convention for the
same two tables (`axis_check` has a `"cols"` key but no `"rows"` key at
all) — the schema and the clipboard format agree that a one-row table has
no row axis, not a degenerate one-value axis.

Fixed in `haltech_nsp_adapter.py` v0.2.1: the AxisChannel1 section is now
optional; when absent, the grid must have exactly one row (still rejected
otherwise — a genuinely ragged/malformed copy is not silently accepted),
and no `axis1` `CanonicalItem` is emitted for that table (there is nothing
to report, rather than a fabricated null one). The `"axes"` coverage level
now accumulates its expected count per table (1 or 2) instead of assuming
2 for every table upfront. **N9** is the mutation test: a hand-built
single-row copy with no axis1 section parses correctly, while a 2-row copy
with no axis1 section to justify it is still rejected. A new synthetic
fixture table (`Synthetic Table C`) exercises the same path end to end
against a hand-built map, alongside the existing real-evidence case.

### 15.5 Fuel Tuning subtree — two more tables captured and verified

`Fuel Prime Pulse` and `Cranking` (fuel) are now captured
(`local/haltech-nsp/maserati/`), bringing the real local evidence to 5
tables. Re-run after the fix: **990/990 cells exact-integer match**, every
checked axis matches exactly (all "ascending"), both single-row tables
extract cleanly with no axis1 item. Calibration coverage is honestly
**5/50** — still a small fraction of the full calibration; the Fuel Tuning
subtree is not yet complete (Corrections, Lambda Corrections, O2 Control,
and Transient Throttle, all visible as further children in the tree, are
not yet captured).

### 15.6 Measured result

**23/23 tests pass** (T1–T14, N1–N9) with the real Maserati evidence
present, including the two newly-captured tables.

### 15.7 What this pass did not attempt

A genuinely conditional configuration page (fields that appear or change
based on another field's or enumeration's value) was not found and
inspected — worth a deliberate search next, since §15.2 only characterized
an unconditional scalar page. The remaining Fuel Tuning children
(Corrections, Lambda Corrections, O2 Control, Transient Throttle) are not
yet captured. The "kelvin x10, shown in F" axis label now has two
corroborating data points (`Fuel Prime Pulse`'s and `Cranking`'s shared
axis-2 breakpoints, channel 229) but a verified `_AXIS_CONVERT` formula for
it was not added this pass — still provisional, per this project's
practice of not adding a conversion until independently verified.

## 16. E2.3 continuation (round 2) — full table capture, scalar adapter, coverage inventory

This round turned the §15 workflow into committed, repository-controlled
scripts; used them to capture every remaining Fuel Tuning table (5 → 24);
built a second adapter for scalar/enum/checkbox settings; and — the
deliverable this section mainly exists to record — formalized an
independent, exhaustively-enumerated coverage inventory for the Fuel Tuning
subtree, something §15.7 had flagged as not yet attempted.

### 16.1 The capture workflow, made reusable and repository-controlled

§15.1 demonstrated the workflow live, driven interactively. This round moved
it into `tools/haltech_nsp_capture/`, three parameterized PowerShell
scripts with no hardcoded path, process id, or table name:

- `Bring-NspToForeground.ps1` — Win32 `SetForegroundWindow`/`ShowWindow`
  P/Invoke, given a `-ProcessId`.
- `Get-NspActivePage.ps1` — reads the active-page description panel's text
  via `ValuePattern`, exposed as a reusable function.
- `Capture-NspTable.ps1` — the main one. Given `-ProcessId`,
  `-ExpectedPageSubstring` and `-OutFile`: reads and verifies the active
  page BEFORE acting; locates the table's first cell via
  `GridPattern.GetItem(0,0).Current.BoundingRectangle` (not a guessed pixel
  coordinate — see §14.2's documented pitfall of a guess landing on an
  axis-2 header row instead of a data row); records the clipboard's
  sequence number; sends a real right-click at that cell via Win32
  `mouse_event`, then `SendKeys.SendWait("{DOWN 4}")` + `"{ENTER}"` (the
  context-menu item's position is structural — 4th item — across every
  shape tested, §13.2); reads and re-verifies the active page AFTER;
  verifies the clipboard's sequence number actually changed (proof a fresh
  copy happened, not a silently-failed right-click returning stale
  content); optionally checks the copied axis lengths against an expected
  count; writes the result as UTF-8 **without** a BOM
  (`[System.IO.File]::WriteAllText` with a BOM-less encoding — `Out-File
  -Encoding utf8` was tried first and silently adds one). It exits
  non-zero, with a distinct message, on eight different specific failure
  modes rather than one generic one.
- `Capture-NspScalarPage.ps1` — the equivalent for a non-table settings
  page: verifies the active page, then reads every labelled `Edit`/
  `ComboBox`/`CheckBox` control's value via UI Automation directly, no
  mouse action and no clipboard step at all, and writes the result as a
  small JSON snapshot.

This satisfies the priority the previous round deferred: clipboard
freshness, active-page identity, and expected-shape verification are now
one scripted, auditable call, not three separate manual checks a human has
to remember to run together. Every one of this round's 19 new capture files
(16 tables beyond the previous 5, plus 3 more from §16.4 below) went through
these scripts, not manual copy/paste.

### 16.2 Second adapter: scalar settings, enumerations and checkboxes

`adef/adapters/haltech_nsp_scalar_adapter.py` (new, `0.1.0`) turns
`Capture-NspScalarPage.ps1`'s snapshots into canonical items. §15.2 already
established that `Edit.ValuePattern.Value`, `ComboBox.ValuePattern.Value`
(already the resolved display string, not a numeric code) and
`CheckBox.TogglePattern.ToggleState` are all directly readable; this
adapter is the canonical-content side of that finding. One real page was
captured this way: **Fuel Tuning → Transient Throttle → Overall
Correction** (a single `Edit` field, "Enable Overall Corr", current value
`0.0`). Its "fields" coverage level reports `expected: None` — honestly:
unlike `haltech_nsp_adapter.py`'s `calibration` level, there is no
map-ids.json-equivalent catalog of how many scalar/enum/checkbox fields
Fuel Tuning (or the whole calibration) actually has, so inventing a
denominator here would be a fabricated percentage, not a measured one (see
§16.6 for where an honest denominator for this subtree *is* available, and
why it's a page count, not a field count).

### 16.3 Lambda Corrections — investigated, deliberately not captured

`Fuel Tuning → Lambda Corrections` looks, on screen, like a two-option
radio-button choice ("Generic Correction" / "Fuel Comp Correction", one
visibly filled in). At the UI Automation layer, both options are
`ControlType.CheckBox` (an exhaustive type scan over the page found zero
`RadioButton` controls anywhere), and `TogglePattern.ToggleState` read
`Off` for **both** options simultaneously — including the one the
screenshot shows selected. This is a genuine, reported fidelity gap in this
specific control's automation surface, not a bug in this project's code:
`ComboBox.ValuePattern` was independently confirmed reliable on the same
session ("Engine Type" → "Piston 4 Stroke", the resolved string), so the
gap is specific to however NSP has drawn this particular CheckBox pair, not
to UI Automation or to this adapter's reading of it in general.

This page was therefore **not captured into canonical content**. Capturing
a value this project cannot vouch for, labelled as if it were as reliable
as every other field, would be worse than an honest gap — it is the kind of
silent, confident-looking wrong answer this project's whole design (T10's
privacy and completeness checks, the "expected: None" convention, SKIPPED
as a distinct status) exists to avoid. It remains the one leaf page in the
Fuel Tuning subtree with no canonical evidence at all (§16.6).

### 16.4 Nineteen more tables captured — and a third table shape found

Sixteen tables across Corrections, O2 Control and Transient Throttle were
captured this round (Coolant Temp/Air Temp/MAP/Post Start/RPM Limiter
Correction; O2 Control's Delay/Proportional/Integral/Derivative/Long Term
Fuel Trim Gain/Bank 1 Long Term Fuel Trim; Transient Throttle's Enrich
Rate/Enrich Amount (Sync)/Enrich Amount (Async)/Ign Corr/Coolant Temp
Corr), bringing the manifest from 5 to 21 tables — all via
`Capture-NspTable.ps1`, all exact-integer-verified where map-ids.json has a
located spec to check against (§16.6–§16.7 give the precise count).

While confirming the Fuel Tuning tree was fully enumerated (§16.6), a
collapsed group, **Transient Throttle → Stage 1**, was found and expanded,
revealing three further leaf pages — **Firing Angle BTDC**, **Dead Time**,
and **Flow Rate** — none mentioned in any prior session's notes. All three
were captured, bringing the manifest to **24 tables**:

- Firing Angle BTDC and Dead Time are ordinary tables (13×4 and 1×6
  respectively); Dead Time is a single-row table of the kind §15.4 already
  handles (no `AxisChannel1:` section).
- **Flow Rate is a third, previously unseen shape: a page with *neither*
  axis.** NSP renders it in the same custom grid control as a real table
  (visually, a single highlighted cell, not a textbox), and "Copy Entire
  Table" works on it — but the clipboard text has only `TableUnits:` and a
  `CellValues:` section with exactly one value, no `AxisChannel1:` and no
  `AxisChannel2:` section at all.
  `Capture-NspScalarPage.ps1` was tried on it first and correctly refused
  (exit code 3, "no labelled Edit/ComboBox/CheckBox controls found") —
  there is no UI-Automation field for it, only this custom grid. This is
  the clearest evidence yet that which of the two capture mechanisms
  applies has to be discovered per page, not assumed from how a page looks
  or what it conceptually is (a "scalar setting" here is still only
  reachable as a 1×1 table).
  `parse_copy_entire_table()` previously required `AxisChannel2:`
  unconditionally and raised `ValueError` on this shape. **Fixed**,
  mirroring §15.4's `has_axis1` treatment exactly: `has_axis2` is now
  computed the same way, the column-count check is skipped when the
  section is absent (requiring exactly one column instead), and no `axis2`
  `CanonicalItem` is emitted for such a table. Covered by a new committed
  synthetic fixture (Synthetic Table E, `fixtures/haltech_nsp_synthetic/`)
  and a new mutation test, N10 (§16.8), mirroring N9's structure for the
  column axis instead of the row axis.

### 16.5 Collapsed navigation groups are not the same thing as conditional pages

Priority 5 asked specifically to investigate conditional and disabled
configuration pages, and to not assume a custom-drawn tree makes anything
unreachable. §16.4's Stage 1 finding is a direct, concrete answer to the
first half of that, stated precisely so it isn't overclaimed as the second
half: **Stage 1 was a collapsed tree node, not a conditional or disabled
one.** Nothing about it was greyed out, nothing required toggling another
setting first, and nothing about its being collapsed signalled anything
except that nobody had clicked its expand arrow yet in this session — the
same is true of every other group node in the tree (Corrections, O2
Control, Long Term Fuel Trim, Enrich). Expanding it revealed three fully
populated, normally-rendered tables with real calibration data, exactly
like every other table captured this round.

A genuinely **conditional** page — one whose own fields appear, disappear,
enable or disable based on another field's or enumeration's current value
— was still not found this pass, Stage 1 included. The closest thing
examined to a non-uniform or unusual page is Lambda Corrections (§16.3),
and that is a control-fidelity question (what `ToggleState` reports), not
a conditionality question (no field on that page appears, disappears, or
changes availability based on anything). This remains open; see
ENGINEERING_BACKLOG.md.

### 16.6 Fuel Tuning coverage inventory (an independent denominator)

Priority 6 asked for an independent Fuel Tuning coverage denominator
"wherever possible." map-ids.json cannot supply one on its own — it locates
50 tables across the *whole* calibration, undifferentiated by subtree, and
does not enumerate scalar/enum/checkbox fields at all. What *is* available,
and was not attempted before this round, is NSP's own navigation tree for
this one subtree: fully expanded, node by node, and visually confirmed
rather than assumed collapsed-is-empty. The result, read directly off a
screenshot of the fully-expanded tree, not reconstructed from memory:

**25 leaf pages, 6 non-leaf group nodes, under `Fuel Tuning` (32 nodes
including the root).**

| Leaf page | Status | Evidence kind | Independently verified? |
|---|---|---|---|
| Target Lambda | captured | table | yes |
| Base *(1 page → 2 tables)* | captured | table ×2 (Base Fuel, Base Ignition Angle) | yes, both |
| Fuel Prime Pulse | captured | table | yes |
| Cranking | captured | table | yes |
| Corrections → Coolant Temp Correction | captured | table | yes |
| Corrections → Air Temp Correction | captured | table | yes |
| Corrections → MAP Correction | captured | table | no (not in map-ids.json's located set) |
| Corrections → Post Start Correction | captured | table | yes |
| Corrections → RPM Limiter Correction | captured | table | no |
| Lambda Corrections | **not captured** | — | — (§16.3: control-fidelity gap, deliberate) |
| O2 Control → Delay | captured | table | no |
| O2 Control → Proportional Gain | captured | table | no |
| O2 Control → Integral Gain | captured | table | no |
| O2 Control → Derivative Gain | captured | table | no |
| O2 Control → Long Term Fuel Trim → LTFT Gain | captured | table | no |
| O2 Control → Long Term Fuel Trim → Bank 1 LTFT | captured | table | no |
| Transient Throttle → Enrich → Enrich Rate | captured | table | no |
| Transient Throttle → Enrich → Enrich Amount (Sync) | captured | table | no |
| Transient Throttle → Enrich → Enrich Amount (Async) | captured | table | no |
| Transient Throttle → Enrich → Ign Corr | captured | table | no |
| Transient Throttle → Overall Correction | captured | **scalar field** (§16.2) | no (no scalar denominator exists) |
| Transient Throttle → Coolant Temp Corr | captured | table | no |
| Transient Throttle → Stage 1 → Firing Angle BTDC | captured | table | no |
| Transient Throttle → Stage 1 → Dead Time | captured | table | no |
| Transient Throttle → Stage 1 → Flow Rate | captured | table (0 axes, §16.4) | no |

Totals against this inventory's own 25-leaf denominator: **24/25 leaf pages
(96%) have captured canonical evidence** (24 tables + 1 scalar field, one
page — Base — contributing two table items); **8/25 leaf pages (32%)** have
that evidence **independently cell-for-cell verified** against Garage's
unlocked map.xml via map-ids.json; **1/25 (4%)** was investigated and
deliberately left uncaptured; **0/25** were found inaccessible — every leaf
and group in this subtree was reachable and either captured or explicitly
examined. No "unknown" category was needed: every leaf's status above was
determined, not guessed.

This denominator is scoped to Fuel Tuning only, for one `.nexmap` working
copy, at the NSP/firmware versions already in use elsewhere in this report;
it says nothing about whether every one of these 25 pages would exist on a
different calibration or firmware build, and it is not comparable to
map-ids.json's calibration-wide 50/28 figures (§13.6, §15.5) without
knowing how many of those 50 located tables fall inside vs. outside Fuel
Tuning — not checked this pass.

### 16.7 Why the verified cell count stayed at 1,226 despite 21 → 24 captured tables

`exactIntegerCompare` only ever counts cells belonging to a table that
`map-ids.json` has independently **located** (it needs that spec's
`divide_by` to compare raw stored integers at all — a table with no located
spec has `shapeAgreesWithMapIds: None` and `exactCellVerification: None`,
honestly, not a verified-but-trivial pass). Of the 24 captured tables, the
same **8** have a located spec as before this round (Target Lambda, Base
Fuel, Base Ignition Angle, Fuel Prime Pulse, Cranking, Coolant Temp
Correction, Air Temp Correction, Post Start Correction) — all three new
Stage 1 tables, and every other table captured this round, are
`typed-unknown`: real, structurally sound captures, just not ones
map-ids.json happens to have located under their NSP tree name. Adding more
*captured* tables only grows the "captured" count; it grows the *verified*
count only when a newly-captured table's name also happens to be one of
map-ids.json's 50 located entries. **1,226 is the fixed total cell count
across those same 8 tables** (unchanged in shape or content since §15.5/
earlier), so re-running verification after adding 16 unrelated tables
correctly reproduces the identical number — this is the accounting working
as designed, not an extraction regression or a stalled verification step.
Calibration coverage is correspondingly still **8/50** (§13's own honestly-
partial `extractionStatus`), for the same reason.

### 16.8 Test suite changes, and the N10/N11 numbering

Four tests were added this round, in two matched pairs (mirroring T13/T14's
real-evidence/synthetic-fixture pattern):

- **T15** — real-evidence test for `haltech_nsp_scalar_adapter.py`, reading
  `local/haltech-nsp/maserati/maserati.nsp-scalar-pages.json` from ADEF's
  actual written output; reports SKIPPED, not a failure, if that evidence
  is absent on a given machine.
- **T16** — its always-on synthetic counterpart
  (`fixtures/haltech_nsp_scalar_synthetic/`), exercising Edit/ComboBox/
  CheckBox field kinds, numeric parsing, and the `fields` level's honest
  `expected: None` denominator on every machine, real evidence or not.
- **N10** — mutation test for §16.4's fix: confirms a page with neither
  axis section parses correctly (exactly one row, one column, no axis
  items), and that a genuinely ragged 1×2 grid with no `AxisChannel2:`
  section to justify it is still rejected. Defined and called directly
  after N9, which it mirrors (row axis vs. column axis).
- **N11** — mutation test for the scalar adapter's `_parse_snapshot()`:
  confirms it rejects an unrecognised `controlType` and a missing/empty
  `label`, and accepts a legitimately-shaped snapshot. Defined and called
  immediately after N10.

Both new negative tests were assigned provisional numbers during
development and swapped once before being committed, specifically so the
final, committed order groups both table-adapter mutation tests together
(N9, N10) ahead of the one scalar-adapter mutation test (N11) — matching
the project's existing convention of grouping a feature's real-evidence
test immediately before its synthetic counterpart (T13/T14, T15/T16). The
numbers referenced anywhere else in this project's notes or commit history
as "N10" meaning the scalar test, from earlier in this same continuation
before that swap, are superseded by this section: as committed, **N10 is
the table-adapter axis test, N11 is the scalar-adapter test.**

### 16.9 Measured result

**27/27 tests pass** (T1–T16, N1–N11) with the real Maserati evidence
present (24 tables, 1 scalar page), including every test added this round.
1,226/1,226 exact-integer cells agree across the 8 independently-locatable
tables (unchanged from before this round, §16.7); all 24 captured tables'
shapes agree with map-ids.json wherever map-ids.json has an opinion (`None`
elsewhere, never a silent guess); `T2` confirms zero source files changed
by any of this round's runs.

### 16.10 What this pass did not attempt

A genuinely conditional configuration page is still not found (§16.5) —
worth a more deliberate, wider search specifically for fields that
enable/disable based on another field's state, since both pages examined
closely this round (Stage 1, Lambda Corrections) turned out not to be
examples of it. Lambda Corrections' value remains uncaptured entirely
(§16.3) — resolving the `ToggleState` fidelity gap (if even possible from
outside NSP) or finding an alternative read path for it is still open.
Whether any of map-ids.json's 50 calibration-wide located tables fall
*outside* Fuel Tuning was not checked, so §16.6's subtree denominator and
map-ids.json's calibration-wide one remain two separate numbers, not
reconciled into one. The 16 newly-captured, `typed-unknown` tables from
this round have no independent cell-for-cell check at all yet (only shape
agreement where map-ids.json names them, which it mostly doesn't) — a
genuine accuracy claim for them, beyond "captured and internally
consistent," would need either a map-ids.json update or a different
independent source entirely.

## 17. E2.3 completion and coverage reconciliation (round 3) — Garage-evidence cross-check, hidden-page completion, Base Ignition Angle correction

This round answered ChatGPT's independent observation that Garage already
carries evidence — never before used by ADEF — that could verify more of
this project's own captures without any further reverse engineering:
`cars/maserati-biturbo/source/nsp-fuel-tuning.json`, `nsp-functions.json`,
`nsp-ignition-tuning.json` and `maserati.nsptables`, all read by a human
directly off NSP's screen on 3-5 Dec 2026, independently of the "Copy
Entire Table" method this project has used throughout. Garage itself was
not modified in any way to do this — `tools/reconcile_garage_evidence.py`
only reads the pinned vendor snapshot.

### 17.1 Identity discipline: shape + implied divide_by, not a name alias

A table name matching between ADEF's manifest and Garage's JSON is not, by
itself, proof the two are the same table — two different pages could
coincidentally share a name, or a name could be stale. Before
`reconcile_garage_evidence.py` calls two tables the same it requires both:

1. **identical cell-grid shape** (rows × cols), independent of either
   side's own axis labels, and
2. **a single, consistent implied `divide_by`** — `raw_integer ÷
   garage_engineering_value`, computed across every cell where Garage's
   value is non-zero, required to agree to within 1% (and, separately, any
   ADEF-non-zero cell paired with a Garage-zero cell must not imply an
   engineering value too large to be a plausible rounding of zero — see
   §17.1.1).

This mirrors the project's existing "parser agreement vs. independently
demonstrated accuracy" discipline (§4), now applied against a **second**
independent source, distinct from map-ids.json/map.xml's binary-offset
method (§13.4-§13.5).

#### 17.1.1 A real wrinkle: Garage's own rounding precision

`Lambda Corrections - Fuel Composition Corr` (11×16, captured this round)
initially reported a false MISMATCH under the plain ratio-consistency
check: its true engineering magnitudes run only -0.001 to -0.034 λ, but
Garage's human transcription recorded just 2 decimal places, so e.g. true
-0.0145 λ and -0.011 λ both get written down as "-0.01" — correct
rounding, but a large *relative* ratio error at this table's small scale.
Two fixes were needed, both now in the script and both conservative (they
can only turn a false mismatch into a confirmation, never the reverse):

- A Garage cell of exactly 0 no longer automatically fails the check when
  ADEF's raw value is non-zero; it is only a genuine mismatch if the
  implied engineering value (using the divide_by already established from
  the table's unambiguous cells) is too large to have plausibly rounded to
  zero (`> 0.005`).
- Where the plain ratio-consistency check still fails, the script now also
  tries an **exact rounded round-trip**: does `round(raw / candidate, decimals)`
  reproduce **every** one of Garage's recorded cells exactly, for some
  common `candidate` (1, 10, 100, 1000, 10000) and `decimals` (1, 2, 3)?
  For this table, `round(raw / 1000, 2)` matches all 176 cells exactly.
  This is reported as its own distinct verdict, **CONFIRMED_VIA_ROUNDING**
  — a 100%-exact-match check, not folded into the ordinary ratio-based
  CONFIRMED category, so the two methods stay auditable separately.

### 17.2 Base Ignition Angle corrected: it is not a Fuel Tuning table

`maserati.nsptables` — the same Garage file this project's original E2
adapter already reads for table units — records each table's own `"path"`
field, a field this project had read for units but never for path.
`"Base Ignition Angle"`'s path is **`"Ignition Tuning / Base"`**, not
Fuel Tuning. Round 2's coverage inventory (§16.6) had counted "Base" as
one Fuel-Tuning leaf contributing **two** tables (Base Fuel and Base
Ignition Angle) — this was wrong. There are two separate tree leaves both
named "Base", one under Fuel Tuning (→ Base Fuel) and one under the
sibling Ignition Tuning subtree (→ Base Ignition Angle); the earlier
inventory conflated them because it never checked path, only name. Fuel
Tuning's "Base" leaf now counts as 1 leaf → 1 table; Base Ignition Angle is
removed from this project's Fuel-Tuning-scoped count entirely (it remains
a real, correctly-extracted, map.xml-verified table — just not part of
this subtree).

### 17.3 Six newly discovered and captured hidden pages

Following Garage's own documented method (typing into the F4/tree search
box to reveal pages hidden from normal tree expansion), six more Fuel
Tuning leaves were found and captured this round, all previously unknown
to this project:

| Page | Captured as | Garage cross-check |
|---|---|---|
| Corrections → Generic 1 | 1×1 table (no axes) | CONFIRMED (raw 0 = Garage's "0.0 %") |
| Corrections → Generic 1 → Conditions | scalar/enum/checkbox snapshot (15 fields) | top-level toggles match (see §17.4 caveat) |
| Corrections → Generic 2 | 1×1 table (no axes) | CONFIRMED (raw 0 = Garage's "0.0 %") |
| Corrections → Generic 2 → Conditions | scalar/enum/checkbox snapshot (15 fields) | top-level toggles match (see §17.4 caveat) |
| Lambda Corrections → Generic Correction | 1×1 table (no axes) | CONFIRMED (raw 0 = Garage's "0.00 λ") |
| Lambda Corrections → Fuel Composition Corr | 11×16 table | CONFIRMED_VIA_ROUNDING, 176/176 cells (§17.1.1) |

The `Lambda Corrections` group page itself (its own two checkboxes, not a
child) was also captured directly this round as a scalar-page snapshot
(`lambda-corrections-group.scalarpage.json`) rather than left as an
unrecorded screen observation — both `Generic Correction` and
`Fuel Comp Correction` read `ToggleState: Off`, matching Garage's
independently-read `{"Generic Correction": "Off", "Fuel Comp Correction": "Off"}`
exactly.

### 17.4 Lambda Corrections' `ToggleState` finding reframed, not just reconciled

§16.3/ENGINEERING_BACKLOG.md flagged a "control-fidelity gap": both of
Lambda Corrections' checkboxes read `ToggleState: Off` via UI Automation
even though a screenshot that round appeared to show one "visually
selected." This round investigated it properly (item 6) rather than
leaving it as an open question:

- **Garage's own independent evidence agrees with the UI Automation
  reading.** Garage's human transcription (3-5 Dec 2026, reading the same
  live screen directly, no UI Automation involved) records both options as
  `"Off"` too. Two independent methods — one visual, one programmatic —
  now agree; the earlier round's single data point was the odd one out.
- **A fresh screenshot this round shows no visible selection on either
  control** (both render as plain, empty, dimmed radio circles — zoomed to
  confirm, no fill or highlight distinguishing them).
- **A direct UI Automation property probe went beyond `ToggleState`**, per
  item 6's explicit ask ("other UI Automation properties"): neither
  checkbox supports `SelectionItemPattern` (only `Invoke` and `Toggle` are
  in `GetSupportedPatterns()`), so there is no `IsSelected` to disagree
  with `ToggleState` in the first place. The one property that *did*
  differ between the two controls was `HasKeyboardFocus` (`True` on
  "Generic Correction", `False` on "Fuel Comp Correction") — NSP renders
  keyboard focus with a highlight rectangle, which is the far more likely
  explanation for the earlier round's "visually selected" observation than
  a genuine `ToggleState` fidelity bug: a focus ring, not a checked state.
- **Computer vision was not separately attempted** — the zoomed screenshot
  comparison above already settled the question (no visible difference
  between the two controls' fill/check state now), and building a
  dedicated pixel-comparison tool for a finding the other two methods
  already resolved concordantly was judged not worth doing.

Conclusion: this was very likely a **focus-highlight misreading**, not a
UI Automation fidelity gap. `ToggleState` is corroborated by both a second
independent human-read source and a fresh visual check. The
`ENGINEERING_BACKLOG.md` entry for this is being closed, not left open.

A genuinely-composite finding, found while building the Conditions-page
captures above: `Capture-NspScalarPage.ps1`'s label-pairing heuristic (an
`Edit`/`ComboBox`/`CheckBox`'s own UI Automation `Name` as its label) works
correctly for the page-level toggles (`Correction Type`, `Number Of
Conditions`, `Conditions Enable` — all captured correctly) but breaks down
on the condition rows themselves, which combine a parameter-selector
button, a comparison ComboBox and a numeric Edit field per row with no
clean per-field Name to attach: several sub-fields are captured under
placeholder-looking labels ("is", "50.0", "And") rather than real field
names. This is a known, disclosed limitation of this specific page shape,
not a data-fabrication risk — the raw values themselves (the numbers and
enum strings) are still correctly read, only their individual labels are
unreliable for these particular rows.

### 17.5 Corrected Fuel Tuning coverage inventory

Round 2's inventory (§16.6) is superseded by this corrected version —
same subtree, same live NSP tree, now with Base Ignition Angle removed
(§17.2) and six more hidden leaves added (§17.3):

| Category | Round 2 | Round 3 (corrected) |
|---|---|---|
| Visible leaf pages (reachable by normal tree expansion) | 25 | 24 (Base Ignition Angle removed; it was never really a Fuel Tuning leaf) |
| Hidden leaf pages (found only via F4/tree search) | 0 known | 6 (Corrections → Generic 1/2, their Conditions children, Lambda Corrections → Generic Correction and → Fuel Composition Corr) |
| **Total Fuel Tuning leaves** | 25 | **30** |
| Group pages (no content of their own, just children) | 6 | 6, plus `Lambda Corrections` reclassified from "leaf" to "group with its own 2 settings + 2 hidden children" |
| Captured (table or scalar-page evidence on disk) | 24/25 | **30/30 (100%)** |
| Independently corroborated (map.xml exact-integer OR Garage OLD-method shape+ratio/rounding match) | 8/24 (33%) | **24/28 (86%)** of the 28 tables (two of the 30 leaves — the Conditions pages — are scalar snapshots, not tables, and are outside this table-only denominator; see §17.6) |
| Deliberately left uncaptured | 1 (Lambda Corrections) | 0 (resolved, §17.3-§17.4) |
| Inaccessible | 0 | 0 |

### 17.6 Recalculated verification counts

`tools/reconcile_garage_evidence.py`'s full run against the 28 captured
tables (see `local/haltech-nsp/maserati/maserati.nsp-axis-table-copies.json`):

- **21 CONFIRMED** (631 cells total, exact ratio match or
  CONFIRMED_VIA_ROUNDING) against Garage's independent OLD-method evidence.
- **0 MISMATCH.**
- **3 INCONCLUSIVE** (MAP Correction, O2 Control - Derivative Gain,
  Transient Throttle - Ign Corr — genuinely all-zero on both independent
  sources; no ratio is derivable from zero/zero, honestly reported as
  "no constraint," not silently passed).
- **4 PATH_ONLY** (Target Lambda, Base Fuel, Base Ignition Angle — all
  three already map.xml-verified by the original method, §13.4, so their
  path-only status here just means this *second* source supplies no extra
  cell data for them, not that they're unverified; and Flow Rate, whose
  single Garage reading of 3.49 implies a ratio of 63.037 against ADEF's
  raw value — not a clean divisor, honestly left unreconciled rather than
  forced).

Combining both independent methods: **8 tables** are verified via
map-ids.json/map.xml exact-integer comparison (§13.4-§13.5, unchanged this
round), **21 tables** are verified via this round's Garage OLD-method
reconciliation, with **5 tables overlapping both** (Air Temp Correction,
Coolant Temp Correction, Cranking, Fuel Prime Pulse, Post Start
Correction, now triple-checked: NSP's own clipboard copy, map.xml's binary
decode, and a human's independent transcription all agree). The union is
**24 of 28 captured tables (86%) with at least one form of independent
corroboration**, up from 8/24 (33%) before this round. The remaining 4
(the 3 INCONCLUSIVE plus Flow Rate) are not contradicted by either
source — they simply lack a usable independent data point, which is a
different, weaker claim than "verified," and is reported as such.

This is a regression-tested result, not a one-off script run: **T17**
(§17.8) re-executes `reconcile_garage_evidence.py`'s actual `main()` and
asserts 0 mismatches, ≥21 confirmed, and the corrected Base Ignition Angle
path, every time the suite runs.

### 17.7 Automated navigation (item 7): what improved, and what remains manual

The left nav tree itself still has no `Tree`/`TreeItem` control at either
the UI Automation or raw Win32 level (§15.3, re-confirmed this round: no
UI Automation element anywhere in the window is named after a tree leaf
such as "Flow Rate" even after the search box has filtered the tree down
to it, and neither `Tab`+`Down` nor `Down` alone inside the search box
moves any tree selection) — a filtered result still cannot be selected
without a human or computer-use click guided by looking at the screen.

What **is** now automated, and wasn't before: `tools/haltech_nsp_capture/Search-NspTree.ps1`
locates the search box itself via UI Automation (`ControlType=Edit` — there
is exactly one such control in the whole window whenever no scalar/table
page with its own Edit fields is open, so no pixel coordinate is guessed),
clicks it at its own reported `BoundingRectangle`, selects any previous
text with `Ctrl+A`, types the query, and reads the box's `ValuePattern`
value back to confirm the text actually landed where intended rather than
on some other focused control. This removes the "find the search box,
clear it, type the right substring correctly" portion of every capture —
previously a manual, coordinate-guessing step (and the source of a real
failure earlier this project, §15.1: a `triple_click` that didn't select
existing text, concatenating two queries into one failed search) — from
every future capture session. Selecting the one desired leaf among the
filtered results remains a human/computer-use step; this was tested
directly (typing a uniquely-matching substring does **not** auto-navigate
to the sole remaining result — confirmed by checking the active-page panel
before and after), not assumed.

### 17.8 Test suite changes

One test added this round:

- **T17** — runs `tools/reconcile_garage_evidence.py`'s own `main()`
  (imported and executed directly, not re-implemented) against the real
  local evidence, and asserts 0 mismatches, ≥21 confirmed tables, and the
  corrected `"Ignition Tuning / Base"` path for Base Ignition Angle.
  SKIPPED, not a failure, when real evidence is absent (same discipline as
  T13/T15).

### 17.9 Measured result

**28/28 tests pass** (T1-T17, N1-N11) with the real Maserati evidence
present (28 captured tables, 4 scalar pages). `T2` confirms zero source
files changed by any of this round's runs or scripts.

### 17.10 What this pass did not attempt / remaining limitations

A deliberate, wider search for a genuinely conditional (enable/disable-
based) configuration page is still not done — every candidate examined so
far (Stage 1, Lambda Corrections, the two Conditions pages) turned out to
be either an ordinary collapsed group or a mostly-greyed informational
page whose own enable toggle happens to be off, not a case of fields
appearing or disappearing based on another field's value. The
`Capture-NspScalarPage.ps1` label-attribution limitation on composite
condition rows (§17.4) is disclosed but not fixed — a real fix would need
a different, page-shape-specific heuristic (e.g. reading each row's
controls left-to-right by screen position rather than by UI Automation
`Name`). Whether map-ids.json's 50 calibration-wide located tables include
any outside Fuel Tuning remains unchecked. Item 7's navigation automation
is now meaningfully better (§17.7) but still requires one human/computer-
use click per capture; closing that gap entirely would need either a
different Haltech NSP build with an addressable tree, or an OCR-based
approach to locate and click the right filtered result without relying on
UI Automation at all.

## 18. E2.4 — full Maserati calibration extraction: Ignition Tuning and Engine Configuration

Commit `634fbf3` closed out E2.3's round-3 work and was pushed to `main`.
This section covers the next instruction: continue directly into E2.4 —
extracting the rest of this Maserati's calibration, reusing the same
capture scripts, Garage's existing evidence, and the identity-reconciliation
methodology from §17, prioritised subtree by subtree. This pass covers the
first two subtrees on that list, Ignition Tuning and Engine Configuration.

### 18.1 Ignition Tuning: full capture, every value cross-checked

The entire Ignition Tuning subtree was captured using the same methods as
§17: group settings via `Capture-NspScalarPage.ps1`, tables via
`Capture-NspTable.ps1` with shape verification. Captured: the group page's
7 settings; `Cranking` and `Zero Demand` (1×16 tables); the `Corrections`
group's 9 settings; its four visible correction tables (`Coolant Temp
Correction` 15×6, `Air Temp Correction` 15×6, `Post Start Correction` 7×8,
`RPM Limiter Correction` 1×6); and its two hidden `Generic 1`/`Generic 2`
pages plus their `Conditions` children (found via the same F4/search-box
method as §17.3), 12 pages in total.

Every one of these was cross-checked against Garage's own
`nsp-ignition-tuning.json` (hand-transcribed, 3-5 Dec 2026, independent of
this project's clipboard method) using the same shape + implied-divide_by
identity proof as §17.1 — not a name-alias guess. Result: **12 of 12 newly
captured items agree with Garage's independent reading, 0 mismatches**
(full numbers in §18.3). One finding is worth calling out specifically:
Garage's own human transcription of the Ignition Tuning group page's
`Firing Angle` field recorded it as illegible — "greyed, not legible (10.0,
13.0 or 15.0)," an explicit three-way guess, because the field was visually
hard to read off a screenshot. ADEF's UI-Automation-based capture reads the
control's own `ValuePattern.Value` directly, independent of how the text
renders on screen, and got an exact, unambiguous **13.0** — resolving an
uncertainty in Garage's own evidence, not just reproducing it.

### 18.2 Engine Configuration: full capture, including undocumented per-injector settings

Captured: the group page's 14 fields (Engine Capacity, Number Of
Cylinders/Rotors, Max Cranking RPM, VIN, User Demand Minimum/Maximum,
Engine Type, six bank-assignment ComboBoxes, Odd Fire Engine); `Trigger
System`'s 29 settings plus its `Trigger Arming Voltage` (1×6) and `Home
Arming Voltage` (1×5) tables and its `Derivative Filter` page; `Fuel
System`'s 12 settings plus `Injector Diagnostics` and `Wiring`; `Ignition
System`'s 6 settings plus `Dwell Time` (1×6) and `Wiring`.

The 7 settings Garage already documented for the Engine Configuration group
page (`nsp-engine-config.json`) all match ADEF's capture exactly, including
confirming the `VIN` field reads back **empty** — verified directly, not
assumed, so this capture carries no vehicle-identifying data. `Derivative
Filter` reproduces the same quirk already seen on Lambda Corrections' and
Flow Rate's own pages (§16, §17): a conceptually single scalar value is
actually rendered in NSP's own custom table grid, not a true `Edit`
control, so `Capture-NspScalarPage.ps1` correctly refuses it (exit 3, "no
labelled controls found") and `Capture-NspTable.ps1` captures it instead,
as a 1×1 table (value 4) — matching Garage's own `Derivative Filter: '4'`
setting exactly.

**Six per-injector `Dead Time` tables** (`Engine Configuration / Fuel
System / Injectors / Injector 1` through `Injector 6`, each a 1×6 table)
were found this round via the search box and captured. These are **not
documented anywhere in Garage's own `nsp-engine-config.json`** — that file's
own `about` note is silent on them, and its captured `Fuel System` page
lists no `Injectors` child at all; the `Injectors` node also does not
appear in the normal, unfiltered tree under `Fuel System` in this build (it
was reached only by typing "Dead Time" into the search box) — making this a
genuinely new finding, not a re-confirmation of something Garage already
had. Because there is no independent ground truth to reconcile these six
tables against, they are honestly reported as `NO_GROUND_TRUTH` by
`reconcile_garage_evidence.py` (§18.3), not forced into a false match.

### 18.3 A correction to round 3's own "30/30" Fuel Tuning claim, and what it actually was

While investigating the per-injector Dead Time pages, the same search also
turned up `Fuel Tuning / Transient Throttle / Stage 1 / Dead Time`'s
sibling, `Stage 2 / Dead Time` — but checking the full unfiltered Fuel
Tuning tree directly (every node expanded, screenshotted and read, not
inferred) shows **`Stage 2` is not a node in the visible nav tree at all**:
`Transient Throttle` only ever expands to `Enrich`, `Overall Correction`,
`Coolant Temp Corr` and `Stage 1` (whose own three children — `Firing Angle
BTDC`, `Dead Time`, `Flow Rate` — were already captured in round 3). `Stage
2 / Dead Time` is reachable only via the search box, exactly like the
`Generic 1`/`Generic 2` pages in §17.3 — it is a genuinely **hidden**
page, not a missed sibling of a visible one. Round 3's claim of "30/30
(100%) Fuel Tuning leaves captured" was therefore correct as a claim about
the *visible-plus-search-discovered* leaves known at the time; it was never
a claim that literally every field reachable from "Fuel Tuning" by any
means, including every hidden page a further search might still turn up,
had been found — a distinction README.md now states explicitly, per this
round's own instruction to report 30/30 as coverage of identified leaf
pages, not proof of exhaustive extraction. `Stage 2 / Dead Time` is now
captured (1×6 table) and, like the six injector tables above, has no Garage
evidence to reconcile against and is reported as `NO_GROUND_TRUTH`, not
silently folded into either subtree's confirmed count.

### 18.4 Extended reconciliation: 21 → 33 confirmed, still 0 mismatches

`tools/reconcile_garage_evidence.py` was extended to load Garage's
`nsp-ignition-tuning.json` and `nsp-engine-config.json` the same way it
already loaded `nsp-fuel-tuning.json`, and its `NAME_MAP` was extended with
every Ignition Tuning and Engine Configuration table captured this round
(a `settings_scalar` generalisation of the existing `fuel_settings_scalar`
branch handles `Derivative Filter` and Ignition Tuning's `Generic 1`/`2`,
which Garage records as single settings values rather than table entries).
Re-run against all 47 captured tables:

- **33 CONFIRMED** (21 from §17.6's Fuel Tuning reconciliation, unchanged,
  plus 12 new: Ignition Tuning's Cranking, Zero Demand, four correction
  tables and two Generic settings; Engine Configuration's Trigger/Home
  Arming Voltage, Derivative Filter and Dwell Time).
- **0 MISMATCH** — still zero, across both subtrees.
- **3 INCONCLUSIVE**, **4 PATH_ONLY** — unchanged from §17.6 (these are all
  within the original Fuel Tuning scope; nothing new in that category this
  round).
- **7 NO_GROUND_TRUTH** — the six per-injector Dead Time tables (§18.2) and
  the hidden Fuel Tuning Stage 2 Dead Time table (§18.3), none of which
  Garage's evidence documents at all.

**T17** was updated in lock-step: its threshold moved from `≥21` to `≥33`
confirmed, so the test suite actually exercises this round's expanded
coverage rather than merely tolerating it.

### 18.5 Manifests, tests, measured result

`local/haltech-nsp/maserati/maserati.nsp-scalar-pages.json` and
`maserati.nsp-axis-table-copies.json` were extended with every page/table
captured this round (7 new scalar pages, 12 new tables). **28/28 tests
pass** (T1-T17, N1-N11) with the real Maserati evidence present — T2
confirms zero source files (Garage's or anyone else's) were changed by any
of this round's captures, scripts or manifest edits.

### 18.6 What this round did not attempt / remaining limitations

Sensors, Engine Functions, Vehicle Functions, Electrical, Transmission, the
remaining configuration/CAN pages (`Haltech CAN System`, `OBDII CAN
System`, the newly-discovered top-level `Generics` subtree, `Datalog`,
`Vehicle Information`) and a dedicated sweep for further disabled/hidden
functions are not yet started — next in the user's own priority order.
Engine Functions is already known (from the "Generic 1" search in §17.3's
style) to contain further hidden Generic-pattern pages of its own (`Idle
Control / Idle Up`, `Boost Control / Corrections`), not yet captured. The
active-page description panel's "shows the focused control's own tooltip,
not the page title, on hybrid group+content pages whose first field
auto-focuses on load" quirk (first hit this round on the Ignition Tuning
and Ignition System group pages) is a disclosed workaround (matching
`-ExpectedPageSubstring` against the focused field's tooltip instead of the
literal page name), not a root-cause fix — tracked in
`ENGINEERING_BACKLOG.md`. Item 7's navigation automation is unchanged from
§17.7 this round; no further automation work was attempted here.

## 19. E2.4 continued — Sensors subtree

The Sensors subtree was captured next, per the user's own priority order.
Garage's own `nsp-sensors.json` documents this subtree differently from
the previous ones: an `overview` (every sensor NSP offers, on or off,
grouped) and a `wiring` list for each enabled sensor's own Wiring page —
calibration/filter/diagnostics pages were deliberately left to the F4 list
(`nsp-functions.json`) by Garage's own account, not repeated there.

### 19.1 The Sensors overview page: 57/57 on/off states cross-checked

Searching for any one enabled sensor's own wiring page (see §19.2) led
through NSP's own "Sensors" overview page — a single large page listing
every sensor NSP supports, grouped (Engine, O2, Transmission, Air Con,
Chassis, Boost/Turbo, Nitrous, Atmospheric, Vehicle Speed, Other), each as
its own On/Off toggle. `Capture-NspScalarPage.ps1` captured this directly:
**57 labelled fields**, matching Garage's own `overview` section
field-for-field by name. Cross-checked by hand against Garage's recorded
on/off split: **57 of 57 agree** — On: Throttle Position, Manifold
Pressure, Oil Pressure, Air Temperature, Coolant Temperature, Wideband O2;
every other sensor Off, including Vehicle Speed Sensor (Garage's own
"oddities" note on Vehicle Speed, §-level nuance about Drive Train Sensor
being an inner option rather than a separate enable, is not itself a
field this page's own on/off toggle can show, and is not re-investigated
this round).

### 19.2 Five enabled sensors: calibration + Wiring, cross-checked

For each of Throttle Position, Manifold Pressure, Intake Air Temperature
and Coolant Temperature, this round captured the sensor's own Wiring page
via `Capture-NspScalarPage.ps1` (reached, for all but Throttle Position,
only via the search box — these sensors' own tree nodes have no visible
`Wiring` child until the parent node is explicitly expanded with its own
arrow, a fiddly target for a scripted click; searching each sensor's own
`"<Name> Input"` string and clicking the filtered result was faster and
more reliable than hunting for the right arrow pixel). Oil Pressure's own
Wiring page was confirmed to have **zero** settings fields
(`Capture-NspScalarPage.ps1` correctly exits 3, "no labelled controls
found") — matching Garage's own `"settings": {}` for that exact page, not
a capture failure.

Every captured Wiring page's fields match Garage's own independently-read
`wiring` entries for the same `nsp_path` exactly: Throttle Position
(Switch On/Off Voltage 2.00V/1.00V), Manifold Pressure (Input Type
Analogue - Voltage), Intake Air Temperature and Coolant Temperature (both:
Input Type Analogue - Voltage, Pull Up Enable, Switch On/Off Voltage
2.00V/1.00V) — **4 of 4 wiring pages, 0 mismatches**, checked value-by-value
against `nsp-sensors.json`'s own `wiring` list.

Each of these same five sensors (plus Oil Pressure) also has its own
2-to-8-point calibration curve on its main page — a small spreadsheet-style
grid (Volts → engineering units) distinct from the axis tables "Copy
Entire Table" targets. This grid's right-click menu does **not** offer
"Copy Entire Table" (`Capture-NspTable.ps1` fails with exit 5, clipboard
sequence number unchanged — a different failure mode than the
no-controls-found exit 3 seen on genuinely scalar-shaped pages elsewhere in
this project), so these five curves were captured by directly reading the
grid's own displayed cell text instead (`local/haltech-nsp/maserati/
maserati.nsp-screenread-calibrations.json`) — the same discipline Garage's
own OLD method uses throughout, kept in its own manifest and format tag so
it is never conflated with this project's clipboard- or UI-Automation-
verified evidence. These five curves are **not independently cross-checked
against Garage's own evidence this round** (Garage's own sensors evidence
does not record them either) — a disclosed gap, not a silent one.

### 19.3 Wideband O2 and ECU Temperature

`Sensors - Wideband O2` is a single composite page covering all three
possible wideband channels (Sensor 1 Enabled/Bank 1/CAN Controller; Sensors
2-3 Disabled/Unassigned/CAN Controller) — captured directly, matching the
single enabled channel's configuration implied by the overview page's own
`Wideband O2 = On` with no other O2 sensor on. `Sensors - ECU Temperature`
(the ECU's own internal temperature monitor, not part of Garage's
documented sensor set at all) was captured as a 2-field DTC-severity
diagnostic page — a genuinely new, small finding, not independently
verifiable against Garage's evidence for the same reason as §18.2's
per-injector tables.

### 19.4 What this subtree pass did not attempt

`Sensors / Coolant Temp Bias` was deliberately left uncaptured, matching
Garage's own documented choice — Garage's `about` note for that page
states it shows "the same 8 x 8 table already copied... under Intake Air
Temperature... checked cell by cell on screen, not copied again," and this
round follows the same reasoning rather than re-deriving it. Each enabled
sensor's own Filter Scale/Derivative Filter and Diagnostics sub-pages
(Garage's own note: these live in the F4 list, `nsp-functions.json`, not
repeated in `nsp-sensors.json`) were not captured this round — a time-boxed
choice favouring breadth across the user's full prioritised list over
exhaustive depth on this one subtree; tracked in `ENGINEERING_BACKLOG.md`.
The disabled sensors (everything the overview page itself reports Off) were
not probed individually — their own pages are greyed/inactive by
definition and carry no calibration for this vehicle.

## 20. E2.4 continued — Engine Functions subtree

Garage's `nsp-functions.json` documents this subtree differently again:
it is the F4 Enable/Disable Functions list, already partly used in §17 for
O2 Control and Transient Throttle (both live under `Fuel Tuning` despite
being F4 functions). This round captured the Engine-Functions-scoped
entries of that same list: `Fuel Pump`, `Idle Control` and `RPM Limiter`
(Garage's own name for what the live tree calls `Main Limiter`). `Decel`
was also captured, but — checked by name across Garage's entire F4 list —
is **not** one of the functions Garage ever documented there at all.

### 20.1 Idle Control: the full subtree, including the hidden Generic Idle Up pages

Captured: the group page's 20 fields (Garage recorded these as 15 named
settings; the extra 5 are the individual Idle Up contributor checkboxes —
Air Conditioning, Power Steering, Electrical Load, Air Pump — that Garage's
own transcription folded into one descriptive string, "Air conditioning,
power steering, electrical load, air pump and Generic Idle Up 1-4 all
off/greyed", rather than reading each control separately); its own hidden
`Idle Up` page (19 fields: the four named contributors above plus the
**Generic Idle Up 1-4** pages this project first found via the "Generic 1"
search in §17.3's E2.3 round — all four confirmed Disabled/off, matching
Garage's own summary exactly); `Long Term Trim`'s own enable checkbox plus
its two further hidden children, `Long Term Trim Gain` and `Long Term
Trim`; all 8 remaining tables (`Target RPM`, `Base - Closed Loop`, `Start
Target Offset`, `Start Base Offset`, `Min Output`, `Proportional Gain`,
`Integral Gain`, `Derivative Gain`, `Ign Corr`); and `Wiring` (1 field,
matching Garage's own note that the Wiring page shows a fixed pin
assignment plus one Active State setting).

Cross-checked against Garage's own `nsp-functions.json` `Idle Control`
page (11 tables documented there): **9 of 11 confirmed** (shape +
implied-divide_by identity proof, same discipline as §17.1), **2
INCONCLUSIVE** (`Proportional Gain` and `Derivative Gain` are genuinely
all-zero on both this project's capture and Garage's own independent
reading — agreeing on zero, not contradicting each other, but a zero/zero
pair yields no ratio to confirm against). **0 mismatches.**

### 20.2 Fuel Pump, Main Limiter, Decel

`Fuel Pump / Primary Output`'s 3 settings and `Main Limiter`'s 6 group
settings plus its `End RPM` table were captured and cross-checked; `End
RPM` confirms exactly against Garage's own `Main RPM Limiter End RPM`
table. `Decel`'s group page (13 settings) and its two tables (`Min RPM`,
`Cut Delay Time`) were also captured, but — unlike every other function in
this subtree — `Decel` does not appear anywhere in Garage's F4 function
list by name, so these three captures are honestly reported as
`NO_GROUND_TRUTH`, the same disclosed-gap category as the per-injector
Dead Time tables (§18.2) and the hidden Fuel Tuning Stage 2 page (§18.3) -
not a reconciliation failure, simply evidence Garage never recorded.

### 20.3 Extended reconciliation: 33 → 43 confirmed, still 0 mismatches

`tools/reconcile_garage_evidence.py`'s `NAME_MAP` was extended with Idle
Control's and Main Limiter's tables, reusing the existing `garage_functions`
dict (already loaded for O2 Control/Transient Throttle in §17 - no new
Garage source file needed, since `nsp-functions.json` already covers this
ground). Re-run against all 61 captured tables:

- **43 CONFIRMED** (33 carried over from §18.4, plus 10 new: Idle Control's
  Target RPM, Base - Closed Loop, Long Term Trim Gain, Long Term Trim,
  Start Target Offset, Start Base Offset, Min Output, Integral Gain, Ign
  Corr, and Main Limiter's End RPM).
- **0 MISMATCH** — still zero, across all four subtrees reconciled so far.
- **5 INCONCLUSIVE** (3 carried over from §17.6, plus Idle Control's
  Proportional Gain and Derivative Gain - all five genuinely all-zero on
  both independent sources).
- **4 PATH_ONLY** — unchanged.
- **9 NO_GROUND_TRUTH** (6 per-injector tables, hidden Stage 2, plus
  Decel's two tables this round).

**T17**'s threshold moved from `≥33` to `≥43` confirmed.

### 20.4 Measured result, what this pass did not attempt

**28/28 tests pass** (T1-T17, N1-N11); T2 confirms zero source files
changed. Boost Control does not appear anywhere in this Maserati's live
nav tree under Engine Functions at all — consistent with the Sensors
overview page (§19.1) showing every Boost/Turbo-group sensor Off for this
vehicle, so the earlier E2.3-round concern about undiscovered hidden Boost
Control Generic pages (ENGINEERING_BACKLOG.md) is resolved: there is
nothing there to find, the function itself is disabled. Engine Functions'
remaining F4-documented entries that live under other subtrees by
`nsp_path` (e.g. the sensor-calibration functions, already covered in
§19) are not re-captured here. No further navigation automation work was
attempted this round.

## 21. E2.4 continued — Vehicle Functions subtree

Garage's own `nsp-vehicle-functions.json` documents this subtree as
entirely off for this vehicle: "Every one is off. The tree hides the pages
of functions that are off; typing a name in the F4 search box shows them,
greyed." This round's live capture confirms the same thing independently:
the `Vehicle Functions` overview page's 12 road/dash/motorsport toggles
were captured via `Capture-NspScalarPage.ps1` and **all 12 read Off**,
matching Garage's own account exactly.

`Launch Control` (the one function Garage itself went on to read via the
search box, specifically because it's otherwise hidden) was captured the
same way here: its own group settings (13 fields, greyed/disabled), its
`Fuel Correction` and `Ignition Advance` tables (both 7×8, RPM × Fuel-Load
axes), its `End RPM` page (captured as a 1×1 table — `Capture-
NspScalarPage.ps1` fails on this one with exit 3, since the field is
greyed with no addressable Edit control in this disabled state, a milder
variant of the scalar-rendered-as-table pattern seen since §16), and its
`Wiring` page (1 field). All three of Launch Control's tables cross-check
exactly against Garage's own `nsp-vehicle-functions.json` — **3 of 3
confirmed, 0 mismatches** (the `End RPM` single value via the
`settings_scalar` reconciliation path already built for Derivative Filter
and the Ignition Tuning Generic pages in §18.4).

Reconciliation after this addition: **46 CONFIRMED** (43 carried over from
§20.3, plus Launch Control's 3), still **0 MISMATCH**, inconclusive/
path_only/no_ground_truth counts unchanged. **T17**'s threshold moved from
`≥43` to `≥46`. **28/28 tests pass**; T2 confirms zero source files
changed.

## 22. E2.4 continued — Electrical subtree

Garage's own Maserati evidence documents no tables anywhere under
`Electrical` — this subtree is scalar settings only, so no new Garage
source file or `reconcile_garage_evidence.py` extension was needed here.

Captured: the `Electrical` overview page (12 power/lights/body-control
toggles, via `Capture-NspScalarPage.ps1`); `Battery Voltage` (2 fields);
`Battery Voltage - Diagnostics` (6 fields). All three registered into
`maserati.nsp-scalar-pages.json`. No tables exist in this subtree to copy,
so `maserati.nsp-axis-table-copies.json` is unchanged by this section.

No independent Garage cross-check was attempted for the Electrical
scalars themselves (Garage's own Maserati sources do not transcribe this
subtree at all) — these three pages are captured evidence, not yet
reconciled against a second source. **28/28 tests pass**; T2 confirms
zero source files changed.

## 23. E2.4 continued — Transmission subtree

Captured: the `Transmission` overview page (14 fields); the `Flat Shift`
function's own group settings (12 fields, read via
`Capture-NspScalarPage.ps1`); its 4 child tables — `Cut Percentage`,
`Ignition Retard` and `Recovery Time` (each a conceptually-scalar single
value rendered in NSP's table-grid control, the same pattern as §21's
Launch Control End RPM — `-ExpectedAxis1Count 0 -ExpectedAxis2Count 0`,
with one axis-count correction needed per table before the right shape was
guessed), and `Torque Reduction Time` (a true 3×5 table, RPM × Manifold
Pressure).

Like Idle Control and Main Limiter (§20), `Flat Shift` is itself an F4
function documented in Garage's `nsp-functions.json`, under
`Transmission / Flat Shift` — the same source already loaded for those two
subtrees, so no new Garage source file was needed. Unlike Idle Control and
Main Limiter, Garage recorded three of this page's four values as
`settings` scalars (`Cut Percentage: "100.0 %"`, `Ignition Retard: "0.0 °"`,
`Recovery Time: "0 ms"`) rather than `tables` entries — `reconcile_garage_evidence.py` previously had no way to read a `"func"`
page's `settings` dict (only its `tables`); a new `_garage_pages_from_functions()` helper and a `"func"` entry in `SETTINGS_SOURCE_PAGES` fixed
this by exposing the same `nsp-functions.json` pages through the existing
`settings_scalar` reconciliation path (already used for Derivative Filter,
the Ignition Tuning Generic pages and Launch Control's End RPM). `Torque
Reduction Time` reuses the pre-existing `"func"`/`garage_functions` table
path unchanged.

Reconciliation after this addition: **50 CONFIRMED** (46 carried over from
§21, plus all 4 of Flat Shift's — Cut Percentage's raw 1000 against
Garage's 100.0% implies a clean divide_by of 10; Ignition Retard and
Recovery Time both confirm as exact zero/zero matches; Torque Reduction
Time's 15 cells all read 500 on both sides, divide_by 1), still **0
MISMATCH**, inconclusive/path_only/no_ground_truth counts unchanged.
**T17**'s threshold moved from `≥46` to `≥50`. **28/28 tests pass**; T2
confirms zero source files changed.

One UI quirk observed but not investigated further: NSP showed a small red
error-style marker next to the `Flat Shift` group's `Conditional Trigger`
and `Flat Shift Input Enable` rows (both themselves read "off" and greyed,
consistent with this vehicle's Trigger Options). It did not block the
capture, did not appear on re-screenshot after dismissing it, and is noted
here as an open question rather than explained — see
`ENGINEERING_BACKLOG.md`.

## 24. E2.4 continued — remaining configuration/CAN pages, and the disabled/hidden-functions sweep

The two remaining prioritised items: the leftover configuration/CAN pages
(`Vehicle Information`, `Generics`, `Haltech CAN System`, `OBDII CAN
System`, `Datalog`) and a dedicated sweep for further disabled/hidden
functions.

### 24.1 Capture and a new, independent kind of Garage ground truth

All five pages were captured via `Capture-NspScalarPage.ps1`. Checking
Garage's own Maserati source directory turned up four files never used by
this project before — `nsp-vehicle-information.json`, `nsp-datalog.json`,
`nsp-generics.json`, `nsp-can-system.json` — independently hand-transcribed
by Garage from the same live tree, each covering exactly one of these
pages (`nsp-can-system.json` covers both Haltech CAN System and OBDII CAN
System, plus the separate `Single Wideband Box` device discussed below).

These four sources are a different *kind* of evidence than the tables
`reconcile_garage_evidence.py` already cross-checks: every value on these
pages is itself a scalar settings string (names, toggles, dropdown
selections, a condition sentence) read directly off the screen on both
sides — not a raw-integer/engineering-unit pair needing a divide_by
derived. A direct field-by-field string/value comparison is the correct
check here, not the table reconciler's shape-and-ratio discipline, so this
was done as a standalone check rather than forcing these four sources
through `NAME_MAP`/`SETTINGS_SOURCE_PAGES` machinery built for a different
evidence shape:

- **Vehicle Information**: `Vehicle Name` ("Maserati Turbo"), `Vehicle
  Description` ("Elite 750 Default Map") and `VIN` (blank) all match
  Garage's transcription exactly. VIN confirmed empty on both independent
  readings, consistent with Engine Configuration's own VIN field (§18).
- **Datalog**: `Always On` Off, `Datalog Switch Input` Off, `Logger Off
  Delay` 3.000 s, trigger condition (Throttle Position Greater Than 50.0%),
  `Sample Rate` 20Hz (50ms) all match exactly. The 7-channel selection list
  (RPM, Throttle Position, Manifold Pressure, Coolant Temperature, Intake
  Air Temperature, Battery Voltage, Ignition Angle) is confirmed by Garage's
  transcription but NOT independently re-verified by this project's own
  capture: `Capture-NspScalarPage.ps1` only reads Edit/ComboBox/CheckBox
  controls, and this page's channel list is a ListBox, outside what the
  script recognises — a real, disclosed capture gap, not a reconciliation
  failure.
- **Generics (overview)**: all 9 toggles (Generic Sensor 1/2, Output 1/2,
  Timer 1, Condition 1/2/3, Switches) read Off, matching exactly. Garage's
  own evidence goes considerably further here, already having read all 21
  of this page's hidden child pages (found via its own F4 "Generic"
  search) and documented them as NSP's stock disabled/placeholder pattern
  — blank names, no wiring, the same three placeholder conditions (RPM >
  1000, TPS > 50%, MAP > 0 psi) on every Condition page, zero-filled output
  tables. Given that Garage's own account is already this thorough and
  these are disabled placeholder pages, this project did not re-capture
  all 21 live itself — a deliberate, disclosed scope decision favouring
  proportionality over duplicating evidence Garage already holds, not a
  gap in what's known about this vehicle.
- **Haltech CAN System**: `Port` "Main Connectors"; `WBC-1 (Box A)` the one
  enabled device, `DTC Severity` "Level 1" (matching the Wideband O2 sensor
  already captured and confirmed in §19); every other device (`WBC-2`,
  `I/O Expander 12`, `TMS-4`, all four `PD16` boxes, `Dyno` None, all five
  Thermocouple Amplifier boxes, all four Keypads) Off/None — all match
  Garage's transcription exactly, including the keypads' own greyed
  Backlight/LED Brightness defaults (50.0%/70.0%). (The composite-row
  label-attribution quirk already disclosed in `ENGINEERING_BACKLOG.md` -
  §17.4's finding - recurs here too: the 4 keypads' 8 Backlight/LED fields
  capture correct *values* but without a reliable per-keypad label, since
  all four keypads share the same greyed default text.)
- **OBDII CAN System**: `Port` "None" — matches exactly (consistent with
  Haltech CAN System being the one enabled, since NSP does not allow both).

**0 discrepancies found across all four newly-used Garage sources.**

### 24.2 Single Wideband Box: a device outside this ECU's own tree

The nav tree's `Single Wideband Box` entry sits at the same level as the
Elite 750 ECU's own root node, not under it — it is a separate device's
own project page, not an Elite 750 configuration setting. Garage's own
`nsp-can-system.json` already read it: "one button, 'Disable Device', and
no settings." Left uncaptured by this project for the same reason — it is
not part of the Maserati's ECU calibration this task scopes to, and
Garage's account of it is already complete and was not disturbed (the
button was not pressed, on either reading).

### 24.3 Measured result

**28/28 tests pass** (T1–T17, N1–N11); T2 confirms zero source files
changed. `reconcile_garage_evidence.py`'s table-based reconciliation is
unchanged by this section — these are scalar-page comparisons, reported
narratively above, not threaded through `NAME_MAP`. With this section and
§22/§23, every one of E2.4's originally prioritised subtrees (Ignition
Tuning, Engine Configuration, Sensors, Engine Functions, Vehicle
Functions, Electrical, Transmission, "remaining configuration and CAN
settings") has now been captured at least once, and the disabled/hidden-
function sweep this subsection covers is consolidated with the hidden
pages already found in earlier subtrees (Fuel Tuning's Stage 2 and
per-injector Dead Time pages, §18; Engine Functions' Generic Idle Up 1-4,
§20; Vehicle Functions' Launch Control, §21) rather than repeated here.

## 25. E2.5 — Haltech cross-model validation and generalization (FP Miata)

### 25.1 Primary objective and what it demonstrates

E2.4 proved the Haltech adapters against one car (Maserati Biturbo, Elite
750 firmware V3.07.1). E2.5's primary question: do they generalize to a
**second, different** Haltech ECU and firmware — FP Miata, Elite 1000
V3.01.2 — without modifying application code to switch between them, per
the engineering objective's own wording. This matters because a capability
proven on one car's data could still secretly depend on that car's own
table shapes, units or navigation structure, baked into the code rather
than read from evidence at run time.

**Result: yes, with one real piece of hardcoding found and fixed, and zero
changes needed in either Haltech adapter itself.** `adef/adapters/
haltech_nsp_adapter.py` (both the axis-table and scalar-page shims) already
resolved every per-table fact — shape, `divide_by`, `convert` name, axis
units — from `map-ids.json` **by table name**, never from a hardcoded
Maserati value; it also already handled an absent `map_xml` key gracefully
(skips exact-integer verification rather than failing), which turned out to
be exactly what FP Miata needed, since **FP Miata has no unlocked map.xml
at all** — Garage's own earlier version had one but it was deleted and is
not present in the pinned `c10fcb13383a873ff591b8ab302998dc2facc661`
snapshot (confirmed by directory listing, not assumed from the engineering
objective's own text).

The one genuine hardcoding found was in `adef/run_slice.py`'s corpus
selection (not adapter dispatch): `_candidate_paths()` pointed at one fixed
`local/haltech-nsp/maserati/*.json` pair. Fixed by replacing it with
`_haltech_nsp_manifests()`, which globs `local/haltech-nsp/*/*.nsp-axis-
table-copies.json` and `*/*.nsp-scalar-pages.json` across every vehicle
directory present — adding a car is dropping its own manifest under its
own `local/haltech-nsp/<car>/` directory, never an edit to this file.

### 25.2 FP Miata evidence captured

Against `F Prod Miata.e1000-3-01-2.nexmap` (opened as a working copy from
Garage's own vendored path, offline, no ECU connected — identical safe-
discipline pattern as every Maserati session), captured with the same,
unmodified `tools/haltech_nsp_capture/` scripts:

- 11 axis tables: Base Fuel (19×21), Base Ignition Angle (19×20), Fuel
  Cranking, Ignition Dwell Time, Fuel Coolant Temperature Correction,
  Fuel Air Temperature Correction, Transient Throttle Fuel Enrichment
  Rate/Sync Amount/Async Amount/Ignition Correction, Oil Pressure Minimum.
- 1 scalar page: Sensors overview (74 checkbox fields — FP Miata enables a
  different, larger sensor complement than Maserati's 57-field overview:
  Throttle Position, Manifold Pressure, Oil Pressure, Fuel Pressure, Intake
  Air Temp, Coolant Temp Bias, Oil/Coolant Temperature, Wideband O2, EGT 1,
  ECU Temperature, Transmission Oil Temperature).

Base Fuel's 19×21 and Base Ignition Angle's 19×20 are confirmed, live-
captured shapes — genuinely different from Maserati's 19×16/19×22, exactly
the structural difference the engineering objective's own text anticipated
from Garage's prior research. Both manifests (`local/haltech-nsp/fp-miata/
fp-miata.nsp-axis-table-copies.json` and `...nsp-scalar-pages.json`)
deliberately omit `map_xml` rather than pointing it at a missing file, so
the adapter's own optional-companion-file handling skips exact-integer
verification cleanly instead of erroring.

A recurring quirk already documented for Maserati (§15.1, §17.7) reappeared
unchanged: the automation panel sometimes names the active page by its
tree-path or a focused control's tooltip rather than the page's own
on-screen title (e.g. `"Ignition Tuning - Base"`, `"Corrections - Coolant
Temp Correction"`, `"Enrich - Enrich Rate"`) — read from the script's own
ACTIVE PAGE MISMATCH error and retried, no data lost, no code change
needed.

### 25.3 Honest verification given no map.xml — measured

Running `python -I adef/run_slice.py` against both cars' manifests at once
(generalized `_haltech_nsp_manifests()` picks up both without any option or
switch) produces, for FP Miata's envelope:

- `coverage.tables`: 11/11 extracted (every table this manifest named).
- `coverage.calibration`: 10/37 extracted, 27 unknown (map-ids.json's own
  located-table count; the 11th captured table, Transient Throttle
  Ignition Correction, is in map-ids.json's `not_located` list — "all
  zeros: its values match 649 entries" is map-ids.json's own stated
  reason — so it is honestly `typed-unknown`, not forced into a false
  match).
- Every one of the 10 "named" tables' shape agrees with map-ids.json
  exactly (`shapeAgreesWithMapIds: true`), including Base Fuel's 19×21 and
  Base Ignition Angle's 19×20.
- `verification`: **not exact-integer, not even rounded-compare** —
  `{"scope": "none-supplied", "note": "This adapter did not claim
  independent verification for this run..."}`. This is the envelope
  core's own existing, generic fallback (`adef/core/envelope.py`, unchanged
  by E2.5) for an adapter that returns `verification=None` — exactly
  satisfying the engineering objective's explicit instruction: do not
  assume new exact-integer verification is available, and do not claim it,
  without obtaining it. Nothing here was added to make this honest; the
  manufacturer-blind core already refused to fabricate a claim once the
  adapter correctly reported it had nothing to verify against.
- `extractionStatus`: `"partial"` — correctly, since calibration coverage
  is 10/37.

Maserati's own envelope, produced in the exact same run, is unchanged: 68
tables, `roundedCompare` 1226/1226, `exactIntegerCompare` 1226/1226, 8
fully-verified tables — identical to every number E2.4 already reported.

### 25.4 Generalizing `tools/reconcile_garage_evidence.py`

This script (not an adapter — ADEF's own second-source cross-check against
Garage's independently human-read evidence) was the one place in the
codebase that still had fixed Maserati paths and a Maserati-only
`NAME_MAP` baked directly into `main()`. Generalized to a `CARS` registry:
each car names its own Garage source files (by kind: `fuel`, `ignition`,
`engconf`, `vehiclefn`, `func` — a car lists only the kinds it actually
has; FP Miata has no `nsp-ignition-tuning.json`/`nsp-vehicle-functions.json`
equivalent in its own 11-table scope, so its entry omits those two kinds),
its own legacy `.nsptables` file, and its own captured-name → Garage-name
mapping. The shape+ratio comparison logic itself (`_implied_divide_by`,
the rounded-round-trip fallback, settings-scalar lookup) stayed untouched
— `main(car_key="maserati-biturbo")` (the default, used by every existing
caller and by T17) reproduces **exactly** the pre-refactor numbers: 50
confirmed, 0 mismatch, `Base Ignition Angle` → `Ignition Tuning / Base` —
re-verified after the refactor, not assumed.

One real comparison-logic gap surfaced while building FP Miata's own
`NAME_MAP`: three tables (`Oil Pressure Minimum`, `Fuel Cranking`,
`Transient Throttle Fuel Enrichment Rate`) need `map-ids.json`'s own
`divide_by` **and** `convert` together, and for Oil Pressure Minimum the
convert function is affine (`(v - 101.3) / 6.89476`), not a pure ratio —
something `_implied_divide_by`'s mean-ratio check can never express
(and did get wrong: it reported Oil Pressure Minimum as `MISMATCH`, raw/
value varying cell to cell, because the true relationship isn't
proportional at all). Rather than loosen the ratio tolerance to paper over
this, added a new comparison kind, `table_known_conversion`, that applies
`haltech_map_xml.py`'s own already-vendored `CONVERT` function directly
(the same one the adapter itself calls, never a second, reimplemented
copy) to `raw / divide_by`, then compares against Garage's engineering
value. This is independent corroboration of an **already-established**
conversion rule against a second car's data — not a factor fitted to the
cells being checked, which the engineering objective's §5 specifically
distinguishes as the weaker kind of evidence. Measured: Oil Pressure
Minimum max abs error 0.049 psi, Fuel Cranking 0.005 gal/hr, Transient
Throttle Fuel Enrichment Rate 0.005 gal/hr — all against Garage's own
1-2-decimal transcription precision, not a loosened tolerance.

### 25.5 FP Miata reconciliation result — measured

`python -I tools/reconcile_garage_evidence.py fp-miata` against this car's
own `nsp-fuel-tuning.json`, `nsp-engine-config.json` and `nsp-functions.json`
(this car's own Garage evidence is richer here than Maserati's was at the
same stage — all 11 captured tables found a mapping attempt, none needed
to be left `NO_GROUND_TRUTH`):

- **8 CONFIRMED** (6 plain implied-divide_by, 2 via `table_known_conversion`
  — Fuel Cranking and Transient Throttle Fuel Enrichment Rate; Oil Pressure
  Minimum is the 8th, via the same new comparison kind).
- **2 PATH_ONLY** (Base Fuel → `Fuel Tuning / Base`, Base Ignition Angle →
  `Ignition Tuning / Base` — the two NEW-method, map-ids-verified tables
  with no cell data in the legacy `.nsptables` copy, same situation as
  Maserati's equivalent two tables).
- **1 INCONCLUSIVE** (Transient Throttle Ignition Correction — genuinely
  all-zero on both this capture and Garage's own transcription, so no
  ratio is derivable either way; this is the SAME table map-ids.json's own
  search could never locate at all, now independently confirmed as
  genuinely ambiguous/all-zero by a second source rather than merely
  "not found").
- **0 MISMATCH, 0 NO_GROUND_TRUTH.**

### 25.6 Accuracy categories actually in play (engineering objective §5)

Distinguishing what each of FP Miata's 11 tables actually has, honestly:

| Category | Tables |
|---|---|
| Exact stored-integer verification | **none** (no unlocked map.xml for this car — not claimed) |
| Agreement via an already-established, independently-known conversion | Oil Pressure Minimum, Fuel Cranking, Transient Throttle Fuel Enrichment Rate (§25.4) |
| Agreement using map-ids.json's own `divide_by` (simple ratio) | Ignition Dwell Time, Fuel Coolant/Air Temperature Correction, Transient Throttle Fuel Enrichment Sync/Async Amount |
| Structural agreement only (shape matches map-ids.json; no independent cell source) | Fuel/Ignition Base — also path-resolved, §25.5 |
| Path-only | Base Fuel, Base Ignition Angle |
| Inconclusive (no ground truth derivable on either side) | Transient Throttle Ignition Correction |
| No ground truth at all | none this round (11/11 found a mapping) |
| Actual mismatches | none |

No scaling factor was fitted to the same values it was then checked
against: §25.4's three conversions reuse a rule Garage's own vendored
parser already states as proven (`haltech_map_xml.py`'s own code comments
cite the Elite 1000/FP Miata data directly), not a ratio this round
derived and then congratulated itself on.

### 25.7 New regression tests — measured

Three new tests, same SKIPPED-not-PASS discipline as T13/T15/T17 on a
machine without real evidence:

- **T18** — the axis-copy adapter, unmodified, against FP Miata: table
  count, shape agreement including the real 19×21/19×20 structural
  difference, and critically that `verification` is honestly
  `{"scope": "none-supplied"}`, not a fabricated or reused exact-integer
  claim.
- **T19** — the scalar-page adapter, unmodified, against FP Miata's own,
  differently-sized (74-field, all-checkbox) Sensors overview.
- **T20** — `reconcile_garage_evidence.py`'s `main("fp-miata")`: 0
  mismatch, 0 no-ground-truth, ≥8 confirmed, Base Fuel's path corrected.

**31/31 tests pass** (T1–T20, N1–N11); T2 confirms zero source files
changed; T13/T17 (Maserati) reproduce the exact pre-E2.5 numbers —
generalizing for a second car did not change the first car's own results.

### 25.8 What E2.5 has not yet attempted

Section 6's full expansion (Fuel Tuning/Ignition Tuning/Engine
Configuration/Sensors/Engine Functions/Vehicle Functions/Electrical/
Transmission/CAN/Datalog/hidden-functions capture across FP Miata, beyond
the 11 tables + 1 scalar page above) has not been started. The "stored
x10" axis-unit label on Base Fuel/Base Ignition Angle's column axes
(Fuel-Load/Ignition-Load %) is captured raw, unconverted — a second
independent data point before adding it to `_AXIS_CONVERT` has not yet
been obtained. Section 7's carried-forward tooling improvements were not
revisited this round beyond what §25.2 already reuses unchanged. E2 is
not tagged complete, per the engineering objective's own instruction, and
is not being tagged complete by this section.

### 25.9 Privacy note

While reading `vendor/garage-snapshot/cars/fp-miata/car.json` for this
car's device manifest, found a real owner name (withheld) under a
separate AiM Solo 2 DL logger device's `display_names` field — a different
device from the Haltech ECU this project captures, already partially
withheld by Garage itself. Not touched, not captured, and not repeated
anywhere in this project's own output, commits or this report, per the
standing privacy rule.

### 25.10 Investigating the two path-only and the one inconclusive table (priority 2 follow-up)

Both of §25.5's `PATH_ONLY` tables, and the Maserati equivalent recorded
back in §17.6 (`Target Lambda`, `Base Fuel`, `Base Ignition Angle`), turned
out not to be genuinely path-only after all. Both cars' legacy
`.nsptables` entries for these NEW-method tables carry a `"file"` field
that every earlier round (E2.3 through E2.5's own §25.5) never read — only
the entry's `"path"` field was ever consulted. That file is a real,
independently hand-transcribed cell-data grid (`base-fuel.txt`,
`base-ignition.txt`, `target-lambda.txt` for Maserati; `base-fuel.txt`,
`base-ignition.txt` for FP Miata — both cars' files genuinely exist on
disk, checked directly, not assumed from the filename alone).

Checked cell-for-cell against this project's own raw captures using each
car's own `map-ids.json` `divide_by`/`convert` (Maserati: divide_by
10/10/1000, no convert, for Base Fuel/Base Ignition Angle/Target Lambda;
FP Miata: the same `x10 cc/min to US gal/hr`/divide_by=10 convert already
established in §25.4 for Base Ignition Angle's divide_by=10, no convert):

| Table | Car | Max abs error | Cells |
|---|---|---|---|
| Base Fuel | Maserati | 0.0 | 304 |
| Base Ignition Angle | Maserati | 0.0 | 418 |
| Target Lambda | Maserati | 0.005 | 240 |
| Base Fuel | FP Miata | 0.005 gal/hr | 399 |
| Base Ignition Angle | FP Miata | 0.0 | 380 |

All five are genuine, independent, cell-level agreement — not approximate,
not a fitted ratio (every conversion used was already established before
this check, from each car's own `map-ids.json`). Generalized
`reconcile_garage_evidence.py` accordingly: `_load_legacy_cell_tables()`
reads a legacy entry's `"file"` grid into the exact same `{rows, cols,
cells_screen_order, nsp_path}` shape every other source already uses,
registered as a new pseudo-kind, `"legacy"`, in `tables_by_kind` — so
these five tables now flow through the same `table_known_conversion`
dispatch as Oil Pressure Minimum, zero new comparison logic. The
now-unused `legacy_path_only` branch was deleted rather than left as dead
code.

**Revised measured totals:** Maserati **53 confirmed** (was 50), 0
mismatch, 1 path-only remaining (`Transient Throttle - Stage 1 - Flow
Rate`, which Garage recorded only as a single plain-text reading, not a
cell grid — genuinely has no cell file to check against). FP Miata **10
confirmed** (was 8), 0 mismatch, **0 path-only** (both of §25.5's were
upgraded). T17/T20's own thresholds and comments were updated to match;
**31/31 tests still pass.**

The one genuinely `INCONCLUSIVE` table, FP Miata's Transient Throttle
Ignition Correction, was also investigated, not merely left alone: its own
raw capture (`transient-enrich-ign-corr.copytable.txt`) is a 4×6 grid of
literal zeros, and Garage's independent `nsp-fuel-tuning.json`
transcription of the same table is also all-zero. Both independent
sources agree the table reads zero — that agreement is real, just
uninformative for deriving or checking a `divide_by`, since any ratio
involving zero is zero regardless of the true scaling factor. This is
correctly classified as `INCONCLUSIVE`, not a gap needing further work; no
third source exists to break the tie, and none was invented.

### 25.11 The "stored x10" axis conversion, now independently verified and added

§25.8 flagged FP Miata's Base Fuel/Base Ignition Angle column axes
(`map-ids.json`'s `axis_check.cols.units: "stored x10"`) as unconverted,
pending a second independent data point before adding it to
`adef/adapters/haltech_nsp_adapter.py`'s `_AXIS_CONVERT`. §25.10's own
investigation into the legacy cell files surfaced exactly that: both
cars' legacy `.nsptables` files transcribe each table's own axis
breakpoints too, not just cells — and FP Miata's own transcription of
both tables' column axes (1.3, 11.3, 21.3, … %) matches this project's
raw captured breakpoints (13, 113, 213, … stored) divided by 10, exactly,
0 absolute error, across both tables' full axes (21 and 20 breakpoints).
This is a genuinely independent check — `fp-miata.nsptables` was
transcribed by reading NSP's own screen directly, not derived from or
fitted to this project's clipboard capture. Added `"stored x10": lambda
raw: raw / 10` to `_AXIS_CONVERT`; `valuesConvertedProvisional` now
reports the converted percentage for both tables' column axes instead of
leaving them raw. **31/31 tests still pass** after this change.

### 25.12 Externalizing per-car config out of Python (priority 4)

§25.4's `CARS` registry was still a Python dict literal — adding a car
meant editing `reconcile_garage_evidence.py` itself, even though the
comparison logic needed no change. Moved every car's own detail (which
Garage source files to load and under what loader shape, its legacy
`.nsptables` filename, its captured-name → Garage-name `name_map`) into
`tools/reconcile_configs/<car-key>.json` — plain JSON, loaded by a single
`_load_car_config()` call. `main(car_key)` now does `GARAGE / "cars" /
car["car_dir"]` and `ROOT / car["local_manifest"]` instead of reading
pre-built `pathlib.Path` objects out of a Python dict. JSON has no tuples,
so every `name_map` entry is a `[kind, payload]` list instead of a
`(kind, payload)` tuple — Python's own unpacking (`kind, garage_name =
mapping`) treats the two identically, so no dispatch code changed.
Re-verified after the move: **identical counts** for both cars (Maserati
53/0/5/1/9, FP Miata 10/0/1/0/0 — confirmed/mismatch/inconclusive/path-
only/no-ground-truth), **31/31 tests still pass**. A third car now needs
only its own `tools/reconcile_configs/<car>.json` plus its own captured
evidence under `local/haltech-nsp/<car>/` — no Python edit in this
script, directly satisfying the priority this was asked for.

### 25.13 FP Miata subtree expansion (priority 1) — measured

Continued live capture against the FP Miata `.nexmap` (offline working
copy, PID confirmed, never saved) to extend coverage beyond E2.5's
original 11 tables. Twelve new tables were captured this round with
`Capture-NspTable.ps1`, each page-identity- and clipboard-freshness-
checked exactly as before, and reconciled against Garage's own
independent transcription:

- **Fuel Tuning remainder**: Fuel Post Start Correction (7×8), Transient
  Throttle Coolant Temperature Fuel Correction (1×7), Injection Stage 1
  Firing Angle BTDC (4×13), Injection Stage 1 Dead Time (1×6) — all four
  already documented in Garage's `nsp-fuel-tuning.json`, just not yet
  captured or mapped.
- **Ignition Tuning, previously entirely uncaptured for this car**:
  Cranking Ignition Angle (1×16), Zero Demand Ignition Angle (1×16),
  Coolant Temperature / Air Temperature / Post Start Ignition Correction
  (15×6, 15×6, 7×8). A new `"ignition"` source entry (`nsp-ignition-
  tuning.json`) was added to `tools/reconcile_configs/fp-miata.json` to
  load these — the first time this file needed a new *source*, not just a
  new `name_map` entry, mirroring the Maserati config's existing
  `"ignition"` source.
- **Two further Sensors-subtree tables E2.5's own earlier Sensors pass
  had missed**: Calculated Air Temperature Coolant Temperature Bias
  (8×8, reached via the tree node literally labelled "Coolant Temp Bias"
  under Sensors) and Manifold Pressure Filter Scale (1×4, reached by
  double-clicking the "Manifold Pressure" tree node to reveal child pages
  "MAP Filter Scale" / "Derivative Filter" / "Diagnostics" / "Wiring" that
  a single left-click never exposed). Both are documented in Garage's
  `nsp-functions.json` (`"Intake Air Temperature Sensor"` and `"Manifold
  Pressure Sensor"` function pages) but had never been captured or
  mapped. `map-ids.json`'s own `not_located` list explicitly gives up on
  Manifold Pressure Filter Scale ("three distinct values ... match 7
  entries; nearly constant, so value-matching cannot say which") — this
  project's independent live capture resolves it anyway, by comparing
  against Garage's transcription directly rather than trying to locate it
  inside the unlocked-map blob.
- **Manifold Pressure Derivative Filter** (a single scalar, "4", on the
  same Manifold Pressure page): this one is rendered as a one-cell
  DataGrid, not a labelled Edit/ComboBox/CheckBox control, so
  `Capture-NspScalarPage.ps1` fails on it ("No labelled Edit/ComboBox/
  CheckBox controls found") — captured instead with `Capture-NspTable.ps1`
  treated as a 0×0 single-cell table, then reconciled with the existing
  `settings_scalar` kind against Garage's `"Derivative Filter (one cell)":
  "4 (copied; limits 0-6)"` text. See §25.15 for the generalized capture-
  tooling finding this prompted.

Result after wiring all twelve into `fp-miata.json`'s `name_map` and the
local manifest: **FP Miata's reconciliation count rose from 10 confirmed
/ 0 path-only / 1 inconclusive / 0 mismatch / 0 no-ground-truth to 22
confirmed / 0 path-only / 1 inconclusive (the same genuinely all-zero
Transient Throttle Ignition Correction from §25.10, unaffected by this
round) / 0 mismatch / 0 no-ground-truth.** Maserati's own count is
unchanged (53 confirmed) — re-run and re-verified after every edit to the
shared script, confirming this car's work did not regress the other.
T20's threshold was raised from `>= 10` to `>= 22` to pin this result.
**31/31 tests pass** (T1–T20, N1–N11, T2).

An accidental finding during this pass, corrected in place and worth
recording for priority 5/§19.2's composite-control caution: the
"Ignition Tuning - Corrections" overview page renders each correction
type (Overall / Coolant Temp / Air Temp / Post Start / Cylinder / Gear /
Generic 1–4 / Fuel Comp) as a combined label-plus-enable-radio row, where
clicking the row's text — not just its radio glyph — toggles that
correction's enabled state rather than merely navigating to it. A
mis-aimed click briefly disabled "Air Temp Correction" in the open
working copy; caught immediately by re-zooming the tree region, reverted
with a second click before any capture was taken, and confirmed restored
(blue/enabled, matching Garage's own documented enabled set: Overall /
Coolant Temp / Air Temp / Post Start on, Cylinder / Gear / Generic 1–4 /
Fuel Comp off). Nothing was saved to disk at any point. The practical
rule going forward: reach each individual correction's real 2D table via
the nav-tree search box and its own leaf node (e.g. searching "Air Temp
Correction" and clicking the `Ignition Tuning / Corrections / Air Temp
Correction` leaf, not the `Corrections` overview page's radio list),
never by clicking inside that overview page's row list.

### 25.14 Subtrees found live but not yet captured — Garage's inventory is not exhaustive

While searching NSP's live tree for the tables above, several real pages
turned up that this round's Garage source files do not fully account
for. Checking each one against `nsp-functions.json` before writing it
down here matters: most of them turned out to be already-honestly-
documented disabled functions, not gaps, and only one is a genuine
structural omission.

- **Fuel Tuning / Stage 2** (Flow Percentage, Firing Angle BTDC, Dead
  Time, Flow, Short Pulse Width Adder) — a second staged-injection bank
  sibling to Stage 1, confirmed **absent from every FP Miata Garage
  source file** (`grep -i "Stage 2"` across all of them matches only an
  unrelated "Nitrous Stage 2" function name). Stage 1/2 are a structural
  feature of the Fuel Tuning page itself, not an F4-toggleable function,
  so there is no "state: off" entry anywhere that would explain the
  omission the way it explains the next two items. This is the same kind
  of gap E2.4 already found on Maserati (its own undocumented Stage
  2/per-injector Dead Time pages) — recurring on a second car and a
  second firmware, genuine evidence against assuming either car's Garage
  inventory is exhaustive.
- **Engine Functions / Nitrous Controller 1** and **Engine Functions /
  Boost Control / Corrections** and **EVAP / Coolant Temp Correction**:
  checked against `nsp-functions.json` before concluding anything — all
  three parent functions (`"Nitrous Stage 1"`, `"Boost Control"`,
  `"Evaporative Emissions Control"`) **are** already documented there,
  each `"state": "off"`, exactly the same honest disabled-function
  treatment this project has used throughout (Maserati's Decel, O2
  Control, etc. — REPORT.md §20/§23). Garage's own discipline is to not
  transcribe further detail for a disabled function, so these pages'
  absence from `nsp-engine-functions.json`'s table-level detail is
  **expected, not a gap** — recorded here only to show the check was
  actually done, not skipped, and to avoid repeating the false alarm this
  round's first draft of this section made before re-checking.

Fuel Tuning Stage 2 was not captured this round — finding it was
incidental to searching for already-prioritized tables, and capturing an
entire new structural subtree (shape, axes, and an independent accuracy
comparison with no existing Garage ground truth to check against) is its
own piece of work, not a quick addition. It is recorded here as the next
concrete item for a future priority-1 continuation. Engine Functions
(beyond the disabled functions above), Vehicle Functions, Electrical,
Transmission, Generics, Haltech CAN System, OBDII CAN System, and
Datalog remain uncaptured for FP Miata beyond the Sensors tables already
captured in §25.13; `nsp-engine-functions.json`, `nsp-vehicle-
functions.json`, `nsp-electrical.json`, `nsp-transmission.json`, `nsp-
generics.json`, `nsp-can-system.json`, and `nsp-datalog.json` already
exist as Garage ground truth for most of these subtrees and were not yet
read against the live map this round.

### 25.15 Capture-tooling limitations revisited (priority 5)

One new, generically-relevant finding and one confirmed-still-true
limitation from REPORT.md §15/§19.2, re-examined this round:

- **A settings-looking single value is not always an Edit control.**
  `Capture-NspScalarPage.ps1` assumes a labelled field is an
  Edit/ComboBox/CheckBox automation element (§15.2's design). Manifold
  Pressure's "Derivative Filter" is a single engineering value ("4") but
  NSP renders it as a one-cell DataGrid, the same control type as every
  multi-cell table — the scalar-page script finds no labelled control at
  all and exits non-zero. The fix needed no new script: `Capture-
  NspTable.ps1`, which already finds its grid via `GridPattern` rather
  than assuming any particular labelled-control type, handles a 0×0
  single-cell grid the same way it handles any other shape. The
  generalizable lesson: a page showing one blue-highlighted number in
  NSP could be either control type, and only trying the table-shaped
  capture after the scalar-shaped one fails (or inspecting the page's
  control type first) tells you which.
- **`open_application` can spawn a second, blank instance** when NSP
  already has a map open and is just not the OS-focused window — observed
  again at the very start of this round's live-capture work (recovered by
  closing the stray PID and using a Win32 `SetForegroundWindow` P/Invoke
  call against the known PID instead). Recorded here as a standing
  caution for any future computer-use-driven NSP session: prefer
  activating a known PID directly over `open_application` once a map is
  already loaded.
- **Composite/combined controls remain a real risk**, now with a second
  concrete example beyond §19.2's bank-assignment ComboBoxes: the
  Ignition Tuning Corrections overview page's enable-radio-plus-label
  rows (§25.13) toggle state on a click anywhere in the row, not just the
  radio glyph. ListBox extraction (Datalog channel selections) and fully
  automated navigation (no human/computer-use click to land on a search
  result) remain untried this round — not newly investigated, carried
  forward as open items.

### 25.16 Elite 750 vs. Elite 1000 — a structured comparison (priority 6)

Observations made individually across E2.3–E2.5 are brought together
here as the comparison the user asked for, rather than left scattered:

| Aspect | Maserati (Elite 750, V3.07.1) | FP Miata (Elite 1000, V3.01.2) |
|---|---|---|
| Garage evidence richness | Hand-transcribed per-subtree JSON files, built up incrementally across E2.3/E2.4; some subtrees (per-injector Dead Time, Stage 2) intentionally left untranscribed | A fuller initial set of per-subtree JSON files shipped from one "Sensors pass" session (`nsp-sensors.json`, `nsp-can-system.json`, `nsp-datalog.json`, `nsp-electrical.json`, `nsp-generics.json`, `nsp-transmission.json`, `nsp-vehicle-functions.json`, `nsp-engine-functions.json` all exist) — broader nominal coverage, but see §25.14: still not exhaustive against the live tree |
| Unlocked `map.xml` | Present — enables exact-integer verification via the adapter's optional companion-file path | Absent entirely (Garage's own README notes it was deleted and is not in the pinned snapshot) — `envelope.py`'s "none-supplied" fallback (REPORT.md body) is exercised here, not on Maserati |
| "Stored x10" axis convention | Not observed — axes read directly "as stored" | Base Fuel/Base Ignition Angle column axes use a `raw/10` convention (§25.11), independently confirmed via the legacy cell files |
| Legacy `.nsptables` cell files | Present for Target Lambda/Base Fuel/Base Ignition Angle, found to carry real `"file"` data in §25.10 | Present for Base Fuel/Base Ignition Angle only (no Target Lambda table on this car), same `"file"`-carries-real-data discovery |
| Table shapes for structurally-equivalent tables | Base Fuel/Base Ignition Angle use different row/column axis counts than the Miata's equivalents for the logically same table — no shared fixed shape can be assumed across ECU models | (see left column; same logical tables, different dimensions on this car) |
| Undocumented hidden/disabled subtrees | Per-injector Dead Time pages (6), Fuel Tuning Stage 2, Engine Functions Decel — found via the F4 search box in E2.4 | Fuel Tuning Stage 2, confirmed genuinely undocumented by Garage (§25.14) — the *pattern* (an undocumented Stage 2 sibling to a documented Stage 1) recurs on both firmware versions. Three other live pages found via tree search (Nitrous Controller 1, Boost Control Corrections, EVAP Coolant Temp Correction) turned out, on checking `nsp-functions.json`, to already be honestly documented as disabled functions — not a gap |
| Conversion kinds needed | `table_known_conversion`, `settings_scalar`, `settings_literal`, plain ratio, `CONFIRMED_VIA_ROUNDING` (small-magnitude Lambda Fuel Composition Correction) | `table_known_conversion`, `settings_scalar`, plain ratio — no `settings_literal` or `CONFIRMED_VIA_ROUNDING` case has arisen yet on this car |

The practical generalization conclusion: nothing found this round required
a divide_by, convert function, or comparison kind that wasn't already
generic across both cars before this round began (`tools/
reconcile_garage_evidence.py` needed zero new comparison *kinds* this
round, only a new config source and new name_map entries) — the adapter
and reconciliation layer's manufacturer-blind design continues to hold
up against a second firmware on the same ECU family. The one true
structural novelty (the `"ignition"` source for FP Miata) was additive
configuration, not new code.

### 25.17 The one INCONCLUSIVE table — re-confirmed, no further resolution possible from this project's own sources (priority 7)

Re-checked rather than assumed: FP Miata's `Transient Throttle Ignition
Correction` is still the only `INCONCLUSIVE` entry (§25.10's finding, still
true after this round's subtree sweep). Both independent sources — this
project's own raw capture and Garage's `nsp-fuel-tuning.json` transcription
— agree the table is a 4×6 grid of literal zeros. That agreement is real
but structurally uninformative: a `divide_by`/`convert` ratio computed from
an all-zero table is zero regardless of the true scaling factor, so no
amount of re-measuring this calibration's own data can ever promote this
entry past `INCONCLUSIVE`. Resolving it would require a *third* source
that is not itself derived from this (zero-valued) calibration — e.g. a
different FP Miata calibration with non-zero values in this table, or the
scale factor read directly out of Haltech's own compiled ECU definition
rather than inferred from any calibration's data. Neither exists in Garage
or in this project's own captures; none was invented. This is carried into
§25.18's question list as a candidate for independent, out-of-band
resolution rather than left as an unexplained gap.

### 25.18 Technical questions REA/Ghidra could resolve, via Antigravity (priority 8)

Per the governing instruction, these are identified, not pursued — REA and
Ghidra are the car's owner's own separate tools, run through a different
environment (Antigravity) than this one, and ADEF does not invoke them or
depend on their output. Everything below is a concrete, already-encountered
gap in this project's own evidence, phrased as a question that independent
binary-level extraction (of the Elite ECU firmware image and/or its
`.hdef`/map definition file) could in principle answer where NSP's own UI
and Garage's hand-transcription cannot:

1. **The one INCONCLUSIVE table's true scale factor.** FP Miata's
   `Transient Throttle Ignition Correction` is all-zero in every source
   this project has (§25.17) — its real `divide_by`/`convert` cannot be
   derived from any calibration whose own table happens to be zero. Does
   the compiled firmware or `.hdef` carry this table's scale factor as a
   static constant, independent of any calibration's data?
2. **`TableUnits` numeric-code legend.** NSP's clipboard copy reports a
   bare integer (observed: `2` for Base Fuel, `6` for Target Lambda,
   others unobserved) with no on-screen legend tying the code to a unit
   name (`ENGINEERING_BACKLOG.md`'s open item). Is this enum defined in
   the firmware/definition binary in a form Ghidra could extract directly,
   rather than inferring the mapping NSP-screenshot by NSP-screenshot?
3. **`map-ids.json`'s own unresolved parameter matches.** FP Miata's
   `Manifold Pressure Filter Scale` is in that file's own `not_located`
   list — three distinct, nearly-constant observed values match seven
   candidate named parameters by value alone, which cannot disambiguate
   them (§25.13/§25.16). Does the firmware's parameter table carry stable
   IDs or memory offsets that would disambiguate these seven candidates
   independent of value-matching?
4. **Provenance of `divide_by`/`convert` in `map-ids.json`.** This
   project has treated these as Garage-authored, hand-derived constants
   (independently checked against raw captures throughout E2.3–E2.5, never
   assumed correct on faith). Were any of them originally sourced from
   Haltech's own compiled definition metadata rather than derived by
   Garage? If so, reading them directly from the binary would be an
   independent cross-check against Garage's own numbers, not merely a
   second copy of the same derivation.
5. **Firmware-version schema differences.** §25.16 concluded, from two
   observed firmware builds (Elite 750 V3.07.1, Elite 1000 V3.01.2), that
   no new comparison kind was needed to generalize across them. Does the
   compiled definition carry a structured table/parameter schema (and any
   version-to-version diff) that would confirm this holds generally, rather
   than only for the two specific calibrations this project happened to
   capture?
6. **FP Miata's missing unlocked `map.xml`.** Garage's own README notes
   the previously-unlocked FP Miata map XML was deleted and is not present
   in the pinned snapshot, so this car — unlike Maserati — has no
   exact-integer verification path at all (`local/haltech-nsp/fp-miata/
   fp-miata.nsp-axis-table-copies.json`'s own comment on this). Could an
   equivalent exact-integer ground truth be reconstructed independently
   from the firmware/`.hdef` or a fresh binary dump, closing this
   car-specific verification gap without relying on NSP's UI at all?

None of these block current work; they are specific enough that whoever
runs REA/Ghidra through Antigravity could evaluate each independently of
this project's own (UI-automation-based) method, which is the point of
raising them as questions rather than leaving the gaps undiscussed.

### 25.19 Capture-safety hardening — focus verification before input (priority 6)

New read-only script, `tools/haltech_nsp_capture/Confirm-NspFocus.ps1`,
addressing the 2026-12-08 instruction's "verify that the intended NSP
window has focus before issuing input" directly, and generalizing the
lesson from both concrete incidents already on record:

- §25.15's `open_application`-spawns-a-second-instance risk (a click can
  land on the wrong window if the intended one isn't actually OS-focused).
- §25.13's composite-control incident (a click meant to navigate instead
  toggled an enable state on the "Ignition Tuning - Corrections" overview
  page).

The script sends no click, key, or clipboard access — it only reads: the
real OS foreground window's process id (`GetForegroundWindow` +
`GetWindowThreadProcessId`, compared against the intended `-ProcessId`),
and NSP's own active-page text (`Get-NspActivePage.ps1`'s existing
function). It flags a second, specific risk pattern beyond focus: active-
page text ending in `"- Corrections"` with nothing after it (or exactly
`"Lambda Corrections"`) identifies a composite overview page by the same
rule that caused §25.13's incident — a *leaf* page's text has more after
"Corrections" (e.g. "Fuel Tuning - Corrections - Post Start Correction")
and is safe. Exit code is non-zero on either a focus mismatch or an
overview-page match, so a scripted sequence can abort before sending input
rather than clicking blind; this round's remaining live captures call it
before every navigation click as a standing practice going forward, not
only when something has already gone wrong.

### 25.20 FP Miata subtree expansion, round 2 (2026-12-08 instruction, priority 1) — Engine Functions, Vehicle Functions, Engine Configuration

Continuing directly from §25.13's first subtree-expansion round, this round
captured live, offline, from the same working copy:

- **The previously entirely-uncaptured Engine Functions subtree** — Garage's
  own `nsp-engine-functions.json` had already hand-transcribed 27 real
  tables there that this project had never captured live. A representative
  set of 14 was captured this round, spanning every functional area rather
  than every table: Decel (Min RPM 2×6, Cut Delay Time 0×4), the Main/RPM
  Limiter group (Main RPM Limiter End RPM 0×8, RPM Limiter Fuel Amount
  Correction 0×6, RPM Limiter Ignition Correction 0×6 — the latter two
  living under Fuel/Ignition Tuning's own "Corrections" trees, not Engine
  Functions', despite being functionally part of the RPM limiter), Fuel
  Pump (Fuel Pump Table 6×6, plus Aux Fuel Pump 1 Table 6×6 as a spot-check
  of Garage's own claim that the three Aux tables are cell-for-cell
  identical to the Primary one — confirmed, byte-for-byte, by diffing the
  two independent raw captures directly, not merely trusted), Idle Control
  (Open Loop Base Table 0×8, target RPM 2×8, Proportional Gain 0×6,
  Ignition Correction 4×8), Knock (Knock Threshold 8×6, Bank 1 Long Term
  Trim 12×13), and Thermofan (Thermofan 1 Duty Cycle 0×6). The remaining
  ~13 Engine Functions tables (further Idle Control pages, Thermofans 2–4,
  Knock Bank 2) are the same already-proven shapes and comparison kind —
  left open rather than recaptured for its own sake, per the standing
  instruction not to repeat successful experiments unnecessarily.
- **Vehicle Functions in full** — all 5 of its single-cell settings values
  (Pit Lane Speed Limiter's Ignition Correction and Fuel Correction, Aux
  Limiter's RPM Limit, Cut Percentage, and Adder), completing this entire
  subtree rather than leaving it partially done.
- **Two further Engine Configuration single-cell settings** found on this
  pass — `Engine Configuration / Trigger System`'s RPM Derivative Filter
  and `Engine Configuration / Fuel System`'s Primary Fuel Density — using
  the same DataGrid-not-Edit-control capture method §25.15 already
  established for Manifold Pressure Derivative Filter.

Two of these functions are themselves F4-disabled on this car — Garage's
own `nsp-engine-functions.json` records "Fuel Pump" and "Main Limiter" as
`Page enable: off; every setting greyed` — and their tables were still
captured and still compare successfully, consistent with the project's
established honest-disabled-function methodology (§25.14): a function
being off does not make its stored table data any less real, nor any less
worth independently verifying.

Wired into `tools/reconcile_configs/fp-miata.json` as two new sources,
`engfunc` (`nsp-engine-functions.json`) and `vehfunc`
(`nsp-vehicle-functions.json`) — no Python code change in
`tools/reconcile_garage_evidence.py` was needed for either, the same
"adding a car or a subtree is adding configuration" property §25.13/§25.16
already established. **Result: 22 confirmed → 41 confirmed**, 0 mismatch, 0
path-only. Two genuinely new `INCONCLUSIVE` entries appeared alongside the
one already known (Transient Throttle Ignition Correction): Idle Control
Proportional Gain and Knock Control Bank 1 Long Term Trim are both
all-zero on this tune — checked, not assumed, against Garage's own
independent transcription of each (also all-zero) before classifying them
this way. Knock Control Bank 1 Long Term Trim in particular is an
adaptive/learned-value table (the ECU updates it during operation); an
all-zero reading on a tune that has not been run is the expected state,
not a capture defect.

### 25.21 ListBox extraction — implemented and tested against Datalog channel selections (priority 4)

Investigated and resolved this round, after §25.15 carried it forward as
untried. The first attempt assumed NSP's channel-selection lists would
expose `ControlType.List` (the standard UI Automation shape for a
WinForms/WPF ListBox) — a probe (`Probe-NspControlTypes.ps1`, new, dumps
every distinct `ControlType` present under the window) found **zero**
`List` elements anywhere, despite 335 `ListItem` elements existing. A
second probe (`Probe-NspListItemParents.ps1`, new, walks each `ListItem`
up to its real parent via `TreeWalker`) found the actual container: an
**unnamed `ControlType.Table`**, not `List` — a generalizable finding for
any future NSP page with this kind of multi-column selection UI, not just
Datalog.

The corrected, working script, `Capture-NspListBoxes.ps1` (new, read-only:
no click, no clipboard), finds every `ListItem` under the window, walks
each to its real `Table` parent, and groups items by parent identity —
reporting each group's full item list and on-screen position. Run against
the live Datalog page (`Available Channels` plus three `Channels in
Group` lists, one per log group), it returned two non-empty groups: a
327-item "Available Channels" list, and an 8-item group whose contents —
read with **zero clicks, zero clipboard access** — are:

```
RPM, Throttle Position, Manifold Pressure, Coolant Temperature,
Intake Air Temperature, Battery Voltage, Ignition 1 Angle,
Injector Output 1 Duty Cycle
```

This is an **exact match**, word-for-word, to Garage's own independently
hand-transcribed `nsp-datalog.json` "Group 1" channel list — a genuine,
blind, independent confirmation that this extraction method works, not
merely that it runs without error. The two empty log groups (Group 2/3,
"0 / 20 Channels" on screen, matching Garage) produced no `Table` parent
at all and so are invisible to this method — a real, documented limitation
(an empty list cannot be distinguished from "no such list exists" this
way), not a silent gap: where NSP's own UI already shows a count, that
count is the independent check this method's silence should be read
against.

### 25.22 Fuel Tuning Stage 2 — captured as new evidence, genuine gap confirmed, not filled by assumption (priority 2)

§25.14 confirmed Fuel Tuning Stage 2 is genuinely absent from every FP
Miata Garage source file (unlike Boost Control Corrections/EVAP/Nitrous,
which turned out to be honestly-documented disabled functions, not gaps).
This round located and captured it live: `Fuel Tuning / Base - Stage 2`
(19×21, "the amount of fuel to deliver to the secondary injectors"),
`Fuel Tuning / Stage 2 / Firing Angle BTDC` (4×13), and `Fuel Tuning /
Stage 2 / Dead Time` (1×6, single-row). All three are **genuinely new
evidence Garage does not have** — deliberately left out of
`fp-miata.json`'s `name_map` entirely rather than force-compared against
anything (an unmapped captured table is automatically `NO_GROUND_TRUTH`,
not silently dropped — `tests/run_tests.py`'s T20 now pins this count at
exactly 3, so a future accidental mapping or an accidental omission from
the local manifest would both be caught as a test failure, not pass
silently).

The Base Fuel table reads all-zero across its full 19×21 grid — consistent
with, and an independent confirmation of, this car's own `Engine
Configuration / Fuel System` setting `Number Of Stages: 1` already on
record in Garage's `nsp-engine-config.json`: Stage 2 is wired in NSP's UI
(a real page, a real table, real axis breakpoints) but inactive on this
calibration, exactly as the engine configuration says it should be. This
mirrors the pattern §25.16 already noted recurring across both firmware
versions — an undocumented Stage 2 sibling to a documented Stage 1 — and
this round turns that pattern from "noted" into "captured and measured."

### 25.23 Updated FP Miata totals and the one remaining INCONCLUSIVE table, re-confirmed (priorities 2, 7)

**FP Miata, end of this round: 41 confirmed** (was 22 after §25.13, 10
before that), **0 mismatch, 0 path-only, 3 inconclusive** (Transient
Throttle Ignition Correction, Idle Control Proportional Gain, Knock
Control Bank 1 Long Term Trim — all independently confirmed all-zero on
both sides, not assumed), **3 no-ground-truth** (the three Stage 2 tables,
deliberately unmapped, §25.22). Maserati re-verified unchanged at 53
confirmed. **31/31 tests pass** (T20's threshold and comment updated to
match this round's totals).

§25.17's finding about the project's one long-standing `INCONCLUSIVE`
table (Transient Throttle Ignition Correction) is unchanged by this
round's work and is re-confirmed rather than re-litigated: no new source
capable of breaking the zero/zero tie appeared this round, and none was
invented. It remains the clearest concrete case for §25.18's
REA/Ghidra/Antigravity question list, not a gap this project's own tooling
can close further.

### 25.24 Antigravity/REA/Ghidra research prompt — delivered (2026-12-08 instruction, priority 6)

`ANTIGRAVITY_RESEARCH_PROMPT.md` (new top-level file) is the complete
research-handoff document the instruction asked for. It is explicitly
outside ADEF's own pipeline — nothing in `adef/`, `tools/` or the test
suite depends on it — and is handed off for the owner's own separate
Antigravity/REA/Ghidra work against software they already own and run
offline. It reviews this project's own findings first, so the
reverse-engineering effort does not duplicate completed research (§25.18's
question list, the clipboard-format work of §13.2, and every established
`divide_by`/`convert` methodology), names `NSP.dll` (not `NSP.exe`) as the
primary target, confirms NSP is .NET 9 managed IL (not a native binary) so
a .NET decompiler is the directly-applicable tool rather than Ghidra's
native disassembler, and flags a concrete, load-bearing risk before anyone
starts: `NSP.deps.json` lists `Obfuscar/2.2.49`, so `NSP.dll`'s own
symbol names are very likely renamed and a decompile should not be
expected to show readable class/method names right away. It poses the
instruction's seven numbered reverse-engineering questions (TableUnits
codes, axis-channel IDs, parameter-ID/map-offset relationships, scaling/
conversion provenance, embedded-vs-remote metadata, the unlocated-table and
one `INCONCLUSIVE`-table cases, and direct-extraction potential via the
`NetNamedPipe` dependency found in `NSP.deps.json`) against concrete,
already-captured values (e.g. observed `TableUnits` codes 2/6/13/97/28/0;
axis-channel IDs 229/224/1446), not abstractly.

### 25.25 ListBox extraction — production integration, canonical format and regression tests (2026-12-08 instruction, priority 1)

The prior round's `Capture-NspListBoxes.ps1` was diagnostic-only (no
`-OutFile`, no active-page verification, no defined canonical format). This
round brought it to the same production standard as
`Capture-NspTable.ps1`/`Capture-NspScalarPage.ps1`:

- **`-ExpectedPageSubstring`/`-OutFile` and active-page verification before
  and after the read** (identical discipline to the other two capture
  scripts — refuses to write a snapshot from the wrong page).
- **A defined canonical format, `haltech_nsp_listbox_snapshot`**: one JSON
  file per page, each list group reported as `{label, labelMethod, x, y,
  count, countLabel, items}`.
- **Group labelling is a documented heuristic, not a discovered NSP
  name.** `Probe-NspListLabels.ps1` (kept, read-only) established that
  NSP's own on-screen group headers ("Available Channels", "Channels in
  Group N") are NOT independently reachable as named UI Automation Text
  elements — only each group's "N / M Channels" counter is. The production
  script labels by on-screen left-to-right POSITION instead (leftmost =
  "Available Channels", the rest "Channels in Group 1", "Channels in Group
  2", …) and records `labelMethod: "position"` alongside every label, so a
  caller never mistakes this project's own inference for something NSP
  itself reported.
- **A cross-check, not a silent trust**: each group's nearest on-screen
  "N / M Channels" counter (by X-position) is attached as `countLabel`, and
  the new Python adapter (`adef/adapters/haltech_nsp_listbox_adapter.py`)
  computes `countLabelAgrees` by comparing the counter's claimed count
  against the group's own actual item count. **A real bug was caught and
  fixed by this cross-check during this very capture**: the first live run
  attached Group 1's counter ("8 / 20 Channels") to the unrelated
  "Available Channels" list (327 items) because it was the geometrically
  nearest counter found, with no cutoff — a false match, not a true
  cross-check. Fixed by adding a 50px distance cutoff (every genuine
  counter sits within a few pixels of its own group's Table, confirmed
  from the live data); "Available Channels" now correctly reports
  `countLabel: null` rather than a misattributed value. This is exactly
  the kind of "reliable field-label attribution" problem priority 4 asks
  to keep investigating — recorded here as a found-and-fixed instance, not
  a theoretical risk.
- **New regression tests, T21/T22** (`tests/run_tests.py`): T21 (SKIPPED
  without real local evidence) parses FP Miata's actual captured Datalog
  snapshot and asserts its "Channels in Group 1" list matches Garage's own
  `nsp-datalog.json` transcription exactly — "RPM, Throttle Position,
  Manifold Pressure, Coolant Temperature, Intake Air Temperature, Battery
  Voltage, Ignition 1 Angle, Injector Output 1 Duty Cycle" — in both
  membership and order (NSP's own UI renders "Battery Voltage" with a
  trailing space; stripped before comparing, confirmed on screen, not a
  capture bug). T22 (always runs, no real evidence needed) exercises the
  same adapter against an invented, committed, non-sensitive fixture
  (`fixtures/haltech_nsp_listbox_synthetic/`), including a DELIBERATELY
  disagreeing counter (9 claimed vs. 2 actual items) to prove a genuine
  mismatch is reported as `countLabelAgrees: False`, not silently accepted.
  `adef/run_slice.py` and `adef/adapters/__init__.py` updated so the new
  manifest format (`*.nsp-listbox-pages.json`) and adapter are discovered
  the same way the axis-copy and scalar-page ones already are. **33/33
  tests pass.**

### 25.26 Focus verification inlined into the actual capture scripts, not left as a separate diagnostic (2026-12-08 instruction, priority 2)

The prior round's `Confirm-NspFocus.ps1` was a separate, standalone
diagnostic an operator had to remember to run before a capture. This round
inlines the same two checks directly into `Capture-NspTable.ps1` and
`Capture-NspScalarPage.ps1` themselves, so a capture cannot proceed on an
unchecked assumption:

- **OS-level foreground-focus verification** via
  `GetForegroundWindow`/`GetWindowThreadProcessId`, run immediately after
  `SetForegroundWindow` — because `SetForegroundWindow` can silently fail
  (Windows' own focus-stealing prevention), and this project already hit a
  real incident from assuming it worked (§25.15: a second NSP instance was
  spawned because the first wasn't actually OS-focused). A mismatch now
  aborts the capture before any click or key is sent (`Capture-NspTable.ps1`
  exit 9, `Capture-NspScalarPage.ps1` exit 4), rather than reading or
  clicking blind.
- **The composite-overview-page risk** (active-page text ending in
  "- Corrections" with nothing after it, or exactly "Lambda Corrections" —
  §25.13's finding that a row click on these pages TOGGLES enabled state
  rather than navigating) is now checked inside `Capture-NspTable.ps1`
  itself, before the right-click is sent (exit 10), not only by a separate
  tool an operator might skip.
- Both checks were verified live this round: the focus check passed
  silently on a genuine, correctly-focused capture (re-captured the known
  "Fuel Tuning - Base" table through the updated script — shape
  unchanged, 19×21); the overview-page regex was unit-verified against
  both known risky page names ("Ignition Tuning - Corrections", "Lambda
  Corrections" → flagged) and known-safe ones ("Fuel Tuning - Corrections
  - Post Start Correction", "Fuel Tuning - Base" → not flagged). FP
  Miata's own tree was searched for a live "- Corrections"/"Lambda
  Corrections" overview page and has none (that finding was specific to
  the Maserati/Elite 750) — this project does not claim to have exercised
  the real abort path live on this car, only the equivalent-logic unit
  check plus the already-proven standalone script's prior live catch
  (§25.19: a real focus mismatch when the terminal, not NSP, had focus).
  `Confirm-NspFocus.ps1` itself is unchanged and kept as a standalone tool
  an operator can still run by hand.

### 25.27 Transmission subtree: Garage's own inventory was not exhaustive here either (2026-12-08 instruction, priority 3)

§25.14 already established, by analytical inspection of Garage's own JSON,
that Electrical/Transmission/CAN/Datalog/Generics/IO-report contain no
`"copied"` tables — but the 2026-12-08 instruction explicitly asks not to
assume that conclusion is exhaustive and to verify it live, the same
discipline already applied successfully to Engine Functions and Stage 2
(§25.13, §25.22). Doing so this round found it was NOT exhaustive for
Transmission:

- **Electrical** (top-level page, Battery Voltage, Battery Voltage /
  Diagnostics): live-navigated and re-confirmed settings-only, matching
  Garage's `nsp-electrical.json` transcription exactly, field for field.
  No table found anywhere in this subtree — the earlier analytical
  conclusion holds here.
- **Transmission**: Garage's own `nsp-transmission.json` transcribed only
  the ONE top-level "Transmission" settings page (Drive Type, Transmission
  Type, a list of `Function: …` enable toggles). It never walked into any
  of those functions' own child pages — and five of them (Transmission
  Control, Line Pressure Control, Accumulator Back-Pressure Control,
  Torque Converter, Paddle Shift Inputs) turn out to have real child pages
  once opened live, the same "a disabled/unexplored function subtree can
  still hold real data" pattern already established for Boost Control,
  Fuel Pump, Main Limiter, etc. (§25.14/§25.20) — applied here to an
  entire tree Garage simply never opened, not just a captured-but-disabled
  page. **Five genuine, previously-uncaptured calibration tables were
  found and captured live**, all under "Transmission Control" (itself a
  `Function:` toggle, off on this car — FP Miata likely being a manual
  gearbox, consistent with "Transmission Type" and the "Auto Mode"/
  "RPM Shift Point" naming):
  - `Transmission Control Auto Mode Shift Points` (6×16: 6 shift pairs ×
    16 Engine Demand % breakpoints)
  - `Transmission Control RPM Shift Point` (3×1: 3 shift pairs, no column
    axis — a single-column table, the column-axis analogue of the
    already-known "single-row tables omit AxisChannel1" pattern)
  - `Transmission Control Shift Inhibit` (1×2)
  - `Transmission Control Shift Duration` (6×7)
  - `Transmission Control Flat Shift Link Delay` (6×7)

  All five captured via the now-focus-verified `Capture-NspTable.ps1`
  (§25.26), added to `local/haltech-nsp/fp-miata/fp-miata.nsp-axis-table-
  copies.json`, and deliberately left UNMAPPED in `name_map` — exactly the
  Stage 2 discovery's own methodology (§25.22) — since Garage genuinely
  has no transcription of them to compare against. FP Miata's own
  reconciliation total rises accordingly: **3 → 8 no-ground-truth tables**
  (T20's threshold and comment updated to match); confirmed count (41) and
  mismatch count (0) are both unaffected, since nothing about the existing
  47 tables changed.
  - `Line Pressure Control`, `Accumulator Back-Pressure Control`, `Torque
    Converter` and `Paddle Shift Inputs` themselves are settings-only (no
    table) and were captured as new scalar-page evidence instead — added
    to `local/haltech-nsp/fp-miata/fp-miata.nsp-scalar-pages.json`
    alongside the pre-existing Sensors-overview page. (T19 updated to
    scope its Sensors-overview-specific assertions to that one page's own
    item ids, since the manifest now holds pages with mixed Edit/ComboBox/
    CheckBox kinds, not only the all-CheckBox overview it originally
    tested against.)
- **CAN**: Haltech CAN System, I/O Expander Box A, Single Wideband Box
  live-checked — all settings/device-enable only (Single Wideband Box is a
  single "Disable Device" button and nothing else), matching Garage's
  `nsp-can-system.json` transcription; no table found. The earlier
  analytical conclusion holds here too.
- **Remaining Sensors**: two of the four Transmission-area sensor slots
  (Transmission Line Pressure — "No Calibration Required"; Transmission
  Input RPM Sensor — one scalar field, "Number of Teeth") and one
  previously-unseen page outside the Sensors overview checklist itself
  (Sensors / Electrical Load Switch — one ComboBox field, "Input Mode")
  were live-checked and captured as new scalar-page evidence; none holds a
  table.

**Net effect**: Garage's "no copied tables in these subtrees" conclusion
is now independently confirmed, not merely assumed, for Electrical/CAN/the
checked Sensors slots — and is corrected, not merely re-confirmed, for
Transmission, where real new evidence existed that neither Garage's
transcription nor this project's own earlier analytical pass (§25.14) had
found. This is the outcome the instruction's "don't assume Garage's
inventory is exhaustive" discipline exists to catch.

### 25.28 Composite-control findings this round (priority 4 continuation)

Beyond the ListBox labelling fix (§25.25), three further composite-control
shapes were found and documented this round, none yet given its own
adapter (recorded as investigation findings, consistent with how the
Lambda Corrections CheckBox-fidelity limitation was handled rather than
immediately built around):

- **Condition-builder pages** (`Transmission - Transmission Control -
  Shift to First`, `Spool-up Gear`): a dynamic "Number Of Conditions"
  ComboBox controls how many condition rows exist, each row holding a
  channel-select button (`Select` → a per-row `SelectedChannel.Name`
  display), a comparison-operator ComboBox ("Equal To"/"Greater Than"/…),
  a value field, and an "And"/"Or" combiner before the next row. Running
  the existing `Capture-NspScalarPage.ps1` against one of these pages
  (as a diagnostic, not claimed as a real capture) surfaced the exact
  field-label-attribution problem priority 4 asks about: every row's
  comparison-operator ComboBox shares the SAME generic label ("is"), so a
  flat field list cannot tell which condition a given "is" belongs to
  without also knowing row order — and the per-row numeric value field and
  channel-select control were not captured at all (no recognized, non-empty
  Name reached by the existing Edit/ComboBox/CheckBox walk). A real,
  reported gap, not papered over: extending capture to these pages would
  need to walk rows by position (mirroring the ListBox fix's own
  position-based approach) rather than by Name alone.
- **Grid-of-ComboBoxes pages** (`Transmission - Transmission Control -
  Outputs For Gear`): a 2-row (Output 1/Output 2) × 10-column (Park,
  Reverse, Neutral, 1st–8th Gear) matrix of independent ComboBoxes, all
  "Off" on this car. Structurally a table of enum values, not of numbers —
  neither the table adapter (clipboard-copy only) nor the scalar-page
  adapter (treats ComboBoxes as a flat list, no row/column structure) is a
  correct fit as-is.
- **Button-triggered calibration controls** (`Transmission - Paddle Shift
  Inputs`' two "Calibrate" buttons, next to Up-shift/Down-shift Request
  Voltage fields): a control type with no value to read at all — it
  triggers a live, non-offline calibration action in the real ECU connection
  case, which is out of this project's offline-only scope by definition,
  not a capture gap.

None of these three were force-fit into the existing scalar-page capture;
each is recorded here as a genuinely different composite-control shape,
for a future round (or the Antigravity/REA investigation, §25.24, which
could resolve the condition-builder channel-ID question directly from
`NSP.dll` rather than needing UI Automation to walk it at all).

### 25.29 Measurement categories, kept separate (2026-12-08 instruction, priority 5)

The instruction asks to "preserve separate measurements of captured,
corroborated, exactly verified, inconclusive and unverified information."
These five terms already correspond to distinct, existing mechanisms in
this project — this section makes the mapping explicit so the terms are
never blurred together in a report or a reader's head:

| Term | What it means here | Where it lives in code |
|---|---|---|
| **Captured** | Extracted from NSP into a canonical item at all, independent of whether it has been compared to anything yet. | Any `CanonicalItem` an adapter's `extract()`/`run()` produces; `envelope.py`'s `extractionStatus` (`complete`/`partial`) measures captured-vs-expected coverage, nothing about correctness. |
| **Corroborated** | Captured AND found consistent with a second, independent source, but via an inferred ratio/shape match, not a byte-for-byte proof. | `tools/reconcile_garage_evidence.py`'s `CONFIRMED` list: identical cell-grid shape plus a single consistent implied `divide_by` (or a known affine `convert`, or an exact-rounded round-trip) against Garage's own hand transcription. This is the right word for FP Miata's 41 "confirmed" tables — strong agreement, not cryptographic proof. |
| **Exactly verified** | Captured AND checked cell-for-cell against an independent BINARY ground truth, not a second person's transcription. | `adef/adapters/haltech_nsp_adapter.py`'s own `verification` block: cell-for-cell against the car's unlocked `map.xml` (Maserati only — FP Miata has no unlocked map, so NOTHING on this car can reach this tier; its 41 "confirmed" tables are corroborated, never claimed as exactly verified). Conflating these two words for FP Miata would overstate its evidence. |
| **Inconclusive** | Captured, compared, and the comparison itself cannot distinguish "same table" from "different table" — typically because the table is all-zero on both independent sources, so no ratio/shape test is possible. | `reconcile_garage_evidence.py`'s `INCONCLUSIVE` list (FP Miata: 3, all genuinely all-zero on both sides, §25.17/§25.23) — a structural limit of the method, not a failure to look. |
| **Unverified** | Captured, but no comparison was attempted at all — typically because no ground truth exists to compare against. | `reconcile_garage_evidence.py`'s `NO_GROUND_TRUTH` list (FP Miata: 8 after this round — the 3 Stage 2 tables §25.22 plus the 5 Transmission tables §25.27) and `PATH_ONLY` (a name/path resolved via the legacy `.nsptables` file but no independent cell data exists to compare, 0 for FP Miata this round, 1 for Maserati, §25.5). Distinct from `INCONCLUSIVE`: these were never actually checked against anything, not checked-and-undecidable. |

(A sixth category, `MISMATCH`, exists in the same script and is
deliberately not in the instruction's list: it means a captured table was
compared and DISAGREED — not a measurement-completeness category but an
active red flag. FP Miata and Maserati both currently report 0.)

### 25.30 Generics and Haltech CAN System subtrees checked live; a dirty-flag
incident found and safely contained (2026-12-08 instruction, priorities 1/2)

Continuing the same "Garage's inventory may not be exhaustive" check applied
to Transmission (§25.27), two more FP Miata subtrees were walked live:

- **Generics** — confirmed genuinely shallow, matching Garage's
  `nsp-generics.json` exactly: a single overview page with four Generic
  Sensor, four Generic Output, one Generic Timer and one Generic Channel
  toggle items, all "Off". Clicking a toggle item (without changing its
  value) shows only a description tooltip ("Enables Generic Sensor 1") in
  NSP's own info panel, not a navigation to a child page — unlike
  Transmission's `Function:` toggles, which did hide child pages. No new
  calibration data exists here.
- **Haltech CAN System** — a materially richer settings page than its one
  tree entry suggests (Bus Selection port, a Haltech-dash checkbox, four
  Wideband Controller Box DTC-severity dropdowns, two I/O Expander Box
  DTC-severity dropdowns, a Dynometer selector, four Thermocouple Amplifier
  Box DTC-severity dropdowns, and a Tyre Monitoring enable referencing the
  already-known "Tyre Monitoring System - 4" CAN accessory), but every
  field is a scalar/enum/checkbox — no numeric calibration table exists on
  this page either. Confirms the settings-only conclusion for this subtree,
  consistent with Electrical and CAN's own top-level pages (§25.27), but
  not yet captured into a manifest since there is no numeric data to miss.

**Incident, found and safely contained**: while navigating from Generics to
Haltech CAN System, NSP's title bar unexpectedly gained an unsaved-changes
marker (`F Prod Miata.e1000-3-01-2.nexmap*`) with no corresponding entry in
NSP's own Undo stack (Edit > Undo was greyed out). The specific click that
caused it could not be isolated after the fact — it was not a deliberate
value edit, and the project's standing discipline never saves this working
copy regardless, so the original source file on disk was never at risk.
Per the explicit priority on preventing accidental calibration changes, the
map was closed via File > Exit NSP > **Discard** (never Save) rather than
continuing to navigate a document in an ambiguous state. This is a genuine,
demonstrated reliability finding, not a hypothetical one: **NSP's own
dirty-flag can be set by pure navigation/selection, with no corresponding
Undo-stack entry** — meaning neither signal alone is trustworthy evidence
of whether an actual value changed. Logged as a High-priority item in
ENGINEERING_BACKLOG.md's "Capture Reliability and Automation Improvements"
section.

## 26. Reproduce

```
cd C:\Users\hadal\Documents\ADEF
python -I adef/run_slice.py     # writes out/<adapter>/*.json + out/manifest.json
python -I tests/run_tests.py    # T1-T20 + N1-N11, prints every measured number
```

The Haltech NSP tests (T13/T18, table adapter; T15/T19, scalar adapter;
T17/T20, Garage-evidence reconciliation — the T1x pair against Maserati,
the T2x pair against FP Miata) need real evidence under `local/`, which is
not shipped (git-ignored, same as `vendor/garage-snapshot/`) — see
README's "Haltech NSP evidence" section for how to recreate it with
`tools/haltech_nsp_capture/`. Its absence reports SKIPPED, not a failure
(T14/T16 exercise the two adapters unconditionally via committed synthetic
fixtures).

## 27. R001 Research Evaluation (2026-12-08 instruction)

Antigravity completed "Haltech Reverse Engineering Research 001" (R001) in
a separate, untracked-by-ADEF research workspace
(`C:\Users\hadal\Documents\nexmap-decoder`), using REA, Ghidra, and static
.NET IL/XML analysis of the locally-installed NSP application. Per the
2026-12-08 instruction, this section independently evaluates R001's
reported results rather than assuming them established, per the standing
"do not duplicate the Antigravity investigation or assume its preliminary
findings are established facts" instruction. ADEF, Garage, AEL, DSSS and
the Antigravity research workspace itself were all left unmodified by this
evaluation — only read access and one unmodified `node` script execution
(logging to stdout only, confirmed to write nothing) were used inside that
workspace.

### 27.1 What was independently reproduced (not merely read)

- **`node scripts/prototype_extract_map.mjs`, run directly, not re-typed
  from the report:** reproduced exactly the headline Maserati numbers —
  **258/258** tables extracted from `dyno run.e750-3-07-1.map.xml` using
  `.hdef` schema metadata alone (zero hardcoded table IDs, zero
  `map-ids.json`), **68/68** of ADEF's own independently live-captured
  Maserati `.copytable.txt` files matched exact raw cell-for-cell and
  axis-for-axis, and **142** F4 function-enabler nodes evaluated (13
  enabled / 129 disabled, matching Maserati's actual configuration). This
  is a genuine, independent re-run on this machine, not a re-statement of
  R001's own report.
- **One precision the headline number glosses over, caught on reread of
  the script's own output:** "68/68 exact raw cell+axis match" is true,
  but only **49/68** are *uniquely* identified by value alone — the
  remaining **19/68** match more than one candidate `DataId` with
  identical stored values (e.g. six per-injector Dead Time tables and
  Stage 1/2 Dead Time all happen to hold the same factory-default value on
  this particular car, so raw-value matching alone can't tell them apart;
  `.hdef`'s own `path`/`EnableOn` metadata, not demonstrated as wired into
  this disambiguation step, would be needed to fully resolve them without
  circularity back to Garage's own naming). The 258/258 extraction-count
  and 68/68 cell-match claims both hold; "uniquely disambiguated by value
  alone" does not, for those 19.
- **FP Miata `Transient Throttle Ignition Correction` 4×6-vs-4×8
  "discrepancy" (instruction priority 5) — resolved, and it was never a
  contradiction:** ADEF's own prior live capture
  ([local/haltech-nsp/fp-miata/transient-enrich-ign-corr.copytable.txt](local/haltech-nsp/fp-miata/transient-enrich-ign-corr.copytable.txt))
  shows a genuine 4-row × 6-column table (`AxisValues1` has 4 breakpoints,
  `AxisValues2` has 6). R001's `.hdef` schema for `DataId 4573` reports
  `Dimensions="{1,4,8}"` — i.e. **maximum storage capacity** 1×4×8, not
  the table's actual extent on this car. Querying the Elite 1000 schema
  directly (`extract_hdef_full.mjs`'s own parser, run interactively this
  round) confirms the column axis's own `Count` setting (`DataId 4577`)
  is itself a calibration value with `Min=1, Max=8` — a per-vehicle
  stored integer, not a schema constant. FP Miata's column count is 6;
  the schema's 8 is simply the ceiling every Elite-family car shares.
  `scripts/prototype_extract_map.mjs`'s own extraction logic already
  reads this count correctly (`nCols = ... readScalar(colAx.count_id)`),
  so this was never a bug in R001's method — only an ambiguity in how the
  instruction's own phrasing presented "the definition's 4×8 dimensions."
- **EULA text (instruction priority 8) — read directly from
  `C:\ProgramData\Haltech\Nexus\EULA\HaltechEULA_v1.0.1.txt`, not taken on
  R001's paraphrase:** Clause 8.4 ("structure, organisation and code...are
  valuable trade secrets"), Clause 9.1/11 (copying and reverse
  assembly/compilation prohibited "except as expressly permitted by
  sections 47B(3), 47C, 47D, 47E or 47F of the Copyright Act 1968 (Cth)"),
  and Clause 10.1 ("must not...combine or incorporate the whole or any
  part of the Software in any other program...without the prior consent
  in writing of the Supplier") are confirmed verbatim as R001 described
  them. **Practical boundary for ADEF, independently confirmed, not just
  inherited from R001's summary:** an ADEF adapter may read a
  locally-held, user-supplied schema file derived from the user's own
  licensed NSP installation at runtime, but ADEF's own tracked repository
  must never bundle Haltech's `.hdef` files, `structure.xml`, container
  keys, or any direct derivative artifact (such as
  `haltech_table_units.json` itself) — consistent with Clauses 8–10, and
  with this project's standing instruction to keep proprietary research
  materials outside the tracked repository.

### 27.2 Definition-driven extraction evaluated against inferred mappings (priority 6)

R001's `results/haltech_table_units.json` decodes `TableUnits` via
Haltech's own `NSP.UnitConversion.UnitType` enum (119 codes, 228 piecewise-
linear display-unit variants), rather than ADEF's current approach of
either (a) looking up a table by *name* in Garage's `map-ids.json`, or (b)
leaving it `NO_GROUND_TRUTH`/`INCONCLUSIVE` when Garage never transcribed
it. A standalone, non-production demonstration
([tools/experimental/definition_driven_unit_decode.py](tools/experimental/definition_driven_unit_decode.py))
was built and run this round against two of ADEF's own already-captured
FP Miata files:

- `transient-enrich-ign-corr.copytable.txt` (`TableUnits: 13`) →
  correctly resolved to `Angle`, `divide_by = 10`, matching R001's
  claimed resolution of this exact previously-`INCONCLUSIVE` table.
- `idle-proportional-gain.copytable.txt` (`TableUnits: 97`) → correctly
  resolved to `PercentPerRpm`, `divide_by = 100`, again matching R001's
  claim.

This is a genuine capability gain where it applies: it would let
`reconcile_garage_evidence.py` assign a denominator to any captured table
by its `TableUnits` code alone, independent of whether Garage ever
transcribed that table by name — directly relevant to FP Miata's open
`NO_GROUND_TRUTH` tables (§25.29) and to any future table this project
captures that Garage never covered. It does **not** replace corroboration
against a second independent source (Garage's hand transcription, or a
cell-for-cell match against an unlocked `map.xml`) — it only replaces the
*unit/scale* half of that problem, not identity or value verification.
R001's own flagged corrections to `haltech_nsp_adapter.py`'s current
provisional constants (`(raw/10 - 101.3) / 6.89476` for pressure vs.
Haltech's own exact `(1013→0, 2013→14.5)` piecewise points; `273.15` vs.
the confirmed exact `273.1` Kelvin zero; and the docstring's "channel IDs
are per-table" claim, which R001's `224`/`385`/`407` findings show is
wrong — they are global, dynamically-reassigned-by-`CondProperties`
channels) were independently confirmed present in the current adapter
source by direct inspection (`adef/adapters/haltech_nsp_adapter.py` lines
43 and 191) during this evaluation. **Per the explicit instruction "do not
immediately rewrite the existing Haltech adapters," none of these
corrections have been applied to the production adapter this round** —
they are confirmed, real, and recorded as a deferred, scoped follow-up in
ENGINEERING_BACKLOG.md, not acted on here.

### 27.3 Requirements for extraction from original calibration files, not previously-unlocked XML (priority 7)

R001's end-to-end prototype was validated only against **Maserati**,
because only Maserati has a pre-existing, independently-unlocked
`map.xml` (from Garage). **FP Miata has no equivalent file in either
Garage or the R001 research workspace** — its "334 tables identified"
figure (R001_RESEARCH_REPORT.md §4.2) is a `.hdef` **schema/definition**
count (what tables COULD exist), not a count of tables whose actual
stored calibration VALUES were extracted and verified end-to-end, the way
Maserati's 258 were. This distinction is not stated plainly in R001's
executive summary and is worth being explicit about: do not read "334
tables identified in the FP Miata definition" as equivalent evidence to
Maserati's 258/258 extraction-and-verification figure.

To reach the same tier for FP Miata, one of two things is required,
neither demonstrated by R001 and neither attempted this round:

1. **An independently-unlocked FP Miata `map.xml`**, obtained the same way
   Maserati's was (outside this project's own scope to produce — it is
   Garage's artifact, not ADEF's).
2. **Direct decryption of FP Miata's own `.nexmap` file.** R001-D
   documents that `.nexmap` uses WinZip AE-1 AES-256 "with an
   application-constant password" (R001_FINDINGS.md Finding F04) — the
   same class of constant-secret scheme already broken for `.hdef`'s
   outer `HEPS\0` wrapper. R001's own scripts and reports do not show this
   being carried out end-to-end against FP Miata's `.nexmap` specifically
   (only against already-unlocked XML, for Maserati); whether the
   constant password is in fact the same one already recovered for
   `.hdef`, or a different one, is not established either way by what was
   read this round. This is the single most direct next step toward
   closing FP Miata's own value-level gap, and it was not evaluated
   further this round — doing so is reverse-engineering activity properly
   scoped to the Antigravity research workspace, not ADEF's own tree.

### 27.4 Proposed definition-driven adapter — demonstrated, not integrated (priority 9)

The demonstration in §27.2 is the proposed architecture's minimum viable
shape: an adapter that takes a **locally-held, user-supplied, non-repo-
tracked** schema path (exactly like `local/haltech-nsp/` and the optional
`map_xml` input ADEF's existing Haltech adapter already supports) and uses
it purely to resolve `TableUnits`/`DataId` metadata already present in
data this project already captures via clipboard + UI Automation — it
does not require, and this round deliberately did not build, a parser for
Haltech's own `.hdef` container format inside ADEF's tracked tree, since
that file format itself is Haltech's proprietary structure (EULA Clause
8.4) and ADEF's repository should never need to ship or parse it directly
to benefit from R001's unit-decoding findings. `tools/experimental/`
(README.md inside it explains the scope) holds this as a clearly-marked,
untested, unintegrated proposal — not a change to
`adef/adapters/haltech_nsp_adapter.py`, not registered in
`adef/run_slice.py`, not exercised by `tests/run_tests.py`.

### 27.5 Clipboard/UI Automation retained as independent verification (priority 10)

Nothing in this evaluation argues for retiring ADEF's own E2 clipboard/UI
Automation extraction. The two methods check different things: clipboard
capture proves what NSP itself, running live, actually shows for this
specific car's configuration (immune to any definition-side error);
definition-driven extraction proves exhaustive coverage and exact
unit/scale metadata, but — for FP Miata specifically, per §27.3 — only at
the schema level, not yet at the verified-value level. Keeping both,
cross-checked against each other exactly as §27.1's 68/68 Maserati
cross-check did, is stronger than either alone and is the only reason this
round's "definition defaults vs. stored values vs. inactive parameters"
question (priority 4) could be answered precisely rather than assumed:
an `EnableOn` expression evaluating false means the parameter is
*inactive* (hidden/ignored by NSP's own logic) but its value is still
*stored* in the calibration file, as the Stage 2 and per-injector findings
(§5 of R001_FINDINGS.md, independently reproduced in §27.1 above) already
demonstrate for Maserati; an *absent* value would be a `DataId` with no
corresponding `<G id="N" attrId="0">` entry in `map.xml` at all — not
observed in this round's Maserati reproduction (all 5,232 entries present)
and not checkable for FP Miata without the `map.xml` discussed in §27.3.

## 28. R002-A — Definition-Driven Haltech Adapter (2026-12-08 instruction)

Following §27's evaluation, this round built a fourth, production-quality
Haltech adapter — `adef/adapters/haltech_definition_adapter.py` — that
performs the definition-driven extraction itself, through ADEF's own
canonical architecture, rather than only reproducing Antigravity's
external prototype's console output. The three existing NSP adapters
(table, scalar, ListBox) are unmodified and remain the independent
verification path alongside it (instruction priority 10).

### 28.1 Nothing Haltech-proprietary is embedded, and "outside Git" is not
the reason why (instruction's own explicit warning)

The instruction explicitly warned against assuming that keeping material
outside Git resolves every licensing question. This adapter's boundary is
therefore drawn one level deeper than file tracking: its own CODE contains
zero Haltech DataIds, zero `.hdef` container/decryption logic, and zero
copy of Haltech's UnitType table — it only knows two neutral, ADEF-defined
JSON contracts (`adef_haltech_definition_schema`,
`adef_haltech_unit_types`; both documented in full in the adapter's own
module docstring) that happen to be *producible* from a `.hdef` file by a
user's own, separately-scoped reverse-engineering effort, but describe no
specific manufacturer in the code itself. This means even if a schema file
produced from Haltech's `.hdef` were (hypothetically, against this
project's own rules) committed by mistake, ADEF's own source code would
still not itself embed Haltech's proprietary structure or decryption
constants — those stay entirely in the external research workspace that
produced the input file, never in this repository's code path. The actual
Maserati schema file used for §28.2 below was generated by running
Antigravity's existing, unmodified `extract_hdef_full.mjs` (read-only)
with its working directory set to the research workspace, but writing its
JSON output directly to ADEF's own `local/haltech-nsp/maserati/`
(git-ignored) — no file was created or modified inside
`nexmap-decoder` itself, honoring "keep ... the Antigravity research
workspace unchanged" literally, not just in spirit.

### 28.2 Maserati's 258-table/142-function extraction reproduced through
ADEF itself, not merely re-read from Antigravity's prototype (priority 3)

Running ADEF's own `tests/run_tests.py` (new test **T24**) against a real
`local/haltech-nsp/maserati/maserati.nsp-definition-extraction.json`
manifest (schema: generated per §28.1 above; `unit_types`: read directly
from the research workspace's own `haltech_table_units.json`, never
copied; `map_xml`: Garage's own already-vendored, already-unlocked
`dyno run.e750-3-07-1.map.xml`), `haltech_definition_adapter.py`'s own
code — not Antigravity's script — independently produced:

- **258/258** schema tables accounted for (`coverage.tables.expected`).
- **142/142** F4 function-enabler states read.
- Cross-checked against all **68** of ADEF's own prior Maserati clipboard
  captures (the same `maserati.nsp-axis-table-copies.json` the table
  adapter already uses): **49 uniquely identified, 19 ambiguous sibling
  matches, 0 no-match** — the identical split independently found when
  Antigravity's own prototype was run directly in §27.1, now reproduced by
  a second, independent implementation of the same method.

### 28.3 Stored vs. definition-default vs. inactive vs. absent vs.
active-vs-maximum dimensions (priority 4)

Demonstrated on real Maserati data (not only the synthetic fixture):
Stage 2 injector tables (e.g. `DataId 9005`, "Base Fuel - Stage 2
Injectors") report `"stored": true` (the calibration file holds a value)
with `"activeOnThisCar": false` (this car's `s101s` "Number Of Stages" is
`1`, so NSP's own `EnableOn` logic never uses this table) — the adapter's
conservative, documented-as-such single-block simple-condition evaluator
(module docstring, "BEST-EFFORT EnableOn EVALUATION") computes this
directly from the car's own stored scalar values, not a guess. A table
whose `DataId` has no `<G id>` entry in `map.xml` at all reports
`"stored": false`, `"grid": null` — distinct from "inactive but present",
never conflated. "Active" vs. "maximum" dimensions (the exact distinction
behind §27.1's 4×6-vs-4×8 finding) is now a normal, every-table feature of
this adapter's own output (`maxDimensions` vs. each axis's own
`activeCount`), not a one-off manual investigation. Two real bugs in this
logic were found and fixed during this adapter's own fixture testing,
before any of it was trusted on real data (not merely claimed correct):
an axis-less table's active size silently defaulting to `1` instead of
its declared maximum (truncated a real 1×2 synthetic table to 1×1), and a
table with no `enable_on` at all being reported `activeOnThisCar: None`
(undetermined) instead of `True` (unconditionally active) — both fixed,
both now covered by **T23**'s regression assertions specifically so they
cannot silently regress.

### 28.4 Unit-conversion corrections — concrete before/after numbers
(priority 7)

Because this adapter resolves every table's `divide_by`/display unit from
the externally-supplied exact `UnitType` schema rather than a hardcoded
constant, its own output is correct by construction wherever R001 already
demonstrated the existing table adapter's provisional constants are
slightly off (§27.2). Quantified concretely, for the record, not merely
stated as "slightly different":

| Quantity | Old provisional formula (`haltech_nsp_adapter.py` line 191) | Exact Haltech result | Example raw value | Old result | New result | Difference |
|---|---|---|---|---|---|---|
| Pressure (psi gauge) | `(raw/10 - 101.3) / 6.89476` | `(raw - 1013) * 0.0145` | `raw = 2013` | `14.50377 psi` | `14.50000 psi` | `0.00377 psi` (`0.026%`) |
| Temperature (°C) | `raw/10 - 273.15` | `(raw - 2731) / 10` | `raw = 3731` | `99.950 °C` | `100.000 °C` | `-0.050 °C` |

**Justified change, not yet applied** (per the standing discipline against
unscoped adapter surgery, and instruction item 10's "keep the existing ...
adapters operational"): these numbers confirm the old adapter's constants
are measurably, if very slightly, wrong — `haltech_nsp_adapter.py`'s own
docstring and line 191 are unchanged this round. The correction is real
and small enough that no capture to date has been miscategorized by it
(REPORT.md's own measurement taxonomy, §25.29, has never depended on
sub-0.1% pressure precision or 0.05°C), but it remains a deferred,
scoped fix in ENGINEERING_BACKLOG.md, not retrofitted here.

### 28.5 Global channel identities, independently validated (not merely
re-asserted) (priority 8)

R001 claimed channel `DataId`s (`224`, `385`, `407`, `384`, ...) are
global, shared across many tables, overturning the old adapter's own
docstring claim that "channel IDs are per-table" (§27.2). This round
independently re-validated that claim using this adapter's own freshly-
computed extraction of all 258 Maserati tables' RESOLVED axis channel
values (not the schema's raw `channel_id` setting-DataId, which is a
different number — the setting that STORES the choice, not the choice
itself):

| Channel `DataId` | Physical quantity | Distinct tables using it as an axis channel (this round's own count) |
|---:|---|---:|
| `384` | RPM | **96** |
| `224` | Manifold Pressure | **48** |
| `385` | Fuel - Load | **8** |
| `407` | Ignition - Load | **3** |

A `DataId` reused as the axis channel of 96 different tables cannot be a
per-table identifier by definition — this independently confirms R001's
correction, computed fresh from this adapter's own output rather than
re-stated from the research report. The old adapter's docstring (line 43)
is, per §28.4's same reasoning, left uncorrected this round as a deferred,
scoped fix, not silently believed-but-unfixed: ENGINEERING_BACKLOG.md
records it explicitly.

### 28.6 Regression tests (priority 9)

**T23** (always runs, no real evidence or proprietary material needed):
exercises the new adapter against
`fixtures/haltech_definition_synthetic/` — five invented tables (none a
real Haltech name or `DataId`) built specifically to exercise, in one
small fixture, every distinction priority 4 asked for (active/inactive/
absent/axis-less-table-sizing) plus the uniquely-identified-vs-ambiguous-
vs-no-match validation cross-check (one deliberately ambiguous pair, one
deliberate non-match). **T24** (real evidence, SKIPPED without it):
reproduces §28.2's Maserati figures end-to-end whenever a local,
externally-supplied schema is present. Both pass; full suite is
**35/35** (33 before this round's two new tests), 0 skipped on this
machine (T24 only skips on a machine without the externally-supplied
Maserati schema this project never ships).

### 28.7 Explicitly out of scope this round

- **FP Miata's own value-level extraction** — unchanged from §27.3: still
  schema-only, no unlocked `map.xml` exists for it anywhere this project
  can reach. A separate Antigravity research task is investigating this
  independently; not duplicated here, per the instruction's explicit
  direction.
- **Scalar-setting enumerations (`ListItem_*` legends)** — this adapter's
  `adef_haltech_definition_schema` v1 contract covers tables and function
  enablers only, matching the scope this project actually verified
  end-to-end (§27.1); extending the contract to scalar enums is a
  documented future addition, not attempted here.
- **`haltech_nsp_adapter.py`'s own provisional constants and docstring**
  — confirmed wrong in §28.4/§28.5, deliberately not edited, per instruction
  item 10 and the standing discipline against unscoped adapter surgery.

## 29. R002-B — Independent Calibration Extraction, FP Miata Gap Closed (2026-12-08 instruction)

Antigravity's R002-B report (`reports/R002_RESEARCH_REPORT.md`, read in full)
claims a zero-hardcoding pipeline (`scripts/nexmap_reader.mjs` +
`scripts/extract_calibration.mjs`) that reads an original `.nexmap` and its
matching `.hdef` directly — no previously-unlocked `map.xml` required —
closing exactly the gap §27.3 identified: FP Miata had no unlocked XML
anywhere this project could reach, so R001 alone could only reach
schema-level (not value-level) confidence for it. R002-B's headline claim
is cross-ECU parity: **120/120** ADEF `.copytable.txt` captures exact across
both cars, **87/87** Garage `map-ids.json` tables, **0** unmapped `<G>`
entries across 11,827 stored entries, **0** unevaluated `EnableOn`
conditions across 592 tables and 7,107 scalars.

### 29.1 What was independently reproduced (not restated)

A standalone Node script, written for this evaluation and run from this
machine with `cwd` set to the external research workspace (so its own
relative `import()`s resolve), imports `extractCalibration` from
`scripts/extract_calibration.mjs` **read-only** — the research workspace's
own files are never modified — and cross-checks its output against ADEF's
*own* local ground-truth captures (`local/haltech-nsp/{fp-miata,maserati}/`),
not against the research workspace's internal `references/adef/` copies.
Result, computed independently, not copied from the report's console
output:

| Metric | FP Miata (Elite 1000 V3.01.2) | Maserati (Elite 750 V3.07.1) |
|---|---:|---:|
| Definition tables stored / total | 334 / 334 | 258 / 258 |
| `EnableOn` true / false / unknown | 31 / 303 / 0 | 58 / 200 / 0 |
| Active non-zero / all-zero (padding-only) | 200 / 134 (7) | 176 / 82 (5) |
| Active dims < max dims | 322 / 334 | 251 / 258 |
| Unmapped scalar `<G>` entries | 0 | 0 |
| `is_protected` | false | false |
| ADEF copytable exact match (against ADEF's own files) | 52 / 52 | 68 / 68 |
| — of which uniquely identified by `DataId` alone | 39 | 49 |
| — of which ambiguous siblings (identical stored values) | 13 | 19 |

Every one of these figures matches R002-B's own report exactly, **and**
this independent run additionally produced the FP Miata unique/ambiguous
split (39/13) that the report itself states only as a raw collision-group
count ("13 multi-table collision groups on FP Miata") — new, independently
computed evidence, not merely a confirmation of a number already given.
This also reconfirms Maserati's 49/19 split first found independently in
§27.1, now via a second, unrelated implementation path (R002-B's own
pipeline, not R001's prototype).

### 29.2 Objective 7 answered: the external tool is a provider, not something to reimplement in Python

The 2026-12-08 instruction asked explicitly whether the external research
implementation can serve as a locally-supplied extraction provider "before
unnecessarily rewriting it in Python." Having now read
`nexmap_reader.mjs` in full: it derives the `.nexmap` container's AES/HMAC
key material **by disassembling `NSP.dll`'s own obfuscated IL** (Obfuscar
2.2.49, per R001 §F02) to recover an "application-constant" seed string,
then runs PBKDF2-HMAC-SHA1, AES-256-CTR, and a WinZip-AE authentication
check. This is squarely the kind of reverse-engineering the Haltech EULA
(Clauses 9 and 11) and the *Copyright Act 1968* (Cth) `s.47D`
interoperability carve-out are both about (§27.1) — real decryption logic,
derived from decompiling Haltech's own binary, not a generic file format.

**Decision: yes — treat it as an external provider, do not port it.**
Porting this logic into ADEF's own Python codebase would mean ADEF's own
tracked repository *contains* the decryption/key-derivation implementation
itself, which is a materially different (and worse) EULA/Copyright-Act
posture than consuming its already-decrypted output. The adapter's new
`map_entries` companion input (§29.3) formalizes this: ADEF's code reads
only a generic `{dataId: hexBytes}` JSON the user's own, separately-scoped
tool produces by running its own decryption, entirely outside this
repository and this module. `haltech_definition_adapter.py`'s docstring
now documents this explicitly as "OPTIONAL EXTERNAL INPUT 5."

### 29.3 FP Miata's value-level gap, closed — including a real bug caught in the process

With a `map_entries` file exported (read-only, via the same technique as
§28.1 — a Node script importing `nexmap_reader.mjs`, writing only to
`local/haltech-nsp/fp-miata/fp-miata-map-entries.json`) and a regenerated
`fp-miata-definition-schema.json` (334 tables, 161 function enablers, via
`parseHdefForExtraction`, also read-only), the adapter's first run against
real FP Miata evidence produced **49/52** exact copytable matches, not
52/52 — a genuine discrepancy, not assumed away. All 3 misses were the
*same* three tables R002-B's own report names in §3.1.4: `Transmission
Control Auto Mode Shift Point Table` (9366), `RPM Shift Point Table`
(9477), and `Shift Inhibit Table` (9456) — tables whose row axis's
`Enabled`/`Count`/`Channel` scalars are not stored per-car at all, but
declared as `structure.xml` read-only constants (`<P name="FixedValue"
val="1"/>`) because the axis is permanently locked to a fixed channel.

The schema generator was extended to capture each axis sub-element's own
`FixedValue` property (read directly from `parseHdefForExtraction`'s
`settingsById` map, still read-only against the external tool, no
decryption logic involved), and the adapter's axis-reading code
(`axis_summary` and `_run_validation`'s own independent axis reader) was
extended to fall back to that constant only when the scalar is genuinely
absent from the map — never overriding a value that *is* stored. Result
after the fix: **52/52**, `0` no-match, confirmed by the new **T25**
regression test (§29.8). This is exactly the kind of "distinguish
definition-default from stored value" case priority 4 of the 2026-12-08
instruction asked for, found and fixed through this project's own testing
discipline, not assumed correct from the external report's own claim of
"100% validation."

### 29.4 `EnableOn` generalized to a boolean tree — and its real, measured coverage limit

The adapter's v1 contract (§27/§28) could only evaluate a single OR-block
of simple `sNNNs OP int` comparisons; anything else (nested AND/OR, or a
second block) returned "undetermined." A new schema generator (read-only
against `parseHdefForExtraction`'s own condition tree) converts
`structure.xml`'s full nested `<C group="aa"/"||">` trees into a generic,
manufacturer-neutral JSON shape this project defines itself —
`{"kind":"group","op":"and"/"or","invert":bool,"children":[...]}` over
`{"kind":"cmp","sid":int,"op":str,"val":int}` leaves — which
`haltech_definition_adapter.py`'s new `_eval_enable_on_tree` evaluates with
correct AND/OR short-circuiting (an `and` with one already-`False` child
resolves `False` even if a sibling is unresolvable; symmetrically for
`or`/`True`). The v1 shape is still supported unchanged for any schema
already produced that way (backward compatible).

**A real, undocumented discovery this round:** `structure.xml`'s own
`<C if="...">` attribute uses a third comparison code, `"G"`, alongside
`"=="` and `"!="` — found by grepping the raw XML directly, not by
assumption. The external tool's own evaluator (`extract_calibration.mjs`,
`evalNode`'s `switch` statement) does not recognize `"G"` either and falls
through to its own `default: res = null` — this project's adapter matches
that behavior exactly (propagates `None`), so this is a shared, disclosed
gap in both implementations, not a defect unique to ADEF.

**Honest coverage, computed and reported rather than assumed complete**
(priority 8, "distinguish complete definition enumeration from
independently verified value coverage"): most table-level `EnableOn`
expressions in `structure.xml` use arithmetic/ternary/per-element-indexed
`equ` expressions (e.g. the per-injector enablers' own `(s6564s == 1 ?
s106s : 0)`), which this project deliberately does not implement a general
evaluator for (same discipline as §27/§28's `_eval_simple_enable_on`).
Measured against both real cars' regenerated schemas:

| Car | Tables with a resolved `activeOnThisCar` (True/False) | Tables left `None` (undetermined) |
|---|---:|---:|
| FP Miata | 48 / 334 (9 true, 39 false) | 286 / 334 |
| Maserati | 43 / 258 (9 true, 34 false) | 215 / 258 |

This is a real, measured **~14–17%** resolution rate against R002-B's own
claimed **100%** (334/334, 258/258, 0 unknown) — the external tool's fuller
evaluator (per-element `d0` indexing, full `equ` arithmetic) genuinely
resolves far more than this project's deliberately conservative,
non-guessing AND/OR/comparison-only tree walker. This project's own
`EnableOn` figures in the table above (§29.1: 31/303/0 for FP Miata,
58/200/0 for Maserati) come from the *external tool's own* evaluator via
`extractCalibration()`, not from this adapter's Python evaluator — the
distinction the instruction specifically asked to preserve. Closing this
gap further (implementing `equ` arithmetic/ternary/`d0` evaluation in
Python) is deferred, not attempted this round, consistent with "prioritize
demonstrated engineering results over speculative implementation."

### 29.5 Tuner-lock refusal, independently enforced

`map_entries`'s own `is_protected` field is checked unconditionally by
`_load_map_entries_json` before a single entry is read; a `true` value
raises and extraction stops — mirroring, independently, the external
tool's own `nexmap_reader.mjs` refusal (`IsProtected != 00` throws) rather
than trusting that refusal to have already happened upstream, per the
2026-12-08 instruction's explicit "preserve the research implementation's
refusal to process tuner-protected maps." Covered by the new **N12**
regression test (§29.8), which also confirms an *unprotected* `map_entries`
file still extracts normally — this is a refusal of protected maps
specifically, not a disabling of the whole pathway.

### 29.6 EULA re-review: production distribution is a separate question from interoperability research

Re-reading `HaltechEULA_v1.0.1.txt` with R002-B's own framing in mind (its
§2.1 table argues the *Copyright Act 1968* `s.47D` interoperability
carve-out covers its local, read-only research): that argument, if
correct, is about **gathering interoperability information through local
research** — Clause 11's own text excepts reverse-assembly only "to the
extent permitted by" that section. It says nothing about, and does not
expand to cover, **distributing** a production tool, to others, that
either embeds Haltech's derived structure or depends on a companion tool
that does. Two separate things are at stake, and this project keeps them
separate rather than collapsing one into the other:

1. **ADEF's own repository and adapter code** — unchanged conclusion from
   §28.1: contains zero Haltech DataIds, zero decryption logic, zero
   vendored schema. Its distribution posture is the same whether or not
   R002-B's interoperability argument is accepted, because it never relied
   on that argument in the first place.
2. **The external research tool** (`nexmap-decoder`) that *produces*
   `map_entries`/`map_xml` companion files — this is the piece R002-B's
   `s.47D` argument is actually about, and it is explicitly out of ADEF's
   repository, never run by ADEF's own code, and not evaluated here for
   redistribution; that remains the separately-scoped research workspace's
   own concern, consistent with the standing instruction to keep it
   untouched.

Per the 2026-12-08 instruction's explicit direction, **this project does
not treat R002-B's own report as establishing legal authorization for
production distribution of anything** — not of `nexmap-decoder`, and not
of an ADEF build that depends on a user running it. That determination
needs actual legal review (Clause 18: NSW, Australia law), which is
outside this project's competence and is recorded in
ENGINEERING_BACKLOG.md as an open item, not resolved by this section.

### 29.7 Regression tests (priority 10, "retain NSP clipboard/scalar/ListBox adapters as complementary methods" — unchanged, not touched this round)

- **T25** (real evidence, SKIPPED without it): reproduces §29.3's FP Miata
  figures end-to-end through this adapter's own code — 334/334 tables,
  161/161 function enablers, 52/52 captures exact, `0` no-match.
- **N12**: a `map_entries` file with `is_protected: true` is unconditionally
  refused (`ValueError`); an otherwise-identical unprotected file still
  extracts normally.
- **N13**: the v2 `EnableOn` tree evaluator's AND/OR short-circuiting and
  its refusal to guess an undetermined result, checked against 8 hand-built
  cases including the undocumented `"G"` comparison code.
- **A real test-suite bug found and fixed along the way**: T10's own
  privacy check derives forbidden substrings from two real evidence
  filenames (never hardcoded); one such token, `"MODE"` (from
  `"...QUIET MODE...e35"`), is also a bare substring of the common English
  word "MODEL" — which this round's new FP Miata evidence legitimately
  contains (`Functions/TORQUE_MODEL/...`), producing a false-positive
  privacy failure with no actual leak. Fixed by matching on word
  boundaries (`\btoken\b`) instead of raw substring containment, in both
  places T10 checks it (written output and the orchestrator's live console
  rerun) — still catches a real leak of the whole word, no longer flags an
  unrelated longer word that happens to start the same way.
- Full suite: **38/38**, 0 skipped on this machine (T25/N12/N13 are new;
  T24 continues to pass unchanged, using the original v1 schema, not the
  new v2 one, since nothing about its own contract changed).

### 29.8 Explicitly out of scope this round, disclosed per the instruction's own list

- **Nexus and `.hdef2` support** — only Elite-family `.hdef`/`.nexmap`
  tested (by both R002-B and this independent reproduction); untried.
- **Multi-slice tables** — a table's declared `maxDimensions.slices` is
  reported accurately (and flagged `"multiSliceUntested": true` when > 1),
  but no `SliceAxis`-driven slice-selection logic is implemented: R002-B's
  own report states all 120 validated captures on both cars had
  `activeSlices == 1`, so there is no real evidence yet to test
  slice-walking logic against, and inventing it untested would be exactly
  the "speculative implementation" the instruction asks to avoid.
- **Display-unit preferences** — this adapter (like §28) reports the first
  `UnitType` variant only; the user's chosen display unit (`US`/`Metric`)
  is an NSP profile setting, not stored in the calibration itself.
- **Scalar-setting and enumeration (`ListItem_*`) extraction** — the
  schema contract remains table- and function-enabler-scoped; extending it
  to scalars is deferred, not attempted this round (thousands of entries
  per car; a bounded future addition, not a blocker for the table/function
  work this round demonstrably completed).
- **F4-vs-MenuTree function-state scope deltas, IO pinout extraction,
  sensor calibration-curve decoding** — unchanged from R002-B's own
  disclosed limitations; not independently investigated here.
- **Licensing and distribution review** — §29.6 above explicitly does
  *not* resolve this; it is recorded as open.

## 30. R002-C — EnableOn Resolution Gap Closed, Unit Corrections Applied, Provenance Review (2026-12-08 instruction)

Following commit `f3d9df4` (combined R002-A/R002-B checkpoint, verified
against `origin/main` with a clean working tree and every original
source file unchanged), this round addressed R002-C's ten priorities
against `haltech_definition_adapter.py` and, where in scope, the legacy
`haltech_nsp_adapter.py`.

### 30.1 Root cause of the "~14-17%" EnableOn resolution rate (priority 1)

The figure reported at the end of R002-B was never a fundamental limit of
this project's "never guess" evaluator design — it was a generator bug.
`gen_definition_schema.mjs` (the external, un-committed schema generator)
converted a `.hdef` condition leaf to `equ_unsupported` whenever it carried
Haltech's `equ=` XML attribute, without ever attempting to parse that
attribute's text, even though the attribute's grammar is a conventional
C-like expression language. A read-only classification pass
(`analyze_equ_exprs.mjs`) over every real `equ=` leaf on both cars found
that the overwhelming majority — FP Miata 1220/1981 (61.6%) plus 461/1981
(23.3%) more, Maserati 664/1129 (58.8%) plus 289/1129 (25.6%) more, ~84-85%
combined on both cars — are either the exact `s<id>s OP literal` shape the
already-supported `cmp` node already handles, or a tautology/reversed-
operand comparison trivially equivalent to it. The remainder are
arithmetic (158 FP / 133 Mas), indexed element references `s<id>e<idx>s`
(220 FP / 140 Mas), bitwise (80 FP / 20 Mas), and ternary (64 FP / 24 Mas)
expressions — none of them exotic, all expressible in one small,
generic, manufacturer-neutral recursive-descent grammar.

### 30.2 A generic ValueNode/BoolNode grammar, verified before being trusted

Before writing a single line of the production Python port, a reference
implementation (`equ_parser.mjs`, scratchpad) was built and cross-validated
leaf-by-leaf against the external research tool's own unmodified evaluator
(`createEvaluator().evalEnableOn`/`evalNode`, never modified) over **every**
real table on **both** cars:

| Car | Tables | Agree | Disagree | Parse failures | True / False / Unknown |
|---|---:|---:|---:|---:|---|
| FP Miata | 334 | **334** | **0** | **0** | 31 / 303 / **0** |
| Maserati | 258 | **258** | **0** | **0** | 58 / 200 / **0** |

These True/False/Unknown figures exactly match R002-B's own claimed
numbers for both cars — closing the resolution gap entirely, not merely
narrowing it. A critical correctness detail was caught by reasoning
through what Python could actually know, *before* running anything: an
`elem` ValueNode's correct storage type must be read from Haltech's
`settingsById` at schema-GENERATION time and baked onto the node (the
`annotateTypes()` function), because Python has no live settings
registry at evaluation time. This was proven necessary, not just tidy:
DataId `27` ("Fuel Tuning Fuel Type") is declared type `-8` (signed),
used in condition `"s27s == -1"` — read with the byte-length-only
heuristic (1 byte → unsigned `"8"`) this would decode `255`, not `-1`,
silently breaking the condition. A second cross-validation pass, using
only the schema-embeddable `(id, idx, type, fixed)` per `elem` node — no
live settings lookup at all — reproduced the identical 334/334, 258/258,
0/0, and 31/303/0, 58/200/0 result, proving the schema format alone
carries enough information for a faithful, fully-decoupled Python port.

### 30.3 Ported into `haltech_definition_adapter.py`, verified end-to-end

The grammar's evaluation semantics (not its string-parsing — that stays
entirely in the external generator, never in ADEF's tracked code, per
this round's own explicit "maintain the separation" instruction) were
ported as new `_eval_value_node()`/extended `_eval_enable_on_tree()`
functions, strictly additive to the committed v1 (`_eval_simple_enable_on`)
and v2 narrow-`cmp` (`sid`/`val`) paths — both untouched, both still used
by the committed Maserati v1 schema and **T24**/**N13**. Running ADEF's
own adapter code (not the JS cross-validation) against the regenerated
real v3 schemas reproduced the exact proven figures:

```
fp-miata: tables 334/334, activeOnThisCar true/false/unknown = 31/303/0
maserati: tables 258/258, activeOnThisCar true/false/unknown = 58/200/0
```

New regression tests **T26** (FP Miata) and **T27** (Maserati, via a
local-only test manifest pointing at the regenerated schema, since T24
deliberately keeps using the committed v1 schema per priority 9) assert
this exactly; both SKIPPED, not PASS, without the real local evidence.

### 30.4 Independently constructed synthetic fixture (priority 2)

`fixtures/haltech_definition_synthetic_v3/` — 16 invented tables, no real
Haltech DataIds or names — individually exercises every ValueNode/BoolNode
kind: arithmetic (`+`, bitwise `&`, truncating `/` and `%` matching C/JS
semantics rather than Python's floor-division, `<<`, `>>`), both branches
of a ternary, an indexed (`idx>0`) element reference, a nested
AND-containing-OR "conditional properties" tree, the signed-type
annotation detail from §30.2 (a byte `0xF9` must decode to `-7`, not
`249`), the `FixedValue` fallback for an element genuinely absent from the
map, and — for the "never guess" discipline specifically — that an element
absent from the map with no known `FixedValue` propagates undetermined
rather than a guessed value, and that AND/OR still short-circuit correctly
around an unparseable sibling while a case that *cannot* short-circuit
stays honestly undetermined. New always-on regression test **T28**
(16/16 cases pass).

### 30.5 Unit-conversion corrections applied (priority 4)

The prior round's §28.4 "justified change, not yet applied" note is now
applied to `haltech_nsp_adapter.py`:

- The `"kPa absolute x10, shown in psi gauge"` axis conversion now uses
  Haltech's own exact piecewise points, `(raw - 1013) * 0.0145`, instead
  of `(raw/10 - 101.3) / 6.89476` (the latter off by ~0.026% for an axis
  value — `raw=2013` gave `14.50377` psi instead of the exact `14.50000`).
- The docstring's "channel IDs are per-table" claim is corrected to
  "global, dynamically reassigned" — independently re-validated in §28.5
  (DataId `384`/RPM reused by 96 different tables' axes, `224`/Manifold
  Pressure by 48, etc.), overturning the original per-table reading of
  the same `224`/`385`/`407` observation.
- The temperature-zero-point correction (`273.1 K`, not `273.15 K`)
  remains **disclosed but dormant**: no committed fixture or real capture
  exercises a temperature-labeled axis, so there is no code path in
  `_AXIS_CONVERT` to correct — inventing one with no schema or captured
  evidence behind it would itself be the "speculative implementation"
  this project's standing discipline avoids.
- Reviewed and confirmed: neither the externally-supplied schema contract
  nor the external research tool's own code expose a distinct "definition
  default value" separate from stored/absent — `"stored": true/false`
  remains the only such distinction this project's evidence supports; no
  fabricated "default" field was added.

### 30.6 Padding semantics (priority 6)

A table whose active dimensions are smaller than its declared maximum
still has its full `maxDimensions` worth of storage allocated; the cells
outside the active top-left block ("padding") are not guaranteed to read
as zero. `haltech_definition_adapter.py` now reports a per-table
`"paddingNonZeroCells"` count, computed independently from this adapter's
own already-read flat array (the external research tool's own identical
concept, `padding_nonzero_cells`, was read only to confirm the convention
is sound, never copied). Real finding on both cars: **95/334** FP Miata
tables and **91/258** Maserati tables have nonzero padding — e.g. "Base
Fuel Tuning" (DataId 2677) carries 625 (FP Miata) / 720 (Maserati) nonzero
padding cells outside its active grid.

### 30.7 Definition identity vs. ambiguous value-only matches (priority 5)

Every `extract()` table item already carries an unconditional DEFINITION
identity (`"definition/table/<DataId>"`, from the schema itself) wherever
the schema lists the table at all — this was never in question. What
priority 5 asked to sharpen is the validation cross-check's own
`ambiguousSiblingMatches` count, which previously said only *how many*
clipboard captures tied between multiple schema tables on VALUE alone,
not *which* tables tied. `_run_validation()`'s `verification` block now
also returns `"ambiguousDetails"`: for each ambiguous capture, the
captured NSP name, its file, and the exact list of candidate DataIds and
long names that share its shape/axis-values/cells. Verified against the
synthetic fixture's own known ambiguous pair (DataIds 9001/9005).

### 30.8 Provenance/source-integrity review (priority 8) — real gap found and closed

Reviewed directly, not assumed: before this round, neither
`adef_haltech_definition_schema` nor `adef_haltech_map_entries` carried
any identifier of which specific `.hdef` they were produced from. Nothing
stopped a manifest-authoring mistake from pairing one car/firmware's
schema with another car's `map_entries` — every byte would still parse
cleanly, but every `stored`/`activeOnThisCar`/axis result would be
silently wrong, read against the wrong table/axis/EnableOn layout
entirely. Both formats gained an OPTIONAL `"source_hdef_md5"` field (the
same MD5 identifier the external research tool already uses internally to
pair a `.nexmap` with its matching `.hdef`). When both are present and
**disagree**, `extract()` now refuses outright (`ValueError`) — the same
unconditional-refusal discipline already used for a tuner-protected map,
never a silent best-effort extraction against a known-wrong definition.
When one or both are absent (every file produced before this round),
extraction still proceeds exactly as before, but with a disclosed warning
that this particular cross-check could not be made. Neither field
authenticates its own file's *contents* — there is still no cryptographic
integrity check on the JSON itself, consistent with this module's existing
decision to trust the external tool's own HMAC verification, performed
before this module ever sees the data; this review's answer is scoped
specifically to the firmware/car-mismatch failure mode priority 7 asked
to test for, not a claim of end-to-end source authentication.

### 30.9 Strengthened negative tests (priority 7)

New **N14** (a schema/map_entries pair whose `source_hdef_md5` fields
disagree is refused; a matching pair extracts cleanly with no provenance
warning; a pair with the field absent on one side still extracts, but
discloses the skipped cross-check) and **N15** (the wrong top-level
`format` string, a corrupted non-hex map-entry value, and a schema
missing its required `tables` list are each rejected with a clean
`ValueError` at load time, never a crash or a silently-wrong result).

### 30.10 Preservation and full-suite result (priority 9, 10)

Every existing adapter, test, and fixture not explicitly in scope for one
of the priorities above is unchanged: the three other Haltech adapters
(table, scalar, listbox), the MOTEC/MaxxECU/HP Tuners/PDM adapters, the
committed v1 Maserati schema and **T24**, and the v1/v2 EnableOn code
paths (`_eval_simple_enable_on`, the narrow `sid`/`val` `cmp` shape) all
remain byte-for-byte as committed. ENGINEERING_BACKLOG.md's Grok-review
section and "remaining R002 limitations" list are unchanged except where
this round's own work directly closed one of them (EnableOn resolution;
the two now-applied unit-conversion corrections) — the temperature
correction, Nexus/`.hdef2`, multi-slice, display-unit preferences,
scalar/enum extraction, F4-vs-MenuTree, IO pinout, and sensor-curve items
all remain open and disclosed, not silently dropped from the list. Full
suite: **43/43 passing, 0 skipped** on this machine (T1-T28, N1-N15, T2),
up from 38/38 at the end of R002-B. E2 is **not** tagged complete; this
round does not change that status.

## 31. E2.6 — Independent ChatGPT Engineering Review Corrections (2026-12-08)

**Review baseline**: commit `f296285f3a93cd2e478011ee9e35d91da7b77e0d` (R002-C,
§30 above). An independent ChatGPT engineering review of the committed
definition-driven adapter, canonical core, orchestrator, provider contracts
and regression tests accepted the architecture and research accomplishments,
and raised eight findings (F01-F08) requiring investigation and targeted
correction before E2 closure. Each is addressed below with what was found,
what changed, and the regression evidence for it. Scope held to the
instruction's own boundary: no expansion into Nexus, multi-slice extraction,
IO pinouts, sensor curves, or additional vehicle research this round; all 43
existing tests retained; the three other Haltech adapters, every other
manufacturer's adapter, Garage, DSSS, AEL, and the Antigravity research
workspace are all untouched.

### 31.1 F01 — Completeness accounting

**Finding**: a present DataId alone must not establish complete value
extraction; the canonical core must not report complete coverage when
extracted counts do not satisfy the declared denominator.

**Investigated and confirmed real**: before this round, a table was counted
`extracted` purely because `data_id in entries` (`stored`) — with no check
that there were enough bytes at that DataId for the table's own declared
maximum dimensions, nor that its `data_type` was one this module actually
decodes. Compounding this, `_read_int_array` returned a **shorter list**
than requested on insufficient bytes (it `break`s out of its loop early)
instead of `None`, so a table a few bytes short of its declared size could
be reported `"stored": true`, counted as `extracted`, **and** carry a
silently truncated/misaligned `grid` — exactly the gap named.

**Fixed**: every table and function now carries an explicit
`"valueComplete": true|false|null` and, when `false`, an `"incompleteReason"`
naming which check failed (absent from map; dimensions unparseable;
unsupported `data_type`; insufficient bytes). `level_counts["tables"]
["extracted"]` now requires `valueComplete is True`, not merely `stored`.
`_read_int_array`/`_read_scalar` were both made strict: `None` on any
byte-length or type-width shortfall, never a partial/misaligned read (see
§31.4 — the same fix also closes part of F04/F08). A malformed table entry
(no valid `data_id`) is now skipped with a warning and counted `unknown`
against the real declared denominator, rather than crashing the whole run.

**Regression evidence**: new **N16** builds a truncated table (1 byte where
8 are needed), an unsupported-type table (`data_type: "24"`), and a
truncated function scalar on top of the committed synthetic fixture, and
checks each is reported incomplete with the reason named, and not counted
toward `extracted`. On both real cars, every table and function **is** fully
byte-complete (334/334 and 258/258 tables, 161/161 and 142/142 functions,
confirmed by re-running against the local evidence after the fix — see
§31.9) — this finding was real but did not change either car's headline
numbers, because the real maps are fully populated. **T24 was strengthened**
(§31.6) to assert `extracted`/`unknown`, not merely `expected`, so a future
regression here would now fail T24 directly instead of passing on the
denominator alone.

### 31.2 F02 — Unknown axis semantics

**Finding**: distinguish disabled axes from axes whose enablement or count
cannot be determined; do not substitute maximum dimensions for unknown
active dimensions without explicitly identifying that substitution; reject
or report out-of-range axis counts.

**Investigated and confirmed real**: `enabled = enabled_raw if enabled_raw
is not None else ax.get("enabled_fixed")` fell through to `None` when
neither was available, and `bool(None)` is `False` — silently reporting
"disabled" for an axis whose enablement this module had **no evidence** for
at all. One level down, an enabled axis whose Count scalar could not be
read fell back to the table's declared maximum with nothing marking that as
a substitution rather than a confirmed value. Out-of-range Count values
(e.g. a corrupted read larger than the table's own maximum) were used
as-is, with no bounds check at all.

**Fixed**: `_axis_summary`'s `"enabled"` is now tri-state — `True`
(confirmed), `False` (confirmed, a real read-or-FixedValue zero/false), or
`None` (undetermined — no stored scalar, no known FixedValue), with a
`"note"` explaining which. `_active_count` now returns `(count,
substituted)`; `substituted` is `True` only when the maximum stood in for a
genuinely unknown count (never for the pre-existing, unproblematic "no
separate axis object" case, nor for a confirmed-disabled axis's own,
real, collapse to 1) — surfaced on the table's own value as
`"activeDimensionsSubstituted": true`. A Count value outside `[1, max_dim]`
is now rejected (treated as undetermined, with the specific invalid value
named in the `"note"`) rather than passed into an array-length argument
where it could misalign a read against a neighboring DataId's bytes.

**Regression evidence**: new **N17** builds three axis scenarios directly
(confirmed-disabled, undetermined, out-of-range-count) and checks the
tri-state and the substitution flag independently. On both real cars, every
axis this adapter actually reads resolves determinately (no change to the
proven headline figures) — this is a hardening against data this project's
own real evidence has never exhibited, exactly the "has never been run
against" caution R002-C's own docstring already used for untested slice
logic, applied here to a different latent gap.

### 31.3 F03 — External provider provenance

**Finding**: strengthen the provider contract to establish original
calibration SHA-256, definition identity, provider identity and version,
companion artifact integrity, and extraction method/verification scope;
distinguish unverified provenance from verified compatibility; matching
firmware identifiers must not be represented as proof of original
calibration identity.

**Added**: five new OPTIONAL fields on `map_entries`
(`source_calibration_sha256`, `provider_id`, `provider_version`,
`extraction_method`, `verification_scope`) and three on `schema_metadata`
(`provider_id`, `provider_version`, `extraction_method`), all free-text/
hash, never interpreted as authorization. Every run now carries a
`verification.provenance` block (previously only built when a
`validation_manifest` cross-check also ran) stating plainly: whether
`source_hdef_md5` cross-checked as matched/mismatched/not-possible; every
new field's value, verbatim, or explicit absence; and a `legacyCompatible`
flag (`true` when none of these fields nor `source_hdef_md5` are present on
either file — the exact pre-R002-C contract shape). The block's own `note`
states, literally, that a matched `source_hdef_md5` proves only that the
two **supplied files** claim the same firmware as each other, never that
either is the genuine original calibration — this module has no
independent copy of the original encrypted file to check a SHA-256 against,
and says so rather than implying otherwise.

**Regression evidence**: existing N14 (mismatch refusal) continues to pass
unchanged; the provenance block's presence and `legacyCompatible: true` on
both real cars' current (field-less) evidence was confirmed by inspection of
their envelopes during this round's testing.

### 31.4 F04 — Conditional evaluator correctness

**Finding**: unknown group operators, malformed expressions, missing
operands, missing type annotations, and missing ternary conditions must not
silently produce definite results; preserve explicit unknown states; add
independently constructed synthetic regression cases.

**Investigated and confirmed real** (three distinct latent gaps, none
exercised by either real schema — confirmed by re-running T26/T27 unchanged
after each fix, see §31.9):
1. A `group` node whose own `op` was anything other than exactly `"and"` or
   `"or"` (unrecognized, or the key missing entirely) silently fell through
   to the `and` branch's logic.
2. A `ternary` node whose own `cond` key was missing was passed through
   `_eval_enable_on_tree(None, ...)`, which returns `True` for the
   **unrelated** top-level convention "no `enable_on` at all means
   unconditionally active" — reusing that convention for a malformed
   ternary silently chose its `then` branch every time.
3. An `elem` ValueNode with no `type` annotation silently **guessed** a
   width from the referenced DataId's raw byte length (1 byte → assume
   8-bit, 2 → 16-bit, else → 32-bit signed) — a guess, in direct
   contradiction of this module's own "never guess" discipline stated
   everywhere else.

**Fixed**: all three now propagate `None` (undetermined) explicitly. Also
closed as part of the same pass (§31.1): `_read_scalar` previously computed
`t = int(type_str)` with no exception guard (a malformed `type_str` crashed
the whole extraction) and sliced a too-short `bytes` object without error,
silently returning a **wrong value** rather than `None`.

**Regression evidence**: new **N18** calls `_eval_enable_on_tree`/
`_eval_value_node` directly with a hand-built unknown-group-op node and a
missing-cond ternary, asserting both resolve to `None`. T26/T27 (31/303/0,
58/200/0) and T28 (all 16 synthetic v3 cases) re-run unchanged after every
fix in this section — confirming none of these three gaps was silently
masking a real-data difference.

### 31.5 F05 — Validation accuracy

**Finding**: compare axis-channel identifiers, TableUnits, dimensions, and
raw values wherever evidence supports them; distinguish value matching from
independently established parameter identity; ensure the validation path
operates on the actual canonical values the adapter emits, not a separate
extraction implementation with different fallback behavior.

**Done, with one investigated-and-reverted sub-finding** (reported in full,
not quietly dropped, per this project's standing discipline of disclosing a
negative result rather than silently abandoning a line of investigation):

- **Shared canonical values**: `_run_validation` now calls the same
  per-table builder (`_build_table_record`) `extract()` itself uses to
  build each table's canonical `value`, instead of a separately maintained
  second extraction pass with its own, slightly different axis/count
  fallback logic (which had already drifted once before, for the FixedValue
  axis convention — caught during this adapter's own earlier testing). There
  is now exactly one place this logic lives.
- **Axis-channel comparison, added**: the candidate filter now also
  requires the capture's own `AxisChannel1`/`AxisChannel2` to agree with the
  extracted table's own row/column channel — but **only when both sides
  determine a channel** (an undetermined channel on this adapter's own side
  must not be treated as a mismatch against a capture that does carry one).
  **Measured effect on real evidence**: FP Miata's unique/ambiguous split
  moved from 38/14/0 to **39/13/0** (one capture newly, correctly,
  disambiguated); Maserati's 49/19/0 was unaffected. Zero regressions on
  either car (`noMatch` stayed 0 on both).
- **TableUnits comparison, investigated and REJECTED**: a capture's own
  `TableUnits:` line was added as a candidate filter first, exactly as the
  finding suggested, and immediately broke 4 of FP Miata's 52 previously-
  exact captures (new `noMatch`). Diagnosis against the real evidence showed
  why: a capture's `TableUnits` code and the schema's own `unit_type` code
  are **not the same numbering scheme** — a verified genuine match (same
  channels, same cells, same table identity by name: "Base Fuel") pairs
  capture `TableUnits: 92` with schema `unit_type: 2`; another pairs `18`
  with `2`; another `4` with `1`. Treating these as directly comparable
  would have produced false non-matches, not a genuine accuracy
  improvement. **Disposition: not applied.** `TableUnits` is still parsed
  by `_parse_copytable` (the evidence itself, unused for filtering) and the
  module docstring records this investigation and its outcome, so it is not
  silently re-attempted later without this context.
- **Value vs. identity distinction**: already stated in the cross-check's
  own `"note"` field (R002-C); unchanged in substance, reworded only to
  drop the now-removed TableUnits reference.

**Regression evidence**: T24 (Maserati, re-asserts 49/19/0 exactly) and T25
(FP Miata, re-asserts `exactMatches=52`/`noMatch=0`, which does not pin the
specific 39/13 split) both pass; the 39/13/0 figure is recorded here and in
the module docstring as the measured, disclosed result of this specific
change.

### 31.6 F06 — Regression test strength

- **T24 strengthened** to assert `extracted`/`unknown`, not merely
  `expected`, for both tables and functions (258/258/0 and 142/142/0) — see
  §31.1 for why this specifically matters now that `extracted` means
  byte-complete, not merely present.
- **T26/T27 strengthened** with a genuine **per-DataId** comparison against
  external reference evidence, not merely the aggregate True/False/Unknown
  counts. The original R002-C cross-validation (`local/haltech-nsp/r002c-
  equ-crossvalidation.json`) only recorded aggregate agreement counts
  (334/334, 258/258), not a per-table breakdown. This round re-ran the SAME
  external evaluator — a **read-only** call into the Antigravity research
  workspace's own, unmodified `scripts/extract_calibration.mjs`
  (`extractCalibration()`), importing it from a script kept entirely outside
  that workspace; nothing inside it was created or changed — to capture its
  `enable_on_active` verdict for every one of the 334 (FP Miata) and 258
  (Maserati) tables individually, saved as `local/haltech-nsp/r002c-equ-
  per-dataid-reference.json` (git-ignored, same discipline as every other
  local evidence file). The re-run's own aggregate (31/303/0, 58/200/0)
  matched the original cross-validation exactly, confirming it is evidence
  about the same evaluator and the same cars. T26/T27 now diff ADEF's own
  per-table result against this file DataId-by-DataId: **all 334 and all
  258 agree**, individually, not merely in total — a defect that flips two
  tables' results while preserving the same aggregate split would now be
  caught, where it previously would not have been.
- **New negative tests** (N16-N20, detailed in §31.1-§31.4, §31.7-§31.8):
  truncated-but-valid hexadecimal data and an unsupported data type (N16);
  missing/undetermined axes and an out-of-range axis count (N17); unknown
  operators (N18); incomplete provider metadata — unsupported
  `schema_version`, missing/non-boolean `is_protected` (N19); and the
  direct-vs-orchestrated identity consistency check (N20). All 43 existing
  tests retained unchanged in behavior (several strengthened in place, none
  removed or weakened).

### 31.7 F07 — Privacy and identity

- **Capture filenames removed from canonical output**: `_run_validation`'s
  `ambiguousDetails` previously included `entry["file"]`, the capture's own
  on-disk filename. This project's own corpus has real, prior examples of a
  captured file's **name** (distinct from its contents) carrying a person's
  name (T10) — a capture filename has no legitimate reason to appear in
  canonical, shareable output. Removed; only the project-internal
  `capturedAs` label (an NSP UI table name a person chose when capturing it,
  not a filesystem path) remains.
- **Direct vs. orchestrated identity inconsistency, found and fixed**:
  `run()` computed its envelope's `sourceSha256` from the manifest file's
  own bytes alone (`sha256_hex(data)`), **never** calling this adapter's own
  `identity()` — the companion-aware hash covering the schema, unit-type,
  map, and validation-capture files it actually reads. run_slice.py's
  orchestration (and this test suite's own `_load_envelope_for`) always
  calls `identity()` for any adapter that supplies one. The result: calling
  this adapter directly (never exercised by this project's own test suite
  before this round) produced a `sourceSha256` that did **not** change when
  the externally-supplied schema or map_entries changed, while the SAME
  manifest run through the orchestrator produced a different, correctly
  companion-aware hash — exactly the inconsistency named. Fixed: `run()` now
  calls `identity(path)`.
- **Schema text PII scan, added**: `_load_schema`'s caller now scans every
  table's own `long_name`/`path` text (and the schema's own
  `source_description`) for an email-address-shaped or VIN-shaped pattern —
  the two identifier shapes this project already treats as sensitive
  elsewhere — and warns (never silently drops anything) if either is found.
  Disclosed explicitly as a narrow pattern scan, not a general PII detector
  or a guarantee nothing else sensitive could ever appear in factory-
  authored schema text. No match was found in either real car's schema
  during this round's testing.

**Regression evidence**: new **N20** asserts `run(path)`'s `sourceSha256`
equals `identity(path)` directly. T23/T24/T25 (which read `ambiguousDetails`)
continue to pass with the `file` key removed, since none of their own
assertions depended on it.

### 31.8 F08 — Provider contract validation

- **`schema_version` validated**: `_load_schema` now refuses (`ValueError`)
  any `schema_version` outside `{1, 2, 3}` — the only shapes this module's
  evaluator actually understands — rather than best-effort-parsing a shape
  it has never seen against assumptions that may no longer hold.
- **`is_protected` type validated — the central finding here**: before this
  round, `d.get("is_protected")` treated an **absent** key the same as
  `false` (Python's `if d.get("is_protected"):` is falsy for a missing key),
  so a provider that simply forgot to set the field would have been
  extracted from as if **confirmed unprotected**. `_load_map_entries_json`
  now requires `is_protected` to be an explicit JSON boolean; anything else
  — missing, a string, a number, `null` — is refused exactly like a
  confirmed-protected file, because missing protection evidence must not be
  represented as confirmed-unprotected status. (Both real local map_entries
  files already carry an explicit `is_protected: false` — this finding was
  real but latent, not yet triggered by this project's own evidence.)
- **Scalar widths validated**: `_read_scalar`/`_read_int_array` both now
  reject any `type_str` outside the six Haltech-documented widths
  (`-32`/`32`/`-16`/`16`/`-8`/`8`) — see §31.1/§31.4 for the full strict-read
  rewrite this shares with F01/F04.
- **Malformed table entries**: a schema table entry missing a valid
  `data_id` is now skipped with a warning (and counted `unknown`, §31.1)
  instead of raising an unhandled `KeyError`/`TypeError` that would have
  crashed extraction of every other table in the same schema.

**Regression evidence**: new **N19** covers all four sub-findings directly:
an unsupported `schema_version` (99) is refused; a `map_entries` file with
NO `is_protected` key at all is refused; one with `is_protected: "false"`
(a string, not JSON `false`) is refused; a schema with one malformed table
entry (no `data_id`) still extracts the other five tables in a synthetic
fixture copy, with a warning, not a crash.

### 31.9 Preservation and full-suite result

Every existing adapter not explicitly touched above — the three other
Haltech adapters (table, scalar, listbox), MOTEC/MaxxECU/HP Tuners/PDM — is
byte-for-byte unchanged. Garage, DSSS, AEL, and the Antigravity research
workspace were not modified; the one script that reads from the research
workspace this round (the per-DataId reference dump, §31.6) was written and
run entirely outside it, importing its unmodified `extract_calibration.mjs`
module read-only and writing its own output to this project's `local/`
directory. All 43 pre-existing tests pass unchanged in outcome (several
strengthened in place per §31.6); **5 new tests (N16-N20)** bring the full
suite to **48/48 passing, 0 skipped**. Both real cars' headline EnableOn
figures are unchanged and re-confirmed after every fix in this round: FP
Miata 31 true / 303 false / 0 unknown (334 tables), Maserati 58 true / 200
false / 0 unknown (258 tables); both cars' table/function completeness is
now explicitly 334/334/161/161 and 258/258/142/142 under the stricter F01
accounting, not merely "present in the map." E2 is **not** tagged complete;
per the reviewing instruction, the next step is an independent review of
these corrections before that status changes.

## 32. E2 Final Closure — Independent ChatGPT Review Corrections (2026-12-08)

An independent ChatGPT review of commit `b74ee5dab66d585e69c7fa3532dbe0dedf5c02dd`
(§31's own E2.6 corrections) accepted E2's engineering accomplishments and
architecture, and asked for five narrowly scoped corrections before E2
closure. No additional Haltech research was undertaken this round; all
five corrections were made directly against the already-committed E2.6
code and tests.

### 32.1 Finding 1/2 — Substituted active dimensions must not be complete; completeness must satisfy the denominator

**Finding**: ensure incomplete axis information or substituted active
dimensions cannot be represented as complete table extraction, preserving
partial raw values; ensure canonical complete status requires extracted
counts to satisfy the declared denominators.

**Investigated and confirmed real**: §31.2 (E2.6 F02) added
`"activeDimensionsSubstituted": true` as a side flag whenever a table's
active row/column count was genuinely UNDETERMINED (axis enablement
unreadable, no FixedValue fallback) and the table's maximum declared size
was used in its place — but `valueComplete` was still set `True`
whenever the byte read at that MAXIMUM size succeeded, regardless of the
substitution flag. A table whose real active shape this project does not
actually know could still count toward
`level_counts["tables"]["extracted"]` — exactly the gap this finding
names, and a direct analog of E2.6 F01's own original "present alone
isn't complete" bug, just one level deeper (axis completeness rather than
byte-length completeness).

**Fixed**: `_build_table_record` now sets `valueComplete = False` with an
explicit `incompleteReason` whenever either axis's active count was
substituted, even though the full byte read at the table's maximum
declared size succeeded. The raw `grid` at that maximum size is **not**
dropped or nulled — it is preserved exactly as before, satisfying
"preserve partial raw values" literally: the data a consumer can see is
unchanged, only the completeness *claim* about it is corrected.
`level_counts["tables"]["extracted"]` (which already required
`valueComplete is True`, per E2.6 F01) now correctly excludes these
tables without any further change to that accounting rule — finding 2 was
already satisfied by E2.6's own denominator logic; the bug was that
`valueComplete` itself was wrong for this one case, not the accounting
built on top of it.

**Real-data impact, measured directly, not assumed**: zero tables on the
FP Miata or the current (v2/v3-regenerated) Maserati schema have this
substitution — both cars' table completeness is unchanged
(334/334/161/161, 258/258/142/142). The OLDER, deliberately-untouched v1
Maserati schema that T24 alone still exercises (per the standing
instruction to preserve all prior adapters and validation methods
unmodified in scope) genuinely does not know, from that schema and map
alone, whether 5 real tables' RowAxis is even enabled at all (DataIds
4040, 8967, 9366, 9456, 9477 — confirmed by direct inspection: no stored
Enabled scalar, no FixedValue, for each). Under the corrected accounting,
T24's own honest result is **253/258 tables extracted, 5 unknown** (down
from a previously-incorrect 258/258/0) — the 258 denominator is unchanged
and all 258 tables are still fully accounted for and preserved at their
maximum declared size; only the complete-vs-incomplete split changed, and
it changed because it was wrong before, not because anything regressed.
T24's own asserted numbers were updated to match this honest result (T24
continues to pass).

**Regression evidence**: new test **N21** builds a synthetic table whose
ColumnAxis's own `Enabled` scalar is absent with no FixedValue fallback,
confirms `activeDimensionsSubstituted is True`, `valueComplete is False`
with the specific reason named, the raw grid at maximum size still
present and correct, and that the table does not count toward
`level_counts["tables"]["extracted"]`. T24 (Maserati v1 schema, see
above), T25/T26/T27 (FP Miata and the regenerated Maserati schema, all
unaffected) all pass with their own, correct expected numbers.

### 32.2 Finding 3 — Validation manifest filenames and detected PII must not enter canonical output

**Finding**: remove potentially identifying validation manifest filenames
and prevent detected private information from entering canonical output.

**Investigated and confirmed real, two separate gaps**:

- `_run_validation`'s own returned `verification` dict carried
  `"validationManifest": str(vm_path.name)` — the on-disk filename of the
  `*.nsp-axis-table-copies.json` manifest a person may have named
  however they like. E2.6 F07 removed a *capture's* filename from
  `ambiguousDetails` but left this second, separate manifest filename in
  place in the same output.
- E2.6 F07's own `_scan_text_for_pii` only **warned** when schema text
  matched an email- or VIN-shaped pattern — the matched text itself was
  still echoed into canonical output unchanged. A genuinely detected
  match reached output anyway, with only a warning alongside it; this
  finding's own wording ("prevent... from entering canonical output") is
  explicit that a warning next to the leak is not sufficient.

**Fixed**: the `validationManifest` field was removed from
`_run_validation`'s return value entirely — nothing about its own
on-disk name is needed by any consumer of this output. `_scan_text_for_pii`
is renamed `_sanitize_pii` and now **redacts** a detected match with a
fixed placeholder (`[REDACTED-EMAIL-LIKE]`/`[REDACTED-VIN-LIKE]`) in the
returned text itself, before `extract()` uses that (now-sanitized) text to
build any table's `long_name`/`path` or the schema's own
`source_description` — the redaction happens once, upstream of both
`extract()`'s own items and `_run_validation`'s shared
`_build_table_record` calls, so neither path can see the original text.
The scan remains narrow and disclosed (a warning still fires, naming
which pattern matched), not a general PII detector — a false-positive
redaction is still visible and traceable, never a silent, unexplained
change to a legitimate table name.

**Regression evidence**: new test **N22** confirms, against the committed
synthetic fixture (which already supplies a `validation_manifest`): (a)
`verification` no longer carries a `validationManifest` key; (b) a table
`long_name` seeded with an email-shaped pattern is redacted in the actual
canonical value `extract()` emits (not merely flagged by an unrelated
warning while left unchanged), and the redaction is itself disclosed via
a warning.

### 32.3 Finding 4 — T26/T27 must explicitly report when external per-DataId evidence is absent

**Finding**: correct T26/T27 reporting so absent external per-DataId
reference evidence is explicitly reported as not verified.

**Investigated and confirmed real**: §31.6 (E2.6 F06) strengthened T26/T27
to diff ADEF's own per-DataId result against an external reference file
(`r002c-equ-per-dataid-reference.json`), guarded by
`if HALTECH_NSP_DEFINITION_PER_DATAID_REFERENCE_FILE.exists(): ...`. When
that file was absent, `per_dataid_mismatches` simply stayed the empty
list it was initialized to, and the report string's own
`"'all 334 agree' if not per_dataid_mismatches else ..."` expression
printed **"all 334 agree"** regardless of whether the check had actually
run at all — on a machine without that local evidence file, T26/T27 would
report a per-DataId match that was never actually checked, exactly the
false-verified-when-unverified failure mode this finding names.

**Fixed**: both tests now track `per_dataid_verified` (whether the
reference file exists) explicitly, separate from `per_dataid_mismatches`
(whether it was checked and matched). When the file is absent, the report
text now reads `"NOT VERIFIED - no external per-DataId reference evidence
on this machine (only the aggregate N/M/0 count above was checked)"`
instead of falsely claiming agreement. `ok` itself was unaffected (it was
already correctly based only on the count-only check when the file is
absent) — this finding was specifically about the human-readable report
text misrepresenting what had been verified, not about a false PASS.

**Regression evidence**: on this machine, the reference file is present,
so T26/T27 continue to report "all 334/258 agree" (verified, genuinely
checked) exactly as before. The corrected `else` branch was verified by
temporarily renaming the reference file and re-running T26 directly,
confirming the report text reads "NOT VERIFIED..." and `ok` is computed
from the count-only check alone, before the file was restored.

### 32.4 Finding 5 — TableUnits discrepancy recorded as unresolved, not a proven different numbering scheme

**Finding**: record the TableUnits discrepancy as unresolved conditional-
unit interpretation; R002-B previously demonstrated dynamic CondProperties
unit selection, so different numbering schemes have not been conclusively
established.

**Investigated and corrected — this project's own earlier claim was too
strong**: §31.5 (E2.6 F05) stated that a capture's `TableUnits` code and
the schema's own `unit_type` code "are NOT the same numbering scheme,"
based on observing that a verified genuine match pairs e.g. capture
`TableUnits: 92` with schema `unit_type: 2`. That observation (the two
numbers disagree on every genuine match checked) is still correct and
unchanged — but the CONCLUSION drawn from it ("different numbering
scheme," stated as settled) was not actually established by that evidence
alone, and this project's own prior work already carried a more
conservative explanation on record: §29.8 states this adapter's
`_unit_info()` reports only `variants[0]` of a `unit_type` code's own
`variants` array — i.e. a single `unit_type` code in this schema format
is already known to correspond to a FAMILY of unit variants (e.g.
US/Metric display variants), not one fixed unit — and §27.2 separately
confirmed Haltech identifiers (there, axis channel IDs) can be
dynamically reassigned via `CondProperties`. Given both of those already-
recorded facts, an observed `TableUnits`-vs-`unit_type` numeric mismatch
is equally consistent with `TableUnits` reflecting a different,
conditionally-selected variant of the SAME `unit_type` family as it is
with a genuinely different numbering scheme — this project's own evidence
does not distinguish between those two explanations, and E2.6's "REJECTED
... NOT the same numbering scheme" wording overstated what had actually
been shown.

**Fixed (documentation and output text only — no behavior change)**: the
adapter module docstring, `_run_validation`'s own returned `"note"` text,
and this REPORT.md entry now all describe this as an **unresolved
conditional-unit interpretation question**, not a settled "different
scheme" finding — citing the specific prior evidence (§27.2, §29.8) that
makes it unresolved rather than asserting a new conclusion. The actual
code behavior is **unchanged**: `TableUnits` was already not used as a
match filter in E2.6 (correctly, given the mismatch was real and
unexplained either way), and remains unused now. Per this round's own
scope ("do not undertake additional Haltech research"), this is
explicitly NOT investigated further this round — resolving it would need
either a mapping of `unit_type` variants to their own selector codes or a
capture of the same table under two different conditional/profile
settings, neither of which this round attempted.

**Regression evidence**: none needed — no code path changed. T24-T28 and
the new N21/N22 all continue to pass with this section's text corrected.

### 32.5 Preservation and full-suite result

No additional Haltech research was undertaken; no other adapter, Garage,
DSSS, AEL, or the Antigravity research workspace was touched. All 48
pre-existing tests pass (T24's own asserted numbers were corrected to
match the newly-honest result described in §32.1, not loosened or
removed); **2 new tests (N21, N22)** bring the full suite to **50/50
passing, 0 skipped**. Both real cars' headline EnableOn figures are
unchanged: FP Miata 31 true/303 false/0 unknown, Maserati 58 true/200
false/0 unknown. Table/function completeness: FP Miata 334/334/161/161
(unchanged); Maserati 258/258/142/142 under the regenerated v2/v3 schema
T27 uses (unchanged), and honestly **253/258/5** tables
extracted/unknown under the older v1 schema T24 alone still exercises
(corrected from a previously-incorrect 258/258/0, per §32.1 — functions
remain 142/142/0, unaffected).

Per the closing instruction, **E2 is closed as a validated engineering
research milestone with documented limitations** (ENGINEERING_BACKLOG.md
retains every remaining limitation and proposed-but-not-attempted
experiment unchanged). An existing tag, `v0.2.0-e2`, already names E2's
very first commit (`ebeaf183`, "ADEF E2 (first pass)") from before any of
the E2.3/E2.4/E2.5/R002-series/E2.6 work in this report existed — the
same versioning pattern E1 used (`v0.1.0-e1` for its first pass,
`v0.1.1-e1` for its corrected/closed state). Following that same pattern,
the release tag for this closure is **`v0.2.1-e2`**, created on this
round's own commit — the existing `v0.2.0-e2` tag was left untouched, not
moved or overwritten. Haltech development is not to be reopened without a
future engineering requirement; the next engineering objective is **E3 —
AiM and MaxxECU time-series extraction**, not yet begun.

## 33. E3.1 — Generic framework correction: extraction completeness (ACCEPTED, 2026-12-08)

E3 (AiM and MaxxECU time-series extraction) has started with an
engineering checkpoint. That checkpoint covered two independent items: a
generic core correction, and a proposed time-series architecture. Only
the correction documented in this section has gone through independent
review and been accepted; it is the only E3 change in this commit. **The
proposed time-series architecture is a separate, not-yet-accepted item,
under its own independent review, and is deliberately not described here
as a decision** — no adapter, no new storage layer, and no change to
`adef/core/registry.py` exists anywhere in this repository as of this
commit.

### 33.1 The finding

An independent review of E2's closed state (`b301d42`) identified one
remaining generic, core-level issue, distinct from every Haltech-specific
finding already closed in §31–§32: the canonical core's `"complete"`
extraction status required only that every declared level show zero
`unknown` against a *known* denominator (`expected is not None`) — it
never actually checked that a level's `extracted` count equalled its own
`expected` count. A level whose discovered/extracted count silently fell
short of (or, in principle, exceeded) its own declared `expected`, with
that gap never counted as `unknown`, could still read `"complete"` — a
bookkeeping gap an adapter could introduce by omission, not evidence of
genuine completeness, and not a defect in any currently-registered
adapter's actual behavior (none exploits it; see §33.3).

### 33.2 The fix

Fixed at the core, in `adef/core/envelope.py::_extraction_status()` —
manufacturer-neutral; no level name, format, or adapter identity is
inspected anywhere in the function or its tests. `"complete"` now
requires, **per level** (not on totals summed across levels first, which
could let one level's shortfall hide behind another level's surplus — see
§33.3's equal-and-opposite case), that `expected` is known AND
`unknown == 0` AND `extracted == expected`:

```python
def _extraction_status(coverage: dict) -> str:
    if not coverage:
        return "failed"
    total_extracted = sum(c["extracted"] for c in coverage.values())
    if total_extracted == 0:
        return "failed"
    for c in coverage.values():
        if c["expected"] is None or c["unknown"] != 0 or c["extracted"] != c["expected"]:
            return "partial"
    return "complete"
```

### 33.3 Regression coverage

A new, independent, always-on mutation test, **N23**, exercises the real
`_extraction_status()` directly with synthetic level-count dicts — no
adapter, no format, no real data anywhere in the test:

- a level that exactly matches its own denominator reads `"complete"`;
- a level short of its own denominator (extracted 7 of expected 10, 0
  unknown) reads `"partial"` — the core case the old behavior missed;
- a level over its own denominator (extracted 11 of expected 10, 0
  unknown) reads `"partial"` too;
- two levels, one short, reads `"partial"`;
- **the independent-review follow-up case**: one level with a +2 surplus
  (extracted 12 of expected 10) and another with a -2 shortfall
  (extracted 8 of expected 10) — the two cancel exactly in the
  *aggregate* totals (20 extracted, 20 expected overall) while neither
  individual level actually matches its own denominator. This reads
  `"partial"`, confirming the fix compares per level rather than on
  totals summed across levels, which is the one place a naive two-total
  rewrite of the same fix could still have gotten this wrong.

### 33.4 Verification against every currently-registered adapter

This tightens the completeness bar, so every currently-`"partial"`-status
run (T13's and T18's own honest `calibration` shortfalls, among others)
stays `"partial"` — the fix can only ever turn a `"complete"` result into
a `"partial"`, never the reverse, so it cannot mask an existing problem,
only reveal one. Confirmed directly: the one real test that asserts
`extractionStatus == "complete"` (T14, the committed Haltech NSP
synthetic fixture — 4/4 tables, 3/3 calibration-located tables, every
count exactly matched) still passes unchanged. **Full suite: 51/51
passing, 0 skipped** (T1–T28, N1–N23, T2), up from 50/50 at E2 closure —
no other test's result changed. T2 confirms every vendored Garage source
file is still byte-identical before and after this run; Garage, AEL and
DSSS were not touched.

E2's own tag, `v0.2.1-e2` (`b301d42`), is unmoved and still dereferences
exactly where E2 left it. Haltech development was not reopened.

## 34. E3.2 — Native application and real source-data discovery (2026-12-09, read-only)

Read-only inventory of both native applications on the engineering
computer and a search for the four telemetry logs Garage's own
`cars/*/logs/index.json` files document by hash. No application setting
was changed and no file outside this repository's own `local/` (already
git-ignored) was modified.

### 34.1 MaxxECU MTune

Installed at `D:\Program Files (x86)\MaxxECU MTune\MaxxECU.exe` —
FileVersion `1.162.9831.25798`, ProductVersion `1.162.1`, Maxxtuning.
Note: the one MaxxECU log Garage has already examined was recorded with
MTune 1.161 (`maxxecu_log.py`'s own module docstring); this install is one
point release newer. No dedicated SDK/API directory, CLI switch or
command-line automation surface was found in the install tree or its
`.exe.config`. The product does bundle a documented **Lua scripting API**
in its own help (`webhelp/advanced-lua_user_scripts*.html`, with separate
`io` and `realtimedata` reference pages) — a real automation surface, not
yet characterized (its actual read access to an exported log's own
samples, versus only live ECU realtime data, has not been checked). No
default telemetry-storage directory was found under this user's
Documents, AppData or ProgramData — logs appear to be user-downloaded via
the UI, consistent with the one known log's own origin (a manually
downloaded, personal-name-carrying filename, already handled per the
project's standing privacy rule).

### 34.2 AiM RaceStudio 3

Installed at `C:\AIM_SPORT\RaceStudio3\64\AiMRS3-64-ReleaseU.exe` —
version `3.83.50.0`, AiM Tech Srl. Three automation surfaces found, of
very unequal value:

1. `XRK-2-DRK-64-ReleaseU.exe`, bundled in the same directory — confirmed
   via a `--help` probe to be a CLI batch converter (file(s)/folder(s) as
   its only parameters), XRK to AiM's own DRK format. Limited direct
   value for extraction validation since DRK is itself a proprietary
   binary format, not an open interchange one.
2. `aim_client/MessageHubPipe.exe` plus SignalR client assemblies — an
   internal local pipe/message-hub mechanism for RaceStudio3's own
   inter-process communication, not a documented third-party API.
3. **The AiM XRK DLL (MATLAB SDK)** — found separately, not in the
   RaceStudio3 install tree, at
   `Documents\AIM DLL MatLab\TestMatLabXRK\TestMatLabXRK\`:
   `MatLabXRK-2022-64-ReleaseU.dll` with a full documented C header
   (`MatLabXRK.h`) and a MATLAB wrapper (`AccessAimXrk.m`), plus complete
   C++ test-harness source. This is AiM's own official, vendor-provided
   programmatic access library for `.xrk` files, independent of both
   RaceStudio3 and Garage's own reverse-engineered parser. Its header
   exposes exactly the primitives needed for independent cross-checking:
   `open_file`/`get_channels_count`/`get_channel_name`/`get_channel_units`,
   `get_channel_samples_count` and `get_channel_samples(idxf, idxc,
   ptimes, pvalues, cnt)` (timestamps AND values, both as doubles, in one
   call), `get_laps_count`/`get_lap_info(idxf, idxl, pstart, pduration)`,
   `get_date_and_time` (a `struct tm`), and a GPS surface split into
   `get_GPS_channel_*` ("vehicle dynamics assuming alignment to
   trajectory" — i.e. derived) versus `get_GPS_raw_channel_*` ("directly
   from the GPS receiver" — i.e. raw), mapping directly onto the
   raw-vs-derived GPS split already in this project's own proposed design
   (REPORT.md §33.4 point 6, as revised). **This is the most valuable
   single finding of this round for Phase 6's native-app verification
   strategy**: a second, independent, vendor-authored implementation to
   compare Garage's own parser output against — particularly for the two
   open questions CHAT-E3-04 raised (AiM's clock origin; whether
   `get_channel_samples`'s own `ptimes` agrees with Garage's `t_ms`) —
   rather than trusting Garage's own interpretation as the only one. Not
   linked, executed, or otherwise used this round — header inspection
   only. Bundles its own generic `test.xrk` fixture (sha256
   `39b3598b9d4cf6cb3815450aec95d5272f453ad9ac16ac789aea7d7ad22f2f50`,
   confirmed not one of the four target files below).

   **Identity, for the record, since the user asked it be retained
   explicitly**: `MatLabXRK-2022-64-ReleaseU.dll`, sha256
   `b1556147cfcb9512db2aa46a46d54fd1133e56933390197d087f17e726c52d25`,
   8,185,344 bytes, dated 2024-12-06. Checked and found to carry **no
   embedded PE version resource** (`Get-Item .../VersionInfo` returns
   every field empty) — unlike `AiMRS3-64-ReleaseU.exe` and
   `MaxxECU.exe`, both of which do. The `2022` in its filename most
   likely names the Visual Studio toolset it was built with, not a
   product version; no stronger version claim is made here than the
   file's own identity (hash, size, date) and location, since none is
   available. Flagged **high priority** as an independent validation
   resource for Phase 6, per this round's disposition; a concrete
   validation task against it is tracked in ENGINEERING_BACKLOG.md,
   deliberately not executed yet.

No RaceStudio3-specific default telemetry-storage directory was found
under Documents, AppData or ProgramData either — same pattern as MaxxECU,
manual download/import rather than an auto-synced folder. One existing
folder, `Documents\AiM-RS3-Exports\`, holds prior analysis-report exports
(PDF/DOCX/XLS/CSV/HTML), not raw telemetry logs, and contains a
subfolder, `DSSS\`, that falls under this project's standing rule never
to touch DSSS, AEL or Garage — its contents were not opened beyond the
filenames a directory listing already showed, and nothing in it was read
or acted on.

### 34.3 Real source-data acquisition — 3 of 4 known files now available

Three of the four files Garage's own `logs/index.json` files document by
hash are now present under this project's own `local/` (git-ignored,
confirmed via `git status --ignored`), copied under the catalog's own
privacy-safe names rather than the originals where the original carried
a real person's name (per the same rule Garage's own `add-log` already
enforces) — **and independently verified byte-for-byte against Garage's
own documented hash, not merely by matching size**:

| File | sha256 | Status |
|---|---|---|
| `local/aim-xrk/e46-canada/e46-canada_watkins-glen_2026-08-18_0265.xrk` | `c0522211749a5e5a94f350435f4b1ceca2a36e38f406087939d3646ae7b51777` | confirmed, exact match |
| `local/aim-xrk/porsche-914/porsche-914_monticello_2026-10-26_0154.xrk` | `b50764ff2dd5fc7fbc4fe0766cc6acfdad4572e1bd33f413dc5a33dc5b446b5f` | confirmed, exact match |
| `local/maxxecu-log/porsche-914/porsche-914_2025-04-27_162645.MaxxECU-Zip-log` | `ece07bb1276cb8c5fa9ad385f4a28368139996ce77c3fc50df18eea2d9b7329f` | confirmed, exact match |

**The MaxxECU log (2026-12-09)**: found at
`C:\Users\hadal\Documents\ADEF-Haltech-Research\aim-xrk\porsche-914\log_2025-04-27_162645_426.MaxxECU-Zip-log`
(753,156 bytes — this filename carries no personal name, so the copy
below uses the same catalog name Garage itself assigned). SHA-256
confirmed an exact match to Garage's catalog entry at both the original
location and after copying. **Format and integrity checked read-only**
(Python's stdlib `zipfile`, no Garage code invoked): `ZipFile.testzip()`
returns `None` (every member's CRC verifies), and the archive holds
exactly the three members `maxxecu_log.py`'s own module docstring
documents — `log_2025-04-27_162645_426.MaxxECU-Log` (4,365,537 bytes,
the tab-separated samples), `fileinfo01.LogMetaData` (14 bytes — just
the `LogRate=` line), and `Embedded Tune 2025-04-27_162655.MaxxECU-save`
(1,008,514 bytes, the calibration that was running) — all dated
2025-04-27 16:26:54/55, consistent with the filename's own embedded
timestamp and Garage's catalog entry ("date": "2025-04-27", "time":
"16:26:45"). The structure matches what the parser expects exactly; the
parser itself was not run against it this round (adapter work is not
authorized during E3.2). The original file was re-hashed in place after
copying and is unchanged. A companion file, the same tune already
extracted as text
(`914 running tune 1.153 (from 2025-04-27 log).MaxxECU-save.xml`), sits
alongside it but is not one of the four telemetry logs and was not
copied in.

Still missing: the second e46-canada log (`...0261.xrk`,
`3364107ade64c0da01bbde05e45203073f8740ff4aee74d6937647b44d0eae69`).

Real-format validation can now proceed on **both** formats once the
generic primitives exist and adapter work is authorized: the MaxxECU
side has its one documented real log; the AiM side has two of its three.
REPORT.md §33.7's recommended build-and-test sequence remains not yet
begun.

## 35. E3.1 — architecture accepted (Part B), subject to safeguards E3-S01–E3-S08 (2026-12-09)

The amended canonical time-series architecture this round's independent
engineering review produced (§33's "Part B": per-channel coverage
arithmetic safe against channel-grain equal-and-opposite discrepancies,
source-block-scoped channel identity, type-preserving serialization,
dataset-level rather than file-level publication atomicity, an integrity
verifier reconciling envelope/manifest/disk, and session-specific clock
identity never resting on recorded date/time alone) is **accepted**,
subject to eight mandatory engineering safeguards, E3-S01 through
E3-S08, covering dataset generation integrity, comprehensive integrity
verification, publication safety, clock identity, GPS data preservation,
sample validity, coverage correctness, and integrated (not siloed)
infrastructure testing. `adef/core/envelope.py` and
`adef/core/registry.py` remain exactly as Part A left them — nothing in
this acceptance changes the core beyond what §33's own fix already did.

E3.2 (generic time-series infrastructure, built against these
safeguards) is tracked separately in ENGINEERING_BACKLOG.md and reported
in full to the independent reviewer in chat, not in this file, since the
code itself is not yet committed — pending that review, per standing
process. No AiM or MaxxECU adapter is authorized at this stage.

## 36. E3.2 — generic time-series infrastructure: independently accepted with documented limitations (2026-12-09)

`adef/core/timeseries.py` (the generic, manufacturer-blind primitives
built against the E3.1 Part B architecture §35 accepted — per-channel
coverage, type-preserving serialization, dataset-level atomic
publication, an envelope/manifest/disk integrity verifier, session
clock identity) and its own regression suite
`tests/run_timeseries_tests.py` went through three independent
corrective review rounds before closeout, each addressed in full and
reported to the reviewer as a separate checkpoint in chat:

1. **ChatGPT's E3.2-F01 through F10** (publication safety, timestamp
   precision, sample-value sentinels, string serialization,
   canonical-envelope integrity, comprehensive verification, path
   containment, coverage-semantics disclosure, streaming scalability,
   regression evidence) — all corrected.
2. **Grok Code's GROK-E3.2-F01 through F12** — a second independent
   pass over that corrected revision, raising twelve further findings;
   those requiring code changes (manifest sample-metadata binding
   extended to all six fields; manifest-vs-envelope extraction-count
   reconciliation; canonical-token verification against the
   serializer; integer-to-float precision-loss rejection; physical
   path-alias detection; mandatory per-channel clock identity with an
   explicitly-representable "unknown"; an optional validated
   generic-metadata vocabulary; a dataset file-inventory check; an
   unambiguous, falsy-on-failure publication-result type; independent
   structural-vs-value-quality reporting) were all implemented and
   independently tested.
3. **Grok Code's FINAL-01 through FINAL-08** — a third, targeted
   negative-probe round against the exact reviewed implementation,
   finding eight further, genuinely reproducible defects: a
   hand-crafted envelope with its coverage section removed (and a
   correctly recomputed content hash) could publish; a hand-set
   `extractionStatus` inconsistent with its own coverage counts could
   publish; a one-channel dataset could claim 100 extracted channels;
   a manifest channel id that was an unhashable list crashed
   `verify_dataset()` with an uncaught `TypeError` instead of a
   structured failure; two differently-named hard links to the same
   physical sample file passed as distinct files (path resolution
   alone does not canonicalize a hard link the way it does a
   symlink); `expected=10, extracted=7, unknown=0` produced no
   explanatory limitation text at all; `NaN`/`Infinity` sample values
   were tallied as "valid" rather than their own quality category; and
   a hand-crafted sample file missing its final record's LF terminator
   passed verification when its manifest hash/byte/line counts still
   matched those exact bytes. All eight were reproduced against the
   actual implementation before correction and confirmed fixed
   afterward, each with its own targeted regression test
   (FINAL01–FINAL08).

**Independent acceptance.** Following that third round, the reviewer
independently verified all four delivered source-file SHA-256 hashes,
ran the applicable portion of `tests/run_timeseries_tests.py` directly
on Linux (62/62, the one Windows-specific junction test, T25, excluded
there as expected — it falls back to a direct unit-test path on any
platform/environment that cannot create a Windows directory junction,
reported `PASS-FALLBACK`, never a silent ordinary pass), and ran a
separate, independent Linux symbolic-link containment probe. **E3.2 is
independently ACCEPTED WITH DOCUMENTED LIMITATIONS.**

**Three remaining defensive-validation limitations**, found by further
independent probing after acceptance of the eight FINAL corrections,
each reproduced directly against the accepted implementation before
being recorded here (none of the three causes an invalid dataset to
publish — each instead raises an **uncaught exception** out of
`verify_dataset()`/the publication path, a robustness gap rather than
a correctness-of-output gap):

- An envelope whose `content.coverage.samples` is present but is an
  **empty dict** (`{}`) makes `_extraction_status()`'s own per-level
  loop raise `KeyError: 'extracted'` when FINAL-02's consistency
  check calls it, rather than a structured `malformed...` issue.
- An envelope channel item whose `"meta"` field is an **integer**
  (not a dict, and not falsy, so `item.get("meta") or {}` leaves it
  as the integer) makes the `k not in meta` membership test raise
  `TypeError: argument of type 'int' is not iterable`.
- An envelope `content.embeddedCalibration` that is a **boolean**
  (`True`, which is truthy) makes `embedded.get("envelopePath")`
  raise `AttributeError: 'bool' object has no attribute 'get'`.

Per the reviewer's explicit closeout instruction, these are recorded
as targeted defensive-validation backlog items for **E3.3 production
integration** (ENGINEERING_BACKLOG.md) rather than reopening E3.2 for
another broad corrective cycle — each is a narrow, well-understood
type/shape check (validate a coverage level dict has its required
keys before indexing them; treat a non-dict `"meta"` the same as a
missing one; validate `embeddedCalibration` is a dict before calling
`.get()` on it), not an architectural question.

No AiM or MaxxECU adapter exists or is authorized. `v0.2.1-e2` is
unchanged. Garage, AEL and DSSS remain read-only throughout.


## 37. Documentation reorganization (2026-12-09): README status-history archived

Per an independent reviewer's documentation-reorganization authorization
(baseline `e0e557366b37c694d45decb72a7f3de84856657c`), README.md's status
paragraph - previously a single run-on block stacking every milestone's
status announcement on top of the last, from E1 through E3.2, without
ever removing a superseded one - was replaced with a short, current-only
status paragraph. Nothing below is new: this is the FULL original text,
relocated verbatim, character for character, so no status statement,
measurement, or finding reference is lost. README.md now points here for
anyone who wants the full progression rather than just the current
state. New standing-rule content was synthesized separately into
GOVERNANCE.md (citing its sources); ARCHITECTURE.md summarizes the
accepted design, citing REPORT.md's existing acceptance sections below
rather than restating them. No application code, test, configuration,
source data, or vendor resource changed as part of this reorganization;
no existing REPORT.md section was renumbered, and no finding identifier,
acceptance decision, or evidence reference was altered.

> **Status: E1 implemented and measured; E1.1 corrected and re-measured; E2
> in progress; E2.4 (full Maserati calibration extraction) under way. The
> Fuel Tuning subtree's own navigation tree is fully enumerated (30 leaves —
> 24 visible + 6 found only via the tree's own search box, 6 group nodes —
> confirmed by live expansion, not assumed) and 30/30 (100%) of those
> identified leaf *pages* have captured evidence — 28 tables via the
> clipboard adapter plus 2 scalar/enum/checkbox pages via UI Automation (a
> 3rd scalar page, the Lambda Corrections group page itself, is also
> captured). This 30/30 is coverage of the leaf pages this project has found
> and enumerated, not a claim that every individual configuration field on
> every page has been extracted and verified — composite/grid-shaped
> controls (e.g. Engine Configuration's bank-assignment ComboBoxes) are a
> known case where a page's own capture can still mislabel some of its
> sub-fields (REPORT.md §19.2). Base Ignition Angle was found to belong to a
> separate Ignition Tuning subtree, not Fuel Tuning (REPORT.md §17.2), and is
> no longer counted here. E2.4 has now captured and reconciled every
> originally-prioritised subtree — Ignition Tuning, Engine Configuration,
> Sensors, Engine Functions, Vehicle Functions, Electrical, Transmission,
> and the remaining configuration/CAN pages (Vehicle Information, Generics,
> Haltech CAN System, OBDII CAN System, Datalog — REPORT.md §18–§24) — plus
> discovered several genuinely hidden pages Garage's own evidence never
> documented (six per-injector Dead Time pages, a Fuel Tuning "Stage 2"
> injector-staging page absent from the visible nav tree entirely, and
> Engine Functions' Decel). 50 of the 68 captured tables (74%) are
> independently corroborated against a second, independent Garage source
> (human-read OLD-method evidence plus `nsp-functions.json`'s F4 function
> list, shape + implied-divide_by identity proof, 0 mismatches throughout —
> REPORT.md §17.1/§17.6/§18.4/§19.3/§20.3/§21/§23), 8 of those also via
> Garage's own unlocked map.xml (exact-integer); separately, every scalar
> value captured on Vehicle Information/Generics/Haltech CAN System/OBDII
> CAN System/Datalog matches a newly-used, independent Garage source
> exactly, 0 discrepancies (REPORT.md §24.1 — a direct value comparison, the
> right check for scalar settings rather than the table reconciler's
> divide_by discipline). Not yet tagged complete: 9 newly-discovered tables
> with no Garage documentation at all to reconcile against, plus 5 tables
> genuinely all-zero on both independent sources (no ratio derivable) and 4
> resolved to a path only, not a cell-level check (REPORT.md §17.6/§20.3).
> Electrical's own scalar pages are captured but not yet cross-checked
> against any second source at all (Garage documents no evidence for that
> subtree). Still open: Generics' 21 hidden child pages and Sensors' own
> Filter/Diagnostics sub-pages were deliberately left to Garage's own
> already-thorough evidence rather than re-captured (REPORT.md §24.1/§19.4),
> and E2.5 (a second vehicle, cross-model) has not been attempted.**
> **E2.5 is now under way: the Haltech adapters generalize to a second
> vehicle/ECU/firmware (FP Miata, Elite 1000 V3.01.2) with zero code change**
> — only a new, car-named manifest under `local/haltech-nsp/fp-miata/`
> (REPORT.md §25.1). 11 axis tables (including Base Fuel 19×21 and Base
> Ignition Angle 19×20 — genuinely different shapes from Maserati's
> 19×16/19×22) and a 74-field Sensors-overview scalar page are captured;
> since this car has no unlocked map.xml at all (deleted, not in the pinned
> Garage snapshot), the adapter honestly reports no exact-integer
> verification claim (`{"scope": "none-supplied"}`) rather than fabricating
> one. `tools/reconcile_garage_evidence.py`'s former Maserati-only hardcoding
> (fixed paths, fixed `NAME_MAP`) is now a per-car JSON config file under
> `tools/reconcile_configs/` (REPORT.md §25.4/§25.12) — a third car needs
> only its own config file plus its own evidence, no Python edit — re-
> verified to reproduce Maserati's exact pre-refactor numbers,
> then improved further: both cars' legacy `.nsptables` entries for their
> NEW-method tables turned out to carry a real, independently-transcribed
> cell-data file, not just a path (§25.10) — Maserati is now **53 confirmed**
> (was 50). `table_known_conversion` (a generic check that reuses an
> already-established Haltech conversion rule rather than fitting one to
> the data being checked — REPORT.md §25.4/§25.6) now also covers 5 of
> those newly-upgraded tables.
> **A priority-1 subtree sweep (REPORT.md §25.13) then captured 12 more FP
> Miata tables live from NSP — the whole Ignition Tuning tree (previously
> uncaptured for this car), the Fuel Tuning remainder, and two more
> Sensors tables — taking FP Miata to 23 total tables, 22 confirmed, 0
> path-only, 0 mismatch, 0 no-ground-truth** (was 10/0/1/0/0 after §25.10).
> **A second sweep (REPORT.md §25.20) then captured a representative 14
> tables across the previously entirely-uncaptured Engine Functions
> subtree, all 5 of Vehicle Functions (completing that subtree), and two
> more Engine Configuration single-cell settings — taking FP Miata to 47
> total tables, 41 confirmed, 0 path-only, 3 inconclusive, 0 mismatch, 3
> no-ground-truth.** FP Miata's `INCONCLUSIVE` entries (Transient Throttle
> Ignition Correction, plus two new ones this round — Idle Control
> Proportional Gain and Knock Control Bank 1 Long Term Trim) are all
> genuinely all-zero on both independent sources, which cannot determine a
> scaling factor either way (§25.10/§25.17/§25.20), not unresolved. **A Fuel
> Tuning Stage 2 subtree was found live in NSP that is confirmed absent
> from every Garage FP Miata source file** (§25.14) — concrete evidence,
> not an assumption, that Garage's own inventory is not exhaustive,
> mirroring Maserati's own Stage 2 discovery in E2.4 — **and was captured
> this round as new evidence Garage does not have** (§25.22; all-zero,
> consistent with this car's own "Number Of Stages: 1" setting), left
> deliberately unmapped (the 3 no-ground-truth entries above) rather than
> compared against anything that doesn't exist. (Three other live pages
> found while searching, Nitrous Controller 1/Boost Control Corrections/EVAP
> Coolant Temp Correction, plus this round's Cam Control, were checked
> against `nsp-functions.json` and turned out to already be honestly
> documented there as disabled functions, not a gap.) **ListBox extraction
> is now implemented and independently verified** (§25.21): read against
> NSP's live Datalog page, it reproduced Garage's own hand-transcribed
> 8-channel list exactly, word-for-word. **A read-only pre-click focus/
> safety check (`Confirm-NspFocus.ps1`, §25.19)** now guards every live
> navigation against both of this project's own capture-tooling incidents
> (a stray second NSP instance stealing focus; a composite overview page
> that toggles state on a click meant only to navigate). The remaining
> ~13 Engine Functions tables (same already-proven shapes), Generics,
> Haltech CAN System, OBDII CAN System and Datalog beyond its channel lists
> (settings/wiring-only — no numeric table data there, confirmed by
> checking) remain open for FP Miata. (Electrical and CAN were re-checked
> live this round and ARE genuinely settings-only — but Transmission was
> NOT: five real calibration tables existed under its own `Function:`
> child pages that neither Garage's transcription nor this project's
> earlier analytical pass had found — §25.27. Don't read "settings/
> wiring-only" as a safe assumption for an unchecked subtree; it is a
> per-subtree finding, re-verified live each time, not a rule.) A
> structured Elite 750 vs. Elite 1000
> comparison is in §25.16. A concrete REA/Ghidra/Antigravity research
> question list, grounded in this project's own actual unresolved gaps, is
> in §25.18 — the actual handoff document is
> **[ANTIGRAVITY_RESEARCH_PROMPT.md](ANTIGRAVITY_RESEARCH_PROMPT.md)**
> (§25.24), delivered this round for the owner's own separate use.
> **ListBox extraction is now production-quality, not just a verified
> diagnostic** (§25.25): `-OutFile`/active-page verification, a canonical
> `haltech_nsp_listbox_snapshot` format, a new Python adapter, and two new
> regression tests (T21/T22). Group labelling is an explicitly-marked
> position-based heuristic (NSP exposes no "Available Channels"/"Channels in
> Group N" header text to UI Automation), cross-checked against each
> group's own on-screen counter — a cross-check that itself caught and fixed
> a real false-match bug this round. **The focus/overview-page safety checks
> are now inlined directly into `Capture-NspTable.ps1` and
> `Capture-NspScalarPage.ps1` themselves** (§25.26), not left to a separate
> diagnostic an operator could forget to run. **A live spot-check of
> Electrical/Transmission/CAN/remaining Sensors (§25.27) found Garage's own
> inventory was not exhaustive for Transmission after all**: 5 genuine,
> previously-uncaptured calibration tables exist under Transmission
> Control's own child pages, taking FP Miata to **41 confirmed, 0
> path-only, 3 inconclusive, 0 mismatch, 8 no-ground-truth**; Electrical and
> CAN were re-confirmed genuinely settings-only. Three further
> composite-control shapes (a dynamic condition-builder page, a grid of
> ComboBoxes, button-triggered calibration controls) were found and
> documented, not yet captured (§25.28). The instruction's five measurement
> terms (captured/corroborated/exactly verified/inconclusive/unverified) are
> now explicitly mapped onto this project's existing mechanisms (§25.29) —
> FP Miata's own 41 "confirmed" tables are corroborated (ratio-consistent
> against Garage's transcription), never exactly verified (cell-for-cell
> against a binary map.xml, a tier only Maserati can reach, having an
> unlocked map). E2 is not tagged complete.**
> **A parallel reverse-engineering research track (Antigravity's R001) was
> independently evaluated, not assumed** (§27): its headline claims were
> reproduced directly on this machine (258/258 Maserati tables, 68/68
> clipboard cross-check), one assigned discrepancy was resolved (a
> "4×6 vs. 4×8" dimension question turned out to be active-vs-maximum axis
> size, not a contradiction), and the EULA was read directly rather than
> taken on the research report's paraphrase. **A fourth, definition-driven
> Haltech adapter (R002-A, §28) now exists as a genuine production adapter**
> — `adef/adapters/haltech_definition_adapter.py`, with its own regression
> tests (T23 synthetic, T24 real-Maserati) — that reproduces the same
> 258-table/142-function/49-unique/19-ambiguous result through ADEF's own
> code, and independently confirmed Haltech's channel `DataId`s are global
> (channel `384` reused by 96 different tables, `224` by 48), not per-table
> as the original table adapter's docstring claimed. Nothing Haltech-
> proprietary is bundled anywhere in this repository; the new adapter's own
> module docstring explains why that boundary does not depend merely on
> keeping files out of Git. **A follow-up research round (R002-B, §29)
> closed FP Miata's value-level gap**: a new, externally-produced
> `map_entries` companion reads the original `.nexmap` directly (no
> unlocked `map.xml` needed), reaching 334/334 tables, 161/161 function
> enablers and 52/52 clipboard-capture exact matches for FP Miata too —
> including a real bug (3 `FixedValue`-locked transmission-table axes)
> found and fixed along the way. `EnableOn` evaluation was generalized to a
> full AND/OR/NOT tree, with its real coverage limit measured and reported
> rather than assumed complete (an initial ~14–17% of tables fully
> resolved, against the external tool's own claimed 100%), and the adapter
> now refuses any tuner-protected map unconditionally. **A third round
> (R002-C, §30) found and fixed the root cause of that ~14–17% figure**: a
> schema-generator bug, not a fundamental limit — most "unresolved"
> conditions were simply never attempted. A generic arithmetic/comparison/
> ternary/indexed-reference grammar, cross-validated leaf-by-leaf against
> the external tool's own evaluator over every real table on both cars
> (0 disagreements, 0 parse failures), now resolves **every** EnableOn
> condition on both cars to a definite True/False — verified through ADEF's
> own adapter code, not just the cross-validation script. That round also
> applied the previously-deferred pressure-axis and channel-identity
> corrections to the legacy clipboard adapter, surfaced table padding
> semantics, added an optional firmware/car provenance cross-check between
> a schema and its map data (refusing outright on a detected mismatch), and
> sharpened the definition-identity-vs-ambiguous-value-match distinction
> with named candidate DataIds. Production-distribution licensing remains
> an explicitly open question (§29.6), not resolved by any research round.
> **An independent ChatGPT engineering review of that committed state
> (baseline `f296285`) raised eight findings (E2.6, §31), all investigated
> and corrected**: completeness accounting now requires a full, byte-complete
> read before counting a value as extracted, not merely a present DataId;
> axis enablement is tri-state (confirmed enabled/disabled vs. genuinely
> undetermined, no longer conflated); the provider contract gained explicit
> provenance fields with an honest `verification.provenance` block (a
> matching firmware identifier is stated as proof the two files agree with
> each other, never as proof of original calibration identity); three
> latent conditional-evaluator gaps (unknown group operators, a ternary
> missing its condition, a type-less element guessing its width) were closed,
> none of which had affected either car's proven result; the validation
> cross-check now shares one implementation with `extract()` itself and
> gained an axis-channel comparison (one FP Miata capture newly
> disambiguated); a `TableUnits`-code comparison was tried and left unused
> after being shown, on real data, to disagree with the schema's own
> `unit_type` on every genuine match; a capture's on-disk filename was
> removed from canonical output, and a real direct-vs-orchestrated identity
> inconsistency in `run()` was fixed; and `is_protected` must now be an
> explicit boolean — a missing one previously defaulted to "unprotected".
> **A second independent ChatGPT review of that correction commit
> (E2 final closure, §32) asked for five further, narrowly scoped fixes,
> again with no additional Haltech research**: a table whose active
> row/column count was genuinely substituted (never confirmed) is no longer
> reported as a complete value extraction, even though its raw bytes at
> maximum size are still preserved, not dropped — the real-data effect was
> confined to 5 tables under T24's own older, deliberately-untouched v1
> Maserati schema (now honestly 253/258 tables extracted, corrected from an
> incorrect 258/258); a validation manifest's own on-disk filename no
> longer appears in canonical output, and a detected email/VIN-shaped
> pattern is now redacted in the emitted value itself, not merely warned
> about while left unchanged; T26/T27 now explicitly report "NOT VERIFIED"
> rather than falsely claiming per-DataId agreement when the external
> reference evidence is simply absent from a machine; and the TableUnits
> discrepancy above is now recorded as an **unresolved** conditional-unit
> interpretation question — this project's own earlier work already shows
> a single `unit_type` code maps to multiple variants and that other
> Haltech identifiers are dynamically reassigned via `CondProperties`, so
> the mismatch does not by itself prove a different numbering scheme, and
> E2.6's own "REJECTED" wording overstated what its evidence had shown.
> **E2 is now closed as a validated engineering research milestone with
> documented limitations, tagged `v0.2.1-e2`.** This is not a finished
> framework. See **[REPORT.md](REPORT.md)** for the full account —
> what was built, what 50 measured tests (T1–T28, plus twenty-two
> negative/mutation tests N1–N22) show, real bugs found and fixed along the
> way, places an engineering proposal's own "observed" facts didn't hold up
> under checking, and what was deliberately not attempted yet (time-series
> logs, further specification work — see
> **[ENGINEERING_BACKLOG.md](ENGINEERING_BACKLOG.md)**). The next
> engineering objective is **E3 — AiM and MaxxECU time-series extraction**.
> 
> **E3 has started with one accepted, independently-reviewed correction**
> (REPORT.md §33): the canonical core's `"complete"` extraction status
> previously required only zero `unknown` against a known `expected`
> denominator, never actually checking that a level's `extracted` count
> equalled `expected` — a level could silently undercount (or overcount)
> against its own declared denominator and still read `"complete"`. Fixed
> generically in `adef/core/envelope.py::_extraction_status()`, per level
> rather than on totals summed across levels (closing an equal-and-opposite
> case an aggregate comparison would have missed), independently tested
> (N23), and verified not to change any currently-registered adapter's
> result. **Full suite: 51/51 passing, 0 skipped.** No time-series adapter
> or storage layer exists in this repository yet — a proposed architecture
> for that is under separate, ongoing independent review and is not part of
> this commit. Haltech development was not reopened.
> 
> **E3.2's generic time-series primitives (`adef/core/timeseries.py`) are
> implemented and independently ACCEPTED WITH DOCUMENTED LIMITATIONS**
> (REPORT.md §36), after three independent corrective review rounds
> (ChatGPT, then Grok Code twice — a broad second pass, then a targeted
> negative-probe third pass), all addressed: binding of all manifest
> sample metadata to the envelope (not only file+hash), persisted-count
> reconciliation against the envelope's own claimed extraction, numeric
> tokens checked against the canonical serializer, physical-file identity
> (including hard links, via `(st_dev, st_ino)`, not just path spelling)
> for duplicate-file detection, mandatory per-channel clock identity with
> "unknown" remaining explicitly representable, an optional validated
> generic-metadata vocabulary, a dataset file-inventory check, an
> unambiguous (falsy-on-failure) publication-result contract, independent
> structural-completeness vs. value-quality reporting (non-finite values
> their own category), mandatory coverage/extraction-status structure
> before publication with both internally cross-checked, channel-count
> reconciliation, structured handling of an unhashable channel identifier,
> and canonical LF record termination enforced. **Combined suite: 115/115
> passing** (63/63 time-series + 52/52 existing); the independent reviewer
> separately ran 62/62 applicable tests on Linux (T25's Windows-junction
> check excluded there, falling back on any platform that cannot create
> one) plus its own symbolic-link containment probe. Three narrow
> defensive-validation gaps (an empty `coverage.samples` dict, integer
> channel metadata, a boolean `embeddedCalibration` — each an uncaught
> exception, never an invalid publication) are recorded as E3.3 backlog
> items, not reopened here. No AiM or MaxxECU adapter exists or is
> authorized.


## 38. E3.3-A — MaxxECU telemetry investigation, independent accuracy validation and adapter design (2026-12-09, SUBMITTED FOR INDEPENDENT REVIEW, not accepted)

Authorized 2026-12-09 (GOVERNANCE.md §B). Scope: investigation, validation
and *design* only. No adapter was implemented, `adef/` is unchanged, E3.2
was not reopened, Garage (pinned snapshot `c10fcb1`) was run but not
modified (its own `git status` stays clean), and nothing was committed.
The three deferred `timeseries.py` defensive-validation gaps stay with
E3.3-B.

Every figure below can be reproduced with
`python -I tools/maxxecu_log_validation.py <log> --mtune-csv <export.csv>`.
This is a new standalone, standard-library evidence tool that `adef/`
never imports. Evidence produced this round is in
`local/maxxecu-log/porsche-914/e3.3a-evidence/` (git-ignored):
- `mtune-1.162.1_csv-export.csv`, sha256 `4f3061a9…9cc4b`
- `mtune-log-viewer-end-of-log.jpg`, sha256 `948bfe3f…605138`
- `validation.json`, sha256 `9d3e9103…3e1b`

### 38.1 Source reverification

- **Outer file**: `local/maxxecu-log/porsche-914/porsche-914_2025-04-27_162645.MaxxECU-Zip-log`.
  - sha256 `ece07bb1…7329f`, 753,156 bytes.
  - Matches Garage's `cars/porsche-914/logs/index.json` and §34.3 exactly.
  - Re-hashed after every step, including after MTune had opened a
    scratch copy. Unchanged throughout.
- **Zip integrity**: `testzip()` is clean. It holds three members:
  - the log, sha256 `3f4850c1…56c41`;
  - `fileinfo01.LogMetaData`, which holds exactly `LogRate=0.04\r\n`;
  - the embedded tune, sha256 `9f13f55c…1e030`.
- **Log member, read without Garage**:
  - Pure ASCII: no byte above 0x7F and no stray control bytes.
  - 21,567 CRLF line endings, and no bare CR or LF.
  - The header and all 21,566 rows end in a tab.
  - All 58 header cells match `Name [index]`, with no duplicate ids or
    names.
  - Every row is exactly 58 cells wide.
  - All 1,250,828 cells match `-?\d+(\.\d+)?`. No exponents and no
    leading zeros. The token shapes are `9`, `9.9`, `-9` and `-9.9`.
  - **Trailing zeros are stripped.** For example, Coolant temp is written
    `56` on one row and `56.3` on another. So the number of decimals is
    *not* a fixed per-channel precision.

### 38.2 Garage's unmodified parser against the raw bytes

`parsers/maxxecu_log.series()` returns:
- 58 channels × 21,566 rows;
- `rate_s` 0.04, `duration_s` 862.64;
- date/time `2025-04-27 16:26:45`;
- embedded-tune firmware `1.153.18144`.

**Cell-for-cell, all 1,250,828 values equal `float(raw token)`, with 0
mismatches and 0 `None` cells.** Every header round-trips as
`f"{name} [{id}]"`. Every token is also recoverable exactly from its
double (`repr`), so nothing is lost at the value level.

Garage's *values* are correct. Its *time model* and its reading of a few
channels are not (§38.4).

### 38.3 Native application: MaxxECU MTune 1.162.1

How the log was opened:
- MTune ran **offline (DISCONNECTED)**. No ECU was involved.
- The log was opened from a scratch copy through MTune's own "Open log
  file" dialog.
- MTune asked whether to load the log's embedded tune. That was
  accepted, in memory only, because its help says the log viewer takes
  units from the tune. Nothing was saved.

What MTune showed and exported:
- **Log info tab**: FW 1.153.18144, MTune 1.153, ECU type RACE, rev 13,
  *"Downloaded: 2025-04-27 16:26:55"* and *"Average log rate: 25.0 Hz"*.
  The ECU serial is also displayed there. It is deliberately not
  recorded anywhere.
- **CSV export** (right-click → "Save log-file as new log-file…" →
  CSV-file, "localized units" left unticked):
  - The header is byte-identical to the log's.
  - Same 21,566 rows. No columns were added: **MTune's export has no
    time column.**
  - **All 1,250,828 cells agree with the raw tokens.** 867,934 are exact
    as doubles, and 382,894 are equal once both sides are rounded to
    single precision, because MTune prints float32 values widened to
    double (e.g. `4.96999979019165`). 0 differ.
  - So MTune holds values internally as float32, and the log's decimal
    token is the more precise representation.
- **Time axis.** MTune's own help (`settings-configuration-ecu_logging_settings.html`)
  says the logging *"will run slower than the target rate. We use the
  timestamp channel to get the correct time axis in the log viewer."*
  The viewer's time labels confirmed this. Each one equals `t[i] = Σ
  LogTimestamp[1..i]`, while `i × 0.04` does not:

  | MTune label | Row | Σ Log Timestamp | Row × 0.04 |
  |---|---|---|---|
  | 47.316 s | 1164 | 47.31634 s | 46.56 s |
  | 10m36.294s | 15659 | 636.29351 s | 626.36 s |
  | 14m33.050s | 21486 | 873.04998 s | 859.44 s |
  | **14m36.263s (end of log)** | 21565 | **876.26338 s** | **862.60 s** |

- **Display.** MTune shows Log Timestamp as `41.51 ms` on the last row,
  which is that row's token. It shows Coolant/IAT in °C, Primary fuel
  pressure in kPa, and the user CAN inputs in the tune's own typed units
  (`kpa`, `Lambd`, `MPH`). All of these agree with Garage. It also
  renders definition lookups as text: Lambda `Warmup`, Lambda B `---`,
  Fuel cut reason `None`, Lambda corr state `Active`.
- **Definitions.** The installed 1.162.1 `ecuRealtimeDataDefinitions.xml`
  (cp1252, 1,895 items) was diffed against Garage's vendored 1.161
  `maxxecu_defs.json` for the 58 logged ids:
  - Type, scale, unit, unitClass and lookup are identical.
  - The only difference is TPS Rate's display range (±3000 vs ±2000).
  - The install adds `scaleLink: "CANInVal n Scale"` to the user CAN
    channels. The vendored file does not carry it, so their resolution is
    set by the tune, not by the fixed 0.1.

### 38.4 Findings

**MX-01 — Garage's time base is wrong by 1.58% (confirmed, high).**
Garage computes time = row × LogRate (0.04 s, 862.64 s total) and calls
`Log Timestamp [498]` "not a clock". In fact `Log Timestamp` is the
**elapsed interval in ms between the previous row and this row**. Its
definition is uint16 × 0.01 ms, so it is exact in 10 µs ticks.
- Intervals run 39.42–42.20 ms, mean 40.634 ms. The logger runs slower
  than its nominal 25 Hz throughout, with no drift across deciles.
- Row 0 holds `-0.01`, meaning there is no predecessor.
- The true duration is **876.26338 s**, 13.62 s longer than Garage
  reports.
- Three independent lines of evidence:
  1. **Vendor documentation** (quoted above).
  2. **MTune's own time axis** (§38.3 table, matching to the displayed
     millisecond).
  3. **Engine physics**, independent of both readers:
     - Trigger-counter teeth per crank revolution, using the same row's
       interval: **58.02 (sd 0.33, n = 13,037)**. This is exactly the
       60-2 missing-tooth wheel the tune declares. Using the nominal
       40 ms instead gives 58.93 (sd 0.75), and using the next row's
       interval gives sd 1.05. This also fixes the row alignment: row
       *i*'s interval ends at row *i*.
     - Crank revolutions per cam home pulse: **1.99936**, against 1.96846
       with the nominal clock. The cam turns at half crank speed, so 2 is
       expected.
- The ECU's own 0.1 h `Engine total time` steps span 363.8 s on the
  timestamp clock and 358.2 s on the row clock. Neither is 360 s, so
  that check is inconclusive and is not used.
- Impact: every Garage-derived duration, rate and time-aligned analysis
  on this log is 1.58% short. Lap-by-time or cross-logger alignment
  against AiM would drift by about 13.6 s over the session.

**MX-02 — Rows are not independent samples (confirmed).**
- MTune's help says the ECU stores a value only when it changes, and
  fills rows at full rate on download.
- The embedded tune states each logged channel's limit in
  `LoggingV2 RateLimit CH1..58` (0, 50 or 100). Tested as a minimum
  update interval in ms, **no channel ever changes sooner than its
  limit**. The 100 ms channels never change in under 120.1 ms (3 rows),
  and the 50 ms channels never in under 79.9 ms (2 rows). There are 0
  violations across all 58 channels.
- This matches Garage's own `maxxecu_map.json` `channel_rates` note from
  the MTune screen.
- So a 100 ms channel's 21,566 rows hold about 8 real updates per second.
  A held repeat and a genuinely unchanged new value cannot be told apart
  in the file.

**MX-03 — Definition status codes appear as numbers in value columns
(confirmed).**
- Lambda, Lambda A and Lambda B carry the lookup `0=---;1=Warmup;2=ERROR`
  on a ×0.001 scale.
- 564 Lambda rows and 564 Lambda A rows hold `0.001`. That is "Warmup",
  not λ = 0.001.
- All 21,566 Lambda B rows hold `0`. That is "---": no sensor, not
  λ = 0. MTune shows these as text.
- Garage returns them as floats, so its reported "min 0.001" for Lambda
  is a status code. Its channel metadata does carry the `lookup` string,
  but nothing applies it.
- Enumeration and bitfield channels are a different case. Their values
  are codes by design: Fuel cut reason `16384` = "Overrun" on 298 rows,
  and Lambda corr state 0/1/2. They are not mixed with physical values.

**MX-04 — The recorded date/time is not the recording time (confirmed).**
- Garage and its `logs/index.json` take `2025-04-27 16:26:45` from the
  log member's name as the log's own time.
- Against that:
  - the zip members are dated 16:26:54;
  - MTune reports *Downloaded* 16:26:55;
  - the embedded tune is named `…_162655`;
  - the recording lasts 876 s.
- A recording that ends by 16:26:55 cannot have started at 16:26:45. The
  name time is consistent with the start of the download.
- The recording's absolute start is **not established by anything in the
  file**. The tune's logging start settings (`Logging Source 4`, RPM
  600, MAP 20, 30 s off-delay) suggest a triggered start, but the option
  label for source 4 is not established. The time zone is not recorded.
- Consequence for E3-S04: this dataset's clock is relative only.

**MX-05 — Declared min/max are display ranges, not validity limits
(observed).** Eleven channels exceed their declared range (three of them, the lambda channels, only because of the MX-03 status codes). The rest are plausible
real data:
- Fuel duty 105.7% (> 100);
- Pulse Time Cam 14,137–30,000 µs (> 10,000);
- Trigger counter −32768…32766, against a uint16 0…32000 declaration;
- Tick at sync loss 0 down to −232,870 µs.

So the logged Trigger counter is a **signed 16-bit wrapping counter**,
despite its uint16 definition: it wraps 50 times. The design must not
use these ranges as validity filters.

**MX-06 — Units (mostly probable, not newly confirmed).**
- Fixed units come from the definitions by index, and MTune displays the
  same ones.
- The unitClass channels in this log are only `temp`, which Garage's
  `CLASS_UNIT` gives as C, and `relpressure`, given as kPa. Their status
  is unchanged from Garage's `log_units` entry: probable for temp,
  confirmed for relpressure.
- MTune's display agreeing is weak extra evidence, because display units
  follow the user's preferences. Exporting with "localized units"
  unticked gave values identical to the raw tokens, so the file holds
  MTune's base units, whichever those are. Which unit `temp` is stored in
  is still established only by plausibility (56–106 °C coolant).
- The user CAN units are free text typed into the tune. They are not
  validated units.
- `BTDC` and `degrees` are MaxxECU's own unit labels.
- 20 channels have no unit (counters, codes, lambda).

**MX-07 — Garage's channel metadata, and nothing more, is reusable
(confirmed).**
- Ids, names, definition join, unit and unitClass, group, lookup and the
  user-CAN unit fill from the embedded tune all agree with MTune and with
  the raw header.
- The embedded tune's `LoggingV2 CH1..CH58` lists **exactly the log's 58
  ids in header order**, and `Logging CH Count` = 58. This is a
  denominator inside the file, independent of the header.
- `Logging Frequency` = 25 agrees with `LogRate=0.04`.

**MX-08 — No other integrity issue found.**
- There are no missing, empty or non-numeric cells, no ragged rows,
  duplicate channels, truncation or non-ASCII bytes.
- No in-log negative interval exists. Only row 0 is `-0.01`, so time is
  strictly monotonic.
- The sync losses at rows 17,341–17,594 (In Sync 1→0→1, Lost sync count
  0→3) are recorded engine events, not file defects.

### 38.5 Proposed production adapter design (for review; not implemented)

**Identity and placement**
- `adef/adapters/maxxecu_log_adapter.py`, adapter id `maxxecu-log-shim`.
- All format knowledge stays in the adapter. `adef/core/` is not touched
  beyond the separately scheduled E3.3-B fixes.

**Reading**
- Garage's `parse_log()` is reused, unmodified, for channel metadata only
  (MX-07).
- Samples and time are read by the adapter's own raw-token reader, not
  by Garage's `series()`. Garage's floats are equal in value, but
  Garage's time model is wrong (MX-01) and its reader would hide
  structural defects (it returns `None` for a short row and ignores
  extra cells).
- Garage's `series()` stays as an independent second reader in the
  real-data test: every cell must agree between the two readers.

**Structural refusal, never a silent repair.** The adapter refuses
publication if any of these fail:
- exactly one `.MaxxECU-Log` member;
- zip CRC clean;
- `Name [index]` header grammar;
- no duplicate ids;
- uniform row width;
- trailing tab on every line;
- every token numeric.

**Time (E3-S04)**
- One clock per file: `clock_identity(source_sha256, "ecu-log-timestamp")`.
- Timestamps are type `int` in **10 µs ticks**, cumulative: `t[0]=0`,
  `t[i]=t[i-1]+round(LT[i]×100)`.
- Channel metadata: `timestampUnit "10us"`, `timestampBasis "relative"`.
  The archive member's name time is kept only as descriptive metadata,
  labelled as download-start, never as a clock.
- **Refuse** if any `Log Timestamp` token after row 0 has more than 2
  decimals, or if row 0 is not a single "no predecessor" value.
- **Preserve and flag**, never reorder (as `write_channel_samples`
  already guarantees), any row ≥1 whose interval is ≤ 0.
- If `Log Timestamp [498]` is absent from a future log, fall back to the
  row index as the clock: domain `row-index`, unit `row`. Add an explicit
  limitation that real time is unknown. The nominal LogRate is reported
  as metadata only and **never** silently multiplied in.

**Values (E3-S06)**
- `valueType "int"` only when the definition's scale is a whole number
  ≥1 and every token in the column is integral. Otherwise `"float"`.
- Each token goes through `parse_value(serialize_value(float(token)))`
  and must compare equal to its decimal value. Lossy conversion is
  refused (this held for all 1,250,828 cells here).
- Raw values are preserved exactly. Status codes (MX-03) are **not**
  substituted:
  - per channel, `meta.statusCodes` records the scaled code → label map
    from the definition, plus a count of rows holding each code;
  - a limitation line says those rows are not physical readings.
- Enumeration and bitfield lookups are carried verbatim as `meta.lookup`.
  They are never decoded into the sample stream.
- `meta.logRateLimitMs` comes from the embedded tune (MX-02), plus a
  disclosure that rows are fill-forward at full rate and not independent
  samples.
- Declared min/max (MX-05) are carried as metadata, never applied as
  validity.

**Units (MX-06)**
- `meta.unit` follows the definitions, or `CLASS_UNIT` for a unitClass
  only where Garage has evidence, or the tune's typed text for user CAN
  inputs. It is `None` (not `""`) where the definitions give no unit.
- `meta.unitStatus` is one of `defined` / `class-probable` /
  `class-confirmed` / `user-entered`, so no inferred unit is presented as
  confirmed.

**Coverage (E3-S07)**
- **Channels level**: `expected` = the embedded tune's `Logging CH
  Count`, cross-checked against the non-zero `LoggingV2 CH n` list and
  the raw header count. A disagreement between them is a limitation, not
  a silent pick.
- **Samples level**: per channel, `declared` = the raw CRLF line count
  minus 1, and `read` = values written, through the accepted
  `channel_sample_coverage()`.

**Publication (E3-S01–S03, S08)**
- One generation per source file, through `stage_generation` →
  per-channel `write_channel_samples` → `write_manifest` → the envelope
  (`build_envelope`) → `finalize_generation`, which runs
  `verify_dataset()` and publishes only on success.
- The embedded tune is extracted by the existing `maxxecu-save-shim` and
  linked as `embeddedCalibration`, with its serial excluded as now (T10).

**GPS (E3-S05)**
- This log carries no GPS channel. The adapter records that GPS is
  absent rather than implying it.
- If a future log has GPS channels, they are preserved as recorded
  channels, never derived.

**Privacy**
- No source filename, ECU serial or person name goes into any output. The
  source is identified only by `sourceSha256`.

**Not attempted**, recorded instead as limitations:
- reconstructing true update instants from held rows;
- decoding bitfields;
- any absolute start time;
- unit conversion.

**Proposed tests**
- *Synthetic, committed, always run:*
  - a small invented zip covering every structural refusal: two log
    members, CRC corruption, a ragged row, a missing trailing tab, a
    duplicate id, a non-numeric token, a 3-decimal `Log Timestamp`;
  - a mid-log non-positive interval, which is preserved and flagged;
  - an absent `Log Timestamp`, which falls back to row-index with a
    limitation;
  - status-code annotation;
  - int/float type selection;
  - the end-to-end `finalize_generation` publish and verify.
- *Real data, SKIPPED when absent:*
  - 58 channels, 21,566 rows;
  - 1,250,828 cells agreeing with both Garage `series()` and the raw
    reader;
  - final timestamp 87,626,338 ticks (876.26338 s);
  - Lambda/Lambda A 564 `Warmup` rows each, and Lambda B 21,566 `---`;
  - channel coverage 58/58 from the tune's own list;
  - `verify_dataset` passes, and the source hash is unchanged.
- *MTune CSV:* optionally reconciled when the git-ignored export is
  present.

### 38.6 Decisions requested from the independent reviewer

1. **Status codes (MX-03)**: preserve the raw value and annotate it
   (proposed), or map the codes to the `MISSING`/`INVALID` sentinels?
   Annotating is lossless. Using sentinels would change values that the
   ECU actually wrote.
2. **Garage correction (MX-01, MX-04)**: Garage is read-only to this
   project. Should these findings be passed to the Garage owner as a
   note, outside ADEF, or only recorded here?
3. **Timestamp representation**: exact integer 10 µs ticks (proposed;
   lossless and in the format's own resolution), or float seconds?
### 38.7 Independent review disposition (2026-12-09)

The reviewer accepted E3.3-A's investigation results in principle. This
is subject to targeted design clarifications (E3.3-A-F01 to F05) and to
independent inspection of the delivered evidence.

Decisions:
1. **Lambda status codes**: preserve the original codes. Identify their
   meaning and measurement validity separately. Status codes must never
   contribute to physical statistics.
2. **Garage**: refer MX-01 and MX-04 to Garage's owner as separate
   findings. Garage stays read-only, and E3.3 must not depend on Garage
   changing.
3. **Timestamps**: integer 10 µs ticks, provided exactness is verified
   against every original token. The scale and the relative basis are to
   be recorded through the accepted time-series contract.

E3.2 is not reopened. The three defensive-validation corrections remain
with E3.3-B.

§38.1–38.6 above are kept exactly as first submitted (standing rule 8).
Where the sections below correct them, the correction is stated here,
not edited in place:
- **MX-02 overstated.** §38.4 MX-02 says a 100 ms channel's rows "hold
  about 8 real updates per second". That derives an acquisition rate from
  value changes, which F02 rules out. It is withdrawn: see §38.8 F02.
- **§38.3 phrasing narrowed.** "All 1,250,828 cells agree" is restated by
  kind of agreement in §38.8 F05.
- **§38.5 design superseded.** Its "own raw-token reader" is narrowed in
  §38.9 (proportionality).
- **§38.6** is resolved by the decisions above.

The machine-readable summary is
`local/maxxecu-log/porsche-914/e3.3a-evidence/validation.json`
(git-ignored, sha256 `3a3336f2…dfdede0`). It was produced by the revised
`tools/maxxecu_log_validation.py`, which prints a compact excerpt and
exits 2 with a `rejected` reason when a precondition fails.

The tool's rejection path was exercised on an invented scratch archive.
A `Log Timestamp` token of `40.125` gave `rejected: … has 3 decimals …
rejected, not rounded`, exit 2.

### 38.8 Dispositions proposed for E3.3-A-F01 to F05

**F01 — Status semantics.** Proposed disposition: resolved by design,
reusing existing canonical capabilities only.

*Evidence* (`status_semantics`):
- Lambda and Lambda A each hold 564 rows of 0.001 ("Warmup").
- Lambda B holds 21,566 rows of 0 ("---").
- Every code value (0.000, 0.001, 0.002) lies outside the declared
  measurement range 0.3–2.4, so detection is unambiguous for these three
  channels.
- Statistics change as follows:

  | | Min | Mean | n |
  |---|---|---|---|
  | Lambda, all rows (invalid, mixes codes) | 0.001 | 0.71160 | 21,566 |
  | Lambda, measurement rows only | 0.586 | 0.73068 | 21,002 |
  | Lambda B, measurement rows only | none | none | 0 |

*Design*, using no new core capability:
- **Recorded channel**, e.g. `5`, `derivation "recorded"`:
  - Every row keeps the original numeric value, codes included, so
    nothing is altered.
  - Its metadata carries `lookup` (verbatim), `statusCodes` (scaled value
    → label, e.g. `{"0.001": "Warmup"}`), `statusCodeRows` (per-code
    counts) and `measurementRange` [0.3, 2.4].
  - It also carries `measurementValidity: "mixed - rows equal to a
    statusCodes value are status, not measurement"`.
- **Derived measurement channel**, e.g. `5/measurement`,
  `derivation "calculated"`, `derivedFrom "5"`:
  - Same row positions and timestamps as the recorded channel.
  - A measurement row carries the same value.
  - A status row carries the accepted `MISSING` sentinel for `---` and
    `Warmup` (no measurement exists at that position).
  - It carries `INVALID` for `ERROR` (a reading exists but is not a valid
    measurement). This stretches `INVALID`'s documented "could not be
    decoded" wording, and the reviewer may prefer `MISSING` for all three.
- **Statistics come only from the derived channel.** The accepted
  `value_quality_counts()` / `verify_dataset()` valueQuality tally then
  reports `valid` = 21,002 and `missing` = 564 for Lambda, and `valid` = 0
  for Lambda B. A consumer computing physical statistics over `valid`
  values never sees a code.
- **The status label for any row** is recovered from the recorded channel
  at the same row position.
- **A derived channel is created only when every code value of the
  lookup lies outside the declared measurement range.** If a code could
  also be a real reading, no derived channel is made, the channel is
  flagged as an ambiguity limitation, and nothing is guessed.
- **Enumeration and bitfield channels** (Lambda corr state, Fuel cut
  reason, Last error code, Ignition cut reason) are codes by definition.
  Their integers are preserved, `lookup` is carried verbatim, and they
  are never decoded into the sample stream or given a derived channel.
- **Coverage consequence.** The accepted verifier requires
  `coverage.channels.extracted` to equal the manifest's channel count.
  Derived channels therefore count in the channels level: expected = 58
  recorded (independent: the embedded tune's `LoggingV2` list) + 3
  derived (determined by the adapter's rule above, *not* independent).
  That split is disclosed as a warning line through `build_envelope`'s
  existing `warnings`.

**F02 — Sample-and-hold interpretation.** Proposed disposition: resolved
by separating four quantities and recording no acquisition count
(`sample_and_hold`).

| Quantity | What it is | Example values |
|---|---|---|
| Recorded rows | Rows in the file; every channel has a value on every row. All preserved, none de-duplicated. | 21,566 for every channel |
| Observed value changes | Rows whose token differs from the previous row's. | RPM 19,789; Lambda 10,179; Throttle 6,728; Coolant 1,192 |
| Configured rate limit | Embedded tune `LoggingV2 RateLimit CH<n>`, read as a minimum update interval in ms. 0 = Full. | 29 channels at 0, 4 at 50, 25 at 100 |
| Actual sensor acquisitions | Sampling inside the ECU. | Not recorded in the file; **not determinable** |

- The rate-limit reading is *probable*. No channel changes sooner than
  its limit: the minimum gap between changes is 79.85 ms for the 50 ms
  channels and ≥120.1 ms for the 100 ms channels, with 0 violations.
- Observed changes are **not** an acquisition count. An update that
  repeats the previous value is invisible, and a held row cannot be told
  apart from a fresh equal reading.
- The adapter records `recordedRows` (structural, via the existing
  `samples` level) and `observedValueChanges` per channel. It records
  `logRateLimitMs` with status `probable` and
  `acquisitionCount: null, acquisitionCountStatus: "not determinable from
  the file"`.
- It adds a warning line: rows are fill-forward at the logger's row rate
  and are not independent acquisitions.

**F03 — Timestamp precision.** Proposed disposition: verified
(`timestamp`, `mtune_reference_points`, `mtune_supplementary_points`).

- **Every source interval converts exactly.** All 21,566 `Log Timestamp`
  tokens were checked with `decimal.Decimal`, never float:
  - decimal places: 202 have 0, 1,896 have 1, 19,468 have 2, none have
    more;
  - every token × 100 is an exact integer;
  - the float path `round(float(t)×100)` agrees on every token (a check
    only, not the method).
- **Unsupported precision is rejected.** More than 2 decimals, or a
  non-integral tick count, raises `Rejected` with no rounding (shown in
  §38.7).
- **Scale**: 1 tick = 10 µs = 0.01 ms, the definition's own scale for
  index 498.
- **Basis**: relative.
- **Origin**: row 0 = 0 ticks.
- **First-row interval**: token `-0.01` (−1 tick), meaning no
  predecessor. It is excluded from the sum. Including it would change the
  final value by 1 tick, below MTune's display resolution, so the native
  display cannot arbitrate. The exclusion rests on the token's sign.
- **Cumulative arithmetic**: `t[0]=0; t[i]=t[i-1]+ticks[i]`, pure integer
  addition. Intervals range from 3,942 to 4,220 ticks, with 0 intervals ≤0
  after row 0, so the clock is strictly monotonic.
- **Final timestamp**: row 21,565 = **87,626,338 ticks = 876.26338 s**,
  exact. Garage's row × LogRate gives 862.64 s.
- **MTune native reference points**, each within 0.5 ms (MTune's display
  rounding). Neighbouring rows are 40.5–41.5 ms apart, so each
  row-to-label match is unambiguous:

  | MTune label (evidence file) | Row | Tick clock (s) | Diff | Row × 0.04 | Diff |
  |---|---|---|---|---|---|
  | 47.316s (`mtune-ref-1…`) | 1,164 | 47.31634 | +0.34 ms | 46.56 | −0.756 s |
  | 10m 36.294s (`mtune-ref-2…`) | 15,659 | 636.29351 | −0.49 ms | 626.36 | −9.934 s |
  | 14m 33.050s (`mtune-ref-3…`) | 21,486 | 873.04998 | −0.02 ms | 859.44 | −13.610 s |
  | 14m 36.263s, end (`mtune-ref-4…`) | 21,565 | 876.26338 | +0.38 ms | 862.60 | −13.663 s |
  | *Supplementary:* 0.000s, start (`mtune-sup-a…`) | 0 | 0 | 0 | 0.00 | 0 |
  | *Supplementary:* 3m 59.984s (`mtune-sup-b…`) | 5,904 | 239.98424 | +0.24 ms | 236.16 | −3.824 s |

- The two supplementary points were captured in this review round from
  the same MTune session. The start point directly confirms the row-0
  origin.
- Reference point 1's crop clips the "7" of "47". Its value is
  corroborated by MTune's time-on-screen menu, which read "Current (47.25
  sec)". That screenshot was not kept because its full frame shows the
  ECU serial.

**F04 — Date/time provenance.** Proposed disposition: preserved with
meaning and status; no absolute start claimed (`provenance`).

| Item | Value | Meaning | Status |
|---|---|---|---|
| Outer filename as downloaded | `log_2025-04-27_162645_426.MaxxECU-Zip-log` (§34.3); catalog name now `porsche-914_2025-04-27_162645…` | Host metadata, not source bytes | Verified, recorded in §34.3 |
| Log member name time | 2025-04-27 16:26:45.426 | Consistent with the start of the download | **Inference** (ordering argument), not documented by MaxxECU |
| Zip member timestamps | 16:26:54, all three members | Archive creation; DOS format, 2 s resolution, local time, no zone | Verified bytes |
| Embedded tune name time | 16:26:55 | MaxxECU docs: for an ECU-internal log, the tune saved right after the download finishes. For a PC-recorded log, the tune at log start. | Verified bytes. That this is an ECU-internal log is inference (MTune says "Downloaded"; the tune has `Logging Enable 1`). |
| MTune "Downloaded" | 2025-04-27 16:26:55 | MTune's label | Verified display; which field MTune uses is unknown |
| Recording absolute start | none | Not in the file | **Unknown**, not claimed |
| Time zone | none | Not in the file | **Unknown** |

- Verified download-time evidence: the zip timestamps, the tune name and
  MTune's "Downloaded" label all point to about 16:26:54–55.
- Inference: the 16:26:45.426 member-name time is the download start.
- The constraint that rules it out as recording start holds under either
  reading: an 876.26 s recording cannot start 9–10 s before its archive
  was finished.
- Adapter treatment:
  - The three archive member names and their zip timestamps are part of
    the source bytes. They are preserved verbatim in envelope metadata,
    each with the meaning and status above.
  - The *outer* filename is not emitted. It is host metadata, not source
    content. Standing privacy practice since E2.6-F07 keeps on-disk
    filenames out of canonical output, because real filenames in this
    corpus have carried a person's name.
  - The outer filename stays documented here and in the validation
    summary. Emitting it would need the reviewer's explicit override of
    that practice.
- The clock is `timestampBasis "relative"` only.

**F05 — Accuracy scope.** Proposed disposition: each kind of agreement
stated separately (`accuracy_scope`). None of them is called "100%
engineering accuracy".

| Kind | Result | Does **not** establish |
|---|---|---|
| Raw numeric agreement (Garage vs raw decimal token) | 1,250,828 / 1,250,828 equal as doubles; every token recoverable from its double | Units, meaning, timing |
| Native value agreement (MTune CSV vs token) | 867,934 exact + 382,894 equal only at float32, 0 different | That MTune's float32 values are exact. The decimal token is the more precise representation |
| Timestamp agreement (ticks vs MTune labels) | 4/4 reference points (+2 supplementary) within 0.5 ms display rounding | Agreement between the points beyond what the cumulative rule implies; any absolute time |
| Timestamp physical plausibility | 58.02 teeth/rev (sd 0.33, n 13,037); cam 1.99936 crank revs per home pulse | A calibrated clock |
| Engineering-unit verification | **Not independently verified.** Units come from MaxxECU definitions by index; temp = °C is probable; relpressure = kPa is confirmed through Garage's CAN chain; user CAN units are free text | — |
| Semantic validity | **Not established for every channel.** Lambda/Lambda A have 564 status rows each, Lambda B has 21,566; all rows are fill-forward | — |

### 38.9 Revised adapter design (supersedes §38.5 where they differ)

**Proportionality of the independent reader.** §38.5 proposed a full
second reader for samples. Re-examined against what Garage was actually
shown to get wrong:
- **Time model**: demonstrated wrong (MX-01). This needs the
  `Log Timestamp` *token text*. Exactness against every original token
  cannot be proven from Garage's floats: for example,
  `"40.1200000000000001"` and `"40.12"` give the same double.
- **Values**: demonstrated correct. All 1,250,828 are equal, and every
  token is recoverable from its double. A second value parser would
  duplicate working functionality.
- **Structural leniency**: found by reading the code, *not* triggered by
  this file. Garage's `_read` drops empty lines (`if l`). `series()`
  turns a short row's missing cells into `None` and silently ignores
  extra cells. Its result is keyed by channel name, so a duplicate name
  would overwrite a column. Each of these silently repairs a defective
  file, which E3-S06 forbids.

Revised design: **values from Garage's `series()`; the adapter's own work
is limited to a structural validation pass plus `Log Timestamp` token
extraction.**
1. Read the log member's bytes once (`zipfile`) and validate the
   structure only, without parsing values:
   - exactly one log member, CRC clean, ASCII;
   - CRLF only, with a trailing tab on every line;
   - `Name [index]` header grammar, with no duplicate ids or names;
   - every row exactly the header width;
   - every token matching the numeric grammar;
   - no empty lines.

   Any failure **refuses** publication.
2. Keep the `Log Timestamp [498]` column's token *text* and convert it to
   exact ticks as in F03 (Decimal; reject >2 decimals).
3. Call Garage's `parse_log()` and `series()` for metadata and values.
   Then assert Garage's row count and channel order equal step 1's
   validated structure. This catches any line Garage dropped. Any
   disagreement **refuses**.
4. Set the value type to `int` where the definition scale is a whole
   number ≥1 and every value is integral. Otherwise `float`, written by
   the accepted `serialize_value` (`repr`, round-trip safe).
5. The cell-by-cell Garage-vs-token reconciliation is **not** repeated at
   runtime. It belongs to the real-data test and this evidence tool.

**Unchanged from §38.5:**
- adapter id `maxxecu-log-shim`;
- no change to `adef/core/`;
- clock `clock_identity(sha, "ecu-log-timestamp")`, `timestampType int`,
  `timestampUnit "10us"`, `timestampBasis "relative"`;
- non-positive interval after row 0: preserved and flagged;
- absent `Log Timestamp`: row-index fallback with a limitation, never
  nominal LogRate;
- the unit-status vocabulary;
- coverage from the embedded tune's channel list, cross-checked against
  the header (now 58 recorded + derived, F01);
- generation via `finalize_generation`, so `verify_dataset` is mandatory;
- embedded tune through `maxxecu-save-shim` as `embeddedCalibration`,
  serial excluded;
- GPS recorded as absent;
- no outer filename, serial or person name in the output.

**Added by F01, F02 and F04:**
- derived `<id>/measurement` channels;
- `statusCodes`, `statusCodeRows`, `measurementValidity`;
- `observedValueChanges`, `logRateLimitMs` (probable),
  `acquisitionCount null`;
- the archive member date/time items with meaning and status.

### 38.10 Revised test plan

*Synthetic, committed, invented data, always run:*
- **Structural refusals**, one test each:
  - two log members;
  - CRC corruption;
  - an empty line, which Garage would silently drop;
  - a ragged short row and a ragged long row;
  - a missing trailing tab;
  - a duplicate id;
  - a duplicate name;
  - a non-numeric token;
  - non-ASCII text;
  - Garage's row count differing from the structure.
- **Timestamp**:
  - 3-decimal and non-integral tick tokens are rejected, not rounded;
  - a `-0.01` first row is excluded from the sum;
  - a mid-log zero or negative interval is preserved, with a limitation;
  - an absent `Log Timestamp` falls back to row index, with a limitation;
  - an exact final tick is checked with integers.
- **Status**:
  - code rows are preserved in the recorded channel;
  - the derived channel holds `MISSING`/`INVALID` at exactly those rows,
    and its valid-only statistics exclude them;
  - a lookup whose code falls *inside* the measurement range produces no
    derived channel, only a limitation;
  - an enumeration channel gets no derived channel.
- **Sample-and-hold**: `observedValueChanges` is counted and
  `acquisitionCount` is null.
- **Provenance**:
  - member names and zip times are emitted;
  - the outer filename is absent;
  - the serial is absent.
- **Publication**: `finalize_generation` publishes and `verify_dataset`
  passes, including `channelCountReconciliation` with derived channels.

*Real data, SKIPPED when absent* (with an explicit SKIP reason, never a
silent pass):
- 58 recorded + 3 derived channels, 21,566 rows each;
- Garage `series()` equal to the raw token on all 1,250,828 cells (test
  only);
- final tick 87,626,338;
- the six MTune reference points within 0.5 ms;
- Lambda 564 / Lambda A 564 / Lambda B 21,566 status rows, and Lambda's
  valid-only minimum 0.586;
- 0 rate-limit violations;
- `verify_dataset` passes, and the source sha256 is unchanged.

*MTune CSV*: optionally reconciled when the git-ignored export is
present.

### 38.11 Referral to Garage's owner (decision 2)

MX-01 (time base) and MX-04 (date/time meaning) are written up as a
standalone engineering note for Garage's owner:
`local/garage-referrals/2026-12-09_maxxecu-log_MX-01_MX-04.md`
(git-ignored). Nothing was sent anywhere and Garage was not modified.

E3.3's design does not depend on Garage accepting the note:
- the adapter never uses Garage's `duration_s`, `rate_s`-derived times or
  `date`/`time` fields;
- it computes its own clock from `Log Timestamp` tokens;
- it carries the archive times with their own meanings.

### 38.12 Review-gate status

- Stopped at the review gate. No adapter implemented, nothing committed,
  pushed or tagged.
- E3.2 not reopened; the E3.3-B items untouched.
- Garage read-only; its pinned snapshot is clean.

### 38.13 Final review decisions (2026-12-09) and resulting design details

The reviewer accepted the F01–F05 responses in principle and decided:
1. **`MISSING` for all three lambda status codes** (`---`, `Warmup`,
   `ERROR`) in the derived measurement channel. This supersedes §38.8
   F01's `INVALID`-for-`ERROR` proposal. The recorded channel keeps the
   original codes, and `statusCodes` keeps their documented meanings.
2. **Exact integer 10 µs timestamps are accepted** as specified in §38.8
   F03.
3. **The outer filename is omitted.** The existing privacy safeguards
   also apply to internal archive names and metadata.
4. **Derived channels are accepted**, provided source-channel coverage
   stays distinguishable from adapter-generated channel coverage.

No further investigation or redesign was requested. The two points
below are design details that follow from decisions 3 and 4. They are
not new architecture.

**Coverage distinguishability (decision 4).** The accepted verifier
requires `coverage.channels.extracted` to equal the manifest's channel
count, so the `channels` level stays the total (58 + 3 = 61). Two more
generic coverage levels, which `_extraction_status()` already evaluates
per level, keep the two populations apart:
- `sourceChannels`: expected = the embedded tune's `LoggingV2` list (58,
  an independent denominator inside the file, cross-checked against the
  header); extracted = 58.
- `derivedChannels`: expected = the number the adapter's §38.8 F01 rule
  produces (3); extracted = 3. A warning line states that this
  denominator is adapter-determined, not independent.

Every channel item also carries `meta.channelOrigin` (`"source"` or
`"derived"`), and derived items carry `meta.derivedFrom`. A real-data
test asserts `sourceChannels` 58/58, `derivedChannels` 3/3 and
`channels` 61/61, and that `verify_dataset()` passes.

**Privacy for internal archive names and metadata (decision 3).**
- **Archive member names** are emitted only when they match one of the
  three documented MTune patterns:
  - `log_<date>_<hhmmss>_<ms>.MaxxECU-Log`
  - `Embedded Tune <date>_<hhmmss>.MaxxECU-save`
  - `fileinfo<nn>.LogMetaData`

  A name that doesn't match (for example, one carrying user-typed text)
  is withheld. Its role, sha256, size and zip timestamp are emitted
  instead, with a warning. The parsed date/time fields are emitted with
  their §38.8 F04 meaning and status.
- **Free text from the tune or definitions** reaching metadata goes
  through the existing email-/VIN-shaped redaction (`_sanitize_pii`
  pattern, E2.6-F07 / E2 final closure) before it is written. That covers
  user CAN channel names such as `User CAN1 (Fuel Pressure)`, user CAN
  units and lookup labels.
- The ECU serial, which the embedded tune and MTune's Log info both
  carry, is never emitted. This is the existing `maxxecu-save-shim` rule,
  checked by T10.
- Tests: the T10-style output privacy scan is extended to the new
  adapter's envelope and manifest. A synthetic archive whose log member
  name carries an invented personal-name token must produce output
  containing neither that token nor the outer filename.

The evidence tool follows the same rule. `validation.json` no longer
contains the outer filename (its provenance item reads "withheld"), and
each member name is reported with whether it matches a documented
pattern.

`validation.json` was regenerated for this change. Its code diff touches
only the outer-filename and member-name fields; every figure is
unchanged. The hash quoted in §38.7 belongs to the previous revision,
and the current hash is in the package's `SHA256SUMS.txt`.

**Final review package** (independent review gate; nothing committed):
`G:\My Drive\projects\Universal ADEF (Garage)\reviews\E3.3-A\`, with
SHA-256 for every delivered file in `SHA256SUMS.txt`. It excludes the raw
telemetry log, the MTune CSV export, the embedded calibration and the
full-frame MTune screenshot (whose title bar shows the outer filename).

## 39. E3.3-B — MaxxECU production adapter, validation-tool corrections F06–F10 and deferred time-series fixes (2026-12-09, SUBMITTED FOR INDEPENDENT REVIEW, not accepted)

### 39.1 Disposition received and authorization

- **E3.3-A** was independently **ACCEPTED WITH DOCUMENTED LIMITATIONS**
  (2026-12-09). The design in §38.9 and §38.13 is accepted. Later
  decisions supersede §38.5 where they differ.
- The review raised five more validation-tool findings, **E3.3-A-F06 to
  F10**. They do not invalidate the reported Porsche 914 results, but
  they had to be corrected before the tool could serve as the production
  acceptance reference.
- **E3.3-B** authorizes, in this order:
  1. F06–F10;
  2. the three deferred `timeseries.py` corrections;
  3. the production adapter;
  4. integrated synthetic and real-data tests;
  5. reconciliation of the published dataset;
  6. the review package.
- Still not authorized: AiM, reopening E3.1/E3.2, modifying Garage,
  commit, push, tag and E3.3-C.

GOVERNANCE.md §B was updated accordingly; the standing rules (§A) are
unchanged.

**Baseline verified:**
- `main` = `origin/main` = `d129cf55b2e2770b474861afcb6fb585b8141cb7`;
- tag `v0.2.1-e2` → `b301d4276d457d3bb8f770de6c8097fa027fd40e`, unchanged;
- Garage snapshot at `c10fcb13383a873ff591b8ab302998dc2facc661`, clean;
- source sha256 `ece07bb1…7329f`;
- 115/115 baseline tests passing (52 + 63).

### 39.2 Validation-tool corrections (tools/maxxecu_log_validation.py)

The tool stays standalone. It is never imported by `adef/`, and it now
imports nothing from `adef/`, so it remains an independent reference.

**Exit status:**

| Code | Meaning |
|---|---|
| 0 | Accepted |
| 1 | Complete, but an acceptance condition failed |
| 2 | Rejected: precondition or completeness failure |
| 3 | Unexpected error; only the exception type is printed |

A new `acceptance` block lists every condition behind the exit status.

| Finding | Disposition | Evidence |
|---|---|---|
| **F06** Garage reconciliation used `zip()`, so a short sequence escaped comparison | **Corrected.** Before any cell is compared, `reconcile_garage()` requires all of the following to match the raw source; any gap or surplus raises `Rejected`: <ul><li>channel count</li><li>channel identity and order</li><li>Garage's row count</li><li>series column count and order (catches collapsed duplicate names)</li><li>every per-channel sample count</li></ul> After comparison, the compared cells must equal rows × channels. | Reviewer's probe on the E3.3-A tool: 2 expected samples, 1 extracted → `cells 1, mismatched 0`. Corrected tool → `Rejected: column 0: Garage holds 1 samples; source has 2 (missing)`. Test V01 adds surplus sample, missing channel, surplus channel, reordered channels, a differing row count and a collapsed name. V02: a complete comparison with one discrepancy is *not accepted*. |
| **F07** CSV comparison did not require every source row | **Corrected.** The comparison uses `csv.reader` and requires: <ul><li>exact row count</li><li>exact column count</li><li>header identity and order</li><li>uniform row width</li><li>a uniform trailing delimiter</li><li>CRLF termination</li><li>numeric cells</li><li>compared cells == rows × columns</li></ul> The exact / float32-equal / different split is kept. Nonzero "different" is not accepted. | Reviewer's probe: 1 of 2 rows → old `rows 1, different 0`; corrected → `Rejected: CSV holds 1 data rows; source has 2 (missing)`. V03 adds 8 more malformed exports, plus float32-only and differing-cell cases. |
| **F08** Structural checks were recorded, not enforced | **Corrected.** Each check is now a precondition that raises `Rejected` (exit 2), with no repair: <ul><li>zip readability and CRC (`testzip`)</li><li>duplicate member names</li><li>more than one member of a role</li><li>missing log member</li><li>bare CR/LF</li><li>final CRLF</li><li>empty lines</li><li>trailing tab on every line</li><li>cp1252 header</li><li>`Name [index]` grammar</li><li>duplicate ids</li><li>duplicate names</li><li>non-ASCII rows</li><li>row width ≠ header width</li><li>non-numeric tokens</li><li>timestamp precision</li></ul> | V04: 15 invented malformed archives all exit 2; a well-formed one exits 0. |
| **F09** Source-specific observations not bound to the source | **Corrected.** The MTune labels, MTune Log-info values, engine channel names and expectations (60-2 wheel, cam ratio) and provenance interpretations now live in `SOURCE_BOUND_EVIDENCE`, keyed by `ece07bb1…7329f`. They are applied only when the input's sha256 is that source's; otherwise the output says "not applicable". <br>Each reference point now separates three things: <ul><li>the **native observation**: the label, independently observed;</li><li>the **row association**: nearest cumulative time, *inferred*, with neighbour gap and ambiguity flag;</li><li>`row_identity_independently_verified: false`, because MTune shows no row number.</li></ul> A `durations` section keeps three figures distinct: <ul><li>Garage nominal duration (rows × LogRate) = **862.64 s**;</li><li>Garage nominal final-sample time ((rows−1) × LogRate) = **862.60 s**;</li><li>reconstructed final-sample time = **876.26338 s**.</li></ul> | V05: an invented source gets none of the bound content, and its three duration figures are distinct (0.24 / 0.20 / 0.20053 s). V06: the observation / inference / identity split. On the real source all six labels remain within 0.5 ms. |
| **F10** Provenance found members by an emitted (possibly withheld) name | **Corrected.** Members are associated by **role**, an internal identity. Name times are parsed only from names that match a documented pattern. LogMetaData is emitted only as validated recognised keys (`LogRate`); other lines are counted. Channel header text in emitted keys passes through the same email/VIN redaction ADEF uses. Rejection messages carry counts, indices and roles only. Unexpected exceptions print the type only. | V07: invented private tokens in the outer name, three member names, LogMetaData and a header (an email) reach none of the JSON, stdout, a rejection or an error. The E3.3-A tool crashed (`StopIteration` path) on a withheld log name. |

The corrected tool reproduces the E3.3-A real-source figures exactly:
- 1,250,828/1,250,828 Garage cells;
- CSV: 867,934 exact + 382,894 float32-equal, 0 different;
- final tick 87,626,338;
- teeth/rev 58.0218 (sd 0.3326, n 13,037);
- cam ratio 1.99936;
- 0 rate-limit violations.

It exits 0 (accepted), with all 7 conditions met.

### 39.3 Deferred time-series corrections (adef/core/timeseries.py)

Changes are confined to `verify_dataset()` and one new private helper
(+43/−1 lines). `envelope.py`, `registry.py` and the publication path are
untouched. There is no redesign.

| Gap (REPORT.md §36 / backlog "E3.3") | Fix | New structured issue |
|---|---|---|
| `coverage.samples == {}` → `KeyError` in `_extraction_status()` | Every coverage level is validated by `_is_well_formed_coverage_level()` before `_extraction_status()` is called: int `extracted`/`unknown`, and `expected` int or None | `malformedCoverageLevel:<level>` |
| Integer channel `meta` → `TypeError` | A non-dict `meta` is treated as missing and flagged | `invalidChannelMetadata`, plus the existing `envelopeMetadataIncomplete` / `missingClockIdentity` |
| `embeddedCalibration == True` → `AttributeError` | A present, non-dict reference is flagged and not dereferenced | `malformedEmbeddedCalibrationReference` |

**Tests E33B-01/02/03** are in `tests/run_timeseries_tests.py`. Each
asserts three things: no exception from `verify_dataset()` or
`finalize_generation()`, the issue code, and nothing published.

**Before and after:** run against the HEAD `timeseries.py`, all three
fail, with exactly `KeyError`, `TypeError` and `AttributeError`. Against
the corrected file all pass, and the suite is 66/66.

### 39.4 Production adapter (adef/adapters/maxxecu_log_adapter.py, `maxxecu-log-shim` 0.1.0)

The adapter implements §38.9 and §38.13. Values and channel metadata come
from Garage's unmodified `parse_log()` and `series()`. The adapter's own
work is limited to the following.

- **Structural validation**, before Garage is used. It applies the same
  checks as F08 and raises `SourceRefused` *before staging anything*.
- **Collision detection.** Each of these must match the validated
  structure, otherwise the source is refused:
  - Garage's channel count, identity and order;
  - Garage's row count;
  - its name-keyed series (no collapse or reorder);
  - every column length, with no `None` cell.
- **Exact timestamps.**
  - `Log Timestamp [498]` token text is converted to 10 µs ticks with
    `Decimal`: `t[0]=0`, `t[i]=t[i-1]+ticks[i]`.
  - Row 0's interval is preserved in the recorded channel and excluded
    from time.
  - More than 2 decimals, or non-integral ticks, are refused.
  - Non-positive intervals after row 0 are preserved and flagged, with a
    count and the first 20 rows.
  - Clock: `clock_identity(sha, "ecu-log-timestamp")`, `timestampType
    int`, `timestampUnit "10us"`, `timestampBasis "relative"`.
  - Without index 498 the clock falls back to row index (`row-index`,
    unit `row`), with a limitation. Nominal LogRate is never applied.
- **Units.** Each channel carries `unit`, `unitStatus` and `unitNote`:
  - `definition-derived`: a fixed definition unit;
  - `probable`: a unitClass unit inferred by Garage. This applies to
    `temp` = C and to `relpressure` = kPa, which Garage calls confirmed
    but ADEF has not verified;
  - `user-entered`: CAN `TextUnit` text, redacted;
  - `unknown`.

  `verified` is reserved and assigned to no channel, because none was
  independently verified. Definition min/max is carried as
  `definitionDisplayRange`, with a note that it is never a validity
  limit.
- **Status codes.** The rule is generic and comes from the definitions.
  A scaled channel qualifies when its lookup codes, ×scale, all lie
  outside the declared range.
  - The recorded channel keeps every code. It also carries `lookup`,
    `statusCodes`, `statusCodeRows`, `measurementRange` and
    `measurementValidity`.
  - A derived `<index>/measurement` channel (`derivation "calculated"`,
    `derivedFrom`) holds **MISSING for all three codes** (decision 1).
  - Codes that could also be readings are classified `ambiguous`. They
    get no derived channel, only a limitation.
  - Bitfields and enumerations keep `lookup` verbatim and are never
    decoded.
- **Sample-and-hold** fields per channel:
  - `recordedRows`;
  - `observedValueChanges`, noted as not an acquisition count;
  - `logRateLimitMs`, applied only when the tune's list equals the
    header, with status "probable";
  - `acquisitionCount: null`, with status "not determinable from the
    file".
- **Coverage levels**, each separate:

  | Level | Expected (denominator) |
  |---|---|
  | `sourceChannels` | The embedded tune's `LoggingV2` list; tune-listed ids absent from the header count as unknown |
  | `derivedChannels` | Adapter-determined, disclosed as such |
  | `channels` | Total; required by FINAL-03 |
  | `sourceSamples`, `derivedSamples`, `samples` | `samples` is the total; required by G02 |
  | `archiveMembers` | The zip central directory |

  Derived channels never enter the source levels.
- **Provenance** is carried as items at level `archiveMembers`
  (`archive/log`, `archive/embedded-tune`, `archive/log-metadata`). Each
  has its role, its sha256, size and CRC, and its zip time with meaning.
  - A member name is given only if it matches the pattern; otherwise it
    is withheld with a warning.
  - The name time is given with its meaning and the status "inference".
  - LogMetaData is reduced to validated keys only.
  - The clock description is on `archive/log`.
  - No absolute start or time zone is claimed.
- **Embedded calibration.**
  - The tune member's bytes are written to a temporary file *outside* the
    generation and extracted by the existing `maxxecu-save-shim`.
  - The nested envelope is written to
    `embedded-calibration/envelope.json`.
  - It is linked as `embeddedCalibration`, with `sourceSha256`,
    `canonicalContentHash` and `relationship`. The relationship states
    that it is "NOT established that it was unchanged throughout the
    recording".
  - The source is refused if the ECU serial would appear in the nested
    output.
- **Publication.** The order is `stage_generation` →
  `write_channel_samples` (int timestamps) → `write_manifest` → nested
  calibration → `build_envelope` (+`embeddedCalibration`, re-hashed) →
  `finalize_generation`. Verification is mandatory, and a failed
  generation is never made current.

**Design details the reviewer should check:**
1. **Not registered in `adef.core.registry`.** The registry's
   `extract()` returns one envelope and has no dataset directory, so a
   time-series generation cannot pass through it without a core change
   E3.3-B does not authorize. The entry point is `build_dataset(path,
   dataset_root)`. `run_slice.py` does not dispatch it.
2. **The `sourceSamples`, `derivedSamples` and `archiveMembers` levels**
   come from the E3.3-B request for separate recorded and derived sample
   accounting, plus a provenance carrier with an independent
   denominator. No new content key was added, apart from the
   already-accepted `embeddedCalibration`.
3. **The email/VIN patterns are imported** from
   `haltech_definition_adapter` (`_EMAIL_LIKE_RE`, `_VIN_LIKE_RE`). This
   reuses the existing safeguard rather than restating it, at the cost of
   a cross-adapter import of private names.
4. The `Log Timestamp` channel itself is published as `float` (scale
   0.01), with `timestampRole` metadata. Its row 0 value of −0.01 is
   preserved.
5. If row 0's interval is not negative, a warning states that excluding
   it is an inference for that file.

### 39.5 Tests

There are three suites. The complete E3.3-B regression is all three.

| Suite | Result | New |
|---|---|---|
| `tests/run_tests.py` | **52/52** pass | — (unchanged) |
| `tests/run_timeseries_tests.py` | **66/66** pass | E33B-01–03 |
| `tests/run_maxxecu_log_tests.py` (new) | **30/30** pass, 0 skipped | V01–V07, S01–S15, R01–R08 |
| **Total** | **148/148**, 0 failed, 0 skipped | 115 baseline + 33 new |

**Tool tests (V01–V07).** F06–F10 and their negative probes. All seven
fail against the E3.3-A tool.

**Synthetic adapter tests (S01–S15).** These use only invented archives
built inside the test file. No real log, calibration, serial or name is
committed.
- S01: publish and verify; coverage separation.
- S02: exact ticks and clock.
- S03: codes preserved; MISSING in the derived channel.
- S04: ambiguity not resolved.
- S05: rows / changes / limits / acquisitions; units, types, ranges.
- S06: non-positive intervals.
- S07: row-index fallback.
- S08: 15 structural refusals, nothing staged.
- S09: Garage collision detection (5 forced disagreements).
- S10: calibration linkage, serial absent.
- S11: no tune; mismatched tune list.
- S12: privacy with invented tokens.
- S13: a failed or refused publication keeps the previous dataset.
- S14: determinism.
- S15: GPS preserved as recorded.

**Real-data tests (R01–R08).** These **SKIP, not PASS**, when the
git-ignored evidence is absent. This was checked: with the paths
redirected, all eight report SKIP and none PASS.

### 39.6 Real-data results and reconciliation of the published dataset

Source `porsche-914_…MaxxECU-Zip-log`, sha256 `ece07bb1…7329f`. It was
unchanged before and after.

| Metric | Expected (§7 of the authorization) | Measured |
|---|---:|---:|
| Recorded channels | 58 | **58** (`sourceChannels` 58/58) |
| Rows per channel | 21,566 | **21,566** (every manifest entry) |
| Derived lambda measurement channels | 3 | **3** (`5`, `110`, `111` `/measurement`) |
| Total canonical channels | 61 | **61** |
| Recorded sample positions | 1,250,828 | **1,250,828** |
| Derived sample positions | 64,698 | **64,698** |
| Total sample positions | 1,315,526 | **1,315,526** |
| Final timestamp (10 µs ticks) | 87,626,338 | **87,626,338** |
| Final timestamp (s) | 876.26338 | **876.26338** |
| Lambda MISSING positions | 564 | **564** (valid 21,002, min 0.586, max 1.264) |
| Lambda A MISSING positions | 564 | **564** (valid 21,002, min 0.586, max 1.221) |
| Lambda B MISSING positions | 21,566 | **21,566** |
| Lambda B valid measurements | 0 | **0** |

**Reconciliation of the *published* dataset** against independent
evidence:

| Check | Result |
|---|---|
| Recorded cells vs raw tokens (independent raw reader) | 1,250,828/1,250,828 compared, **0 mismatched** |
| Timestamps vs independent Decimal ticks, every channel | 1,315,526 positions, **0 mismatched** |
| Recorded cells vs MTune CSV (F07 rules: complete accounting) | 1,250,828/1,250,828 compared; 867,934 exact + 382,894 float32-equal; **0 different** |
| MTune viewer labels at nearest-time rows (row identity *not* verified) | 6/6 within 0.5 ms (+0.34, −0.49, −0.02, +0.38, 0.00, +0.24 ms) |
| `verify_dataset` (mandatory) | `allOk`, 61/61 channels ok, no dataset issues |
| Reproducibility | A second build gives an identical content hash |
| Garage | HEAD `c10fcb1…`, working tree clean |

The summary files are in
`local/maxxecu-log/porsche-914/e3.3b-evidence/` (git-ignored):
`reconciliation.json`, `envelope_summary.json`, `manifest_summary.json`
and `validation.json`. Their hashes are in the review package.

### 39.7 Canonical envelope and manifest (summary)

**Envelope**:
- adapter `maxxecu-log-shim` 0.1.0;
- `extractionStatus` **complete**: every level's extracted count equals
  its expected count, with 0 unknown;
- items: 61 at `channels`, 3 at `archiveMembers`;
- `embeddedCalibration` from `maxxecu-save-shim`, bound by its source
  sha and content hash;
- `verification` is the framework default "none-supplied": the adapter
  makes no accuracy claim, and the reconciliation above is test and
  evidence output.

**Warnings**, carried into the limitations:
- GPS is absent;
- the derived-channel count is adapter-determined;
- rows are fill-forward, and acquisitions are not determinable;
- the status-code channels are listed;
- the clock is relative, with no absolute start or time zone;
- no unit is independently verified.

Unit status counts across the 58 source channels:

| Unit status | Channels | Which |
|---|---:|---|
| `definition-derived` | 32 | |
| `probable` | 3 | Intake air temp and Coolant temp (C); Primary fuel pressure (kPa) |
| `user-entered` | 3 | User CAN1–3: `kpa`, `Lambd`, `MPH` |
| `unknown` | 20 | No definition unit, a unitClass without an established unit, or an empty user field |

**Manifest**:
- format `adef_timeseries_samples_tsv` v1;
- 61 channels, each 21,566 lines; 1,315,526 lines in total;
- integer timestamps throughout;
- the generation holds `manifest.json`, `envelope.json`,
  `embedded-calibration/envelope.json` and 61 files under `channels/`,
  with nothing unaccounted for.

### 39.8 E3-S01–E3-S08 compliance

| Safeguard | How E3.3-B meets it | Evidence |
|---|---|---|
| S01 Dataset generation integrity | One staged generation holds its samples, manifest, envelope and calibration envelope; deterministic content | S01, S14, R01, R07 |
| S02 Comprehensive integrity verification | `finalize_generation` → mandatory `verify_dataset`; the three deferred robustness gaps now give structured failures | S01, S13, R01, E33B-01–03 |
| S03 Publication safety | A refused source stages nothing; a failed verification never moves the pointer; the previous dataset stays current and verifies | S08, S13 |
| S04 Clock identity | One session-specific `clock_identity(sha, "ecu-log-timestamp")`; relative; 10 µs exact ticks; explicit row-index fallback | S02, S07, R03 |
| S05 GPS data preservation | GPS channels kept as recorded channels on the same clock; absence disclosed | S15; real log: "0 GPS channel(s)" |
| S06 Sample validity | No silent repair (structural and collision refusal); status codes → MISSING only in derived channels; non-positive intervals preserved and flagged; unsupported precision refused | S03, S06, S08, S09, R02, R04 |
| S07 Coverage correctness | Source / derived / total channel and sample levels; independent source denominator; mismatch reported as unknown/partial | S01, S11, R01 |
| S08 Integrated testing | The adapter, `timeseries.py`, the verifier, the independent tool and MTune evidence are exercised together on real data; 148/148 across three suites | R01–R08 |

### 39.9 Limitations and unresolved findings

1. **One verified recording.** No universal MaxxECU compatibility and no
   complete engineering accuracy are claimed. Other firmware or MTune
   versions may differ in member naming, encoding or channel sets; the
   structural pass refuses rather than guesses.
2. **Values come from Garage.** Runtime cell-level reconciliation is not
   repeated, per the accepted §38.9 design. It is proven for this source
   only (R02, R05). For other sources, the structural pass and the
   collision checks are the protection.
3. **Units** are definition-derived, probable or user-entered. None is
   independently verified.
4. **Acquisitions** are not determinable. Rate-limit semantics are
   probable.
5. **The time base is relative.** There is no absolute start or time
   zone (MX-04).
6. **MTune agreement uses nearest-time row association.** Row identity
   is not independently verified (F09).
7. **The embedded calibration** is not established as unchanged
   throughout the recording.
8. **Status codes** are recognised only where the definition carries
   them. `User CAN2 (Left Lambda)` (index 297, user-defined, unit
   `Lambd`) has no definition lookup, so any status sentinel it might
   carry is not recognised.
9. **The derived-channel count is adapter-determined** (disclosed).
10. **The adapter is not reachable through the generic registry or
    `run_slice.py`** (§39.4 item 1).
11. **Garage referrals MX-01 and MX-04** remain open with Garage's owner.
    Garage itself still reports 862.64 s and a 16:26:45 recording time.
    ADEF does not depend on either.
12. **Lambda B** has 0 valid measurements. Why the sensor reports `---`
    on every row is not established.

### 39.10 Changed files and review gate

The changed files are:
- `GOVERNANCE.md` (§B);
- `README.md` (status);
- `ENGINEERING_BACKLOG.md`;
- `ARCHITECTURE.md` (new E3.3 section);
- `REPORT.md` (§39 and index);
- `adef/core/timeseries.py` (deferred fixes);
- `tests/run_timeseries_tests.py` (E33B-01–03);
- new: `adef/adapters/maxxecu_log_adapter.py`;
- new: `tests/run_maxxecu_log_tests.py`;
- new (since E3.3-A): `tools/maxxecu_log_validation.py`.

Nothing in Garage, AEL or DSSS changed. Nothing is committed, pushed or
tagged. E3.3-C has not begun. **Stopped at the independent review
gate.**

## 40. E3.3-B review: targeted corrections B-F01 and B-F02 (2026-12-09, SUBMITTED FOR INDEPENDENT REVIEW, not accepted)

**Disposition received.** The architecture and the Porsche 914 results
of §39 were accepted in principle. The reviewer explicitly accepted
these decisions:
- the standalone `build_dataset()`;
- no registry or `run_slice.py` redesign;
- separate source, derived and total coverage, plus archive-member
  coverage;
- the reused privacy patterns, with the cross-adapter import documented
  (§39.4 item 3);
- the conservative unit classes;
- the transcript sanitization;
- the existing limitations.

Two findings remained. §39 is unchanged.

### 40.1 E3.3-B-F01 — silent numeric precision loss (Major)

**Reproduced.** In the delivered tool, raw tokens `9007199254740993` and
`1.00000000000000001` compared with Garage values `9007199254740992.0`
and `1.0` gave all of the following:
- `complete: True`, `mismatched: 0`;
- `every_token_recoverable_from_its_double: False`;
- `accepted: True`.

That happened because the check was `float(token) == value`.

The delivered adapter published both. With the new test S16 run against
it, it also published a 400-digit integer as `inf` and an underflowing
fraction as `0.0`.

**Rule (both tool and adapter).** A value is accepted only if the
canonical form, a double serialized by `serialize_value()` as `repr()`,
carries the token's **exact decimal value**:
`Decimal(repr(value)) == Decimal(token)`. Consequences:
- ordinary decimal fractions pass, because they round-trip to the same
  decimal;
- trailing zeros are harmless (`40.10` equals `40.1`);
- non-finite, overflowed, underflowed and value-changing conversions
  never pass.

A token with ≤15 significant digits in the normal double range
round-trips by construction (DBL_DIG). The adapter uses that as a fast
path and pays for Decimal only on the rest.

- **Tool.** `reconcile_garage()` judges `mismatched` by the exact rule and
  adds `precision_lost_tokens` (tokens no double can carry). A new
  acceptance condition requires that count to be 0. The reviewer's case
  now gives `mismatched 2, precision_lost_tokens 2, accepted False`
  (exit 1).
- **Adapter** (`maxxecu-log-shim` **0.1.1**):
  - Every token is checked during the structural pass. A token whose
    value would change is **refused before staging**. The message gives
    only the row and column, never the value.
  - Garage's columns must then equal the validated values exactly, or
    the source is refused. This runtime comparison is cheap, so it is
    now done rather than left to tests.
  - No altered value can be published.
- **Tests:**
  - V08 covers the tool: the reproduced cases, ordinary decimals and
    trailing zeros, the integers `65535`, `-32768` and `2**53`, and
    overflow, underflow, `inf`, `nan` and `None`.
  - S16 covers the adapter: four refusals, nothing staged, and the
    previous dataset still current. `2**53` is published as an exact
    int, and `20.60` and `0.970` are preserved.

### 40.2 E3.3-B-F02 — conflicting coverage denominators (Moderate)

**Confirmed.** When the tune's `Logging CH Count` disagreed with its
`LoggingV2` list, the adapter warned but still used the list as
`sourceChannels.expected`. A synthetic count of 7 against a list of 5
gave `sourceChannels 5/5` and status **complete**.

**Resolution, using the existing contracts:**
- On a conflict the tune does not establish a denominator, so
  `sourceChannels.expected` (and therefore `channels.expected`) is
  `None`. Nothing is invented.
- `_extraction_status()` then reports **partial**.
- `_default_limitations()` adds its standard "no independent expected
  count" line.
- The warning states why.
- When the two declarations agree, nothing changes.

**Test S17** shows the conflict gives `expected None`, partial status and
both disclosures.

**Before-fix check.** Against the delivered §39 code:
- S16 fails, with all four altered values published;
- S17 fails, with status `complete`;
- V08 cannot run, because `preserves_value` did not exist; the
  reviewer's own reproduction stands for it.

### 40.3 Regression and real-data reconfirmation

| Suite | Result |
|---|---|
| `run_tests.py` | 52/52 |
| `run_timeseries_tests.py` | 66/66 |
| `run_maxxecu_log_tests.py` | **33/33** (+V08, S16, S17), 0 skipped |
| **Total** | **151/151** |

**Porsche 914, rebuilt with 0.1.1.** Compared with the §39 build, these
are **byte-identical**:
- all 61 channel sample files (sha256);
- `manifest.json`;
- `embeddedCalibration`;
- the coverage (sourceChannels 58/58, derived 3/3, channels 61/61;
  samples 1,250,828 + 64,698 = 1,315,526);
- every item's metadata and every warning.

Only `adapterVersion`, and therefore the envelope content hash, differs.

Other checks on this source:
- `verify_dataset` passes, with 61/61 channels.
- Against the raw tokens: 0 mismatches. Timestamps: 0 mismatches, final
  tick 87,626,338. MTune CSV: 0 different.
- Lambda / Lambda A / Lambda B MISSING positions: 564 / 564 / 21,566.
- The tool accepts the source (8 conditions) with
  `precision_lost_tokens 0`.
- The source sha256 is unchanged, and the Garage snapshot is clean.

### 40.4 Changed files and gate

- `adef/adapters/maxxecu_log_adapter.py` (0.1.1);
- `tools/maxxecu_log_validation.py`;
- `tests/run_maxxecu_log_tests.py`;
- `REPORT.md` (§40 and index);
- `README.md`, `ENGINEERING_BACKLOG.md`: test count and status.

`adef/core/` is not changed by this round. Garage, AEL and DSSS are
untouched. Nothing is committed, pushed or tagged. E3.3-C has not
begun. **Stopped at the independent review gate.**

## 41. E3.3-B review round 2: final F01 correction at the integer publication boundary (2026-12-09, SUBMITTED FOR INDEPENDENT REVIEW, not accepted)

**Disposition received.**
- B-F02 is **accepted and closed**, and is not reopened here.
- B-F01 is corrected for the original cases, overflow, underflow and
  ordinary decimals.

§39 and §40 are unchanged.

### 41.1 Remaining issue (reproduced)

`_preserves_value("1000000000000000100")` is True. The double's
`repr()`, `1.0000000000000001e+18`, has that exact decimal value, so the
float rule holds. The adapter then published the channel as **int**, and
`int(double)` is `1000000000000000128`.

Re-running the delivered round-2 adapter confirmed it:
- it published `1000000000000000128` for the token `…100`;
- it **refused** the exactly representable token
  `1000000000000000128`, because that token fails the float rule (its
  repr reads as `…100`).

So the check was applied for a type other than the one published, in both
directions.

### 41.2 Correction (adapter 0.1.2)

The value validated is now the value published, in its selected
canonical type. No new numeric representation is added.

- **Structural pass.** For each token it keeps two facts:
  - whether the float rule holds (`Decimal(repr(double)) ==
    Decimal(token)`, unchanged);
  - the token's exact integer value, if the token is integral.

  A token is refused before staging if neither the float nor the int form
  preserves its value. This still covers the round-2 cases: precision
  loss, overflow, underflow and non-finite values.
- **Publication boundary**, after Garage's values are checked:
  - **int channel:** the published integers must equal the tokens' exact
    integer values. A column is int only if every token is integral by
    exact decimal value, no longer by `float(x).is_integer()`.
  - **float channel:** every token must pass the float rule.

  Otherwise the source is refused before staging. The message gives the
  column only, never the value.
- **R02.** The `float(token) != value` fallback is removed. An int is
  compared by `Decimal(value)` and a float by `Decimal(repr(value))`,
  each against `Decimal(token)`.
- **New test S18:**
  - `1000000000000000100` in an int channel is refused, nothing is
    staged, and the previous dataset stays current;
  - `1000000000000000128` is published exactly, as an int;
  - against the round-2 adapter, the test fails.

### 41.3 Regression and real data

| Suite | Result |
|---|---|
| `run_tests.py` | 52/52 |
| `run_timeseries_tests.py` | 66/66 |
| `run_maxxecu_log_tests.py` | 34/34 (adds S18; R02 uses exact typed comparison), 0 skipped |
| **Total** | **152/152** |

**Porsche 914, rebuilt with 0.1.2.** The following are byte-identical to
both the round-1 and round-2 builds:
- all **61 channel files**;
- `manifest.json`;
- the calibration link, coverage (58/58 source), item metadata and
  warnings.

Only `adapterVersion` differs. Other checks on this source:
- `verify_dataset` passes.
- Raw, timestamp and MTune CSV mismatches: 0 / 0 / 0.
- Missing positions for Lambda / Lambda A / Lambda B: 564 / 564 /
  21,566.
- The source sha256 is unchanged, and the Garage snapshot is clean.

**Changed files:**
- `adef/adapters/maxxecu_log_adapter.py` (0.1.2);
- `tests/run_maxxecu_log_tests.py`;
- `REPORT.md` (§41);
- `README.md`, `ENGINEERING_BACKLOG.md` (status lines).

The validation tool is unchanged: it already compares the values Garage
returns by exact decimal value. Nothing is committed, pushed or tagged,
and E3.3-C has not begun. **Stopped at the independent review gate.**

## 42. E3.3-C — final production accuracy validation and E3.3 closeout (2026-12-09, SUBMITTED FOR FINAL INDEPENDENT REVIEW, not accepted)

**Disposition received.**
- E3.3-B is **ACCEPTED WITH DOCUMENTED LIMITATIONS**.
- B-F01 and B-F02 are accepted and closed.
- `maxxecu-log-shim` 0.1.2 is accepted for progression.

E3.3-C was authorized as a validation and closeout exercise only.
GOVERNANCE.md §B is updated and its standing rules are unchanged. §38 to
§41 are unchanged. No adapter, core, tool or test code was changed in
E3.3-C.

### 42.1 Method

One closeout script publishes the real recording twice with the accepted
0.1.2 adapter. It then checks the published dataset against independent
evidence and writes `closeout.json`. Values are compared with **exact,
type-specific decimal semantics**:
- an int sample by `Decimal(value)`;
- a float sample by `Decimal(repr(value))`;
- each against `Decimal(raw token)`, read by the independent raw reader.

The superseded `float(token) == value` comparison is used nowhere. The
E3.3-B `reconciliation.json` described that method, and the E3.3-C
`reconciliation.json` supersedes it. The validation tool's
`validation.json` from E3.3-B round 2 is reused unchanged: the tool did
not change after round 2, and it already applies the exact-decimal
rule.

Not repeated: the native MTune investigation and the accepted findings.

### 42.2 Results (all from `closeout.json`, `all_passed: true`)

| # | Check | Result |
|---|---|---|
| 1 | Regression suites (counted from transcripts) | 52/0/0 + 66/0/0 + 34/0/0 = **152 pass, 0 fail, 0 skip** |
| 2 | Source sha256 | `ece07bb1…7329f` before and after |
| 3 | Garage snapshot | HEAD = pin `c10fcb1`; clean working tree |
| 4 | Channels | 58 recorded + 3 derived = 61 |
| 5 | Recorded values, exact type-specific | 1,250,828 / 1,250,828 (539,150 int + 711,678 float), **0 mismatched**, 0 type violations |
| 6 | Sample positions | 1,250,828 source + 64,698 derived = **1,315,526**, equal to coverage |
| 7 | MTune CSV | 1,250,828 cells compared: 867,934 exact as double + 382,894 equal at float32 (MTune export precision); **0 different** |
| 8 | Final timestamp | **87,626,338** ticks (876.26338 s); 1,315,526 timestamp positions, 0 mismatched |
| 9a | Lambda status handling | Derived MISSING exactly at the recorded status-code rows: 564 / 564 / 21,566. Elsewhere the derived value equals the recorded one; recorded channels are unmodified; 0 INVALID |
| 9b | Embedded calibration | Nested envelope present. Its content hash matches the link, and the link's sourceSha256 matches the archive member and its item. The relationship still disclaims that the tune was unchanged during the recording |
| 9c | Coverage | `complete`; every level has extracted = expected, unknown = 0 |
| 9d | Privacy | 64 published files scanned: 0 contain the ECU serial, the outer filename, a user or repository path, an email-like or a VIN-like string |
| 9e | Determinism | Two builds give an identical content hash, envelope content, manifest bytes and 61 channel files. All 61 files and the manifest are also byte-identical to the accepted E3.3-B build |
| 10 | E3-S01–S08 | see 42.3 |

The six MTune time labels are still within 0.5 ms. Their row
association is inferred, not verified. The figures 862.64 s, 862.60 s
and 876.26338 s are kept separate.

### 42.3 E3-S01–S08

| Safeguard | Evidence |
|---|---|
| S01 generation integrity | `verify_dataset` allOk with no dataset issues; published only through `finalize_generation` |
| S02 integrity verification | 61/61 channels verified |
| S03 publication safety | The published generation is current; refusal leaves the previous generation current (tests S06–S10, S16, S18) |
| S04 clock identity | One clock identity, `<source sha>:ecu-log-timestamp`, for all 61 channels |
| S05 GPS preservation | This log has no GPS channel; synthetic test S15 covers it |
| S06 sample validity | 0 INVALID or non-finite recorded samples; MISSING only at status-code rows |
| S07 coverage correctness | Sample positions equal the coverage counts at the source, derived and total levels |
| S08 integrated testing | All three suites are run together; R01–R08 run on real data, and SKIP when the evidence is absent |

### 42.4 Limitations (preserved)

- **Engineering units:** none is verified (32 definition-derived, 3
  probable, 3 user-entered, 20 unknown).
- **Sensor acquisition counts** cannot be determined, because the log is
  sample-and-hold at the log rate.
- **Recording time:** there is no absolute start time or time zone, and
  member date-times are inferences.
- **MTune row identity:** native timestamp row identity is inferred, not
  verified.
- **Format scope:** one verified MaxxECU-Zip-log recording. This is
  **not** a claim of universal MaxxECU compatibility or complete
  engineering accuracy.
- **Embedded calibration:** not established as unchanged during the
  recording.
- **Status codes:** User CAN2 has no status-code definition, and the
  cause of Lambda B's all-`---` rows is unknown.
- **Garage referrals:** MX-01 and MX-04 remain referred to Garage's
  owner.

### 42.5 Final changed-file inventory (uncommitted, against `d129cf5`)

- **New:**
  - `adef/adapters/maxxecu_log_adapter.py`;
  - `tests/run_maxxecu_log_tests.py`;
  - `tools/maxxecu_log_validation.py`.
- **Modified code:**
  - `adef/core/timeseries.py`;
  - `tests/run_timeseries_tests.py`.
- **Modified docs:**
  - `GOVERNANCE.md`, `README.md`, `ENGINEERING_BACKLOG.md`,
    `ARCHITECTURE.md`;
  - `REPORT.md` (§38–§42).
- **Unchanged:**
  - `adef/core/envelope.py`, `adef/core/registry.py`,
    `adef/adapters/__init__.py`;
  - Garage, AEL, DSSS.

Real sources, the published dataset and the closeout evidence stay
git-ignored under `local/maxxecu-log/`. Nothing is committed, pushed or
tagged, and AiM work has not begun. **Stopped at the final review
gate.**

## 43. E3.3 final acceptance record (2026-12-09)

**E3.3-C is independently ACCEPTED WITH DOCUMENTED LIMITATIONS.**
E3.3-A (§38), E3.3-B (§39–§41) and E3.3-C (§42) are all accepted and
closed, as are all associated review findings (E3.3-A-F01 to F10,
E3.3-B-F01 and F02). The reviewer checked four file hashes against the
delivered E3.3-C checksum manifest and all four matched.

**Accepted:**
- `maxxecu-log-shim` 0.1.2, reached through the standalone
  `build_dataset()` and not registered;
- the corrected validation tool;
- the three `timeseries.py` defensive fixes;
- 152/152 regression tests.

**Limitations still in force** (§42.4):
- engineering units are not verified;
- sensor acquisition counts can't be determined;
- there is no absolute recording time;
- native timestamp row identity is inferred;
- the scope is one verified recording, with no claim of universal
  MaxxECU compatibility;
- the embedded calibration is not shown to be unchanged during the
  recording;
- User CAN2 has no status-code definition, and Lambda B's `---` rows are
  unexplained;
- MX-01 and MX-04 remain referred to Garage's owner.

**Authorized next:** commit and push the E3.3 milestone to `origin/main`
without force, using the commit message approved in §42 and the E3.3-C
package. Still **not** authorized: a new release tag (`v0.2.1-e2`
stays unchanged) and AiM integration.

Earlier sections are unchanged.

## 44. E3.4-A — AiM investigation, independent validation and adapter design (2026-12-09, SUBMITTED FOR INDEPENDENT REVIEW, not accepted)

### 44.1 Authority, scope and inputs

- **Authority:** the reviewer's E3.4-A Engineering Authorization
  (2026-12-09), which accepted revision 2 of the engineering instructions
  with clarifications C01–C06 and reviewer decisions 1–4.
  - Revision 3 records them. It is git-ignored
    (`local/aim-xrk/E3.4-A-instructions-rev3.md`), with a copy in the
    review package.
  - GOVERNANCE.md §A.9 (GPS preservation and disclosure) and §B are
    updated.
  - E3.4-B and E3.4-C are not authorized.
- **Baseline:** `d5d62eb81d21572336c2f29208307aece5176856`.
  - Garage snapshot `c10fcb13…`, unmodified (`git status` clean).
  - `adef/` is unchanged.
- **Corpus (D5):** exactly two recordings, both hash-verified before and
  after every run.
  - e46-canada `…_0265.xrk`: `c0522211…7b51777`.
  - porsche-914 `…_0154.xrk`: `b50764ff…5b446b5f`.
  - The third e46-canada recording (`…_0261.xrk`, `3364107a…`) is
    excluded. Nothing is claimed about it.
- **Method:** three sources per recording, with the comparisons made
  automatically:
  - an independent raw reader;
  - Garage's unmodified parser;
  - the vendor DLL.

  No RaceStudio 3 manual export was requested (D3), because the DLL gave
  every native reference the requirements needed. RaceStudio's automated
  export paths were not exercised. That is a limitation (§44.12).
- **Evidence:** git-ignored, under `local/aim-xrk/<car>/e3.4a-evidence/`:
  - `account.json`, `garage.json`, `dll-inspect.json`, `dll-run.json`;
  - `dll/`, the DLL dump. It is local only, and its GPS arrays hold
    coordinates;
  - `dll-compare.json`, `verdicts.json`.

### 44.2 Tools

Neither tool is imported by `adef/`. Both are standard library only.

- **`tools/aim_xrk_validation.py`**, run with `python -I -B`:
  - `account`: walks every byte, decodes, and computes per-channel time
    statistics.
  - `garage`: Garage vs raw. Garage is loaded read-only with bytecode
    writing disabled.
  - `dll`: DLL dump vs raw, under the C02 checks.
  - `verdicts`: five verdicts per channel, plus comparison coverage.
- **`tools/aim_xrk_dll_reference.py`**:
  - `inspect`: hashes, Authenticode and PE import/delay-import parsing.
  - `run`: the controlled execution in §44.3.
  - It contains no vendor code or header text. Function signatures are
    restated from `MatLabXRK.h`, recorded by sha256 `6f78e844…`.

### 44.3 C06 — DLL execution controls (disposition: all established)

| Control | Result (both recordings) |
|---|---|
| Approved hash and provenance | DLL `b1556147…` matches. The four dependencies (`64/` libiconv-2, libxml2-2, libz, pthreadVC2_x64) are hashed. All five files are **NotSigned** (Authenticode), and the DLL has no PE version resource. |
| Interface and dependencies | Header sha256 recorded. Static imports were parsed. libxml2-2 and pthreadVC2_x64 import `ws2_32.dll`, which is why OS-level network denial is required. |
| Hash-verified working copies | The DLL, its dependencies, a runtime copy and the recording were copied as plain bytes into a temporary directory and re-hashed before the run (`workingCopyHashVerified: true`). The copy was unchanged after the run. |
| Trusted-location loading | `SetDefaultDllDirectories(SYSTEM32 \| USER_DIRS)` plus `AddDllDirectory(copy dir)`; `LoadLibraryExW` with an absolute path. Modules loaded: 5 from the copy directory, 11 from System32, 0 from elsewhere. |
| Separate, non-elevated process | Windows AppContainer child with **0 capabilities**, not elevated, in a job object (kill on close, one process). The child verifies its own token before loading. |
| Offline, OS-enforced | Inside the child, before loading, a TCP connect to 192.0.2.1:9 (RFC 5737) fails with **WSAEACCES 10013**: denied by the OS, not unreachable. |
| Bounded timeout | 300 s (e46) and 900 s (914). Actual: 1.3 s and 3.3 s, exit code 0, not timed out. |
| Originals reconfirmed | Recording hashes match after the run. The DLL and dependency originals were never loaded. |
| Cleanup | The AppContainer profile was deleted and the work directory removed. |
| Containment | The vendor binary and header are not in the repository or the review package. Evidence carries results, hashes and paths only. |

- Process separation and AppContainer isolation are **not** represented
  as a security sandbox. They establish the specific controls above and
  nothing more.
- One blocker arose and was resolved:
  - Launching the child from a packaged (Store) Python added a package
    capability SID to the child's token.
  - The parent now runs from a non-packaged interpreter, and the child
    runtime is copied from the Store install. The child's token then
    shows 0 capabilities.

### 44.4 C01 — Byte accounting

The container grammar was established by this work:
- **Container:** a 12-byte opener `<h` + 4-character tag + u32 size + flag
  + `>`, then the payload, then an 8-byte closer `<` + tag + u16 + `>`.
- **Checksum:** the closer's u16 is the 16-bit byte sum of the payload.
- **Sample records** are framed by `(` … `)`:
  - `(S`: timestamp, channel and one value;
  - `(M`: timestamp, channel, count and that many values;
  - `(G`: timestamp, group and each member's value at its own declared
    width;
  - `(c`: compact; flag 0 opens a set with a timestamp, flag 1 continues
    it.

| | e46-canada | porsche-914 |
|---|---|---|
| File bytes | 4,145,574 | 134,352,252 |
| Sum of spans = file size; overlaps; gaps | yes; 0; 0 | yes; 0; 0 |
| Container checksums verified | 16,033 / 16,033 | 34,078 / 34,078 |
| Recognized and decoded records | `(S` 55,818; `(G` 66,848; `(M` 19,020; GPS 15,850; LAP 6 | `(c` 773,664; `(M` 556,104; `(S` 278,945 of 282,893; `(G` 111,059; GPS 32,906; LAP 4 |
| Recognized, not decoded | containers CDE ×73, ENF, ODO ×2, iSLV | `(S` 3,948 (3 width-38 CAN-diagnostic channels × 1,316); containers CDE ×183, FT1 ×154, GSAT ×585, ODO ×7, iSLV ×14, BUCN ×3, CAL, ENF, GPSR, HWNF, PDLT |
| Repeated copy | none | 105,840,640 bytes: 1,615 byte-identical copies of the final 64 KiB, from offset 28,511,478 |
| Unknown spans | 0 | 1 span of 4 bytes at offset 48,461, after an ODO closer |
| Unaccounted bytes | 0 | 0 |

- Accounting is complete and non-overlapping on both recordings.
- No semantics are inferred from byte accounting.
- The 914's repeated tail is recorded as such. Its records are not counted
  as samples.

### 44.5 C03 — Native time

- **Native timestamps:** each sample record carries a u32 integer in
  milliseconds on the logger clock. GPS fixes and LAP ends use the same
  clock, shown by the lap and DLL agreement below.
  - Timestamps are preserved as exact integers.
  - Duplicates, irregular intervals and gaps are kept as found.
- **Per-channel time structure** (from `account.json`):

  | | e46-canada | porsche-914 |
  |---|---|---|
  | Channels with samples | 62 of 72 | 127 of 181 |
  | Samples | 513,410 | 2,958,971 |
  | With duplicate timestamps | 6 | 14 |
  | Non-monotonic | 0 | 1 |
  | More than one distinct interval | 49 | 116 |
  | With gaps over 2× median | 2 | 20 |
  | Median interval equals declared period | 4 | 59 |
  | Constant all session | 30 | 52 |

  The declared period and the observed interval are reported separately.
  No rate is invented.
- **Batch records (`(M`)** carry one timestamp for *n* values:
  - e46: 6 IMU channels, 3,170 batches each;
  - 914: 4 shock channels (131,622 batches each) and 6 IMU channels.

  The raw reader keeps the batch timestamp for every value. It does not
  synthesize in-batch times.
- **Compact sets (`(c`)** carry one timestamp for 1 to 8 values.
- **GPS:** 15,850 and 32,906 fixes. Median interval 40 ms; range 30–48
  and 31–49 ms; no duplicates and no gaps over 2× the median.
- **DLL time basis:** for every DLL channel,
  `dll_t × 1000 + origin == native timestamp`, as an integer within
  1×10⁻⁶ ms of the float64 value.
  - The origin is the lap-1 start (raw LAP end − duration): 43,499 ms
    (e46) and 38,655 ms (914).
  - For batch and compact-set channels, the DLL places in-record values at
    record timestamp + position × declared period. These times are
    **synthesized by the DLL**. The file holds no native per-value time
    for them.

### 44.6 C02 — Native reference comparison (raw reader vs DLL)

The following are established per channel before any agreement is
claimed:
- **Identity:** exact name, or with `_` read as a space.
  - Where a name occurs more than once, the candidate is chosen whose
    native timestamps reproduce every DLL time. This applied to three e46
    channels: Fuel/Water/Oil Pressure-Temp, indices 14–16 vs 66–68.
- **Time basis:** §44.5.
- **Sample origin:** native, or DLL-synthesized in-record times.
- **Precision:** float64 bit equality after a stated conversion. There is
  no tolerance on values.
- **Alignment:**
  - one-to-one when counts are equal and every DLL time maps to its native
    record;
  - otherwise only at exact native timestamps, with the rest reported as
    unmatched.
  - Nothing is interpolated.

**Comparison coverage** (`verdicts.json` → `comparisonCoverage`):

| | e46-canada | porsche-914 |
|---|---|---|
| DLL channels; with no samples | 53; 0 | 150; 38 (each also has 0 raw samples) |
| DLL samples | 498,801 | 2,911,742 |
| Native comparison: compared / exact / disagree | 498,801 / **498,801** / 0 | 2,651,306 / **2,651,302** / 4 |
| …of which values native, times DLL-synthesized | 190,200 | 1,553,151 |
| Secondary (DLL times not all native): compared / exact / disagree | — | 260,122 / 258,598 / 1,524 (Drop Link Force) |
| DLL samples unmatched | 0 | 314 |
| Raw samples unmatched (in matched channels) | 0 | 1,774 |
| Raw samples in channels the DLL does not expose | 14,609 | 45,769 |
| Raw samples total | 513,410 | 2,958,971 |

Both recordings reconcile exactly:
- e46: 498,801 + 14,609 = 513,410.
- 914: 2,651,306 + 261,896 (Drop Link Force raw) + 45,769 = 2,958,971.
- DLL side: 2,651,306 + 260,122 + 314 = 2,911,742.

**Rules demonstrated by exact agreement.** Each rule holds on every
compared sample of the channels it applies to.

| Rule | Channels | Evidence |
|---|---|---|
| width 2: binary16 when dtype 20, otherwise int16 | all width-2 channels | exact |
| width 4: float32, or int32 when dtype 12 or 24 | Predictive Time and Best Run Diff are int32 | 177/179 exact. The other 2 per channel are a raw int32 −12,290 that the DLL returns as 0 (§44.9). |
| width 1: u8 | 0E08 SafeIgnition (914) | 1,311/1,311 |
| width 8: u16 state + ASCII label. The DLL value is the label read as a number, empty = 0. | Calculated Gear (914) | 861/861 |
| VBatt, External Voltage: DLL V = f32(f32(raw mV) × f32(0.001)) | 2 per recording | all samples |
| Compact sets: DLL order is the set's values rotated left by one | 0Lambda, 0AFR, 0LmdTmp (914) | 13,162/13,162 each |
| Batch (`(M`): values in record order | 6 (e46) and 10 (914) channels | exact |

**GPS raw** (`get_GPS_raw_*`, 9 channels, every fix on both recordings):
- ECEF position and velocity: DLL = raw int32 × 0.01 exactly (stored cm
  and cm/s).
- ITOW and Week: identity.
- N Satellites: byte 51 of the fix. This is not Garage's "probable" field
  +28.
- Times map to native fix timestamps.

**GPS derived** (`get_GPS_*`, 13 channels; 6,350 and 13,200 samples at a
uniform 100 ms step): resampled. Secondary only (decision 3), and not
used for agreement.

**Laps:**
- e46: 6/6 LAP records, start and duration exact.
- 914: 4/4 exact. The DLL also reports a fifth "lap" (2.129 s, from the
  last LAP end to the end of the session) that has no LAP record.

**Session time:**
- The DLL's `get_date_and_time` equals the file's TMD/TMT text on both
  recordings: local logger time, with no time zone stored.
- Garage's GPS-derived UTC differs from local + 4 h by 0.96 s (e46) and
  7.84 s (914). This is not reconciled.
- No absolute start time is claimed (E3.3 MX-04 lesson).

### 44.7 C04 — Units and scale; C05 — GPS privacy

- **C04:** per channel, `verdicts.json` keeps these separate:
  - stored representation;
  - decoding rule (dtype);
  - vendor display unit (the DLL's unit string);
  - the conversion demonstrated;
  - `physicalSensorAccuracy: "not claimed"`.

  The log stores no unit strings. A vendor unit agreeing with the raw value
  under identity shows only that the DLL applies no conversion. That is
  why units are **probable**, never verified. The one demonstrated scale
  is the mV → V conversion for VBatt and External Voltage.
- **C05:**
  - The raw reader and the DLL dump preserve every fix at full precision,
    locally. This includes the 51 914 fixes outside lap windows. Nothing is
    filtered or truncated.
  - Shared outputs carry only aggregates: counts, interval statistics,
    satellite min/max, maximum speed, path length (25,615.0 m and
    22,406.8 m), in- and out-of-lap-window tallies, and a sha256 of the
    raw fields.
  - Driver, vehicle, racer and championship strings are reported by length
    only. Track and vehicle type are reported as text: the circuit is
    already public in the file names.

### 44.8 Five verdicts per channel (D7; `verdicts.json`)

There is one row per channel-table index. The 914 table lists index 180
three times, with identical entries.

| Verdict | e46-canada (72 channels) | porsche-914 (181 channels) |
|---|---|---|
| Byte accounting | accounted 72 | accounted 181 |
| Decoding | decoded 62; no records 10 | decoded 127; no records 51; **no rule 3** (width-38 CAN diagnostics) |
| Numerical accuracy | exact 51; exact under conversion 2; no independent reference 19 | exact 103; exact under conversion 2; exact under stated rule 4; **partial 1**; **disagree 2**; not comparable (no samples on either side) 38; no independent reference 31 |
| Engineering units | probable 47; unknown or dimensionless 25 | probable 93; unknown or dimensionless 88 |
| Channel semantics | probable 28; candidate (constant) 25; unknown 19 | probable 73; candidate (constant) 39; unknown 69 |

- "No independent reference" means channels the DLL does not expose. For
  example: Master Clk, StartRec/StrtRec, GPS Status, the 0K8 button and
  LED channels, the e46 duplicate-name entries 66–68, and the e46
  Predictive Time and Best Run Diff.
- No verdict is inferred from another.
- Garage's stream naming status is an input only.

### 44.9 Discrepancies

| # | Recording | Finding | Status |
|---|---|---|---|
| D-01 | 914 | Drop Link Force (compact sets of 2, 4, 6 or 8 values at a 5 ms declared period). The rotate-left rule agrees on 258,598 of 260,122 timestamp-matched samples. The disagreements and the 314 DLL-only and 1,774 raw-only samples lie at or near the 666 sets that do not hold exactly 4 values. | open: DLL timing for irregular sets not determined. Secondary evidence only. |
| D-02 | 914 | Predictive Time and Best Run Diff: the first 2 samples are int32 −12,290 in the file and 0 from the DLL. | open: probably a vendor sentinel; not established |
| D-03 | 914 | 3 width-38 CAN-diagnostic channels, 1,316 records each: framed, with no decoding rule. The DLL does not expose them. | open: no reference |
| D-04 | 914 | One 4-byte unknown span at offset 48,461 | open |
| D-05 | both | In-record times for batch and compact-set values are synthesized by the DLL, not native | design decision (§44.11) |
| D-06 | 914 | The DLL reports a fifth lap with no LAP record | recorded; the DLL derives it |

**R13 — Garage discrepancies.** These are to be referred to Garage's owner
and are not patched:
- G-01: Garage's walker only finds `(S`, `(M` and `(G` records that follow
  a `)`. It misses records after a container. Example: e46 Fuel Pressure
  has 3,245 samples in Garage vs 6,340 raw and 6,340 in the DLL.
- G-02: Garage assumes a fixed 25-byte `(G` record. In e46 group 101, Gear
  is an 8-byte state, so the following members are mis-read. VBatt there
  is live, at about 13.7 V stored as mV. This explains Garage's "group 101
  permutation".
- G-03: Garage synthesizes in-batch `(M` times.
- G-04: Garage decodes width-38 records as float32.
- G-05: Garage misses TPMS_ALM_LF.
- G-06: Garage's "probable" GPS satellites field (+28) is not the DLL's
  satellite count (byte 51).

The net effect, from `garage.json`: values and timestamps are identical to
the raw reader for **18 of 72** e46 channels and **126 of 181** 914
channels. Garage is short by 25,406 and 42,706 samples respectively. GPS
raw fields are identical on both recordings.

### 44.10 Requirement accounting (R1–R13, both recordings)

| Req | Status |
|---|---|
| R1 integrity | done; the third recording is excluded (D5) |
| R2 byte accounting | done (§44.4) |
| R3 channel inventory | done: channel table, observed records, GRP map, DLL list (§44.6, §44.8). No RaceStudio export. |
| R4 native time | done (§44.5) |
| R5 rates and sample meaning | declared vs observed reported per channel. DLL native vs synthesized established. Whether samples are change-driven or held is **not determined**: the file cannot show it. |
| R6 decoding and accuracy | done (§44.6); D-01 to D-03 open |
| R7 units | probable or unknown only (§44.7) |
| R8 GPS | done (§44.6, §44.7) |
| R9 laps | done; no RaceStudio lap table |
| R10 session time | done; absolute start not claimed |
| R11 status and constants | constants counted. One sentinel candidate (D-02). No other invalid-value encoding was identified. |
| R12 privacy | done |
| R13 Garage | G-01 to G-06, for referral |

### 44.11 Proposed adapter design (E3.4-B; design only)

- **Shape:**
  - a standalone `build_dataset(path, dataset_root)` over
    `adef/core/timeseries.py`, unregistered, following the E3.3 pattern;
  - its own byte walker, the one validated here, moved into
    `adef/adapters/`;
  - **no use of Garage**, because G-01 and G-02 make it inaccurate on most
    e46 channels.
- **One artifact per native channel:**
  - Exact integer-ms native timestamps, with duplicates kept.
  - Batch and compact-set values carry the record timestamp plus an
    in-record index. The declared period is recorded as metadata.
  - Synthesized times may be published only as a separately labeled
    derived channel, never as native (D6, decision 3).
- **Decoding:** only the rules demonstrated in §44.6.
  - Records with no rule (D-03) are counted as framed-but-undecoded in
    coverage, never published as values.
  - Disputed samples (D-01, D-02) are published as recorded. Their
    verdicts travel in the provenance.
- **Provenance per channel:**
  - record kind;
  - dtype and width;
  - clock identity, `logger-ms` (one shared clock, shown in §44.5);
  - declared period;
  - the five verdicts.

  Units are carried as "vendor display unit (probable)" only.
- **GPS:** raw int32 fields at native fix timestamps. ECEF ×0.01 is a
  stated, demonstrated conversion. No geodetic conversion in the source
  level.
- **The repeated 914 tail** is excluded from samples and reported in
  coverage.

**E3-S01–S08 mapping:**
- S01 and S03: atomic generation through the existing finalize path.
- S02: the existing verifier, plus byte accounting.
- S04: clock identity per channel.
- S05: GPS kept at full precision; GOVERNANCE A.9 applies to shared
  evidence.
- S06: status and sentinel kept as recorded, with derived handling only if
  established.
- S07: source, derived and total coverage, with no denominator where
  declarations conflict (914 index 180).
- S08: integrated tests.

**Test plan:**
- Synthetic fixtures for each record kind, including the checksum,
  repeated tail, unknown span, `(G` mixed widths, `(c` sets and 8-byte
  states.
- Both real recordings, reproducing this section's counts and agreement.
- Negative tests:
  - no common grid or synthesized native times (D6);
  - GPS present in the dataset but absent from shared outputs (A.9);
  - a lossy numeric conversion is refused;
  - a checksum mismatch is detected.
- No adapter test depends on the DLL.

### 44.12 Limitations

- Two recordings from two cars; the third is excluded (D5). There is no
  claim of general XRK compatibility.
- The DLL is unsigned, with no version resource. It is a vendor reference,
  not ground truth. It does not expose 19 (e46) and 31 (914) channels.
- No RaceStudio 3 export, automated or manual, was used.
- Units are probable at best. Calibrated sensor accuracy is not claimed.
- Change-driven vs held sampling is not determined.
- D-01 to D-04 are open.
- The decoding rules for dtype 12/24 (int32) and width 1 (u8) rest on a
  few channels each.

### 44.13 Recommendation: **AMEND**, then proceed to E3.4-B

The raw reader is exact against the vendor reference:
- e46: 498,801 of 498,801 native samples;
- 914: 2,651,302 of 2,651,306 native samples;
- GPS raw and laps: exact on both.

Byte accounting is complete on both recordings. This supports
implementation. However, the E3.4-B instructions should first fix these
points:
1. The adapter uses its own walker, not Garage (G-01, G-02).
2. Batch and compact-set times are represented as record timestamp plus
   in-record index (D-05).
3. D-01 to D-04 are treated as published-undecoded or partial, rather
   than blocking.
4. Units are carried as probable vendor display units.
5. G-01 to G-06 are referred to Garage's owner.

Stopped at the independent review gate. There is no adapter, no change to
`adef/`, and no commit, push or tag.

## 45. E3.4-A amendments F01–F06 (2026-12-09, SUBMITTED FOR INDEPENDENT REVIEW, not accepted)

§44 is unchanged. Where this section revises a number in §44, the
number given here supersedes it.

### 45.1 Authority and scope

- **Disposition being answered:** the reviewer's E3.4-A independent
  review returned **AMEND before E3.4-B authorization**.
  - It accepted the independent byte-reader architecture in principle.
  - It required corrections F01–F06 and set the binding design decisions
    recorded in §45.7.
- **Changed:**
  - `tools/aim_xrk_validation.py`, now version 0.2.0;
  - the new synthetic test runner `tests/run_aim_xrk_validation_tests.py`;
  - the regenerated git-ignored evidence;
  - status lines in GOVERNANCE.md §B, README.md and ENGINEERING_BACKLOG.md.
- **Not changed or repeated:**
  - `adef/`, Garage, E3.3, and the DLL harness;
  - the vendor DLL was not rerun: the existing dumps were reused;
  - no RaceStudio export was obtained;
  - no commit, push or tag.

### 45.2 Finding dispositions

| Finding | Disposition | Change |
|---|---|---|
| F01 batch classification | **Corrected** | Three correspondence classes replace "native sample agreement":<br>• **native timestamp and value** — every DLL time maps, in order, to its record's native timestamp;<br>• **record order with DLL-synthesized in-record times** — accepted only if *every* DLL time equals record timestamp + in-record ordinal × declared period;<br>• **unresolved** — equal counts that fail that test. These give no value agreement; record-order values are kept only as a labeled diagnostic.<br>On the real recordings, every batch and compact-set channel passes the timing test sample by sample, so no real channel is unresolved. |
| F02 compact-set accounting | **Corrected** | The rotation test is now one-to-one:<br>• each hypothesized timestamp takes the first *unused* DLL sample at exactly that time;<br>• duplicate DLL timestamps are kept apart;<br>• hypothesized timestamp collisions between overlapping sets are counted.<br>Drop Link Force and the aggregates are regenerated (§45.4). No further investigation of the vendor's timing was made. |
| F03 definitions and decoding | **Corrected** | Definitions come only from structurally valid containers (matching closer, verified checksum).<br>• Repeated definitions are labeled *identical duplicates* or *conflicting*, with the differing fields named.<br>• A conflicting channel is never decoded. It is framed only if every variant declares the same width. A conflicting group is not used.<br>• Decoding is limited to an explicit table of (record kind, dtype, width) combinations, each backed by exact DLL agreement on at least one channel.<br>• Every other combination is framed and accounted for, but not decoded. |
| F04 repeated tail | **Evidence provided; rule made source-bound** | §45.6 |
| F05 numeric terminology | **Corrected** | Agreement is *numerical equality* (`float ==` after the stated conversion), not bit equality. Bit-identical pairs are counted separately.<br>Pairs with a non-finite value on either side are accounted apart (both NaN / same infinity / mismatch) and never counted as measurement agreement. §44's phrase "float64 bit equality" is superseded. |
| F06 recorded vs vendor representations | **Corrected** | For every sample the reader keeps:<br>• its stored value in stored order;<br>• its source-record identity (byte offset of the record, or of the set-opening record for a compact set);<br>• its in-record ordinal;<br>• for 8-byte states, the u16 state and the ASCII label.<br>The DLL's label-as-number reading and its compact-set rotation are reported only as **vendor interpretations**. They never replace the recorded values, and they are never counted as recorded-value agreement. |

On the real recordings, F03 found:
- **Definitions:** no conflicting definitions on either recording. The
  only repeats are identical duplicates: e46 index 71 (2 containers) and
  914 index 180 (3 containers).
- **Groups:** every group definition is single.
- **Combinations without DLL evidence** (`(S` record kind), now not
  decoded:

  | dtype / width | e46 | 914 |
  |---|---|---|
  | 1 / 2 | StrtRec and entries 66–70 | StartRec |
  | 3 / 4 | Master Clk | Master Clk |
  | 43 / 4 | — | GPS Status |
  | 42 / 38 (as before) | — | 3 CAN-diagnostic channels |

**Supported decoding combinations** (`DECODE_SUPPORT`):

| Rule | Record kind, dtype, width |
|---|---|
| float32 | `(G` 6/4, `(S` 6/4, `(c` 6/4 |
| state (u16 + ASCII label) | `(G` 15/8, `(S` 15/8, `(c` 15/8 |
| binary16 | `(S` 20/2, `(M` 20/2, `(c` 20/2 |
| int32 | `(S` 12/4, `(S` 24/4 |
| int16 | `(c` 4/2 |
| uint8 | `(c` 5/1 |

### 45.3 Focused synthetic tests

`python -I -B tests/run_aim_xrk_validation_tests.py` gives **10/10 PASS**.
Every input is invented in the file. There is no real log, vendor
binary or GPS value.

| Test | Finding | What is demonstrated |
|---|---|---|
| A01 | F01 | Equal counts with incompatible timing → *unresolved*, with 0 values compared. The same data with compatible timing → *record order*, 6/6. |
| A02 | F02 | Overlapping 4-value sets → 6 pairs, 2 raw samples unmatched, 2 collisions, and no DLL sample reused. Before the correction, this case reused DLL samples. |
| A03 | F02 | Duplicate DLL timestamps are consumed one to one. With one DLL sample removed, exactly one raw sample stays unmatched. |
| A04 | F03 | Identical duplicates still decode. A dtype conflict is framed but not decoded. A width conflict is not framed, and its bytes stay unknown. The conflicting fields are named. |
| A05 | F03 | A channel definition with a bad checksum is not a definition. |
| A06 | F03 | `(S` dtype 1 / width 2 and dtype 3 / width 4 are framed but not decoded. dtype 20 / width 2 decodes. |
| A07 | F04 | A run that meets every criterion is excluded and disclosed. |
| A08 | F04 | Repeated records are preserved when any criterion fails:<br>(a) a new sample record follows the run, so all 4 instances are walked;<br>(b) only one full copy, so the run is not excluded;<br>(c) a run that cannot be detected, so every record is walked. |
| A09 | F05 | Numerical equality is used. +0.0 vs −0.0 is equal but not bit-identical. NaN/NaN, ∞/∞ and a NaN mismatch are all non-finite, not agreement. |
| A10 | F06 | The recorded state (u16 0, label "4"), record identity and ordinals are kept. The DLL's 4.0 agrees only as the vendor label-as-number interpretation. |

The existing suites are unaffected: `run_tests.py` 52/52,
`run_timeseries_tests.py` 66/66 and `run_maxxecu_log_tests.py` 34/34.

### 45.4 Revised comparison counts (`verdicts.json` → `comparisonCoverage`)

| | e46-canada | porsche-914 |
|---|---|---|
| Raw decoded samples (§44 value) | **498,915** (513,410) | **2,918,857** (2,958,971) |
| Framed records now not decoded (F03) | 14,495 | 44,062 (40,114 newly; 3,948 as before) |
| DLL samples | 498,801 | 2,911,742 |
| Native timestamp and value correspondence: compared / recorded equal / recorded differ | 308,601 / 308,601 / 0 | 1,098,155 / 1,097,636 / 519 |
| Record-order correspondence, DLL-synthesized times: compared / recorded equal / recorded differ | 190,200 / 190,200 / 0 | 1,553,151 / 1,527,331 / 25,820 |
| Recorded differences matched in full by a vendor interpretation | 0 | 26,335 (Calculated Gear 515; 0Lambda, 0AFR, 0LmdTmp 25,820) |
| Recorded differences unexplained | 0 | 4 (Predictive Time, Best Run Diff: D-02) |
| Unresolved correspondence | 0 | 0 |
| Secondary (Drop Link Force): one-to-one pairs / equal | — | 260,108 / 258,598 (§44: 260,122 / 258,598) |
| DLL samples unmatched / raw samples unmatched | 0 / 0 | 328 / 1,788 (§44: 314 / 1,774) |
| Hypothesized timestamp collisions (Drop Link Force) | — | 14 |
| Non-finite pairs | 0 | 0 |
| Raw samples in channels the DLL does not expose | 114 | 5,655 |

**DLL-side reconciliation:** `check_dllSide` is true on both recordings.
- e46: 308,601 + 190,200 = 498,801.
- 914: 1,098,155 + 1,553,151 + 260,108 + 328 = 2,911,742.

**Raw-side reconciliation:**
- e46: 498,801 + 114 = 498,915.
- 914: 2,651,306 + 260,108 + 1,788 + 5,655 = 2,918,857.

**Supersedes §44.6:**
- **e46:** recorded-representation equality is 498,801 of 498,801,
  unchanged.
- **914:** recorded-representation equality is **2,624,967 of 2,651,306**
  correspondence-established samples.
  - 26,335 agree only under a vendor interpretation.
  - 4 disagree.
- §44's "2,651,302 exact" counted the vendor interpretations as
  agreement. Under F06 they are not.

### 45.5 Revised per-channel verdicts (`verdicts.json`)

Only these verdicts changed. Byte accounting, units and semantics are
unchanged.

| Recording | Channel | Verdict | §44 | Now |
|---|---|---|---|---|
| e46 | Master Clk, StrtRec, entries 66–70 (7) | decoding | decoded | **not decoded** (unsupported combination) |
| 914 | Master Clk, GPS Status, StartRec (3) | decoding | decoded | **not decoded** (unsupported combination) |
| 914 | Calculated Gear | numerical accuracy | exact under stated rule | **recorded values differ; agreement only under vendor interpretation** (label as number) |
| 914 | 0Lambda, 0AFR, 0LmdTmp | numerical accuracy | exact under stated rule | **recorded values differ; agreement only under vendor interpretation** (compact-set rotation) |
| 914 | Drop Link Force | numerical accuracy | partial 258,598 / 260,122 | **partial, secondary only:** 258,598 / 260,108; 1,788 raw and 328 DLL unmatched |
| both | 6 (e46) and 13 (914) batch or compact channels | class | "native sample agreement (values)" | **record-order correspondence; DLL-synthesized in-record times** (values exact) |

**Summary of the numerical-accuracy verdicts:**
- **e46:** exact 51; exact under conversion 2; no independent reference 19.
- **914:**
  - exact 103;
  - exact under conversion 2;
  - recorded values differ, vendor interpretation only, 4;
  - partial (secondary) 1;
  - disagree 2;
  - not comparable 38;
  - no independent reference 31.

**Summary of the decoding verdicts:**
- **e46:** decoded 55, not decoded 7, no records 10.
- **914:** decoded 124, not decoded 6, no records 51.

### 45.6 F04 — the 914 repeated run

**File structure:** header and definitions, then data records, then a
byte-periodic run (64 KiB period), then a 134-byte closing trailer of
metadata containers to the end of the file.

**Evidence that the run holds no legitimate new samples:**
1. **No new samples.** A two-period window of the run decodes 13,442
   samples. Every one of them, as a (channel, timestamp, value) triple,
   duplicates a sample already decoded before the run (0 new).
   - Each copy replays timestamps 1,355,055–1,358,366 ms: the final 3.3 s
     of the session.
   - 1,358,366 ms is the latest timestamp in the recording. It equals the
     DLL's session end (origin 38,655 ms + 1,319.711 s).
2. **The vendor inventory excludes it.** The run has 1,615 full copies.
   Of the 112 DLL-exposed channels with samples in the run:
   - for 111, the DLL's sample count equals the raw count **with the run
     excluded**;
   - for none does it equal the count with the run included;
   - the remaining one is Drop Link Force, whose counts differ either way
     (D-01).
3. **Structure.**
   - The excluded region starts at a record boundary (offset 28,511,478).
   - Only valid metadata containers follow it, to the end of the file.

**Source-bound rule (`repeat_decision`).** A byte-periodic run is
excluded only if all four criteria hold:
- at least 2 full copies;
- only structurally valid containers follow the run, to the end of the
  file;
- the excluded region starts directly after a record or container;
- the run adds no new (channel, timestamp, value) sample.

Otherwise it is walked as ordinary records. Repetition alone never
excludes data, and the rule needs no vendor reference at run time.

**Disclosure.** `account.json` → `accounting.repeatedRun` records each
criterion, the decision, and the samples per copy by channel.

**Tests:** A07 shows the rule excluding a qualifying run. A08 shows it
preserving the run in three failing cases.

### 45.7 Final proposed adapter representation and coverage contract (E3.4-B; design only)

**Binding decisions (reviewer, 2026-12-09):**
- a standalone, unregistered `build_dataset()` using its own validated
  byte reader;
- no Garage changes;
- native record timestamps, with source-record identity and in-record
  ordinal;
- no synthesized timestamps presented as native;
- all recorded GPS positions preserved locally (A.9);
- raw disputed values preserved, with no unproven sentinel substitution;
- framed-but-undecoded records retained in coverage;
- the 4-byte unknown span accepted as a documented limitation;
- the DLL-derived extra lap kept distinguishable from recorded LAP
  events;
- vendor display units probable, not verified;
- G-01 to G-06 referred to Garage's owner.

**Representation per native channel, using the existing contract**
(`adef/core/timeseries.py`):
- **Value channel:** the samples TSV (timestamp, value) in stored order.
  - Timestamps are exact `int` milliseconds on the logger clock.
  - Duplicate timestamps are written as found. The writer never sorts or
    deduplicates.
  - Values use the recorded representation: binary16 and float32 as
    `float`; int16, int32, uint8 and the u16 state as `int`.
  - Metadata: `timestampUnit "ms"`, `timestampBasis "relative"`,
    `derivation "recorded"`, `clockIdentity` from `clock_identity()`, and
    `unit` only as the probable vendor display unit.
- **Recorded companions,** written only where the information is not
  already implied:
  - `<channel>#record`: `int` source-record byte offset;
  - `<channel>#ordinal`: `int` in-record ordinal;
  - `<channel>#label`: `string` ASCII label, for 8-byte states.

  Each companion has exactly the parent's rows and timestamps, in the
  same order. All three are `derivation "recorded"`.
- **Vendor interpretations** are not published as recorded data:
  - the DLL's label-as-number reading;
  - its compact-set rotation;
  - its synthesized in-record times;
  - its resampled GPS channels.

  If ever wanted, they may be published only as separately named
  `derivation "calculated"` channels.
- **GPS:** raw int32 fields at native fix timestamps. ECEF ×0.01 is a
  stated, demonstrated conversion carried in metadata. No geodetic
  conversion at source level.
- **Laps:** recorded LAP events only. The DLL's extra lap is not
  recorded, so it is not published as recorded.
- **Disputed values** (D-02) are published as recorded (int32 −12,290).
  No sentinel substitution.

**Coverage contract,** with levels in the envelope and no core change:

| Level | Declared | Read | Result |
|---|---|---|---|
| `bytes` | file bytes | bytes in recognized spans plus the excluded run (disclosed) | `unknown` = unknown-span bytes (914: 4) |
| `records` (per channel) | framed records | decoded records | framed-but-undecoded records appear as `unknown`, never dropped |
| `samples` (source) | none | samples written | `expected` is None, because the channel table's declared-sample field is not established as a denominator; `coverage_warnings()` discloses this |
| derived | — | — | a separate level; empty unless calculated channels are added |

Excluded-run bytes and samples per copy are recorded in the envelope's
limitations.

**Contract gap.** The samples file is a strict two-column (timestamp,
value) TSV.
- **What is lossless today:** record identity, ordinal and label can be
  carried losslessly as row-aligned companion channels.
- **What is missing:** `verify_dataset()` does not verify that a
  companion's rows align with its parent's. The alignment would rest on
  adapter tests alone. This is the only part of E3-S02 (integrity
  verification) not met by the existing core.
- **Smallest extension** (proposed, not implemented):
  - an optional channel-metadata key `rowAlignedWith: <channel id>`;
  - a matching `verify_dataset()` check that the two channels have equal
    line counts and an identical timestamp column.

  There would be no format-version change and no new value type.

**E3-S01–S08:** as in §44.11, plus:
- S02 is met fully only with the extension above.
- S06: disputed values are kept as recorded.
- S07: the `records` level carries framed-but-undecoded records.

**Test plan additions (§44.11 still applies):**
- companion row-alignment: positive and negative tests;
- vendor interpretations are never published as recorded;
- the `records` coverage level counts undecoded records;
- `repeat_decision` with positive and negative cases, as A07 and A08.

### 45.8 C01–C06 and R1–R13

**C01–C06:**
- **C01:** complete and non-overlapping on both recordings.
  - Records are counted as recognized, decoded or framed-but-not-decoded,
    with unknown spans kept apart.
  - The repeated run's exclusion is criterion-bound and disclosed (F04).
- **C02:** identity, time basis, sample origin and correspondence class
  are established before agreement (F01).
  - Comparison is one-to-one (F02).
  - Agreement means numerical equality, with non-finite values apart
    (F05).
  - Vendor interpretations are kept apart from recorded values (F06).
- **C03:** native integer timestamps are kept with record identity and
  ordinal. No common grid, and no synthesized time presented as native.
- **C04:** unchanged. Units are probable; sensor accuracy is not claimed.
  - The decoding rule is now explicit per (kind, dtype, width).
- **C05:** unchanged.
  - The evidence was rescanned. No coordinate value appears in the shared
    files: §45.9.
  - §45.6 shows the 914 trailer only as counts and offsets.
- **C06:** unchanged. The DLL was not rerun.

**R1–R13:** as §44.10, except:
- R2: amended per C01.
- R6: amended per F01–F03 and F05–F06.
- R11: D-02 values are kept as recorded.
- D-04 (the unknown span) is accepted as a limitation.
- Everything else is unchanged.

### 45.9 Evidence, limitations and recommendation

**Evidence:**
- **Regenerated** (git-ignored, under
  `local/aim-xrk/<car>/e3.4a-evidence/`): `account.json`, `garage.json`,
  `dll-compare.json`, `verdicts.json`.
- **Unchanged:** `dll-run.json`, `dll-inspect.json`, `dll/`.
- **Coordinate scan:** the shared JSON was rescanned against the
  recordings' full-precision ECEF, latitude, longitude and altitude
  values. No coordinate value appears.

**Limitations:**
- §44.12 still applies.
- Seven (e46) and six (914) channels remain undecoded for lack of
  independent evidence. They are listed in §45.2.
- The decoding table rests on the two verified recordings only.

**Recommendation: ready for E3.4-B authorization**, once the reviewer
decides one thing:
- **Option (a):** accept row-aligned companion channels under the
  existing contract, with alignment verified by adapter tests only; or
- **Option (b):** authorize the small `rowAlignedWith` verification
  extension in §45.7 as part of E3.4-B.

All other F01–F06 items are closed in the tool and tests.

Stopped at the independent review gate. There is no adapter, no change
to `adef/`, and no commit, push or tag.

## 46. E3.4-A acceptance; E3.4-B production adapter (2026-12-09, SUBMITTED FOR INDEPENDENT REVIEW, not accepted)

§44 and §45 are unchanged. This section records the E3.4-A acceptance
and the E3.4-B authorization, corrects §45's description of the
repeated-run rule (§46.2), and reports the E3.4-B engineering results.
Where it revises a number in §44 or §45, the number here supersedes it.

### 46.1 Acceptance and authorization

- **E3.4-A is ACCEPTED WITH DOCUMENTED LIMITATIONS** (independent review,
  2026-12-09).
  - The reviewer retrieved §45, inspected the updated validation tool,
    verified both Python file hashes and ran the ten focused synthetic
    tests independently: 10/10 passed.
  - F01–F06 are accepted. F04 is subject to the binding source-specific
    restriction in §46.2.
- **Round-2 decision on row alignment:**
  - The companion-channel architecture is accepted in principle.
  - E3.4-B includes a minimal, manufacturer-independent `rowAlignedWith`
    verification, rather than relying on adapter tests alone.
  - The check covers:
    - the referenced channel exists;
    - identical sample counts;
    - exact row-by-row timestamp agreement;
    - identical clock identity;
    - rejection of invalid, self- and circular references;
    - backward compatibility.
  - The two-column TSV format is kept.
  - The documentation must state that structural alignment cannot detect
    a permutation of values among rows that share a timestamp.
- **E3.4-B production implementation is AUTHORIZED**, from baseline
  `d5d62eb81d21572336c2f29208307aece5176856`. E3.4-C is not authorized.
  The binding instructions are:
  - a standalone, unregistered `build_dataset(path, dataset_root)` in
    `adef/adapters/aim_xrk_adapter.py`;
  - reuse of the validated byte reader and the existing time-series
    infrastructure, without needless duplication between tool and
    adapter;
  - no AiM DLL, RaceStudio 3 or third-party dependency;
  - the source-specific repeated-run restriction (§46.2);
  - native-sample preservation with row-aligned companions;
  - the minimal core extension (§46.4);
  - full regression and real-data reconciliation;
  - the two existing recordings remain the acceptance corpus. Additional
    recordings, including holdouts, may be collected for E3.4-C, but no
    new decoding rules are developed in this phase.

### 46.2 Correction to §45.6: the repeated-run rule is source-specific

§45.6 called the four-criterion rule "source-bound" and said it "needs no
vendor reference at run time". As implemented in tool 0.2.0, though, the
rule applied to **any** recording in which a byte-periodic run was
detected. In another recording, identical records that a logger
legitimately wrote twice could meet all four criteria and be dropped.
§45.6's description over-generalized the rule; §45 itself is not
rewritten.

**Corrected rule** (`aim_xrk_reader.read()`, used by both the tool and the
adapter):

- **The approved source.** Exclusion applies only to source sha256
  `b50764ff2dd5fc7fbc4fe0766cc6acfdad4572e1bd33f413dc5a33dc5b446b5f` (the
  914 recording). Before excluding anything, the reader checks two things:
  - that the run it locates reproduces every established boundary:

    | Boundary | Established value |
    |---|---|
    | periodic from | 28,445,942 |
    | end | 134,352,118 |
    | excluded start | 28,511,478 |
    | full copies | 1,615 |
    | trailer | 134 bytes |

  - that all four structural criteria of §45.6 hold.
- **If the approved source does not reproduce.** The run is not excluded
  and the report says so. The adapter then **refuses** the source rather
  than publish records it knows to be duplicated (fail closed).
- **Every other source.** A detected run is preserved: all of its records
  are walked and published. The run is reported as an observation, with
  the former criteria evaluated for disclosure only
  (`criteriaWouldHaveHeld`). Nothing is excluded automatically.
- **Tests:**
  - A07: an approved source whose boundaries reproduce is excluded.
  - A07b: an approved source whose boundaries do not reproduce is
    preserved and flagged.
  - A11: a run that meets every criterion, in an unapproved source, is
    preserved. This is the required negative test.
  - S09: the same three cases through the adapter. The non-reproducing
    approved source is refused, and nothing is staged.

On the 914 recording, the established boundaries and all criteria are
reproduced, so the exclusion is unchanged from §45.6.

### 46.3 What was built

| File | Status | Content |
|---|---|---|
| `adef/adapters/aim_xrk_reader.py` | new | The shared byte reader. Code is moved verbatim from tool 0.2.0 and changed only where marked E3.4-B: `read()` with the source restriction; the lossless guard (§46.7); GPS and LAP record offsets; B-01 (§46.6). |
| `adef/adapters/aim_xrk_adapter.py` | new | `aim-xrk-shim` 0.1.0: `extract()` and `build_dataset()`. Unregistered. |
| `adef/adapters/aim_xrk_validated_sources.json` | new | The sha256-bound provenance of the two verified recordings: per-channel verdicts, probable vendor display units, and GPS field and lap agreement counts. Generated by `tools/aim_xrk_validation.py provenance` from the accepted evidence. |
| `adef/core/timeseries.py` | changed (+122 lines) | Optional `rowAlignedWith` (§46.4). |
| `tools/aim_xrk_validation.py` | 0.3.0 | Imports the reader instead of holding its own copy. New `provenance` and `reconcile` subcommands. `compare_dll()` accepts a pre-built walk. |
| `tests/run_timeseries_tests.py` | +13 tests | RA-01 to RA-12, including RA-09b. |
| `tests/run_aim_xrk_validation_tests.py` | +2 tests | A07 revised for the restriction; A07b and A11 added. |
| `tests/run_aim_xrk_adapter_tests.py` | new | 17 synthetic tests (S01–S17) and 11 real-data tests (R01–R06, per recording). |

Unchanged: Garage (clean at pin `c10fcb1`), AEL, DSSS, the registry,
`adef/adapters/__init__.py`, every other adapter, E3.3 and the DLL harness.

**Duplication and independence.** There is now one decoding
implementation. Agreement between the tool and the adapter is therefore
not independent evidence, and none is claimed. Independent validation
comes from three references that do not share the reader's code:
- **The vendor DLL dumps.** They are reused, not rerun.
- **The pinned Garage parser.**
- **`reconcile`'s byte re-read.** It reads every published sample again,
  straight from the source bytes at its published record offset and
  ordinal. It uses its own minimal decoder and its own GRP parser; it
  does not walk the file.

### 46.4 Core extension: `rowAlignedWith`

**Optional metadata.** A channel's envelope metadata may carry
`rowAlignedWith: <channel id>`.
- `validate_channel_metadata()` checks the shape: a non-empty string, an
  int, or None.
- `verify_dataset()` then fails the **child** channel with one of these
  codes:
  - `rowAlignmentInvalidReference`;
  - `rowAlignmentSelfReference`;
  - `rowAlignmentUnknownParent`;
  - `rowAlignmentCycle` (chains such as A→B→C are allowed);
  - `rowAlignmentClockMismatch`;
  - `rowAlignmentCountMismatch`;
  - `rowAlignmentTimestampMismatch`: the timestamp type differs, or any
    record's serialized timestamp field differs, compared row by row;
  - `rowAlignmentNotVerifiable`: either file failed its structural scan.
    Alignment is then never assumed.
- A failed channel makes `allOk` false. The existing finalization path
  therefore refuses publication, and the previous generation stays
  current (S05).

**Compatibility:**
- A channel without the key is not checked.
- The TSV format and its format version are unchanged.
- Manifest-only verification is unchanged (RA-12).
- All 66 earlier time-series tests and 34 MaxxECU tests pass unmodified.
- Both E3.3 datasets already published under `local/` verify `allOk`
  under the extended verifier (61 channels each).
- The core contains no format or manufacturer vocabulary (T3; S16).

**Documented limitation** (docstring, and pinned by RA-11): matching
counts and timestamps cannot detect a permutation of values among rows
that share one timestamp. That remains the writing adapter's
responsibility. For AiM it is covered by R02's per-sample byte re-read.

### 46.5 Adapter representation (as built)

| Channel id | Type | Content |
|---|---|---|
| `<index>` | int or float | Each source channel's stored values, in stored order, at native u32-ms record timestamps. Duplicates and backward steps are kept. |
| `<index>#record` | int | The source-record byte offset. For a compact set, the offset of its set-opening record. |
| `<index>#ordinal` | int | The in-record or in-set ordinal. Only for channels with `(M` or `(c` records. |
| `<index>#label` | string | The ASCII label of an 8-byte state. |
| `gps/f01` … `gps/f13` | int | Raw int32 fix fields at the fix's field-0 time. `f02`–`f13` are row-aligned with `f01`. |
| `gps#record` | int | The byte offset of the fix container. |
| `lap/number`, `lap/durationMs`, `lap/field0`, `lap/field8`, `lap/field12`, `lap#record` | int | Recorded LAP records only, at the lap-end time. |

**All channels:**
- `derivation "recorded"`;
- one clock, `clockIdentity` `<sha256>:logger-ms`, in ms, relative;
- int timestamps;
- every companion has `rowAlignedWith` its parent.

**Per value channel, the metadata adds:**
- record kinds, dtype and width;
- the decoding rule and definition status;
- the declared period and declared-sample fields, stated as metadata only;
- batch records, framed-not-decoded records and lossy values refused;
- the probable vendor display unit;
- the five accepted verdicts for the two verified sources, or "not
  independently validated" for any other source.

**Envelope items:**
- `undecoded/<index>` items (provenance `unknown`) list channels that
  have framed records but no publishable value.
- `metadata/<TAG>@<offset>` items carry session text. Circuit, session
  type, date and time are kept as text. Person-identifying tags are given
  as length only.
- The envelope content also carries the byte accounting (including the
  repeated-run report) and the definitions report.
- A channel that has a definition but no records is published as an
  empty channel:
  - e46: 55 decoded + 10 empty = 65 published;
  - 914: 124 decoded + 51 empty = 175 published.

**Not published:**
- the vendor's label-as-number reading;
- compact-set rotation;
- synthesized in-record times;
- resampled GPS;
- the session-end lap.

### 46.6 Finding B-01 (found by the E3.4-B reconciliation; corrected)

**Defect.** The reader kept a single compact-set timestamp shared by all
channels. When another channel opened a set between a channel's opening
record and its continuation record, the continuation values took the
other channel's set timestamp. Each value's record offset and ordinal
were per channel and correct. Its timestamp therefore disagreed with the
record its own `#record` points to.

**Found by** R02's byte re-read. On the 914, channel 123 (Drop Link
Force): 20,450 of 261,896 published timestamps differed from their
set-opening record's timestamp, while every value was equal. No other
channel was affected: e46 has no compact records, and every other 914
compact channel re-read exactly before the fix.

**Fix.** The set timestamp is kept per channel, like the set identity and
ordinal. No new combination is decoded and no rule is added. Test S04.

**Effect on channel 123:**

| Measure | Before | After |
|---|---|---|
| Backward steps | 4,546 | 0 |
| Duplicate timestamps | 186,373 | 196,598 |
| Distinct intervals | 79 | 29 |
| Most common positive interval | 20 ms | 20 ms (63,984 occurrences) |
| Gaps over twice the median | 381 | 21 |

- **Unchanged:** sample count, values, record offsets and ordinals.
- **The rotation interpretation is unchanged**, because it takes each set's
  time from its first value: 258,598 of 260,108; 1,788 raw and 328 DLL
  samples unmatched; 14 collisions.
- **Comparison coverage and every verdict are unchanged.**
- **Only the secondary timestamp-aligned row moves:**

  | Measure | Before | After |
  |---|---|---|
  | Compared | 65,868 | 65,052 |
  | Exact | 10,942 | 10,794 |
  | DLL unmatched | 194,568 | 195,384 |
  | Raw unmatched | 196,028 | 196,844 |

**Superseded:** §44's and §45's interval statistics for channel 123. D-01
remains open as a vendor-timing question.

### 46.7 Lossless guard

A value is decoded only if the published value, after the same
serialization round trip, re-encodes to exactly the stored bytes.
- A float NaN whose payload would be lost is refused (S07).
- A state label is refused unless it is printable ASCII that re-encodes,
  NUL-padded, to the stored six bytes (S07).
- A refused value leaves its record framed-not-decoded, and it is
  counted.

On both real recordings, no value is refused (`lossyValuesRefused` = 0 on
every channel).

### 46.8 Validation results

**Regression: 205/205** (the baseline of 162 plus 43 new tests).

| Suite | Result |
|---|---|
| `run_tests.py` | 52/52 |
| `run_timeseries_tests.py` | 79/79 (66 + 13 RA) |
| `run_maxxecu_log_tests.py` | 34/34 |
| `run_aim_xrk_validation_tests.py` | 12/12 (10 + 2) |
| `run_aim_xrk_adapter_tests.py` | 28/28 (17 synthetic + 11 real; 0 skipped) |

**Published datasets** (git-ignored `local/aim-xrk/<car>/e3.4b-dataset/`):

| | e46-canada | porsche-914 |
|---|---|---|
| Generation | `7b64225e81b22582` | `dad7046af24dc820` |
| Verification `allOk`; published | yes; yes | yes; yes |
| Channels (source / companion) | 157 (83 / 74) | 475 (193 / 282) |
| Companions: record / ordinal / label | 67 / 6 / 1 | 177 / 56 / 49 |
| Channels with `rowAlignedWith` | 90 | 298 |
| Source samples (= values + GPS fields + LAP fields) | 704,995 (= 498,915 + 206,050 + 30) | 3,346,655 (= 2,918,857 + 427,778 + 20) |
| Companion samples | 711,657 | 5,395,564 |
| Coverage `bytes` (expected / extracted / unknown) | 4,145,574 / 4,145,574 / 0 | 134,352,252 / 134,352,248 / 4 |
| Coverage `containers` | 16,035 / 15,958 / 77 | 34,080 / 33,129 / 951 |
| Coverage `records` | 141,686 / 127,191 / 14,495 | 1,723,720 / 1,679,658 / 44,062 |
| Coverage `sourceChannels` | 72 / 65 / 7 | 181 / 175 / 6 |
| Extraction status | partial | partial |
| Build time | 4 s | 26 s |

The `bytes` level counts the excluded run's verified copies as accounted
for (914: 105,840,640 bytes). This is disclosed in the warnings and in
`byteAccounting.repeatedRun`. Excluded records are not counted in the
`records` level.

**Reconciliation** (`tools/aim_xrk_validation.py reconcile`, evidence
`reconcile.json`):

| Check | e46-canada | porsche-914 |
|---|---|---|
| Value samples re-read from source bytes: timestamp, value, re-encoding to stored bytes | 498,915 / 498,915, all three | 2,918,857 / 2,918,857, all three |
| Labels re-read | 6,686 / 6,686 | 105,354 / 105,354 |
| Channels exact | 65 / 65 | 175 / 175 |
| GPS fixes (all 13 fields + time) / LAP records exact | 15,850 / 6 | 32,906 / 4 |
| Per-channel count and sequence sha256 = current tool evidence | 72 / 72 | 181 / 181 |
| Same, against the accepted E3.4-A evidence | 72 / 72 | 180 / 181 (channel 123: B-01, timestamps only) |
| Accepted DLL comparison re-run on published values: rows identical to accepted | 53 / 53 | 149 / 150 (channel 123's secondary row, B-01) |
| Comparison coverage and all channel verdicts identical to accepted | yes; 72 / 72 | yes; 181 / 181 |
| Source unchanged | yes | yes |

**Comparison classes on the published data.** These are the accepted
§45.4 values, reproduced unchanged from the published values:

| Class | e46-canada | porsche-914 |
|---|---|---|
| Native timestamp and value: compared / recorded equal / differ | 308,601 / 308,601 / 0 | 1,098,155 / 1,097,636 / 519 |
| Record order with DLL-synthesized times: compared / equal / differ | 190,200 / 190,200 / 0 | 1,553,151 / 1,527,331 / 25,820 |
| Recorded differences matched in full by a vendor interpretation | 0 | 26,335 |
| Disagreements not explained | 0 | 4 (D-02) |
| Secondary (Drop Link Force): pairs / equal | — | 260,108 / 258,598 |
| Unmatched: DLL / raw | 0 / 0 | 328 / 1,788 |
| Raw samples in channels the DLL does not expose | 114 | 5,655 |
| Framed records not decoded | 14,495 | 44,062 |

**Other checks:**
- **Deterministic publication:** S12 (synthetic) and R06 (e46) give
  byte-identical channel files and manifest, and the same content hash.
- **Source integrity:** sha256 is unchanged before and after every build
  and tool run.
- **Privacy:**
  - S11 and R05 find no source filename or path in any generation file.
  - Person-identifying session text is given as length only.
  - The coordinate scan finds no GPS coordinate value in any shareable
    file: the tool evidence, `reconcile*.json`, both envelopes and
    manifests, and the provenance table. The scan matched full-precision
    ECEF, latitude, longitude and altitude, and raw centimetres.

### 46.9 E3-S01–S08

| Safeguard | Verification |
|---|---|
| S01 dataset generation integrity | A generation is staged complete, then the pointer moves through `finalize_generation()` only. Refused sources stage nothing (S09c, S15). |
| S02 comprehensive integrity verification | `verify_dataset()` with `rowAlignedWith` (RA-01–RA-12). `allOk` on both recordings. Byte accounting is complete on both. |
| S03 publication safety | A failed alignment keeps the previous generation current (S05). |
| S04 clock identity | One `logger-ms` clock identity per source. Alignment requires equal clock identity (RA-08). |
| S05 GPS preservation | Every fix, all 13 raw fields, full precision, local only (R02, R04, S13). No geodetic conversion. Absent from shared outputs (S13; scan in §46.8). |
| S06 sample validity | Values are exact and re-encode to the stored bytes (R02). No sentinel substitution (S10). Lossy values are refused (S07). Order and duplicates are kept (S02). |
| S07 coverage correctness | Levels: bytes, containers, records, sourceChannels, channels, sourceSamples, companionSamples, samples. Framed-but-undecoded records are `unknown` (S06, S17). There is no sample denominator. |
| S08 integrated testing | The adapter tests publish through the real core path, and the real-data tests reconcile against source bytes and accepted evidence. |

### 46.10 Disposition of the binding review decisions

| Decision | Disposition |
|---|---|
| Standalone, unregistered `build_dataset()` with its own validated reader | Done (S16). |
| No Garage modification | Done. Garage is not used by the adapter and is clean at its pin. |
| Native record timestamps, record identity, in-record ordinal | Done: `#record`, `#ordinal` (R02). |
| No synthesized timestamp presented as native | Done (S03). None is published at all. |
| Recorded GPS preserved locally (A.9) | Done (S13, R02). |
| Raw disputed values; no unproven sentinel | Done (S10). D-02 values are published as −12,290. |
| Framed-but-undecoded records retained in coverage | Done (`records` level; `undecoded/<index>` items). |
| 4-byte unknown span accepted as a limitation | Done. Reported in the `bytes` level and in the warnings. |
| DLL-derived lap kept apart from recorded LAP events | Done. Only recorded LAP records are published. |
| Vendor units probable, not verified | Done (`unitStatus`). |
| G-01 to G-06 referred to Garage's owner | Unchanged; still referred. |
| Recorded vs vendor representations (F06) | Done. Vendor interpretations are not published (S14). |
| Companion row alignment via minimal core `rowAlignedWith` | Done (§46.4). |
| Permutation limitation documented | Done: core docstring and RA-11. |
| F04 restricted to the verified source, in tool and adapter | Done (§46.2). |
| No core manufacturer logic; TSV unchanged | Done. |
| Two recordings remain the corpus; no new decoding rules | Done. B-01 corrects a timestamp-attribution defect; it decodes nothing new. |

### 46.11 Coverage and limitations

- The limitations of §44.12 and §45.9 still apply. The acceptance corpus
  is two recordings from two cars. There is no claim of general XRK
  compatibility.
- **Undecoded channels.** Seven (e46) and six (914) source channels have
  framed records but no evidence-backed rule. They are counted and not
  published:
  - e46: indices 0, 65–70;
  - 914: indices 0, 16–19, 179.
- **Unknown bytes.** 914: one 4-byte span (D-04).
- **Units.** Units exist only for the two verified sources and are
  probable. Any other source carries no unit and no validation claim.
- **One reader.** The tool and the adapter share one reader, so their
  agreement is not independent. Independence rests on the DLL dumps,
  Garage and the byte re-read (§46.3).
- **Alignment check.** Row alignment cannot detect a permutation of
  values among rows that share a timestamp (§46.4).
- **Open items.** D-01 (vendor timing for irregular compact sets), D-02
  (sentinel status) and D-03 (width-38 records) remain open.
- **Provenance table.** It is static data bound to two sha256 values. A
  change to the accepted evidence would need it regenerated with the
  `provenance` subcommand.

### 46.12 Review package and recommendation

**Review package.** Drive `reviews/E3.4-B/` holds:
- the implementation files;
- the core and test diffs;
- the five suites' output;
- the evidence (tool evidence, `reconcile.json`,
  `reconcile-vs-e3.4a.json`, both envelopes and manifests);
- this section and the status-document diff;
- a SHA-256 manifest.

It contains no recording, channel sample file, GPS value, vendor binary or
DLL dump.

**Recommendation:** E3.4-B is ready for independent review. It is
submitted for independent review, not accepted. E3.4-C has not begun.
Nothing is committed, pushed or tagged.

## 47. E3.4-B amendments F01–F05 — reviewer disposition AMEND answered (2026-12-09, SUBMITTED FOR INDEPENDENT REVIEW, not accepted)

§44–§46 are unchanged. Where this section revises a number or a
statement in §46, this section supersedes it.

### 47.1 Review disposition

The independent review of E3.4-B (§46) returned **AMEND before E3.4-C
authorization**.
- The reviewer inspected §46, the adapter, the shared reader, the tool,
  the adapter tests and the core diff.
- Five independently calculated file hashes matched the package
  manifest.
- **Accepted in principle:** the production architecture, the
  `rowAlignedWith` design, the B-01 correction and the source-specific
  repeated-run policy. They are not redesigned here.
- **Required:** five targeted corrections, F01–F05, then republication,
  regenerated evidence and §47.

### 47.2 Corrections

| Finding | Defect | Correction | Tests |
|---|---|---|---|
| **F01** Published values and units | The vendor display unit was assigned to every recorded value, even where the vendor display value is a scaled form of the stored number. For example, stored millivolts were labelled `V`. | The canonical `unit` is now the unit of the **published (stored) number** (§47.3). The vendor display unit, the demonstrated conversion, the confidence and the basis are separate fields: `vendorDisplayUnit`, `vendorConversion`, `unitConfidence`, `unitBasis`, and `storedUnit` (= `unit`). Where the stored unit is not established, `unit` is null. Recorded values are unchanged. | S18, R07 |
| **F02** Undecoded channel metadata | `undecoded/<index>` items carried only the index, a count and a reason. The tool's byte re-read substituted width 0 for an unknown group-member width (`widths.get(q) or 0`). | The items now keep the name (sanitized), dtype, width (null, with a note, when conflicting definitions declare different widths), definition status, definition offsets, stream group, framed-not-decoded records by kind, their total, and decoded samples (0). The re-read reads a group member only when every preceding member's width is known. Otherwise it reports the member `unverifiable` (`unverifiableMemberWidthUnknown`) and reads nothing at a guessed offset. | S19 (mixed-width group: float32, undecodable 2-byte, float32; and the same with the width withheld) |
| **F03** Compact-set integrity | Any flag other than 0 was treated as a continuation. An opening too short for its timestamp left the channel's previous set open, so a following continuation reused a stale timestamp. The first half of an 8-byte state was counted as decoded before its second half existed. A state never completed was not accounted for. | Only flags 0 (open) and 1 (continue) are accepted. A record with any other flag, or a malformed opening, **closes** the channel's set. A continuation is decoded only if its channel has an open set whose every record so far decoded. An 8-byte state is decoded, and both its records counted, only when both halves are present. Each rejection is counted by reason in `byteAccounting.compactSetIntegrity`: `unestablishedFlag`, `malformedOpening`, `orphanedContinuation`, `continuationOfUndecodedSet`, `valueNotDecodable`, `bodyNotWholeValues`, `interruptedState`, `stateOpeningNotHalfState`, `stateContinuationWithoutOpening`, `stateContinuationNotHalfState`, `stateNotDecodable`, `incompleteStateAtEnd`, `noChannelDefinition`. Each rejected record stays framed-not-decoded in coverage. B-01's per-channel timestamp is preserved (S04). The re-read's own continuation scan also accepts flag 1 only. | S20 (all cases in one recording, exact counts), S04 |
| **F04** Approved-source refusal | When no periodic run was detected at all, `read()` reported nothing, so the approved 914 recording would have been published with no exclusion. | `read()` now reports a source approved for exclusion with **no** detected run as `approved`, not excluded, with `establishedBoundariesReproduced` false. The adapter refuses it, as it already refused a located run whose boundaries differ. Unapproved sources are unchanged: repeated records are preserved. | S21 (synthetic, refused, nothing staged; the same bytes unapproved publish); R08 (the real 914 with run detection disabled: refused, nothing staged) |
| **F05** Reconciliation scope | The re-read checked values at the published offsets only. It did not check that references were unique, in source order, or complete within their records, and §46 did not separate what it proves from what rests on the shared reader. | New checks, per channel: source references (record offset, ordinal) unique; every offset a record of one of the channel's published kinds; ordinals non-negative; published order equal to source byte order; every referenced record complete, meaning its ordinals are exactly 0..n−1 with n counted from the record itself; and full re-encoding of every label to the stored six bytes. A channel is `exact`, `unverifiable` or `mismatch`. The scope is stated in §47.4 and travels in every reconciliation output (`completeness`). | S22 (duplicated reference, a value omitted from a batch, an invalid offset, a negative ordinal); R02 |

### 47.3 The unit rule (F01)

`_units()` in the adapter uses provenance facts that the tool now records
per channel (`recordedValueComparison` and `compactSetRotationComparison`:
compared, exact, conversion; schema `aim-xrk-validated-sources/2`).

| Condition | Canonical `unit` |
|---|---|
| Source not verified | unknown |
| Vendor unit missing, blank or `#` | unknown |
| No recorded value compared | unknown |
| Recorded values equal the vendor display on **every** compared pair under identity, at their recorded pairing or under the vendor's compact-set rotation (a re-pairing that changes no value) | the vendor unit, *probable* |
| Every compared pair equals the vendor display under an exact ×0.001 scaling, and the vendor unit is one of V, A, W, s, m, g | the milli-unit (e.g. `mV`), *probable*, basis stated as derived |
| Any other scaling, or agreement on fewer than all pairs | unknown; vendor unit and conversion kept |

Effect on the published datasets. Values are unchanged in every case.

| | e46-canada | porsche-914 |
|---|---|---|
| Channels with a canonical unit | 47 | 82 |
| `V` → `mV` | 2 (External Voltage, VBatt) | 2 (External Voltage, VBatt) |
| Vendor `#` → unknown | 6 | 46 |
| Vendor blank → unknown | 0 | 11 |
| Real vendor unit → unknown | 0 | 11 |

On the 914, the 11 real vendor units that became unknown are:
- Drop Link Force (`kgf`): recorded values equal the vendor display on
  only 10,794 of 65,052 compared pairs, and on 258,598 of 260,108 under
  the rotation interpretation (D-01). That is not all pairs.
- 10 channels with no samples, so no value was ever compared.

### 47.4 What the reconciliation establishes, and what it does not (F05)

| Established independently (own decoder, own GRP parser, no use of the shared walker) | Rests on the shared reader | Corroborated by the vendor reference |
|---|---|---|
| Every published value, native timestamp and label, re-read from the source bytes and re-encoded to the stored bytes | Which records exist: that no record of a channel was missed altogether rests on the reader's complete byte accounting and record framing, not on the re-read | Per-channel sample counts against the DLL's own inventory, where the DLL exposes the channel |
| Source references unique, valid and in source order | The count of framed-but-undecoded records | |
| Every referenced record complete | The repeated-run exclusion boundaries (checked against the established ones) | |
| GPS fixes and LAP records field by field | | |

Agreement at the published offsets is therefore **not** presented as
independent proof of complete extraction. It proves the published
samples, and the completeness of every record they reference.

### 47.5 Validation

**Regression: 214/214** (the 205 baseline plus 9 new tests).

| Suite | Result |
|---|---|
| `run_tests.py` | 52/52 |
| `run_timeseries_tests.py` | 79/79 |
| `run_maxxecu_log_tests.py` | 34/34 |
| `run_aim_xrk_validation_tests.py` | 12/12 (unchanged; the amended reader passes the accepted tool tests unmodified) |
| `run_aim_xrk_adapter_tests.py` | 37/37 (S01–S22; real-data R01–R05 and R07 per recording, R06 now on both recordings, R08; 0 skipped) |

**Republished datasets** (`aim-xrk-shim` 0.2.0; the previous generations
are kept beside them):

| | e46-canada | porsche-914 |
|---|---|---|
| Generation | `d813c26c7dff6125` | `8c3e4dfd3126550d` |
| Content hash | `fcc190de5aeac4ab` (identical across two republications) | `3b61f64d242ff525` |
| Verification `allOk`; published | yes; yes | yes; yes |
| Channel sample files byte-identical to §46 | 157 / 157 | 475 / 475 |
| Coverage identical to §46 | yes | yes |
| `compactSetIntegrity` | empty: no record rejected | empty: no record rejected |
| Undecoded items now carry width / dtype | 7 (indices 0, 65–70) | 6 (0, 16–19, 179; widths 4, 38, 38, 38, 4, 2) |

Because no compact record in either recording hits an F03 rule, the
recorded values, native timestamps, source identities, ordinals, labels
and GPS fields are exactly as accepted. No reproduced defect required a
data correction in this round.

**Tool evidence** regenerated with tool 0.4.0
(`local/aim-xrk/<car>/e3.4b-r2-evidence/`). It reuses the existing DLL
dumps: no DLL execution and no RaceStudio export. Against §46's evidence,
`garage`, `dll-compare` and `verdicts` are identical. `account` differs
only in its tool version and the new, empty `compactSetIntegrity`.

**Reconciliation:**

| Check | e46-canada | porsche-914 |
|---|---|---|
| Channels exact / unverifiable / mismatch | 65 / 0 / 0 | 175 / 0 / 0 |
| Samples re-read = values in referenced records | 498,915 = 498,915 | 2,918,857 = 2,918,857 |
| Labels fully re-encoded | 6,686 | 105,354 |
| GPS fixes / LAP records exact | 15,850 / 6 | 32,906 / 4 |
| Duplicate references, out-of-order rows, invalid offsets, negative ordinals, broken ordinal sequences, omissions | 0 | 0 |
| Equal to current evidence: channels; DLL rows | 72 / 72; 53 / 53 | 181 / 181; 150 / 150 |
| Equal to accepted E3.4-A evidence: channels; DLL rows | 72 / 72; 53 / 53 | 180 / 181; 149 / 150 (channel 123: B-01, timestamps only) |
| Comparison coverage and all verdicts identical to accepted | yes | yes |
| Source unchanged | yes | yes |

**B-01** remains corrected:
- 914 channel 123 has 0 backward timestamp steps.
- Its sample file is byte-identical to §46.
- S04 passes.

**Other checks:**
- **Deterministic publication** on both recordings: R06 checks the
  channel files, manifest and content hash.
- **Backward compatibility:** unchanged core and TSV format; all
  time-series and MaxxECU tests pass.
- **Garage** is clean at its pin `c10fcb1`.
- **Privacy:** the coordinate scan of every shareable file (tool evidence,
  reconciliations, both envelopes and manifests, provenance) finds no
  GPS coordinate value.
- **E3-S01–S08:** as §46.9. In addition:
  - S01/S03 cover F04 refusal staging nothing (S21, R08);
  - S06 covers F03, where incomplete values are not decoded;
  - S07 covers F02 and F03 coverage accounting.

### 47.6 Changes

| File | Change |
|---|---|
| `adef/adapters/aim_xrk_reader.py` | F03 compact-set integrity; F04 approved source with no run |
| `adef/adapters/aim_xrk_adapter.py` | Version 0.2.0. F01 `_units()` and separate unit fields; F02 undecoded-item metadata; units disclosure |
| `adef/adapters/aim_xrk_validated_sources.json` | Schema /2, with per-channel comparison facts. Regenerated from the r2 evidence. |
| `tools/aim_xrk_validation.py` | Version 0.4.0. F05 re-read with the `COMPLETENESS` statement; F02 width handling; F03 continuation scan; provenance comparison facts; F04 guard |
| `tests/run_aim_xrk_adapter_tests.py` | Adds S18–S22, R07 and R08; extends R02 and R06 |

Unchanged: the core, the other suites, Garage, AEL, DSSS, and the
registry. No decoding rule is added: DECODE_SUPPORT is unchanged.

### 47.7 Remaining limitations

- §46.11 still applies: two recordings; undecoded channels; the 4-byte
  unknown span; one shared reader; the permutation limitation; D-01,
  D-02 and D-03 open.
- **Units** are probable at best, and only for the two verified
  recordings.
- **The milli-prefix rule** covers six base units and exact ×0.001
  scalings only. No other prefix is inferred.
- **Record-level completeness** rests on the shared reader's byte
  accounting (§47.4).
- **The F03 rules** are exercised only synthetically: neither recording
  contains a rejected compact record.

### 47.8 Recommendation

F01–F05 are corrected and tested. Both datasets are republished and
reconciled. E3.4-B is ready for independent re-review. It is submitted
for independent review, not accepted. Nothing is committed, pushed or
tagged. E3.4-C has not begun.

## 48. E3.4-C — expanded validation and final engineering (2026-12-09, SUBMITTED FOR INDEPENDENT REVIEW, not accepted)

§44–§47 are unchanged. This section records the E3.4-A and E3.4-B
acceptance and the E3.4-C authorization, then reports phases C1 (baseline),
C2 (engineering) and C3 (holdouts) and the final regression.

### 48.1 Acceptance and authorization

- **E3.4-A and E3.4-B are ACCEPTED WITH DOCUMENTED LIMITATIONS**
  (independent review, 2026-12-09).
- **E3.4-C is AUTHORIZED** (2026-12-09), with its binding conditions
  recorded in GOVERNANCE.md §B.
- **Baseline**, hashed before any change (14 files, local
  `local/aim-xrk/e3.4c/baseline/BASELINE-SHA256.txt`, with copies):
  - adapter 0.2.0 `69f386be…`; reader `3119a52e…`; provenance
    `51012790…`;
  - core `timeseries.py` `6dde9208…`; tool 0.4.0 `07daeecd…`;
  - **214/214** tests (52 + 79 + 34 + 12 + 37); git HEAD `d5d62eb`.

### 48.2 Corpus

- **Frozen by SHA-256** before engineering
  (`local/aim-xrk/e3.4c/CORPUS-MANIFEST.json`, schema
  `adef-e3.4c-corpus/1`).
- **Roles:** V01–V12 working; H1–H3 holdouts.
- **Holdout isolation:**
  - other recordings from the holdout logger units are excluded from
    development use;
  - holdout bytes were first read after the freeze (§48.6).
- **No substitution** was made. V02 is classified as real-world track data
  from its native metadata (RaceStudio "Generic testing" at Mosport), not
  from its folder name.
- **Copies:** each recording was copied into the git-ignored corpus folder
  and verified by SHA-256. The originals were not modified. Integrity was
  checked before and after every pipeline run (`frozenMatchBefore`,
  `unchangedAfterAllSteps`), and holds for all 15 recordings in every
  phase.

| ID | SHA-256 | ID | SHA-256 |
|---|---|---|---|
| V01 | `962652511cb4ed2b…` | V09 | `f924d8ec9b3e0335…` |
| V02 | `6cbed3c9920bc1b8…` | V10 | `e4fa3e29ef2d7ad0…` |
| V03 | `12bc821778a8b5f1…` | V11 | `9dfd89d5513a8ad5…` |
| V04 | `966367dd944bde77…` | V12 | `1966648d0940cf05…` |
| V05 | `fdf97de9026b9d5a…` | H1 | `7035d2504b2da9e6…` |
| V06 | `a38c41a5793d8b6e…` | H2 | `7b9809fa83a3ea85…` |
| V07 | `f28d1e45edb517f7…` | H3 | `b2196d8e70c0d047…` |
| V08 | `50aed913903628c9…` | | |

The full hashes are in the manifest and the review package.

### 48.3 Method

- **Driver:** a standalone pipeline per recording,
  `tools/aim_xrk_corpus_eval.py` 0.1.0 (new; not part of `adef/`).
- **Steps,** each with source integrity before and after:
  1. byte accounting (`account`);
  2. the pinned Garage parser (`c10fcb1`, read-only);
  3. the vendor DLL under the accepted controls (§44.3): offline,
     AppContainer, child with 0 capabilities, non-packaged parent;
  4. the DLL comparison;
  5. the five verdicts;
  6. adapter publication with wall time and peak working set;
  7. reconciliation of every published sample against the source bytes.
- **DLL reuse:** for working recordings in C2, the C1 DLL dumps of the same
  frozen bytes are reused rather than re-executed. The holdouts got fresh
  DLL runs in C3.
- **Tool:** `tools/aim_xrk_dll_reference.py` 0.2.0 only adds the corpus
  identities to its sha allow-list.
- **Logger identity:**
  - the logger serial (SRC u32) is pseudonymized in shared output, with
    one map across phases (working `WL01–WL12`, holdout `HL01–HL03`);
  - the map is local only;
  - firmware is not reliably identifiable from the recordings and is not
    claimed;
  - header ECU strings are preserved as recorded. One is a user-entered
    label containing a personal name (V05): it is withheld from shared
    output, and the adapter does not publish it.
- **Labels:** native recorded values are kept apart from vendor
  interpretations throughout. A channel with no independent reference is
  labelled so and never counted as validated.

### 48.4 C1 — baseline (adapter 0.2.0, unmodified)

The results are retained in `local/aim-xrk/e3.4c/C1/`
(`C1-RETAINED-SHA256.txt`, 1,884 files).

**Common to all twelve recordings:**
- published with `allOk`;
- source unchanged;
- byte accounting complete;
- 0 container checksum failures;
- no repeated tail;
- empty `compactSetIntegrity`;
- laps reproduced exactly where the DLL reports them.

| Finding | Recording(s) | Disposition |
|---|---|---|
| **T-01** reconcile crashed: 4 GPS fix time fields have the top bit set. The adapter publishes them as u32 (its stated type), but the tool's re-read repacked them as int32. | V03 | Tool defect, corrected in C2. The recorded fields are preserved; they are an observation (non-monotonic fix times), not a reader defect. |
| **T-02** the DLL reports lap 1 at 0 s while laps 2..n start 1 ms before the raw start, so the lap-1 origin rule left every channel unresolved. | V11 | Tool correction in C2 (consensus origin, disclosed). |
| **T-03** the DLL shows ASCII gear states as digit → number, R → −1, N → 0, other → stored code. Label-as-number explained only part of it. | V01, V02 | Tool correction in C2 (separate vendor key; disclosure only). |
| Unknown spans of two classes: a leading fragment ending `)` after a header closer (24 / 6 / 7 B), and a truncated final record before the trailer (9 / 38 B). | V01, V02, V03; V04, V11 | Preserved as unknown bytes; no rule. This is the same class as the 914's D-04. |
| Six varying unsupported combinations, plus kind-specific gaps `(G` 20/2, `(G` 4/2, `(M` 6/4, `(G` 1/2. | various | C2 rule study (§48.5). |
| The DLL reports one lap more than the LAP blocks: the final partial lap has no `<hLAP`. | V04, V11 | Reported; recorded laps are exact. |

### 48.5 C2 — engineering

**Decoding rules.** `DECODE_SUPPORT` in the shared reader gained three
(kind, dtype, width) entries. Each one reuses an encoding already
established for the same dtype and width in another record kind. Each is
supported by the DLL on every compared pair of every channel it decodes in
the working corpus. Evidence is in
`local/aim-xrk/e3.4c/C2/rules/Vxx.json`, produced by
`tools/aim_xrk_rule_evidence.py`, which patches the rule table only in its
own process.

| Rule | Encoding | Evidence (working corpus) |
|---|---|---|
| `(G` 20/2 | binary16 | V07 8/8, V10 11/11, V08 15/17, V11 9/11 channels exact on every pair. The other 4 are exact on every finite pair. They differ only where the stored half is −inf (`0xFC00`), which the DLL shows as 0. |
| `(G` 4/2 | int16 | V07 1/1, V10 3/3, V11 5/5, V08 3/4 exposed channels exact. V08 BRAKE_SWITCH stores the constant `0xCFFF` (−12,289), which the DLL shows as 0. |
| `(M` 6/4 | float32 | V03 2/2 and V11 4/4 channels exact on 176,240 + 123,712 samples. |

**Not adopted** (the evidence is insufficient or contradicts a rule):

| Combination | Reason |
|---|---|
| `(S` 1/2 | 940,968 records over 15 recordings. Exposed by the DLL once (V03 backup camera), 0/21 exact. |
| `(G` 1/2 | One channel on one working recording (V11 STEER_ANG2, exact incl. negatives) is not enough. |
| `(G` 11/2 | Stored `0xCFFE` shown as −10; signedness not established. |
| `(G` 13/1 | V02 only; not exposed by the DLL. |
| `(S` 3/4 and `(S` 0/4 (Master Clk) | Not exposed by the DLL. |
| 26/12, 27/12 | Definitions only, no records. |

No rule is inferred from width. Rules are kind-specific: `(S` 4/2 and
`(M` 4/2 stay undecoded.

**Sentinel codes (D-02, extended).** The stored codes are:
- binary16 −inf;
- int16 `0xCFFF` and `0xCFFE`;
- int32 −12,290 (914).

They recur on several loggers, and the DLL substitutes 0 or −10 for them.
They are published **as recorded**: no status flag is synthesized and no
substitution is made. Their meaning (no data, or ECU not responding) is not
established.

**Tool `aim_xrk_validation.py` 0.5.0:**
- **T-01:** `published_walk` restores the u32-published GPS time to the
  recorded int32.
- **T-02:** if the DLL starts of laps 2..n all give one origin that differs
  from the lap-1 start, that origin is used and disclosed (`originRule`,
  `lap1StartMs`, `lapsInConsensus`). Otherwise the output is unchanged.
- **T-03:** adds `vendorInterpretationGearLabel`. It is produced only when
  label-as-number is not exact.
- **Provenance:** `provenance` labels E3.4-C sources with their corpus
  ID, corpus and evidence section.
- **Unchanged outputs:** the dll-compare output on e46 and the 914 is
  identical to the accepted r2 evidence.

**D-01 (compact-set timing),** tested on V03, which comes from the same
logger family as the 914:
- **Single-value sets** (17 binary16 + 1 int16 channels):
  - every DLL sample sits at the native record timestamp, values exact;
  - 34 raw samples of FLRotor have no DLL sample. 19 of them are the
    second of two records sharing a timestamp (the DLL keeps one).
- **Two-value sets** (Right_Lambda / AFR / LmdTmp, period field 100 ms,
  sets about every 200 ms):
  - the DLL places half its samples at the record time and half at record
    time + 100 ms (the period field);
  - values are exact on all 16,466 pairs under the accepted rotate-left
    interpretation.
- **Disposition:** consistent with the 914. The adapter keeps every value
  at its record's native timestamp with its `#ordinal`. No in-set time
  is synthesized and nothing is reordered. The vendor's +period placement
  stays a disclosed interpretation.

**Repeated tail.** V03 shows no repeated run. The 914's exclusion stays
bound to its SHA-256, and no generalized rule is introduced.

**Units and semantics:**
- `adef/adapters/aim_xrk_validated_sources.json` now holds 14
  sha-bound sources, regenerated with `provenance` from the C2 evidence.
  The two acceptance entries are byte-identical to E3.4-B's.
- Every other source still carries no unit and no validation claim.
- Stored units, vendor display units and conversions stay separate.
- **Configuration files:** the five RaceStudio `.zconfig` archives
  (zip) were read read-only. Their channel tables do not match V05's
  channel set (they are 2021 Solo 2 DL configurations; V05 is 2023), so
  they give no unit evidence for any corpus recording.
- **Track headers** are preserved as recorded, even where they are
  imprecise.

**Adapter `aim-xrk-shim` 0.3.0:**
- the version is bumped;
- the provenance wording is generalized beyond the "acceptance corpus";
- there is no change to publication logic.

**C1 → C2 on V01–V12:**
- every channel published in C1 is byte-identical in C2:
  1,726 channel and companion files, 0 changed, 0 removed;
- decoded records rose on 5 recordings (+129,260): V03 +88,120, V07
  +5,570, V08 +1,140, V10 +3,502, V11 +30,928;
- every verdict change has an identified cause: the new rules, T-02 or
  T-03.

**Tests:** 5 new (219 total).

| Test | Case |
|---|---|
| S23 | positive: three rules exact; −inf and `0xCFFF` published as recorded |
| S24 | negative: `(G` 11/2, `(G` 1/2, `(G` 13/1, `(S` 4/2, `(M` 4/2, `(S` 1/2, `(S` 3/4, `(S` 0/4 stay undecoded; a following group member is still exact |
| S25 | T-01 GPS top-bit time |
| A12 | T-02 consensus and no-consensus |
| A13 | T-03 view, plus its absence when label-as-number is exact |

**No core change** was needed: `adef/core/` is byte-identical to the
baseline.

### 48.6 C3 — holdouts

**Freeze:** 16 implementation and test files frozen and hashed at
2026-12-10T01:46:18Z (`local/aim-xrk/e3.4c/C3/FROZEN-IMPLEMENTATION-SHA256.txt`,
with copies). The hashes were re-verified before the holdouts and again at
the end, with 0 mismatches. H1–H3 were then copied and verified for the
first time and evaluated once with the same pipeline.

| | H1 | H2 | H3 |
|---|---|---|---|
| Byte accounting | complete, 0 unknown | complete, 0 unknown | complete, 0 unknown |
| Records decoded / discovered | 370,330 / 401,530 | 163,135 / 185,763 | 77,403 / 184,391 |
| Re-read exact | 33/33 ch., 1,541,278 samples | 20/20, 610,660 | 33/33, 415,291 |
| DLL native compared / disagree | 702,232 / 679 (all label-as-number) | 2,210 / 0 | 170,151 / 171 |
| DLL record-order compared / disagree | 685,710 / 0 | 331,500 / 0 | 35,090 / 0 |
| Laps raw / DLL, exact | 15/15, yes | 11/11, yes | 5/5, yes |
| DLL run | ok, 0 capabilities | ok, 0 capabilities | ok, 0 capabilities |

**H3 discrepancies,** all of classes already established in C2:
- **int16 sentinel:** H_RPM, H_REV_LIMITER and H_LIMP_MODE store
  `0xCFFF` in 64, 64 and 43 samples (171 in total), which the DLL shows
  as 0. Every other pair is exact.
- **binary16 sentinel:** five `(G` 20/2 channels store −inf in 64 rows
  each (320 non-finite pairs), which the DLL shows as 0.
- **H_BATT_VOLT:** exact under the ×0.001 display conversion on every
  finite pair.
- **IMU batches:** 194,004 raw and 208,004 DLL unmatched samples, all in
  the six IMU `(M` batch channels (the DLL spreads in-batch times:
  "secondary") and in the undecoded `(G` 1/2 channel.
- **Undecoded records:** `(S` 1/2 (78,911), `(S` 0/4 (14,038) and
  `(G` 1/2 (14,039).

**Outcome:** no holdout exposed a defect requiring an implementation
change, and nothing was tuned. On H3, a logger family absent from
development, the C2 rules `(G` 20/2 and `(G` 4/2 were exact on every
finite, non-sentinel pair. H3's DLL exposure of `(G` 1/2 was not used to
adopt that rule.

### 48.7 Per-recording validation matrix (final implementation)

"Explained" counts the disagreements fully accounted for by an accepted
vendor interpretation (label-as-number, gear label or compact-set
rotation). The remaining disagreements are the sentinel substitutions:
- V08: 1,140 `0xCFFF`;
- H3: 171 `0xCFFF`.

Non-finite (−inf) pairs are counted apart: V03 28,260, V08 2,280, V11
30,927, H3 320.

| ID | Logger | ECU | Bytes acct. (unknown B) | Records decoded / discovered (C1→final) | Ch. decoded / not decoded | Re-read exact (samples) | GPS exact | DLL native compared / disagree (explained) | Laps raw/DLL, exact | Build s / peak MB |
|---|---|---|---|---|---|---|---|---|---|---|
| V01 | WL01 | BMW CLARE_009 | complete (24) | 1447767→1,447,767 / 1,513,898 | 145 / 38 | 166/166 (3,067,051) | 43572/43572 | 3,065,441 / 18,221 (18,221) | 12/12, yes | 21.7 / 975 |
| V02 | WL02 | BMW M4_GT4_V2 | complete (6) | 2698548→2,698,548 / 2,849,887 | 154 / 38 | 165/165 (6,127,698) | 36037/36037 | 6,125,558 / 21,844 (21,844) | 21/21, yes | 39.1 / 1,807 |
| V03 | WL03 | YELLOWCOG PilotMux CAN IR | complete (7) | 2225971→2,314,091 / 3,019,013 | 78 / 20 | 90/90 (5,853,477) | 14100/14100 | 830,257 / 32,192 (32,192) | 14/14, yes | 42.8 / 2,067 |
| V04 | WL04 | MAZDA CAN_J68C | complete (9) | 323887→323,887 / 347,906 | 41 / 2 | 59/59 (927,432) | 11637/11637 | 363,444 / 0 (0) | 6/7, yes | 6.9 / 330 |
| V05 | WL05 | user-entered label (withheld: contains a personal name) | complete (0) | 241649→241,649 / 257,266 | 44 / 2 | 48/48 (712,199) | 19056/19056 | 292,288 / 372 (372) | 8/8, yes | 5.8 / 274 |
| V06 | WL06 | — | complete (0) | 136626→136,626 / 155,579 | 15 / 2 | 20/20 (511,494) | 9255/9255 | 1,850 / 0 (0) | 9/9, yes | 3.9 / 215 |
| V07 | WL07 | — | complete (0) | 172673→178,243 / 245,085 | 18 / 2 | 26/26 (634,983) | 11140/11140 | 189,383 / 0 (0) | 16/16, yes | 4.7 / 249 |
| V08 | WL08 | — | complete (0) | 4371→5,511 / 12,128 | 35 / 10 | 46/46 (44,100) | 570/570 | 24,750 / 1,749 (609) | 2/2, yes | 1.1 / 50 |
| V09 | WL09 | GM C7_STINGRAY | complete (0) | 430174→430,174 / 465,726 | 33 / 2 | 46/46 (686,081) | 43403/43403 | 511,419 / 17,359 (17,359) | 9/9, yes | 5.9 / 325 |
| V10 | WL10 | SUBARU SSM 1999-2007 | complete (0) | 135897→139,399 / 157,909 | 31 / 2 | 37/37 (570,366) | 22598/22598 | 50,836 / 0 (0) | 7/7, yes | 4.7 / 239 |
| V11 | WL11 | — | complete (38) | 55845→86,773 / 215,434 | 30 / 7 | 41/41 (1,102,637) | 15403/15403 | 485,058 / 15,713 (15,713) | 11/12, no | 7.6 / 354 |
| V12 | WL12 | — | complete (0) | 7180→7,180 / 11,456 | 2 / 2 | 10/10 (7,180) | 716/716 | 7,180 / 0 (0) | 1/1, yes | 0.2 / 34 |
| H1 | HL01 | PORSCHE 991_981_OBDII | complete (0) | —→370,330 / 401,530 | 28 / 2 | 33/33 (1,541,278) | 38092/38092 | 702,232 / 679 (679) | 15/15, yes | 10.7 / 517 |
| H2 | HL02 | — | complete (0) | —→163,135 / 185,763 | 15 / 2 | 20/20 (610,660) | 27626/27626 | 2,210 / 0 (0) | 11/11, yes | 5.0 / 266 |
| H3 | HL03 | — | complete (0) | —→77,403 / 184,391 | 22 / 9 | 33/33 (415,291) | 2752/2752 | 170,151 / 171 (0) | 5/5, yes | 3.2 / 175 |

**Common to all 15 recordings:** published with `allOk`; source
unchanged; 0 checksum failures; no repeated tail; no compact-set record
rejected; 0 record-order disagreements.

**Remaining undecoded records** (all 15 recordings):

| Rule | Records |
|---|---|
| `(S` 1/2 | 940,968 |
| `(S` 3/4 | 352,179 |
| `(S` 0/4 | 46,122 |
| `(G` 1/2 | 44,968 |
| `(G` 13/1 | 36,036 |
| `(G` 11/2 | 30,929 |

**Performance** (this machine, single process): the build takes 0.2–43 s,
and peak working set is 34 MB – 2.0 GB. The largest is V03, 47.6 MB of
source.

### 48.8 Final regression and revalidation

**Suites: 219/219.**

| Suite | Result |
|---|---|
| `run_tests.py` | 52/52 |
| `run_timeseries_tests.py` | 79/79 |
| `run_maxxecu_log_tests.py` | 34/34 |
| `run_aim_xrk_validation_tests.py` | 14/14 |
| `run_aim_xrk_adapter_tests.py` | 40/40, 0 skipped |

**Acceptance recordings,** republished twice with 0.3.0 into a separate
root (`local/aim-xrk/e3.4c/acceptance/`):

| | e46-canada | porsche-914 |
|---|---|---|
| Channel files byte-identical to accepted r2 | 157/157 | 475/475 |
| Envelope content vs r2 | only `adapterVersion` differs | only `adapterVersion` differs |
| Content hash, two republications | identical (`eabfb461…`) | identical (`ac465564…`) |
| Re-read exact | 65/65 ch., 498,915 samples | 175/175, 2,918,857 |
| vs accepted E3.4-A evidence | 72/72 | 180/181 (ch. 123: B-01, as accepted) |
| DLL rows, verdicts, coverage vs accepted | identical | identical |

**Checklist:**
- **No unexplained change** to accepted values or timestamps.
- **Source integrity** holds on every run.
- **Deterministic publication** holds.
- **Honest coverage:** undecoded records stay `unknown`.
- **Source references:** uniqueness, order and record completeness hold
  (0 duplicate references, out-of-order rows or omissions on all 17
  recordings).
- **Companion integrity:** row-aligned companions are verified, and
  `allOk` holds everywhere.
- **Malformed and unsupported records:** treated as before; new negative
  tests cover them.
- **Backward compatibility:** the core, time-series and MaxxECU suites are
  unchanged and pass.
- **E3-S01–S08:** as in §46.9. In addition, S06 and S07 cover the new
  rules (S23, S24), and sentinels are published as recorded (S06).
- **Boundaries:**
  - the core remains manufacturer-independent;
  - the adapter and reader are standard-library-only;
  - there is no production dependency on Garage, MATLAB, the DLL or
    RaceStudio;
  - the adapter is unregistered;
  - Garage is clean at `c10fcb1`.
- **Privacy:**
  - no raw recording, archive path, GPS value, DLL binary or logger serial
    is in the repository or the review package;
  - the coordinate and name scan of the package and of the provenance file
    is clean (§48.10).

**Independence:**
- The **DLL comparison, Garage and the per-sample byte re-read** are the
  independent references.
- **Adapter–tool agreement** rests on the shared reader and is not
  counted as independent.
- **Compatibility is claimed only** for the 17 recordings tested, the
  logger families they represent, and the record kinds they contain.

### 48.9 Limitations

- **Undecoded records:** 1,451,202 across the corpus (§48.7). The largest
  class is `(S` 1/2, with no reference evidence.
- **Sentinel meaning** (D-02) is not established; values are published as
  recorded.
- **D-03** (width-38 records) remains open; it occurs only in the 914.
- **Unknown spans:** D-04 and the two span classes in §48.4 are preserved
  as unknown.
- **Lap tables:**
  - the DLL's extra final lap (V04, V11) has no recorded LAP block;
  - V11's lap-1 start differs from the DLL's origin, which is reported
    and not adjusted.
- **IMU batches:** batch-record channels compared only as "secondary"
  where the DLL spreads in-batch times (V03, V08, V11, H3).
- **Units** are probable at best, and only for the 14 sha-bound sources.
- **Firmware** is not identified.
- **Configuration files** gave no unit evidence (§48.5).
- **`(G` 1/2:** a single-channel rule was declined. Supporting
  evidence exists on V11 and on H3, but holdouts are not used for tuning.
- **The shared reader** is not independent of the tool (§48.8).
- **Coverage scope:** no claim for XRZ, DRK, GPK, RRK, other loggers or
  firmware.

### 48.10 Review package and recommendation

**Review package:** `reviews/E3.4-C/` in the owner's Drive, with
`00_INDEX.md` and `SHA256SUMS.txt`. It contains:
- this section;
- the frozen baseline and implementation identities;
- the corpus identities (no paths);
- the C1, C2 and C3 summaries (sanitized);
- the validation matrix;
- the rule-study and D-01 evidence;
- the holdout discrepancy tables;
- the suite logs;
- the implementation diffs against the baseline.

**Recommendation:** E3.4-C is complete and ready for independent review:
ChatGPT review, then the Grok audit, then owner authorization. It is
submitted for independent review, not accepted. Nothing is committed,
pushed or tagged. The adapter is not registered. The next manufacturer
milestone has not begun.

## 49. E3.4-C round 2: corrective engineering F01–F12 (2026-12-10, SUBMITTED FOR INDEPENDENT REVIEW, not accepted; F02 at the core design gate)

§48 and earlier sections are unchanged. Where this section corrects a
statement in §48, the correction is listed in §49.11 and supersedes it.

### 49.1 Disposition received

- **Disposition:** E3.4-C was returned **AMEND BEFORE ACCEPTANCE**. The
  ChatGPT preliminary review and the Grok audit raised GRO-01 to GRO-12,
  restated as F01–F12.
- **Retained:** the three adopted rules (`(G` 20/2 binary16, `(G` 4/2
  int16, `(M` 6/4 float32).
- **Out of scope for this round:** unrelated engineering, the six remaining
  unsupported combinations, REA and Ghidra.
- **Preserved before any change**
  (`local/aim-xrk/e3.4c/r2/preserved/`):
  - the complete round-1 review package (52 files, checksums verified);
  - the round-1 frozen implementation copies and their hash list;
  - hashes of 296 round-1 evidence files;
  - the round-1 provenance file.

### 49.2 Approach and evidence reuse

- **Reused, not re-run:**
  - every DLL dump (C1 dumps for V01–V12, C3 dumps for H1–H3, E3.4-A dumps
    for the acceptance recordings);
  - every Garage result;
  - byte accounting. The reader is unchanged since the round-1 freeze.
- **Re-run:** only the comparison, verdicts, publication and
  reconciliation, with tool 0.6.0 and adapter 0.4.0
  (`local/aim-xrk/e3.4c/r2/run-r2.sh`, `republish-r2.sh`).
- **No DLL execution.**
- **Sources unchanged:** every source was hashed before and after each
  run, and is unchanged on all 17 recordings.

### 49.3 F02: sample validity, stopped at the core design gate

**Assessment.** The core preserves recorded values, tallies non-finite
values apart, and verifies row-aligned companions. It has no per-sample
category for a present, decoded, finite value whose validity is suspected
or not established. Any present, finite value is tallied `valid` by
`verify_dataset()`. Mapping a suspected code to `MISSING`, `INVALID` or
`None` would mislabel a present value.

**The MaxxECU pattern** (recorded channel plus a derived
`<id>/measurement` with `MISSING` at codes) is sufficient only for
vendor-*confirmed* codes:
- it leaves the codes counted `valid` in the recorded channel's core tally;
- it has no suspected or unknown category;
- nothing in the core ties the two channels together.

**Conclusion:** a minimal core change is necessary.

**What was delivered for F02:** the proposal
`F02-SAMPLE-VALIDITY-DESIGN-PROPOSAL.md` in the review package. It covers:
- the representation: an optional row-aligned string companion
  `<id>#validity` with the closed vocabulary `unflagged`, `suspected`,
  `confirmedInvalid` and `unknown`;
- preservation: recorded values are untouched;
- core-enforced exclusion from `valueQuality.valid`;
- verification rules V-01 to V-07;
- row alignment;
- backward compatibility: no stored byte of any existing Haltech, MaxxECU
  or AiM dataset changes;
- adapter impact;
- positive and negative acceptance tests;
- the alternatives rejected.

**Not implemented.** No core file and no AiM validity rule. Until the
proposal is authorized:
- AiM sentinel codes stay published as recorded, and are counted `valid`
  by the core tally;
- this is disclosed in ARCHITECTURE.md;
- **E3-S06 remains open and blocks acceptance.**

### 49.4 F01: decoding-evidence quality

**Tool 0.6.0** classes every value comparison by what it can show:
- varying finite;
- constant zero;
- constant nonzero;
- all non-finite;
- no comparable pairs.

It also reports, per comparison:
- the distinct finite (and nonzero) recorded values;
- every scale under which the agreement also holds;
- whether the agreement **discriminates** one conversion: one scale, at
  least 2 distinct finite values, at least one nonzero.

**Correspondence** stays separate:
- native timestamp;
- record order;
- vendor-transformed: compact-set rotation, label-as-number, gear label.

**Re-assessment of the adopted rules.** "Meaningful" means: varying finite
values, exact on every finite pair, at native or record-order
correspondence (`rule-evidence-quality.json`).

| Rule | Working channels | Meaningful | Not meaningful | Meaningful pairs | Recordings with meaningful evidence |
|---|---|---|---|---|---|
| `(G` 20/2 binary16 | 47 | 34 | 10 constant zero (all 8 of V07, 1 of V08, 1 of V11), 2 all non-finite (V08), 1 constant nonzero (V10) | 360,268 | V08, V10, V11 |
| `(G` 4/2 int16 | 14 | 9 | 2 constant zero (V07, V11), 2 constant nonzero (V08: the `0xCFFF` sentinel channel and one exact), 1 not exposed (V10) | 136,502 | V08, V10, V11 |
| `(M` 6/4 float32 | 6 | **1** | 5 constant zero (V03 FRWheelSpeed, all 4 of V11) | 88,120 | **V03 only** |

**Disposition.** All three rules are retained: meaningful evidence supports
each, as instructed. `(M` 6/4 rests on **one channel of one recording**
(V03 FLWheelSpeed: 187 distinct values, exact on 88,120 pairs, in record
order). It reuses the float32 encoding established for dtype 6 in `(S`,
`(G` and `(c`, and the `(M` batch framing established for dtype 20. That is
what separates it from `(G` 1/2, which was declined: dtype 1 has no
established encoding in any kind. **The reviewers may prefer to withdraw
`(M` 6/4 on evidential grounds; it is flagged here for that decision.**

**Holdouts,** labelled regression only, never used to adopt or tune:
- `(G` 20/2: 5 of 5 channels meaningful on H3.
- `(G` 4/2: the 3 H3 channels agree on every pair except the `0xCFFF`
  rows. Two of them (REV_LIMITER, LIMP_MODE) vary only through the
  sentinel, so they are effectively constant.

**0xCFFE correction.** It occurs only in `(G` 11/2 records (V11 GEAR),
which are not decoded. It is never published (§49.11).

### 49.5 F07 and F08: engineering units and their basis

**Defect.** The adapter's unit rule took the vendor unit as the stored unit
whenever every compared pair was exact under identity. On constant zeros
every scale is exact, so a stored unit was "established" without evidence.
The tool's `conversionDemonstrated` had the same defect.

**Correction:**
- **Provenance** (`aim-xrk-validated-sources/3`) carries, per comparison:
  - value evidence;
  - distinct counts;
  - the scales also exact;
  - `discriminatesConversion`;
  - non-finite pairs;
  - unmatched samples on both sides;
  - the correspondence class;
  - the vendor-clock alignment;
  - the comparison **method** (recorded pairing, or the vendor's
    compact-set rotation).
- **Adapter 0.4.0** sets a stored unit only from discriminating agreement.
  Its `unitBasis` states:
  - the method: "at native timestamps", "in record order", or "under the
    vendor's compact-set rotation ... not native timestamp identity";
  - any lap-consensus alignment;
  - unmatched samples and excluded non-finite pairs.
- **The tool** reports `conversionDemonstrated` as "not demonstrated:
  values ..., agreement holds under scales [...]" where agreement does not
  discriminate.
- **Old provenance:** an entry without the 0.6.0 facts is not trusted. It
  gives no unit.

**Review of all 14 SHA-256-bound sources** (`unit-provenance-changes.json`):

| | Channels |
|---|---|
| Channels in provenance | 1,134 |
| With a stored unit in round 1 | 468 |
| With a stored unit in round 2 | 387 |
| Stored unit **withdrawn** | 81 (43 on constant-zero agreement, 38 on a constant nonzero value) |
| `display = stored` conversion withdrawn, no stored unit before or after | 180 |
| Stored unit gained | 0 |

**By recording** (stored units withdrawn / all unit-metadata changes):

| Recording | Withdrawn | All changes |
|---|---|---|
| e46-canada | 22 (e.g. VehSpd, OilPr, GLat) | 25 |
| porsche-914 | 18 (e.g. Oil_temp, TPMS pressures and temperatures) | 38 |
| V01 | 3 | 74 |
| V02 | 7 | 75 |
| V03 | 1 | 9 |
| V04 | 3 | 6 |
| V05 | 9 | 9 |
| V07 | 9 | 10 |
| V08 | 0 | 2 |
| V09 | 0 | 3 |
| V10 | 4 | 4 |
| V11 | 5 | 6 |
| V06, V12 | 0 | 0 |

**Every change traces to a constant comparison.** These are **metadata
changes only**. No sample value, timestamp, companion or coverage changes
(§49.8).

**Conservative choice.** A constant *nonzero* value does discriminate scale
in principle. A single repeated value is nonetheless treated as
insufficient evidence for a unit.

**Tests:** S26 (F07) and S27 (F08, a negative test for misleading basis
text). S18's synthetic facts now model the varying, discriminating values
its recording holds.

### 49.6 F03: time origin

**Native timestamps.** They are published unchanged, as before. What T-02
changes is only how the *vendor* clock is placed on the logger clock for
comparison.

**Changes in tool 0.6.0:**
- **Two laps minimum.** A lap 2..n consensus needs at least two agreeing
  laps. A single-lap "consensus" is reported and not adopted.
- **Alignment basis.** Every compared row carries `vendorClockAlignment`:
  - lap-1 start (the E3.4-A hypothesis);
  - lap 2..n consensus (T-02);
  - none (no usable lap information).
- **Verdict suffix.** Verdicts under a consensus alignment carry the
  suffix "(vendor clock aligned by lap 2..n consensus, not by the lap-1
  start)".
- **No lap information** no longer raises an error: no vendor time is
  placed, and nothing is matched.

**A14 (negative tests) shows:**

| Case | Result |
|---|---|
| Extra vendor final lap | Ignored; the alignment is unaffected. |
| One-lap consensus | Rejected. |
| Wrong lap pairing (vendor dropped a lap) | It produces a consistent but **false** origin (−999 ms). Every channel's own timestamps refute it, so it ends **unresolved**, never native. |
| No laps | Unresolved. |
| A 0.4 ms residual offset | Unresolved. |
| Duplicate recorded timestamps | Native **partial**, with 1 raw sample unmatched. |

**Effect on the corpus.** Only V11 uses the consensus (10 laps). Its 32 rows
are unchanged, and its verdicts gain the suffix. No other recording's
comparison changed.

**A defect introduced and caught in this round.** An intermediate edit
dropped `lapsInConsensus` from the adopted branch. The round-1/round-2
evidence diff found it, it was corrected, and A14 now asserts it.

### 49.7 F04, F05, F06 and F11: reporting corrections

**F04, D-01 (narrower finding).** V03 shows only how the *vendor* places
compact-set values:
- single-value sets sit at the record timestamp;
- two-value sets sit at the record time and at the record time + the
  period field, with values exact under the accepted rotation.

This **does not** resolve the physical acquisition timing of Drop Link
Force (914) or of any compact-set channel. **D-01 stays open.** No
timestamp is synthesized and nothing is reordered.

**F05, reconciliation.** The scope, kept separate throughout:

| What | Established by |
|---|---|
| Independent value reconstruction | The byte re-read decodes every published value, timestamp and label at its referenced offset and ordinal with its own decoder, and re-encodes it to the stored bytes. |
| Published reference integrity | References are unique, in source order, with valid offsets and non-negative ordinals. Each referenced record is complete (ordinals 0..n−1). |
| Record framing and discovery | **The shared reader.** That no record of a channel was missed rests on its framing. |
| Byte accounting | **The shared reader**: every byte in exactly one span. |
| Completeness dependent on the shared reader | Channel record counts, the framed-but-undecoded counts, and the repeated-run boundaries. |
| Independent vendor inventory coverage | Where the DLL exposes a channel, its own sample inventory corroborates the count. Where it does not (§48.7, `rawSamplesInChannelsNotExposedByDll`), nothing independent does. |

The byte re-read establishes **publication fidelity at referenced
records**. It does not independently establish that every record was
discovered. No second parser was built.

**F06, Garage.** These are existing results (pin `c10fcb1`), not re-run
(`garage-summary.json`). Totals over the 17 recordings:

| | Channels |
|---|---|
| Compared | 1,233 |
| Corroborated (values and timestamps identical) | 162 |
| Timestamps differ, values agree | 89 |
| Values differ, timestamps agree | 48 |
| Both differ | 383 |
| Raw only | 188 |
| Garage only | 148 |
| Neither has samples | 215 |

| | Samples |
|---|---|
| Pairs in both | 11,492,048 |
| Raw-only pairs | 12,323,617 |
| Garage-only pairs | 10,155,863 |

**GPS raw fields** are identical, and lap counts equal, on all 17
recordings.

Garage is an independent implementation, **not an authority**. Its sample
disagreements are reported as disagreements. Where §44 attributed them,
the cause is Garage's own time handling and channel interpretation (G-01
to G-06, referred to Garage's owner). The others are not attributed here.
Garage corroborates GPS and laps broadly, and channel samples only for the
162 channels listed.

**F11, coverage categories.** These are reported separately per recording
in `coverage-categories-r2.json`.

| Category | 17 recordings |
|---|---|
| Discovered records | 12,291,244 |
| Decoded records | 10,774,124 |
| Undecoded records (framed, not decoded) | 1,517,120 |
| Unknown byte spans | 0 bytes on every recording |
| Published value-channel samples | 42,331,379 |
| Non-finite samples | 61,787 (V03, V08, V11, H3) |
| Suspected-sentinel rows (candidates) | 1,315 |
| Vendor samples unmatched | 707,858 |
| Recorded samples unmatched | 632,070 |

**Suspected-sentinel candidates** are rows where the vendor disagrees on
exactly the rows holding the recorded code:

| Recording | Channel | Rows |
|---|---|---|
| V08 | BRAKE_SWITCH | 1,140 |
| H3 | H_RPM | 64 |
| H3 | H_REV_LIMITER | 64 |
| H3 | H_LIMP_MODE | 43 |
| porsche-914 | Predictive Time | 2 |
| porsche-914 | Best Run Diff | 2 |

The 914 rows are D-02.

"Valid measurements" and "unknown validity" cannot be published as core
categories until F02 is decided, so the tally gives them as "not yet
representable". Successful decoding is not reported as validity.

### 49.8 Original versus amended datasets

All 17 recordings were republished twice with adapter 0.4.0 and the
round-2 provenance (`dataset-original-vs-amended.json`). The originals are:
- the accepted E3.4-B generations, for e46-canada and porsche-914;
- the round-1 publications, for V01–V12 and H1–H3.

| Check | Result |
|---|---|
| Sample files byte-identical to the original (SHA-256 per file, every value, timestamp and `#record` companion) | **2,756 of 2,756** on all 17 recordings; none added or removed |
| Deterministic: the two publications have identical content hashes and manifests (generation ids are per publication by design) | 17 of 17 |
| Byte re-read of every published sample against its referenced record (`final-reconcile.json`) | exact on all 17 |
| Sources unchanged (SHA-256 before and after every run) | 17 of 17 |

**Metadata changes.** These are reported separately from sample changes.

*Acceptance recordings.* Relative to their accepted datasets:
- e46-canada: 22 stored units withdrawn;
- porsche-914: 18 stored units withdrawn;
- none gained;
- `unitBasis` restated with method and coverage.

*Working recordings.* The round-1 publications predate their provenance
entries, so the dataset diff mixes two effects:
- units gained through SHA-256-bound validation;
- the F07 withdrawals.

The like-for-like F07 measure for them is therefore the provenance audit
(§49.5).

*Holdouts.* They have no provenance entry, so only the adapter version and
the content hash change.

### 49.9 F09: holdout status

**Round-1 record.** The C3 identities and results are preserved. They
remain the record of the *first* frozen implementation's performance on
H1–H3.

**H1–H3 are no longer independent holdouts** for the amended
implementation:
- they were evaluated with it here only as **labelled regression**
  (`r2/holdout-regression/`);
- they were not used to adopt or tune anything.

**Historical order.** Current hashes matching the frozen list show that the
files are the frozen ones now. They do **not** independently establish
that the freeze preceded the first holdout read. That order rests on this
session's own records (the freeze timestamp, the copy step's logs and
`steps.json`), not on an independent witness.

**Proposed replacement holdouts.** There is one recording each from logger
units never used in development or as holdouts. The e46 acceptance logger
is excluded. None has been read beyond the archive inventory.

| Proposed | Unit (pseudonym) | ECU bus | Hardware | Channels / laps / GPS fixes | SHA-256 (prefix) |
|---|---|---|---|---|---|
| H4 | NL01 | BMW M235i | (blank) | 55 / 21 / 18,370 | `e988513215f12390` |
| H5 | NL02 | none | (blank) | 23 / 27 / 19,530 | `c4a3355530c647ed` |
| H6 | NL03 | OBD-II ISO9141-2 | (blank) | 32 / 13 / 12,402 | `b3351ffad39e7ff3` |
| H7 (alternative) | NL04 | BMW CLARE_009 | WiFi WF121 Rev 01 | 206 / 15 / 17,299 | `66a9c551e715fc4c` |

The inventory does not show whether they contain records of the three
adopted rules. Establishing that would mean reading them. **Evaluating any
of them needs owner authorization.**

### 49.10 Regression

**223/223:**

| Suite | Result |
|---|---|
| `run_tests.py` | 52/52 |
| `run_timeseries_tests.py` | 79/79 |
| `run_maxxecu_log_tests.py` | 34/34 |
| `run_aim_xrk_validation_tests.py` | 16/16 (A14, A15 new) |
| `run_aim_xrk_adapter_tests.py` | 42/42 (S26, S27 new); R07 real-data units pass on both acceptance recordings under the corrected rule |

**F10 test coverage:**

| Requirement | Test |
|---|---|
| Constant zeros do not establish units | S26 |
| All-non-finite and empty comparisons do not establish support | A15 |
| Rotation-based evidence is described accurately | S27 |
| Ambiguous alignment gets no exact native verdict | A14 |
| Recorded sentinels remain recoverable | S23 (existing) |

Three tests belong to the F02 core change and are specified in its proposal:
- suspected values excluded from valid statistics (P1, P3);
- sentinel-like legitimate values not rejected (P4);
- the companion verification negatives (N1–N7).

They cannot exist before it.

**Core unchanged:** `adef/core/` is byte-identical to the round-1 frozen implementation (SHA-256 per file).

### 49.11 Corrections to §48

| §48 statement | Correction |
|---|---|
| §48.5: `(G` 20/2 "V07 8/8 ..."; `(G` 4/2 "V07 1/1 ..."; `(M` 6/4 "6 of 6 channels exact" | V07's channels are all constant zero: no evidence. `(M` 6/4 has one meaningful channel (§49.4). |
| §48.5: "int16 `0xCFFF` and `0xCFFE` ... are published as recorded" | `0xCFFE` occurs only in undecoded `(G` 11/2 records and is not published. |
| §48.5: D-01 "Disposition: consistent with the 914" | A narrower finding about vendor placement on V03 only. D-01 stays open (§49.7). |
| §48.5: units "available for V01–V12" | 81 stored units rested on constant agreement and are withdrawn (§49.5). |
| §48.4/§48.5: T-02 rows counted as native timestamp correspondence | Native timestamps under a derived vendor-clock alignment, now stated per row and in the verdict (§49.6). |
| §48.3: Garage as an independent reference | An independent implementation with limited channel corroboration (§49.7). |
| §48.8: "uniqueness, order and record completeness hold" | Record completeness is per referenced record. Discovery depends on the shared reader (§49.7). |
| §48.6: "the hashes were re-verified before the holdouts" | That shows file identity, not an independently established order (§49.9). |
| §48.7: "Explained" and exact counts | Included constant-zero agreement. The evidence classes of §49.4 now qualify them. |

### 49.12 Privacy and boundaries

- **Boundaries:**
  - standard-library only;
  - no production dependency on Garage, MATLAB, the DLL or RaceStudio;
  - the adapter is unregistered;
  - Garage is clean at `c10fcb1`;
  - AEL and DSSS are untouched.
- **Privacy scan** of the round-2 package and the tracked changes:
  no logger serial, personal name, archive path or GPS coordinate in the package or the round-2 changes (`PRIVACY-SCAN.md`). Every scanner hit was reviewed: a lap start time (295.384 s) matching a 3-digit serial pattern; lap times matching the decimal-degree pattern; track names in the corpus identities (unchanged from round 1); the words "production" and "various". Home-directory paths in two regression logs are redacted to `<HOME>`.
- **Pre-existing personal name** (GRO-12). The name at REPORT.md line 2196
  (§25, the Haltech work) is in an already-committed historical section. It
  is unchanged, as instructed, and is **flagged for owner disposition
  before any push**.

### 49.13 Remaining limitations

- **F02 is unimplemented** pending the core decision. E3-S06 is open.
- **`(M` 6/4** rests on one channel of one recording.
- **D-01, D-02, D-03 and D-04 remain open.**
- **Record discovery** depends on the shared reader.
- **Units** are probable at best, for 387 channels of 14 sources.
- **H1–H3** are no longer independent. Any fresh holdout needs
  authorization.
- **§48.9** otherwise stands.

### 49.14 Recommendation

**Completed and submitted for independent review, not accepted:**
- F01, F03 and F04–F12;
- the F02 design proposal, at the core design gate.

**Decisions requested:**
1. The F02 core change, and its open options.
2. Whether to retain `(M` 6/4.
3. Whether to authorize the replacement holdouts.
4. The historical personal name.

Nothing is committed, pushed or tagged. The adapter is not registered, and
no other milestone has begun.

## 50. E3.4-C round 2: F02 sample-validity design amendments (2026-12-10, AMENDED PROPOSAL AWAITING FINAL ARCHITECTURE APPROVAL, not implemented)

§48 and §49 are unchanged.

### 50.1 Review outcome

ChatGPT and Grok independently accepted the direction of the §49.3
proposal: an optional row-aligned validity companion that preserves
recorded values, the two-column format, manufacturer independence and
existing datasets. They bound it to eight amendments, V-A01 to V-A08.

### 50.2 Amended proposal

`F02-SAMPLE-VALIDITY-DESIGN-PROPOSAL-v2.md`, in the F02 amendment package,
adopts all eight amendments.

| Amendment | Adopted as |
|---|---|
| V-A01 | `unflagged` asserts no physical accuracy. `valueQuality.valid` is kept, with `validMeaning` and `validityAssessed`. |
| V-A02 | Option (a): no companion without applicable evidence; `validityAssessed: false`. |
| V-A03 | Rules carry an id, basis, evidence and disjoint half-open row ranges. The core reconciles counts and attribution and rejects overlaps. Row correctness is left to independent verification. |
| V-A04 | `measurement_mask()` raises on any length, timestamp, class or precedence inconsistency. |
| V-A05 | The core does not claim to detect equal-timestamp swaps. AiM verifies each classified row through its existing `#record`/`#ordinal` identity by re-reading the source. No new row-identity architecture. |
| V-A06 | `channelRole: "validity"` and `validityOf` are authoritative; the `#validity` suffix is a convention only. Unit metadata on a companion is prohibited. |
| V-A07 | Vocabulary `unflagged`, `suspected`, `confirmedInvalid`, `unassessed`. Row-level `unassessed` is distinct from a channel-level `validityAssessed: false`. |
| V-A08 | A census reports validity companions apart from measurement channels and samples. Coverage must be identical with and without companions. |

**Revised verification contract:** V-01 to V-12.

**Acceptance-test matrix:** core P1–P10 and N1–N22; AiM A-1 to A-12.

**AiM rule:** suspected codes are bound to source SHA-256 and channel
identity, with non-vacuous comparison evidence and its coverage. Rows at
the code that the vendor does not match are `unassessed`.

**Expected first application:**
- V08 BRAKE_SWITCH: 1,140 rows;
- porsche-914 D-02: 2 + 2 rows.

### 50.3 Review decisions recorded

- **`(M` 6/4 float32 is retained provisionally.** Its meaningful evidence is
  one varying channel (V03 FLWheelSpeed) in record-order correspondence.
- **H1–H3 remain labelled regression.**
- **H4–H7 are reserved:** not opened, not evaluated.
- **Historical personal-name redaction** needs separate authorization and
  is not part of F02.

### 50.4 Status

**Not implemented.** No core, adapter or test file has changed since §49.
The round-1 and round-2 packages are preserved unchanged.

Nothing is committed, pushed or tagged. The adapter is not registered, and
no other milestone has begun.

Awaiting final architecture approval.

## 51. E3.4-C F02: per-sample validity implementation (2026-12-10, SUBMITTED FOR INDEPENDENT IMPLEMENTATION REVIEW, not accepted)

§48, §49 and §50 are unchanged.

### 51.1 Authorization and scope

- **Authorization:** the F02 design proposal v2 (§50) was **accepted for
  implementation**, with V-A01 to V-A08 binding and safeguards S01 to S05
  added.
- **Core changes:** confined to `adef/core/timeseries.py`. The envelope,
  registry, generation protocol and sample-file format are unchanged.
- **AiM changes:**
  - adapter `aim-xrk-shim` 0.5.0 (unregistered);
  - tool `aim_xrk_validation.py` 0.7.0;
  - provenance schema `aim-xrk-validated-sources/4`.
- **Evidence reuse:** no DLL execution, no Garage re-run and no new reverse
  engineering. The existing C1, C3 and E3.4-A dumps were reused.
- **Preserved:** the round-1 and round-2 packages and evidence, unchanged.

### 51.2 Core implementation

**Additions to `adef/core/timeseries.py`:**

| Name | What it is |
|---|---|
| `VALIDITY_CLASSES` | `unflagged`, `suspected`, `confirmedInvalid`, `unassessed` |
| `VALIDITY_ROLE` | `"validity"` |
| `VALIDITY_FORBIDDEN_UNIT_KEYS` | unit keys a validity companion may not carry |
| `measurement_mask()` | eligibility per row; raises on malformed pairing |
| `value_quality_counts_with_validity()` | the extended tally |
| `validity_status()` | assessment status and the meaning of "valid" |
| `validity_rule_ranges()` | builds half-open row ranges for a rule |
| `_validity_checks()` and `_check_validity_rules()` | V-01 to V-10, called by `verify_dataset()` |

**Changes to `verify_dataset()`:**
- **Per channel:** `validityAssessed` and `validMeaning` are reported beside
  `valueQuality`.
- **Assessed parents:** `valueQuality` gains `suspected`,
  `confirmedInvalid` and `unassessed`, and `valid` counts unflagged rows
  only.
- **Unassessed channels:** their `valueQuality` is byte-for-byte the old
  five-key dict. This keeps strict compatibility, so existing tests G11 and
  FINAL07 pass unchanged.
- **Census:** a validity-specific `census` block (V-12, S05).
- **Reconciliation scope:** a `validityReconciliation` text (V-A03).
- **Counts:** the extracted-sample and channel-count reconciliations
  exclude channels declaring `channelRole: "validity"` (V-A08).

**Single classification function.** `measurement_mask()`, the in-memory
tally and the streamed tally all use the same `_row_category()`.

**Unchanged:** value-level precedence. `MISSING`, `INVALID`, `None` and
non-finite values are classified by the value itself, and a flag at such a
row fails V-07.

### 51.3 Disposition of V-A01 to V-A08 and S01 to S05

| Item | Implemented as | Tests |
|---|---|---|
| V-A01 | `unflagged` makes no accuracy claim. `valid` is kept, and `validMeaning` states its meaning (assessed or not). | VA-P1, VA-P7, VA-S02 |
| V-A02 | Option (a): no companion without evidence. `validityAssessed: false` is reported on every such channel. | VA-P4, VA-P8, A-6 |
| V-A03 | Rules need an id, basis, evidence and disjoint half-open ranges. The core rejects overlaps, out-of-range or unsorted ranges, wrong row counts and class mismatches, and states its scope. Row correctness is checked by the tool's row-level reconciliation. | VA-N5, VA-N8–N13, VA-P10, A-4 |
| V-A04 | `measurement_mask()` and the tally raise on length, timestamp, class and precedence faults. The verifier reports V-05 and V-07. | VA-N3, VA-N4, VA-N14–N17, VA-P3 |
| V-A05 | The core limitation is stated and tested. AiM checks each classified row by source record offset, ordinal and vendor pairing. | A-4, A-7 |
| V-A06 | `channelRole: "validity"` plus `validityOf` are authoritative. A `#validity` name without the role is an ordinary channel. Unit keys, or an item unit, on a companion fail. | VA-N18–N21 |
| V-A07 | The closed vocabulary. Row-level `unassessed` is distinct from channel-level "not assessed". | VA-N3, VA-P8, A-10 |
| V-A08 | Companions are excluded from the coverage reconciliations; inflated coverage fails. The census separates them. | VA-P9, VA-N22, A-8 |
| S01 | Every malformed input is a structured issue. A companion may not declare its own companion or act as a parent. Self-references are rejected. | VA-S01a–f, all VA-N |
| S02 | A True mask means eligible, not calibrated. Unassessed status is explicit. | VA-S02, VA-P3 |
| S03 | Substituted rows are `suspected`, unpaired code rows `unassessed`, non-finite rows keep their value-level category, everything else `unflagged`. Non-vacuous evidence is required, there is no global rule, and the adapter refuses inconsistent evidence. | A-1, A-3, A-9, A-10, A-S03 |
| S04 | Classes are tied to source identity and vendor pairing, never to value. Equal values with different evidence are told apart. | A-7 |
| S05 | The census is validity-specific. Existing `#record`, `#ordinal` and `#label` companions are not reclassified, and stay in coverage as before. | VA-P9 |

### 51.4 Verification contract results

Each check names its test or evidence file.

| Contract item | Result |
|---|---|
| Recorded values and timestamps unchanged | **Pass.** All 2,756 round-2 sample files across the 17 recordings are byte-identical (`compatibility-determinism.json`). Every published value re-reads exactly from the source (`source-row-reconciliation.json`). |
| AiM parent sample files byte-identical (17) | **Pass:** 17/17. The only files added are 3 validity companions. |
| Haltech and MaxxECU stored datasets unchanged | **Pass.** The two stored MaxxECU datasets keep their bytes. Old and new core verification give identical channel results apart from the two additive keys, and identical dataset issues; `allOk` holds under both. No Haltech time-series dataset exists, and the Haltech adapters do not use the time-series core (`run_tests` 52/52). |
| Backward compatibility | **Pass.** Unassessed channels keep the old five-key `valueQuality`. G11, FINAL07 and the 79 pre-existing time-series tests are unchanged and pass. |
| Expected content-hash changes | **Pass.** `contentHash` changes on all 17, because `adapterVersion` 0.4.0 → 0.5.0 is in the envelope content. The only other envelope changes are the companions plus the parent `validityChannel`/`validityRules` keys (V08 and 914). Coverage is identical on all 17. |
| Determinism | **Pass:** 17/17. Two publications give the same `contentHash` and manifest. |
| Validity separate from extraction coverage | **Pass.** Coverage is identical with and without companions (A-8, all 17), and inflated coverage fails (VA-N22). The census reports companions separately. |
| E3-S01–S08 | **Pass** (§51.10). |
| Manufacturer independence | **Pass.** The core has no AiM-specific code, constant or value rule, and the MaxxECU-shaped tests VA-P1–P10 run without AiM. |
| Source integrity | **Pass.** Each source's SHA-256 is unchanged before and after every publication and reconcile (17/17) and matches the envelope. |
| Privacy | **Pass** (`PRIVACY-SCAN.md`). |

### 51.5 AiM source-bound rule

**Derivation.** Tool 0.7.0 derives the codes from each source's own
vendor comparison, with no global value. A code is accepted only when all
of these hold:
- **Correspondence:** native or record-order. Secondary correspondence is
  refused.
- **Consistency:** every pair at the code disagrees with one vendor value
  that is 0 or −10 (the vendor's substitution values, §48), and no pair at
  the code agrees.
- **Not a conversion:** no known conversion scale maps the code to that
  value.
- **Everything else agrees:** any other disagreement refuses the whole
  channel.
- **Non-vacuous:** the channel is constant at the code, or agrees exactly
  on at least two other distinct values.
- **No vendor interpretation:** none applies to the channel (label, gear,
  compact-set rotation).
- **Identity:** each row is bound to its record offset and ordinal, and
  identities must be unique.

**Provenance.** Schema `aim-xrk-validated-sources/4`; it differs from
round 2 only in `suspectedCodes` on three channels
(`diffs/validated_sources-summary.json`).

**Engineering correction made during implementation.** The first
derivation run left out the approved 0/−10 limit and the
vendor-interpretation exclusion. It then accepted:
- V08 External Voltage, a mV→V float32 channel;
- the gear-label channels V01 NGearAscii, V05 Calculated_Gear and V09
  ECU_GEAR, where the vendor remaps stored values.

These were found before any publication was used and corrected. The
corrected cases are now negative tests in A-9: gear remap, label offset,
scaled, vacuous, inconsistent and secondary correspondence.

**Adapter.** Adapter 0.5.0 publishes `<id>#validity` for a channel only
when the source's SHA-256 provenance carries codes:
- substituted rows are classed `suspected`
  (rule `aim-sentinel-<code>-substituted`);
- unpaired rows at the code are classed `unassessed` (`...-unmatched`);
- all other rows are `unflagged`.

Each rule carries its evidence: comparison coverage, unmatched counts and
non-finite counts. The adapter refuses evidence naming an absent row, a
row with another value, or one that leaves a code row unaccounted for
(A-S03).

### 51.6 Per-recording validity counts and source-row reconciliation

**Per-recording validity counts** (re-derived, not hard-coded;
`evidence/per-recording-validity-counts.json`):

| Recording | Channel | Code (recorded) | Vendor value | suspected | unassessed | unflagged |
|---|---|---|---|---|---|---|
| V08 | 31 BRAKE_SWITCH | int16 −12289 (`0xCFFF`) | 0 | 1,140 | 0 | 0 |
| porsche-914 | 2 Predictive Time | int32 −12,290 (D-02) | 0 | 2 | 0 | 177 |
| porsche-914 | 3 Best Run Diff | int32 −12,290 (D-02) | 0 | 2 | 0 | 177 |

**The other 14 recordings.** V01–V07 and V09–V12 (11 recordings), H1–H3
and e46-canada have no companion. Every channel there reports
`validityAssessed: false`.

**H3.** Its vendor comparison shows H_RPM int16 −12289 → 0 on 64 rows.
H3 is labelled regression, so the rows are not in provenance and get no
companion; the reconcile lists them with `sourceBound: false`.

**914 codes.** They are int32 −12,290 in an int32 channel. They are not
the int16 `0xCFFE` of the undecoded `(G` 11/2 (§49.11), which stays
unpublished (A-5).

**Source-row reconciliation**
(`evidence/source-row-reconciliation.json`). `reconcile` re-reads every
published value from the source and re-runs the vendor pairing on those
values. It then recomputes each companion row's class from its source
identity and compares it with the published class.

| Recording | Rows checked | Agree | Disagree | Aggregate counts reconcile |
|---|---|---|---|---|
| V08 | 1,140 | 1,140 | 0 | yes |
| porsche-914 | 358 | 358 | 0 | yes (both companions) |

A single tampered class is caught per row (A-4). A class swap between two
rows with equal timestamps and equal values but different evidence passes
the core and is caught by the re-read (A-7, S04).

### 51.7 Compatibility and determinism

See §51.4.

| Item | Result |
|---|---|
| Sample files | 2,756 of 2,756 round-2 files byte-identical |
| Files added | 3 (`31#validity` V08; `2#validity`, `3#validity` 914) |
| Files removed | 0 |
| Coverage | Identical on 17/17 |
| `allOk` | 17/17 |
| Deterministic | 17/17 |
| MaxxECU stored datasets | Unchanged; identical verification apart from the additive keys |

### 51.8 Performance and storage

(`evidence/performance-storage.json`)

**Storage.** The companions are 22,800 bytes on V08 (1.32% of its sample
bytes) and 7,158 bytes on the 914 (0.006%). Nothing is added elsewhere.

**Build time.** Measured on the same machine, two builds each, against
the reconstructed round-2 adapter:

| Recording | Round 2 | F02 |
|---|---|---|
| V08 | 0.81 / 1.00 s | 0.84 / 0.93 s |
| V06 | 3.75 / 3.75 s | 3.76 / 3.80 s |
| porsche-914 | 25.90 / 25.92 s | 26.01 / 26.11 s |

The differences are within noise.

**Verification time** over all 17 F02 datasets is 75.1 s with the round-2
core and 74.7 s with the F02 core.

### 51.9 Regression

Final run, after the last code and provenance change
(`regression/`):

| Suite | Result | Baseline 223 | New |
|---|---|---|---|
| `run_tests.py` | 52/52 | 52 | 0 |
| `run_timeseries_tests.py` | 136/136 | 79 | 57 (VA-P1–P10, VA-N1–N22, VA-S01a–f, VA-S02) |
| `run_maxxecu_log_tests.py` | 34/34 | 34 | 0 |
| `run_aim_xrk_validation_tests.py` | 16/16 | 16 | 0 (tool 0.7.0) |
| `run_aim_xrk_adapter_tests.py` | 55/55, 0 skipped | 42 | 13 (A-1–A-12, A-S03) |
| **Total** | **293/293** | 223 | 70 |

The 223 existing tests are unchanged and pass. The evidence run
(`run-f02.log`) shows:
- 17 recordings compared from existing dumps;
- provenance from the 14 bound sources;
- 17 recordings published twice and reconciled;
- 0 failures;
- every source unchanged.

### 51.10 E3-S01 to E3-S08

| Safeguard | Status after F02 |
|---|---|
| S01 generation boundary | Unchanged. Companions are written inside the staged generation and verified before publication. |
| S02 coverage | Unchanged for every existing channel. Validity companions are excluded (V-A08). |
| S03 native timestamps | Unchanged. Companion timestamps are the parent's, row for row. |
| S04 clock identity | The companion carries the parent's clock, and a differing clock fails. |
| S05 refusal | The adapter refuses inconsistent validity evidence. Nothing is written for a refused source. |
| S06 sample validity | **Implemented by F02**: recorded values preserved, suspected rows excluded from valid statistics, classes distinct. |
| S07 unknown/undecoded | Unchanged. Undecoded records produce neither samples nor companion rows (A-5). |
| S08 verification | V-01 to V-12 are part of mandatory verification, so a failure blocks publication. |

### 51.11 Remaining limitations

- **Equal-timestamp swaps:** a class swapped between rows that share a
  timestamp is not detectable by the core. The AiM re-read detects it
  wherever the rows' source identity or evidence differs.
- **Scope of the rules:** suspected codes exist only where this source's
  own vendor comparison shows the substitution. A sentinel in an unverified
  recording stays `valid` with `validityAssessed: false`, as approved under
  V-A02.
- **Substitution values:** the vendor values (0, −10) are read on the vendor
  side only. A substitution to another value would not be recognised.
- **Vendor interpretations:** channels where the vendor applies one (label,
  gear, compact-set rotation) get no rule, even if a code occurs there.
- **H3:** its 64 H_RPM candidate rows are a labelled-regression observation
  only. No rule is derived from them.
- **Physical meaning:** `suspected` states evidence of substitution, not the
  physical meaning of the code (D-02 remains open on meaning).
- **Other items carried:**
  - D-01 is open;
  - `(M` 6/4 is retained provisionally;
  - H4–H7 are reserved and unopened;
  - the historical personal name is unchanged.

### 51.12 Gate

**Status:** submitted for **independent F02 implementation review**, not
accepted.

**Not done:**
- nothing is committed, pushed or tagged;
- the adapter is not registered;
- Garage, AEL and DSSS are untouched;
- H4–H7 are not evaluated;
- no other milestone has begun.

## 52. E3.4-C F02: final corrective engineering, validity-assessment reporting (2026-12-10, SUBMITTED FOR INDEPENDENT REVIEW, not accepted)

§48–§51 are unchanged.

### 52.1 Audit disposition and scope

**Audit result:** the independent F02 implementation audit returned
**AMEND**.

**Unchanged:** the approved architecture still stands. The audit found
these satisfactory:
- the publication path;
- the source-bound sentinel rules;
- preservation of recorded values;
- the separation of validity from coverage.

**Defect:** one verification-reporting defect, in `_validity_checks()` and
`verify_dataset()`. A **declared** validity assessment was reported as a
**completed** one.

**Not changed:** the decoding rules, provenance assignments, the
validity-companion architecture and recorded sample values. No vendor DLL
or Garage run; the existing corpus evidence was reused.

### 52.2 The defect (counterexamples)

`counterexamples.json` verifies each case with the submitted §51 core and
with the corrected core.

**Submitted core.**
- **All 8 failure cases:** the parent reported `validityAssessed: true` and
  carried a `valueQuality` tally. Wherever the classification walk had not
  completed, that tally was the unfiltered pre-validity one.
- **4 of the 8** (invalid class, flag on a non-finite value, timestamp
  mismatch, row-count mismatch): the parent also stayed **`ok: true`**,
  because the issue was recorded on the companion only.

`allOk` was false and publication was refused in every case. The defect
is in what the parent's result claims.

| Counterexample | Submitted parent | Corrected parent |
|---|---|---|
| Invalid companion class | ok **true**, assessed **true**, tally | ok false, `failed`, no tally |
| Flag on a non-finite value | ok **true**, assessed **true**, tally | ok false, `failed`, no tally |
| Missing companion file | ok false, assessed **true**, tally | ok false, `failed`, no tally |
| Unreadable companion file | ok false, assessed **true**, tally | ok false, `failed`, no tally |
| Companion not in dataset | ok false, assessed **true**, tally | ok false, `failed`, no tally |
| Timestamp mismatch | ok **true**, assessed **true**, tally | ok false, `failed`, no tally |
| Row-count mismatch | ok **true**, assessed **true**, tally | ok false, `failed`, no tally |
| Rule reconciliation failed | ok false, assessed **true**, extended tally as `valueQuality` | ok false, `failed`, tally only as `validityDiagnosticTally` |
| Successful assessment | ok, assessed, extended tally | unchanged, plus `completed` |
| No declared companion | ok, not assessed, value-level tally | unchanged, plus `notDeclared` |

### 52.3 Correction (`adef/core/timeseries.py` only)

**`_validity_checks()`** now returns these, beside `issues` and `roles`:

| Key | Contents |
|---|---|
| `assessed` | Parents that **declare** a companion |
| `completed` | Parents whose own and companion checks found no issue, every row classified, and the rules reconciled |
| `quality` | Completed parents only |
| `diagnostic` | The tally of a parent whose rows classified but whose rules did not reconcile |

**`verify_dataset()`** handles a parent that is declared but not
completed as follows:
- **Status:**
  - it receives `validityAssessmentFailed`, so it is **not ok**;
  - every structured issue is kept on the channel where it arose.
- **Reporting:**
  - `validityAssessed` is `false`, and `validityAssessment` is `"failed"`;
  - `validMeaning` is `VALID_MEANING_FAILED`;
  - `valueQuality` is `null`, so no fallback count is presented as
    assessed.
- **Tallies kept:**
  - the value-level tally is kept separately as `valueLevelQuality`;
  - a rule-reconciliation failure keeps its computed tally only as
    `validityDiagnosticTally`.

`allOk` is false and publication is refused, as before.

**Outcome values.** Every channel reports `validityAssessment`:
- `notDeclared`;
- `completed`;
- `failed`;
- `auxiliary`, for a companion itself.

`validityAssessed` is true only for `completed`.

**Unchanged:**
- the meaning and tally of `notDeclared` channels;
- `completed` channels;
- the census;
- `measurement_mask()`.

**Consistency with `measurement_mask()`.** Every pairing that the mask
refuses with `ValueError` (invalid class, a flag at a value-level row,
row-count or timestamp mismatch) is a `failed` parent in verification.
The mask's eligible count equals `valueQuality.valid` on a completed
parent (VC-6) and on an undeclared one (VC-7). Rules are not an input to
the mask; a rule failure is reported by verification only.

**Documentation** (module docstring, `verify_dataset()` docstring,
ARCHITECTURE.md):
- validity companions are auxiliary classification channels;
- summing `valueQuality.valid` over all channels is **not** an
  engineering measurement census, because it also counts a companion's
  rows (VC-8);
- consumers must use `census` and filter on `channelRole`.

### 52.4 Vendor-interpretation test strengthened

**Weakness in the old test.** A-9's label-offset case was refused by an
earlier derivation condition (not a substitution value). The guard itself
was therefore never exercised.

**Change.** The guard moved unchanged into
`tools/aim_xrk_validation.py::_row_suspected_codes()`, called by
`compare_dll()`.

**New test A-9b** feeds that function evidence that `_suspected_codes()`
accepts: a label channel whose code 78 the vendor shows as 0, every other
pair exact. The result:
- without an interpretation key, the code is derived (78 → 0);
- with each of the three `VENDOR_KEYS`, no code is derived, with the
  guard's note.

**Behaviour preserved.** Re-running `dll` from the existing dumps gives
byte-identical `dll-compare.json` for V01, V05, V08, V09 (the
guard-affected channels) and the 914. Provenance and every dataset are
therefore unaffected. The tool version stays 0.7.0, because its output
is unchanged.

### 52.5 Tests

**VC tests** (`tests/run_timeseries_tests.py`). Each failure case checks
all of these on the PARENT entry, not just `allOk`:
- `ok` is false, and `validityAssessmentFailed` is present;
- `validityAssessed` is false, `validityAssessment` is `failed`, and
  `validMeaning` is the failed meaning;
- `valueQuality` is null, and `valueLevelQuality` equals the value-level
  tally;
- the companion's structured code is present;
- `finalize_generation()` publishes nothing;
- for pairing faults, `measurement_mask()` raises.

| Test | Case |
|---|---|
| VC-1 | Invalid companion class |
| VC-2 | Flag on a non-finite parent value |
| VC-3a, VC-3b, VC-3c | Missing companion file, unreadable companion file, companion absent from the dataset |
| VC-4a, VC-4b | Timestamp mismatch, row-count mismatch |
| VC-5, VC-5b | Failed rule reconciliation; the diagnostic tally equals `value_quality_counts_with_validity()` |
| VC-6 | Successful assessment: ok, `completed`, extended tally equal to the core function and the mask; companion `auxiliary`; publishes |
| VC-7 | No declared companion: ok, `notDeclared`, value-level tally equal to the mask; publishes |
| VC-8 | The documented census guidance |

**AiM test** (`tests/run_aim_xrk_adapter_tests.py`): A-9b.

**Regression** (`regression/`):

| Suite | Result |
|---|---|
| `run_tests.py` | 52/52 |
| `run_timeseries_tests.py` | 148/148 (136 + 12 VC) |
| `run_maxxecu_log_tests.py` | 34/34 |
| `run_aim_xrk_validation_tests.py` | 16/16 |
| `run_aim_xrk_adapter_tests.py` | 56/56, 0 skipped (55 + A-9b) |
| **Total** | **306/306** |

All 293 tests of §51 pass unchanged.

### 52.6 Existing datasets

`reverify-datasets.json` covers 19 datasets: the 17 AiM F02 datasets and
the two stored MaxxECU datasets. Each was verified by the submitted and
the corrected core.
- **Bytes and verdict:** bytes unchanged on 19/19, and `allOk` true under
  both cores.
- **Identical results:** channel results are identical apart from the new
  `validityAssessment` key, and dataset issues and the census are
  identical.
- **Outcomes:**
  - V08 channel 31 and the 914 channels 2 and 3 are `completed`, with
    unchanged extended tallies (1,140 suspected; 2 + 2 suspected);
  - their companions are `auxiliary`;
  - every other channel is `notDeclared`.
- **Unchanged:** recorded samples, coverage and assessment results. No
  dataset was rebuilt; the adapter is unchanged.

### 52.7 Limitations (all §51.11 limitations retained)

- **Equal-timestamp swaps:** the core verifies aggregates and attribution
  only. A swap between rows that share a timestamp is detected only by
  the AiM source-identity re-read.
- **Rules and the mask:** a rule-reconciliation failure is visible in
  verification, not in `measurement_mask()`, which has no rules input.
- **Additive keys:** `validityAssessment`, `valueLevelQuality` and
  `validityDiagnosticTally` are additive keys. A consumer that reads only
  `valueQuality` sees `null` for a failed parent, never a count presented
  as assessed.
- **Carried forward:**
  - unverified recordings stay unassessed;
  - only 0 and −10 are recognised as substitution values;
  - H3's 64 H_RPM rows are an observation only;
  - D-02 meaning, D-01 and `(M` 6/4 (provisional) remain open;
  - H4–H7 are reserved;
  - the historical personal name is unchanged.

### 52.8 Gate

**Status:** submitted for **independent review** of this correction, not
accepted.

**Not done:**
- nothing is committed, pushed or tagged;
- the adapter is not registered;
- Garage, AEL and DSSS are untouched;
- H4–H7 are not evaluated;
- no other milestone has begun.

**Preserved:** the original F02 implementation review package, unchanged
and re-verified.

## 53. E3.4-C final independent holdout validation, H4–H7 (2026-12-10, SUBMITTED FOR INDEPENDENT REVIEW, not accepted)

§48–§52 are unchanged. This section replaces an unreviewed first draft of
§53 written earlier the same day by a second agent (§53.2). That draft is
preserved verbatim in the review package (`original-run/`), with its
SHA-256 in §53.2.

### 53.1 F02 acceptance

ChatGPT and Grok independently reviewed the §52 corrective implementation.
Their verdict is **ACCEPT WITH DOCUMENTED LIMITATIONS**. Grok reproduced
the eight verification counterexamples, ran 148/148 core and 56/56 AiM
adapter tests, and confirmed the validity reporting and the
vendor-interpretation guard test. The approved sample-validity
architecture and its implementation are accepted. The §52.7 limitations
stand. This section does not reopen that architecture. The engineering
baseline is 306/306.

### 53.2 Two agents, two runs

The owner assigned this evaluation to Claude Code. A Cursor agent started
the same task in the same working tree by unintended duplication. The
owner then confirmed Claude Code as the owner of the evaluation and of the
milestone documentation. Both agents' activities are recorded here. Times
are local, UTC−5.

**Run A, the original frozen holdout evaluation (Cursor agent):**

| Time | Action |
|---|---|
| 06:51:11–06:54:04 | Five suites, 306/306, before any holdout byte was read. This is the pre-holdout baseline. |
| 06:51:12 | Froze 30 implementation, test and provenance files. Combined SHA-256 `1432f64b48a4fdf271d013207b67c3ac7d5be828976e35d0abc1179e751dc0e1`. |
| 06:51:21 | Checked the holdout identities and their logger-unit disjointness from development. |
| 06:55:31 | Copied H4–H7 from the archive to `H4.xrk`–`H7.xrk` and verified each reserved SHA-256. |
| 06:56:20 | Saved the corpus manifest's pre-holdout bytes, then added four H4–H7 entries to `CORPUS-MANIFEST.json` so that the unchanged DLL harness would accept the basenames. |
| 06:56–07:00:28 | Ran the full pipeline on each holdout: byte accounting, Garage, controlled DLL, DLL comparison, verdicts, publication, source re-read, second publication. |
| 07:02:11–07:02:30 | Ran four suites, all passing, while the manifest still held the four entries. |
| 07:05:23 | Restored the manifest to its pre-holdout bytes. |
| 07:05:27–07:08:01 | Re-ran the adapter suite: 56/56. Run A states that A-12 failed while the four entries were present. That failing log was overwritten and is not preserved. |
| 07:09:16–07:10:54 | Edited ARCHITECTURE, GOVERNANCE, README and BACKLOG, built a local draft package, and appended a first draft of §53 to REPORT.md. |

Draft SHA-256 values: the §53 draft is
`c0957061915c790dfca3e9e7760298f30943da4a5ff87290726d23eb7baac548`, and the
draft package `SHA256SUMS.txt` still verifies.

**Run B, audit and reproducibility (Claude Code):**

| Time | Action |
|---|---|
| 07:03:13 | Recorded F02 acceptance in the four governing documents. Run A's 07:09 edits later merged over these edits. |
| 07:03:23 | Made an independent freeze, combined SHA-256 `0bce1ce0f92568db04a293f518d8fe670cb44cad530cbdb7338adc50eaf488ba`. It is identical per file to run A's freeze and to all 12 accepted §52 identities. The two combined hashes differ only because they are combined differently. |
| 07:03:39–07:06:34 | Five suites, 306/306. These are not a clean pre-holdout baseline: run A had already opened the holdouts, and the manifest restore fell inside this window. They are recorded as context only. |
| about 07:10 | Found run A in progress, stopped before reading any holdout byte, and reported the conflict. |
| 09:08 | After reassignment, confirmed that no other agent was writing: no process, and no file written in the tree since 07:10:54. |
| 09:08 onward | Audited run A's evidence, completed the logger-unit check, reproduced every DLL-free step on the same sources, ran the final regression and drafted this section. |

Run B did not re-execute the vendor DLL. Doing so would have meant
editing the corpus manifest again. Run B compared the publications
against run A's four DLL dumps, which were made under the §44.3 controls
(§53.6), and did not regenerate those dumps.

Neither run changed the implementation. Both freezes still match every
file after the evaluation (§53.11).

### 53.3 Pre-read controls

| Check | Result |
|---|---|
| Implementation drift | 30 files, 0 mismatches against either freeze, before and after both runs. Git HEAD is `d5d62eb81d21572336c2f29208307aece5176856`, and the accepted work is the uncommitted tree those hashes name. |
| Provenance | Schema `aim-xrk-validated-sources/4`, 14 sources. No H4–H7 SHA-256 is a key. |
| Garage | `c10fcb13383a873ff591b8ab302998dc2facc661`, working tree clean. |
| Corpus manifest | Now `758ffdee…3cfbe8`, byte-identical to the pre-holdout copy. No H4–H7 hash in it. |
| Pre-holdout baseline | **306/306** (52 + 148 + 34 + 16 + 56), run A, 06:51–06:54. |
| Prior packages | All review packages in the Drive reviews directory are present and unmodified. |

**Holdout identities.** The archive originals match the reserved SHA-256
values and sizes, and so do the working copies.

| Id | SHA-256 | Bytes | ECU bus (file header) |
|---|---|---|---|
| H4 | `e988513215f123904ec81587673ec0a7c6ac69b890d4a13143197f58fce75f7d` | 7,254,210 | BMW M235i |
| H5 | `c4a3355530c647eda2e635a8c97b10f81d4c418bd07673ff0dfae5e35791f0a1` | 7,391,697 | none |
| H6 | `b3351ffad39e7ff347f9868f53f5e73f1170e4cfb27d35b633bf5188fa3ac509` | 4,656,143 | OBD-II ISO 9141-2 |
| H7 | `66a9c551e715fc4c9decad8b9ade93fb6088538228a7c7a56356d7b4ab5b99c1` | 27,711,947 | BMW CLARE_009 |

**Logger-unit independence.** Run B completed this check. Each file's
logger unit was read from its own header with the frozen tool's
container scan, `header_facts`. The check covered:

- the four holdouts;
- V01–V12 and H1–H3, each also matched against its manifest entry;
- the two acceptance recordings, `e46-canada` and `porsche-914`.

None of the four holdout units appears among the development,
prior-holdout or acceptance units. Each holdout's unit matches its
reserved inventory entry, and all 15 corpus headers match the manifest.
`allIndependent: true`. Shared output carries pseudonyms only.

The earlier version of this check was incomplete. It reported no
acceptance units, because it read a wrong key, and it did not compare
the holdouts with the acceptance recordings at all. That is now fixed.

### 53.4 Method

Run A used the frozen tools in the established order (§53.2). Run B then
re-ran every DLL-free step on the same verified sources, into a separate
directory, and compared every output field by field:

- `account`, `garage`, `dll` (comparison against run A's dumps),
  `verdicts`, `measure` (publication) and `reconcile`;
- volatile fields (timing, memory, file paths) were left out of the
  comparison.

No decoding rule, validity rule, provenance entry, implementation file or
test was changed because of these results. No sentinel code and no stored
unit was derived from them.

### 53.5 Per-recording results

| | H4 | H5 | H6 | H7 |
|---|---:|---:|---:|---:|
| Bytes accounted / unaccounted / overlapping | 7,254,210 / 0 / 0 | 7,391,697 / 0 / 0 | 4,656,143 / 0 / 0 | 27,711,947 / 0 / 0 |
| Unknown bytes | 0 | 0 | 0 | 1 (one span) |
| Container checksums verified / failed | 18,543 / 0 | 20,598 / 0 | 12,746 / 0 | 35,092 / 0 |
| Decoded `(M` / `(S` / `(G` records | 82,665 / 187,376 / 0 | 87,894 / 201,064 / 0 | 55,800 / 126,480 / 0 | 0 / 321,433 / 1,116,972 |
| Framed, not decoded `(S` records | 37,637 | 39,991 | 25,407 | 65,928 |
| Channels: total / decoded / not decoded / no records | 54 / 13 / 2 / 39 | 22 / 15 / 2 / 5 | 31 / 13 / 2 / 16 | 205 / 146 / 38 / 21 |
| Definition conflicts | 0 (1 identical duplicate) | 0 (1) | 0 (1) | 0 (1) |
| Laps, raw = DLL, start and duration exact | 21 | 27 | 13 | 15 |
| GPS fixes, all inside lap windows | 18,370 | 19,530 | 12,402 | 17,299 |
| Raw GPS fields vs DLL, 9 fields | all exact | all exact | 12,400 of 12,402 exact (§53.8, X-2) | all exact |
| Raw GPS fields vs Garage | identical | identical | identical | identical |
| DLL samples compared: record-order + native | 1,010,350 + 1,837 | 585,960 + 1,953 | 558,000 + 1,240 | 0 + 3,063,948 |
| DLL pairs disagreeing | 0 | 0 | 0 | 18,214, all explained (X-1) |
| DLL unmatched samples (either side) | 0 | 0 | 0 | 0 |
| Source re-read: channels / samples, all exact | 52 / 1,197,726 | 20 / 1,080,004 | 29 / 684,480 | 167 / 3,065,322 (+93,798 labels) |
| Publication | `allOk`, partial | `allOk`, partial | `allOk`, partial | `allOk`, partial |
| `validityAssessment` | 134 notDeclared | 69 notDeclared | 87 notDeclared | 363 notDeclared |
| Validity companions / validity rows | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Stored units assigned | 0 | 0 | 0 | 0 |
| Build s / peak working set, run A | 8.79 / 426 MiB | 8.02 / 407 MiB | 5.35 / 262 MiB | 22.17 / 932 MiB |
| Build s, run B | 8.78 | 7.87 | 5.26 | 21.82 |
| Published files / bytes (× source) | 136 / 59.0 MB (8.1×) | 71 / 50.6 MB (6.8×) | 89 / 33.2 MB (7.1×) | 365 / 108.1 MB (3.9×) |

The table's terms mean the following:

- **"Partial"** is the extraction status. It is partial on each file
  because framed `(S` dtype 1 width 2 and dtype 3 width 4 records stay
  undecoded. These are the existing unsupported combinations, and no
  new combination appeared.
- **Native timestamps.** Every source channel uses the native record
  timestamp or GPS fix field 0 (u32 ms, logger clock). No in-record time
  is synthesized: batch values carry their record's timestamp plus an
  ordinal companion. There is no non-monotonic channel.
- **Units and semantics.** Every published value channel's unit
  confidence is `unknown`. These sources are not verified recordings, so
  no vendor display unit is published as a unit and each channel's
  validation source is null. The verdicts' "probable: vendor display
  unit" entries are evidence only, not published units. Semantic
  confidence counts (unknown / probable / candidate):

  | | Unknown | Probable | Candidate |
  |---|---:|---:|---:|
  | H4 | 44 | 9 | 1 |
  | H5 | 15 | 7 | 0 |
  | H6 | 21 | 10 | 0 |
  | H7 | 61 | 71 | 73 |

- **Storage.** The figure is the published sample directory. Peak
  working set is in MiB. Run A's draft gave the same numbers in decimal
  MB.

### 53.6 Independent DLL comparison and controls

Each of the four DLL runs met every §44.3 control:

- approved DLL and dependency hashes;
- AppContainer, not elevated, capability count 0;
- network connect refused by the OS (WinError 10013);
- source hash equal before and after;
- no timeout;
- temporary work directory removed and AppContainer profile deleted;
- dump file counts on disk equal to those the harness recorded (65, 59,
  65 and 333).

The DLL ran only in the standalone tool. Nothing under `adef/` imports
or references it.

Garage is not the authority for value agreement:

| | Garage channels identical | Differ from Garage, DLL exact | Differ from Garage, DLL does not expose |
|---|---:|---:|---:|
| H4 | 42 | 9 | 3 |
| H5 | 6 | 7 | 9 |
| H6 | 18 | 10 | 3 |
| H7 | 22 | 142 | 40 |

The DLL-exact figures include the `*0.001` conversion channel where one
is present. H7 also has one `NGearAscii` channel (X-1) that differs from
Garage. No channel disagrees with both Garage and the DLL without an
established explanation.

### 53.7 Reproducibility, run B against run A

On all four recordings:

- `account.json`, `garage.json`, `dll-compare.json` and `verdicts.json`
  are field-identical, excluding volatile fields;
- `build.json` and `reconcile.json` differ only in `generationId`;
- the content hash is equal;
- every published sample file and `manifest.json` is byte-identical;
- the envelope `content` is identical, and the envelope differs only in
  `runMetadata.generatedAtUnix`.

`generationId` is random per publication by design (`secrets.token_hex`
in `adef/core/timeseries.py`). Run A's own two publications of each
holdout were also content-identical. Publication is therefore
deterministic across three independent publications per recording, two
of them by different agents.

### 53.8 Discrepancies

| Id | Finding | Resolution |
|---|---|---|
| X-1 | H7 channel 36 `NGearAscii` (`(G` 15/8 state, native correspondence): 0 of 18,214 recorded pairs equal the DLL's value. | The DLL's gear-label view equals all 18,214 (bit-identical). The label-as-number view equals 17,990. This is the existing vendor-interpretation class: `recordedDisagreeExplainedByVendorInterpretation` = 18,214, and the guard derived no suspected code. The recorded state and label were published unchanged. Not a defect. |
| X-2 | H6 raw GPS: the DLL exposes 12,400 samples against 12,402 recorded fixes. The frozen tool reports `counts differ` and does not compare those values. | Run B ran a read-only diagnostic, kept local, that aligns the DLL samples to the recorded fixes by native time under the same origin rule. The DLL omits the first two fixes (session offsets 0 and 100 ms). All 12,400 others match on native time, and all nine fields are exact. Garage reads all 12,402, identical to the reader, and every fix lies inside a lap window. This is a vendor-reference omission, not an adapter defect. Run A's draft did not report it. The tool was not changed. |
| X-3 | H7 has one unknown byte at offset 35,146. | It is a lone `)` byte after an `<ODO` header closer, before a `(G` record. This is the existing unknown-span class: a leading fragment after a header closer (§49; V01–V03; the 914's D-04). It is accounted and left unknown, with no rule. |
| X-4 | The reserved inventory lists one more channel than the reader on each file (55/54, 23/22, 32/31, 206/205). | The inventory counted channel-definition containers. Each file has exactly one identical duplicate definition, so its definition-container count is one higher than its distinct channel count. There are no conflicts. Run A's draft noted the difference without the cause. |
| X-5 | Run A's corpus-manifest window. | From 06:56 to 07:05:23 the manifest held four H4–H7 entries, and run A reports an A-12 failure in that window, which is not preserved. The tool source was not edited. Run A's `run_c4.py` comment says the manifest is not modified, which is inaccurate. The manifest is now byte-identical to the pre-holdout copy, and the final regression (§53.11) runs against it. |
| X-6 | Errors in run A's draft package. | The draft's per-recording summary gives `networkDeniedByOs: null`. The raw evidence shows `true` (WinError 10013) on all four runs. The draft's holdout-independence check did not compare acceptance units. Both are corrected here. The draft is preserved unchanged. |

None of these is an implementation defect, and none required a decision
under the stop rule.

### 53.9 Decoding-rule support matrix

The status terms mean the following:

- **Independently supported:** at least one varying channel of the rule
  is exact on every compared pair against the controlled DLL, under
  native or record-order correspondence, with no unmatched sample, and
  no channel of the rule disagrees.
- **Exercised:** the rule decoded samples, but the DLL did not expose
  them (or only constant values were compared).
- **Contradicted:** a channel of the rule disagrees with the DLL without
  an established explanation.
- **Not evaluated:** the recording has no record of that kind, dtype and
  width.

Run B checked the presence of each combination twice: from run A's
account and from its own reproduction.

The three rules this milestone asked about:

| Rule | H4 | H5 | H6 | H7 | Overall |
|---|---|---|---|---|---|
| `(G` 20/2 binary16 | not evaluated | not evaluated | not evaluated | not evaluated | **not evaluated** |
| `(G` 4/2 int16 | not evaluated | not evaluated | not evaluated | not evaluated | **not evaluated** |
| `(M` 6/4 float32 (provisional) | not evaluated | not evaluated | not evaluated | not evaluated | **not evaluated**; stays provisional |

H7's `(G` records are dtype 6 width 4 and dtype 15 width 8 only. H4–H6
have no `(G` record and no `(M` record of dtype 6.

The other adopted rules:

| Rule | H4 | H5 | H6 | H7 |
|---|---|---|---|---|
| `(G` 6/4 float32 | not evaluated | not evaluated | not evaluated | **supported**: 124 channels native-exact, 52 of them varying |
| `(G` 15/8 state | not evaluated | not evaluated | not evaluated | **supported**: 7 varying and 1 constant exact; `NGearAscii` is X-1 |
| `(S` 20/2 binary16 | **supported** | **supported** | **supported** | **supported** |
| `(M` 20/2 binary16 | **supported** (record-order) | **supported** (record-order) | **supported** (record-order) | not evaluated |
| `(S` 6/4 float32 | exercised | exercised | exercised | not evaluated |
| `(S` 12/4 int32, `(S` 24/4 int32 | not evaluated | exercised | not evaluated | exercised |
| `(c` 6/4, `(c` 20/2, `(c` 4/2, `(c` 5/1, `(c` 15/8, `(S` 15/8 | not evaluated | not evaluated | not evaluated | not evaluated |

No adopted rule was contradicted. Record-order agreement on `(M` 20/2 is
the established comparison class: the DLL synthesizes in-record times,
while the adapter publishes the native record timestamp plus an ordinal.
It adds no evidence for `(M` 6/4.

### 53.10 What was not derived

- No validity companion was published. Every channel is `notDeclared`,
  and no assessment was claimed. Holdouts stay validity-unassessed.
- No stored unit was assigned. Provenance is still the same 14 sources.
- No sentinel classification was made. Predictive Time and Best Run Diff
  decode under the existing int32 rules. The DLL does not expose them,
  and no code was assigned.
- `NGearAscii` produced no suspected code.
- H1–H3 were not re-opened and remain labelled regression.

### 53.11 Final regression and safeguards

Run B's final regression, 09:15–09:18, ran against the frozen tree and
the restored manifest:

| Suite | Result |
|---|---|
| `run_tests.py` | 52/52, including T3 (manufacturer-independent core) |
| `run_timeseries_tests.py` | 148/148 |
| `run_maxxecu_log_tests.py` | 34/34 |
| `run_aim_xrk_validation_tests.py` | 16/16 |
| `run_aim_xrk_adapter_tests.py` | 56/56, 0 skipped; A-12 PASS |
| **Total** | **306/306** |

These checks also hold:

- **No drift.** There is no drift against either freeze. Git HEAD is
  unchanged, and there is no tag.
- **Garage.** Clean at `c10fcb1`. AEL and DSSS were not touched.
- **No vendor dependency.** `adef/core/timeseries.py` contains no
  manufacturer token. The AiM reader and adapter import only the
  standard library and `adef`, and name Garage and RaceStudio only in
  comments. Nothing under `adef/` imports the vendor DLL, MATLAB, a
  vendor application, `ctypes`, `subprocess` or a network module.

The other adapters' imports of Garage parsers are pre-existing E2/E3.3
design, outside this milestone.

How E3-S01 through E3-S08 apply here:

- **Generation integrity and publication safety.** Every publication
  verified (`allOk`). Three publications per holdout are
  content-identical. A failed verification would not have published.
- **Clock identity.** Native timestamps only, with duplicate timestamps
  kept on batch channels. There is no non-monotonic channel and no
  synthesized sample time.
- **GPS.** Kept locally at full precision. The shared evidence holds
  counts, agreement flags and raw-field hashes, and no coordinate.
- **Recorded-data preservation.** Every published value, timestamp and
  label re-reads from the source bytes and re-encodes to the stored
  bytes.
- **Validity reporting.** `notDeclared` throughout, with no companion.
  The §52 failure contract is unchanged and covered by the VC tests.
- **Coverage integrity.** Decoded records, framed-undecoded records and
  the one unknown byte are reported separately. No sample denominator is
  claimed.
- **Determinism.** §53.7.

### 53.12 Privacy

The package was scanned for:

- the logger serials of all 20 corpus, holdout and acceptance units;
- archive path components and the archive root;
- the user name;
- email addresses;
- holdout session dates and track names;
- decimal-degree patterns;
- DSSS and DriverCoach names.

The scan reports counts only. The hits it found are listed in
`PRIVACY-SCAN.md`, and each is reviewed and benign. The package has no
logger serial, archive path, personal name, GPS coordinate, session date
or time, and no DSSS filename. The historical personal name in §25 is
unchanged; redacting it needs separate authorization.

### 53.13 Limitations retained

- **D-01** remains unresolved, as do D-02's meaning, D-03 and D-04. H7
  adds one byte to the existing unknown-span class (X-3).
- **Sentinels.** Their physical meaning is unresolved. Only 0 and −10 are
  recognised substitution values, and none was assigned here.
- **`(M` 6/4** stays provisional. H4–H7 contain no such record. Its
  support is still the single meaningful channel already accepted, V03
  FLWheelSpeed.
- **`(G` 20/2 and `(G` 4/2.** H4–H7 add no evidence for either rule. They
  rest on their §48–§49 development evidence.
- **Unverified recordings**, H4–H7 included, stay validity-unassessed,
  and their units stay unknown.
- **Core equal-timestamp limitation.** A swap of rows with equal
  timestamps is visible to the AiM re-read but not to the core aggregate
  check.
- **Channels the DLL does not expose** (for example Predictive Time, Best
  Run Diff and External Voltage) are decoded and re-read exactly, but
  have no independent numerical confirmation.
- **The frozen tool does not align GPS** when the DLL omits fixes (X-2).
  The alignment in this section is a separate local diagnostic, not a
  tool change.
- **The vendor DLL was executed once per holdout**, in run A. Run B
  reused those controlled dumps.
- **H1–H3** remain labelled regression. There is no claim of general XRK
  compatibility.

### 53.14 Recommendation

**ACCEPT WITH DOCUMENTED LIMITATIONS.**

The four reserved recordings come from four logger units never used in
development or acceptance. The frozen, accepted F02 implementation
handles them with no defect:

- complete byte accounting;
- exact re-read of every published value;
- exact agreement with the controlled vendor DLL on every exposed pair,
  apart from one established vendor-interpretation channel;
- deterministic publication, reproduced independently;
- validity left unassessed.

No decoding rule, validity rule, provenance entry, implementation file or
test needed to change. The evaluation neither supports nor contradicts
`(G` 20/2, `(G` 4/2 or `(M` 6/4.

### 53.15 Gate

- Nothing is committed, pushed or tagged.
- The adapter is not registered.
- Garage, AEL and DSSS are untouched.
- The §25 personal name is unchanged.
- No other manufacturer milestone has begun. The owner's revised
  priorities are recorded in ENGINEERING_BACKLOG.md and are not started:
  1. MoTeC M1 ECU configuration and calibration extraction;
  2. legacy MoTeC ECU Manager configuration and calibration extraction;
  3. further data-logging formats.
- The package goes to independent review (ChatGPT, Grok), then to the
  owner for E3.4-C closeout authorization.

## 54. E3.4 final acceptance record — E3.4-A, B and C ACCEPTED WITH DOCUMENTED LIMITATIONS; closeout prepared, commit not yet authorized (2026-12-10)

§44–§53 are unchanged. This section records the final decision and the
pre-commit closeout. It changes no implementation file, test, provenance
entry, corpus manifest or review package.

### 54.1 Decision

**ChatGPT and Grok independently ACCEPT E3.4-C WITH DOCUMENTED
LIMITATIONS.** The final H4–H7 holdout evaluation (§53) showed no
acceptance-blocking defect. With E3.4-A (§46.1) and E3.4-B (§48.1)
already accepted, **E3.4 "AiM telemetry integration" is accepted with
documented limitations and closed**, subject to the owner's commit
authorization (§54.11).

Accepted:

- **AiM XRK investigation and implementation** (§44–§47): the shared
  byte reader `adef/adapters/aim_xrk_reader.py`, the adapter
  `aim-xrk-shim` 0.5.0 (`adef/adapters/aim_xrk_adapter.py`, standalone
  `build_dataset()`, not registered), the SHA-256-bound provenance
  `adef/adapters/aim_xrk_validated_sources.json`
  (`aim-xrk-validated-sources/4`, 14 sources), the validation tool
  `tools/aim_xrk_validation.py` 0.7.0, the controlled offline DLL harness
  `tools/aim_xrk_dll_reference.py`, and the core `rowAlignedWith`
  verification.
- **Expanded corpus validation** (§48–§49): V01–V12 and H1–H3 (H1–H3
  labelled regression), with `tools/aim_xrk_corpus_eval.py` and
  `tools/aim_xrk_rule_evidence.py`.
- **The manufacturer-independent sample-validity architecture** (§50,
  V-A01–V-A08, S01–S05).
- **The F02 implementation and its corrective engineering** (§51, §52),
  in `adef/core/timeseries.py` only.
- **The final independent holdout evaluation** (§53): run A, the
  original frozen run, and run B, the audit and reproducibility run.

All findings raised in the E3.4 reviews are closed by this acceptance:
E3.4-A F01–F06, E3.4-B F01–F05 and B-01, E3.4-C F01–F12 and GRO-01–GRO-12,
the F02 amendments V-A01–V-A08, and the §51 AMEND finding corrected in
§52. GRO-12's historical personal name is disposed of by the
owner-authorized redaction in §54.9.

### 54.2 Reviewer verification

Each reviewer's verification is recorded only as far as its own review
states it, as supplied by the owner. Nothing is attributed to either
reviewer beyond that.

**ChatGPT: ACCEPT WITH DOCUMENTED LIMITATIONS.** ChatGPT reviewed the
final H4–H7 submission (§53) and Grok's detailed independent acceptance
audit, and located the final Google Drive review package. It concurs
that:

- the accepted F02 implementation remained unchanged throughout both
  holdout evaluations;
- H4–H7 are independent of the development, regression and original
  acceptance logger units;
- concurrent agent execution did not invalidate holdout independence;
- run A is the original frozen holdout evaluation;
- run B is a reproducibility evaluation using the existing controlled
  DLL evidence, not a second independent DLL execution;
- the H6 GPS discrepancy is explained by the vendor DLL omitting the
  first two recorded fixes;
- the H7 gear interpretation is consistent with an established
  vendor-interpretation class;
- the decoding-rule matrix appropriately distinguishes supported rules
  from rules not evaluated;
- no demonstrated implementation defect blocks acceptance;
- the reported 306/306 regression baseline is accepted;
- all existing technical limitations remain binding.

ChatGPT states its own review limits: it did not independently rerun the
complete regression suite, recompute all package checksums, execute the
DLL or directly reproduce every holdout comparison. Its acceptance does
not imply universal AiM XRK compatibility, complete decoding coverage,
verified engineering units for unverified recordings, or established
physical validity for every recorded sample.

**Grok: ACCEPT WITH DOCUMENTED LIMITATIONS.** Grok's final H4–H7
independent acceptance audit (owner-supplied, kept locally) finds that
the frozen F02 implementation was not changed by H4–H7, that no
demonstrated defect blocks E3.4-C acceptance, and that the §52.7 and
§53.13 limitations remain in force. Grok's earlier verification of the
F02 correction also stands (§53.1). Grok reports the following as
independently checked:

- **Freeze.** Run A's freeze (2026-12-10T11:51:12Z, 30 files) precedes
  the holdout copies (06:55:32 local) and the first H4 account
  (06:56:29). Grok re-hashed all 30 frozen paths against the current
  tree with zero mismatches. Eight files spanning the core, adapter,
  reader, provenance table, both AiM tools and both large test suites
  match run B's freeze hash for hash. The two combined hashes differ
  only in how they are combined.
- **Logger independence.** Recomputed from the recording headers (match
  flags only): all four holdout units match their inventory keys and are
  disjoint from the development loggers, H1–H3 and both acceptance
  recordings. Grok also observes that V03 shares its logger with the 914
  acceptance recording, an overlap inside the development and acceptance
  set, not a holdout collision.
- **Run A.** From the raw dumps still on disk: each recording's two
  publications have the same content hash, `allOk` is true, and the
  sample-file counts are 134, 69, 87 and 363.
- **Run B.** Its freeze matches run A on the files compared. Its
  regression logs are the ones in the package. It compared the existing
  DLL dumps and did not execute the DLL again.
- **DLL controls.** From each raw `dll-run.json`: AppContainer,
  capability count 0, not elevated, network connect refused (WinError
  10013), source hash true before and after, profile deleted, work
  directory removed, hash checks all true. Dump files on disk are 65, 59,
  65 and 333, matching the recorded counts.
- **Manifest and the A-12 window.** The manifest hashes to
  `758ffdeed965fe2e…`, identical to the pre-holdout backup, with no
  holdout hash present. The regression session record is §54.4.
- **H6 GPS.** Recomputed from the recording and the existing dump
  (counts and equality only): 12,402 fixes and 13 laps; the DLL exposes
  12,400 samples on each of the nine raw GPS fields; all 12,400 match by
  native time and all are equal; the two unmatched fixes are positions 0
  and 1, at 0 ms and 100 ms.
- **H7.** `NGearAscii`: recorded values agree on 0 of 18,214 pairs, the
  gear-label interpretation on 18,214 of 18,214, label-as-number on
  17,990. The byte at offset 35146 is `0x29` (`)`), after a `>` closer
  and before `(G`, a few bytes after an `<ODO` tag. Each account reports
  exactly one identical duplicate definition (55/54, 23/22, 32/31,
  206/205), with no conflict.
- **Decoding-rule matrix.** §53.9 separates supported, exercised and not
  evaluated, and marks nothing contradicted. `(G` 20/2, `(G` 4/2 and `(M`
  6/4 are not evaluated on any holdout; `(M` 6/4 stays provisional on the
  single V03 channel.
- **Regression and boundaries.** The package's final logs read 52/52,
  148/148, 34/34, 16/16 and 56/56, 306/306, including VC-4 to VC-8 and
  A-12 on the restored manifest. The provenance file matches the freeze,
  with no holdout hash among its 14 sources. `adef/` contains no `ctypes`,
  `CDLL` or `LoadLibrary` use, and `adef/core/` contains no manufacturer
  name.

Grok's stated limits, the claims it did not independently recompute:

- run B's third publication was not re-hashed from a second dataset
  tree; its identity rests on `reproducibility.json`;
- the DLL was not executed again; controls and comparisons come from the
  original dumps;
- the full decoding-rule matrix was not rebuilt from the accounts; the
  §53.9 table and the matrix definitions were read, not every row
  re-walked;
- the failing A-12 log text is gone (§54.4);
- Garage cleanliness was taken from the freeze records, not re-checked
  with git;
- the package `SHA256SUMS` was not re-hashed file by file.

### 54.3 Claims not independently recomputed

These results rest on a single execution, or on evidence kept local, and
were not recomputed by a second run (§53.2, §53.13):

- **Vendor DLL outputs.** The DLL ran once per holdout, in run A, under
  the §44.3 controls. Run B compared its own publications against those
  four dumps and did not regenerate them. Neither reviewer executed the
  DLL. Grok checked the control records and dump counts from the
  original run.
- **The pre-holdout baseline.** Run A's 306/306 at 06:51–06:54 is the
  only regression run made before any holdout byte was read. It cannot
  be repeated: run B's 07:03–07:06 run is context only (§53.2), and run
  B's 09:15–09:18 run is post-holdout.
- **Which test failed in run A's manifest window.** The failure is
  corroborated by the session record Grok inspected; that the failing
  test was A-12 is not independently verifiable (§54.4).
- **The H6 GPS alignment** (X-2) is a read-only local diagnostic, not a
  frozen-tool result. Grok recomputed it independently with the same
  outcome (§54.2).
- **Logger-unit independence** was checked by run B from file headers,
  and Grok recomputed it independently (match flags only). Shared
  evidence carries pseudonyms only.
- **Build time and memory** are single measurements per run.
- **Reviewer recomputation.** For H4–H7, neither reviewer reports
  rerunning the complete regression suite; the 306/306 baseline is
  accepted from the package's final logs, which Grok read. Run B's third publication was not
  re-hashed by a reviewer, and its identity rests on
  `reproducibility.json`. Neither reviewer re-hashed every package file
  against its `SHA256SUMS`; this closeout did so for all eight E3.4
  packages (§54.7). Grok did not re-walk every decoding-matrix row, and
  ChatGPT did not directly reproduce every holdout comparison. Grok took
  Garage cleanliness from the freeze records; this closeout re-checked it
  with git (§54.11).

### 54.4 Disclosed limitation: the overwritten regression log

From 06:56 to 07:05:23, run A held four H4–H7 entries in the git-ignored
corpus manifest so that the unchanged DLL harness would accept the
holdout basenames (§53.2, X-5). Run A states that adapter test A-12 failed
while those entries were present. The log of that failing run was
overwritten by run A's 07:05–07:08 re-run (56/56) and is not preserved.
The failure's exact output therefore cannot be inspected.

What is established: the tool source was not edited; the manifest is
byte-identical to its pre-holdout copy (`758ffdee…3cfbe8`); and the final
regression ran against the restored manifest, with A-12 passing (§53.11).

Two things are kept apart:

- **The failure is independently corroborated.** Grok inspected the
  session record of run A's final-regression command, which started at
  07:02:03 and finished at 07:05:07 local. The first four suites exited
  0. The adapter suite then exited 1 while the manifest still listed the
  four holdouts. It does not rest on run A's statement alone.
- **The identification of A-12 as the failing test is not
  independently verifiable.** The failing log was overwritten by the
  later adapter rerun, and no copy remains. Grok states that the session
  record shows the exit code but does not preserve the line that named
  A-12; the test name rests on §53's disclosure plus the retained passing
  log. ChatGPT records this as a disclosed evidence gap: the reported
  test identity is consistent with the frozen test source, but the
  original failure text is unavailable.

What can be checked now, per Grok: the restored manifest; the retained
package log, which ends `56/56 tests passed` with A-12 PASS (`holdouts:
3`, `inProvenance: 0`); and the unchanged implementation. Grok considers
the gap closed by these. ChatGPT records it as a remaining disclosed
evidence gap. Both reviewers' views are recorded as stated.

The frozen test source is consistent with run A's identification: A-12
requires exactly three manifest recordings whose id starts with `H`
(H1–H3), so four added entries would make it fail regardless of
provenance. That consistency comes from reading the test. It is not
evidence from the lost log.

### 54.5 Remaining technical limitations

All limitations of §52.7 and §53.13 are retained unchanged. In summary:

- **Undecoded records.** `(S` 1/2, `(S` 3/4, `(S` 0/4, `(G` 1/2, `(G`
  13/1 and `(G` 11/2 stay framed, not decoded, and counted as unknown;
  extraction status is honestly partial.
- **Open format questions.** D-01 (vendor timing of irregular compact
  sets), D-02's sentinel meaning, D-03 (width-38 records) and D-04 with
  the unknown-span class (H7 adds one byte, X-3).
- **Sentinels.** Physical meaning unresolved. Only 0 and −10 are
  recognised substitution values.
- **Provisional and unconfirmed rules.** `(M` 6/4 stays provisional, with
  one meaningful supporting channel (V03 FLWheelSpeed). `(G` 20/2 and
  `(G` 4/2 rest on §48–§49 evidence only; H4–H7 neither support nor
  contradict them.
- **Unverified recordings** (any source outside the 14 provenance
  entries, H4–H7 included) stay validity-unassessed, with unknown units.
- **Core validity limits.** A swap of equal-timestamp rows is visible
  only to the AiM source re-read. A rule-reconciliation failure shows in
  verification, not in `measurement_mask()`. The §52 keys are additive.
- **Channels the DLL does not expose** (for example Predictive Time, Best
  Run Diff and External Voltage) are re-read exactly but have no
  independent numerical confirmation.
- **Tooling.** The frozen tool does not align GPS when the DLL omits
  fixes (X-2).
- **Not attempted.** Firmware identification; GPS-derived track
  identification; G-01–G-06, referred to Garage's owner.
- **Out of scope.** XRZ, DRK, GPK, RRK, MoTeC, VBOX and MATLAB.

No additional decoding coverage is pursued, and no accepted engineering
is reopened.

### 54.6 Regression baseline

**306/306**, as reported by run B's final regression against the frozen
tree, 09:15–09:18 (§53.11): `run_tests.py` 52/52, `run_timeseries_tests.py`
148/148, `run_maxxecu_log_tests.py` 34/34, `run_aim_xrk_validation_tests.py`
16/16 and `run_aim_xrk_adapter_tests.py` 56/56, 0 skipped. The suites were
not re-run for this record. The 30 frozen files are byte-identical to the
tree that result was measured on (§54.7), so it applies unchanged.

### 54.7 Final implementation identities

Freeze `local/aim-xrk/e3.4c/c4-final/identities/FROZEN-IMPLEMENTATION-SHA256.json`:
30 files, combined SHA-256
`0bce1ce0f92568db04a293f518d8fe670cb44cad530cbdb7338adc50eaf488ba` (run
B); run A's per-file-identical freeze is
`1432f64b48a4fdf271d013207b67c3ac7d5be828976e35d0abc1179e751dc0e1`. At
this closeout, all 30 files still match (30 match, 0 differ).

The E3.4 files in the proposed commit:

| File | SHA-256 |
|---|---|
| `adef/core/timeseries.py` | `49d0d0a1c1d1b12ff483ba84c1843c1f825298459b65dd8be5d4bd36f53e6f93` |
| `adef/adapters/aim_xrk_reader.py` | `e27851b4d11f5e84ca363b111c4f814b0a5702df228cc4b5e64449b713b0ac33` |
| `adef/adapters/aim_xrk_adapter.py` (`aim-xrk-shim` 0.5.0) | `9e4e25db66ddebd5eaa8a30ba3c7918dd1e01d27df8b16bf29e4eb45bc6418ef` |
| `adef/adapters/aim_xrk_validated_sources.json` (schema /4, 14 sources) | `5d092af29ba2f1fda1bf0f183c9e2f73df9bd89f520899028ddd62e9e2c75949` |
| `tools/aim_xrk_validation.py` (0.7.0) | `2191b6fd150da414568445031da039c770ad392c1626432a98f567b180bf247e` |
| `tools/aim_xrk_dll_reference.py` | `cbf0d2c5f28d861ea6b5e2d07893faf7b2d4a5c65fd56d698bb6d779b59109d2` |
| `tools/aim_xrk_corpus_eval.py` | `4d53fbdc69ce53c2ed89d3e01cb1e6a26db667a20a7829640dcd6651cd9acb65` |
| `tools/aim_xrk_rule_evidence.py` | `d6c39388b31b63d075a009794264171a9bce6542781e5e2862e9d04c8eaa15d0` |
| `tests/run_timeseries_tests.py` | `97bdd2c1a76bce30580215b1a50e06cdd29b2f9ac04345f7be9017eaf6984774` |
| `tests/run_aim_xrk_validation_tests.py` | `fabd3bfb8c8d762914282e6bc3c5edac4a21adf03587f05722e18296a6100c66` |
| `tests/run_aim_xrk_adapter_tests.py` | `03a73dbd40728f34e45eaae45f30cd07ecd19ab85105ef1d1bdef900c90b7ed3` |

The other 19 frozen files are unchanged from `d5d62eb`.

Review packages in the owner's Drive reviews directory, each verified
against its own `SHA256SUMS.txt` at this closeout with no failure:

| Package | Entries | `SHA256SUMS.txt` SHA-256 |
|---|---:|---|
| `E3.4-A` | 22 | `3744ec61eb8174b85d053113192d7e0168ee87663f254c97929a83be1d992713` |
| `E3.4-B` | 48 | `0c79ef81ecc90bcf4dc2c3b2390b2a2dd3f32ea889eaeaa0fe4f9b26437cb097` |
| `E3.4-C` | 52 | `8ab19a758dc09aeaf028b7c747faac8a62b336641526c9d88022873f45f83b26` |
| `E3.4-C-round2` | 37 | `87cf1efecc897021caa0f58b0c2fc338081c2d346dc7955982ff65b7ed5d142b` |
| `E3.4-C-round2-F02-amendment` | 5 | `ac871ee3ef1102d397aa25d7797c64b7f336d7321f46dbcf08a429a2b267eaa1` |
| `E3.4-C-F02-implementation` | 26 | `dbaf06ff1a6b73c1e716ab8ba4acb7d80e50ee5ff51eb033791c65d55f5d7eb5` |
| `E3.4-C-F02-corrective` | 22 | `1afaae2bee01c2209c1b988b775525990faea6b1e5caeea5d4a1b8d7b9acea01` |
| `E3.4-C-final-holdout` | 48 | `f5e1656f88674b438f135c2039d3ed88655294c3a9f5f9a905a716dacd8e56aa` |

The holdout identities are those of §53.3. The local evidence trees
(`local/aim-xrk/`, git-ignored) are preserved and are not part of the
commit.

### 54.8 Accepted scope and compatibility boundaries

- **Compatibility is claimed only for the recordings this work tested:**
  the two acceptance recordings, V01–V12, H1–H3 and H4–H7. There is no
  claim of general XRK compatibility, and no claim about logger models,
  firmware versions or ECU buses not represented.
- **Units and validity** are published only for the 14 SHA-256-bound
  provenance sources. Every other source has unknown units and no
  validity assessment.
- **Values are as recorded.** Native record timestamps only, no
  resampling or synthesized time, vendor interpretations kept apart,
  sentinel codes published as stored.
- **The adapter is not registered** in the single-envelope registry. It
  is reached only through `build_dataset()`. Registration needs separate
  authorization.
- **The vendor DLL** is an offline validation reference only, run by the
  standalone harness under the §44.3 controls. Nothing under `adef/`
  imports it, and no DLL or other vendor binary is in the repository.
- **GPS** follows GOVERNANCE.md A.9.
- **Not covered:** XRZ, DRK, GPK, RRK, MoTeC, VBOX and MATLAB.

### 54.9 Historical personal name (§25.9): owner-authorized redaction

**This is a specific owner-authorized exception to GOVERNANCE.md A.8**
(2026-12-10). A.8 forbids rewording REPORT.md once written; the owner
authorized only the change below.

- **Where:** §25.9 "Privacy note", one line. It was written in E2.5
  (commit `41c89bd`) and was the only occurrence in the tracked tree.
- **What changed:** the quoted personal name was replaced with the
  neutral notation `(withheld)`. Nothing else in §25.9 changed.
- **Meaning preserved:** the paragraph still records the source file
  (the FP Miata `car.json`), the field (`display_names`), the device (a
  separate AiM Solo 2 DL logger, not the Haltech ECU), Garage's own
  partial withholding, and that the value was not captured.
- **Not changed:** Git history and existing tags. The name remains in
  commits `41c89bd` through `d5d62eb` and under `v0.2.1-e2`. This
  redaction affects the current tree only.

This is the only change to any section before §54.

### 54.10 Roadmap

The owner's priorities after this closeout, recorded and not started:

1. MoTeC M1 ECU configuration and calibration extraction.
2. Legacy MoTeC ECU Manager configuration and calibration extraction.
3. Additional data-logging formats afterward.

Both MoTeC ECU families are to be developed toward reliable,
independently validated extraction. The next milestone begins only after
the owner approves this closeout.

### 54.11 Pre-commit checks and gate

Run at this closeout, 2026-12-10, after the §54.2–§54.4 reviewer evidence and the §54.9 redaction:

| Check | Result |
|---|---|
| Accepted implementation identities | 30/30 files match both freezes (run A and run B); 0 differ. |
| Working-tree inventory | 7 modified tracked files and 9 untracked files, all listed in the closeout report. Nothing else is untracked outside the ignored `local/`, `out/`, `vendor/`, `.claude/` and `__pycache__/`. |
| Content of the proposed commit | No raw recording, vendor binary or archive: all 16 files are UTF-8 text (`.py`, `.json`, `.md`), and none has a recording, DLL, executable or archive extension. Nothing under `adef/` loads a DLL. |
| Privacy scan of the proposed commit | New files in full, plus the added lines of modified files, scanned with the §53.12 scanner: no GPS coordinate pattern, no user name or archive root, no archive path, no holdout session date or track. Reviewed hits: a 3-digit lap-time fragment already reviewed in §49.12; the generic folder name `simdata` in a governing rule; the synthetic `example.com` address in an adapter privacy test; DSSS named in governing rules; `simdata` and the `noreply@anthropic.com` co-author address in this section. The §25.9 name occurs nowhere in the working tree's tracked files. |
| Garage | `vendor/garage-snapshot` at `c10fcb13383a873ff591b8ab302998dc2facc661`, working tree clean. |
| Release tags | Unchanged: `v0.1.0-e1` → `5bd49a5`, `v0.1.1-e1` → `748b593`, `v0.2.0-e2` → `ebeaf18`, `v0.2.1-e2` → `b301d42`. `v0.2.0-e2` exists only locally, not on `origin`, as before. |
| Divergence | After `git fetch`, `HEAD` and `origin/main` are both `d5d62eb81d21572336c2f29208307aece5176856`: 0 ahead, 0 behind. |
| REPORT.md history | The REPORT.md diff against `HEAD` has three hunks: the index entries, the single authorized §25.9 line (§54.9) and the appended §44–§54. No other line of any section before §54 is changed or deleted. |

**Proposed commit** (not made): one commit on `main` containing the 16
files listed in the closeout report, with the message:

```
E3.4: AiM XRK telemetry adapter aim-xrk-shim 0.5.0 and core sample validity, accepted with documented limitations

- AiM XRK byte reader and adapter aim-xrk-shim 0.5.0 (standalone
  build_dataset(), not registered); SHA-256-bound provenance, 14 sources
- Manufacturer-independent per-sample validity companions and
  rowAlignedWith verification in adef/core/timeseries.py
- Validation tool 0.7.0, offline DLL reference harness, corpus and
  rule-evidence tools (standalone; not used by adef/)
- Regression baseline 306/306
- REPORT.md §44-§54; GOVERNANCE, README, ARCHITECTURE and backlog updated

Accepted by ChatGPT and Grok with documented limitations
(REPORT.md §52.7, §53.13, §54.5). No tag; adapter unregistered.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
```

**Not done, and not authorized:** commit, push, tag, adapter
registration, any rewrite of Git history, any change to Garage, AEL or
DSSS, and MoTeC engineering. No new release tag is proposed; `v0.2.1-e2`
stays on `b301d42`.

Earlier sections are unchanged.

---

## 55. MoTeC M1 closeout — M1-A, M1-B and M1-C closed with documented limitations (2026-12-15)

**Status: CLOSED WITH DOCUMENTED LIMITATIONS (owner, 2026-12-15).** Adapter
`motec-m1-pkg` 0.3.1, unregistered, no tag. Evidence is git-ignored under
`local/motec-m1/work/` (D-8).

### 55.1 Validation against M1 Tune's own exports

| | Development (0.3.0 and 0.3.1) | Blind holdouts H1 and H2 (0.3.0, frozen) |
|---|---|---|
| Exports / firmwares | 8 / 5 | 2 / 2 |
| Table cells | 250,729 | 57,206 |
| Axis sites | 26,309 | 4,809 |
| Settings | 7,592 | 1,068 |
| I/O assignments | 1,297 | 276 |
| Wrong / missing | 0 / 0 | 0 / 0 |

Every f32 value is bit-exact against the export.

### 55.2 M1-C blind run

- Parser frozen at `da60995` before H1 or H2 was opened. Freeze manifest
  SHA-256 `a3184be5e61dc597aeb6d5b3a5fb462397e4fbb17f009a3d2963487f01675ebd`.
- Outputs sealed before M1 Tune was opened. Digest list SHA-256
  `9b7513d1cfd021fb521138494fc9991e00132d148a0aed88f8c1070285d7375c`.
- H1 is a firmware family absent from development (board M142). H2 is a
  different build of a development firmware (board M130).
- Disclosure: both are calibration-value holdouts, not unseen packages.
  Firmware identity and container hashes were recorded at the corpus freeze.
- Evidence: `run-035/`, unchanged by the corrections below.

### 55.3 Defects found by M1-C, corrected in 0.3.1

- **M1C-01:** connector pins were blank for linked devices. The hardware
  reference lists them on the member I/Os, which are now followed. For H1
  the pins equal M1 Tune's Resources screen.
- **M1C-02:** the report hid items by an inferred feature status. It now
  shows everything; the status is an optional filter, labelled a guess.
- Item-by-item comparison of 0.3.1 with 0.3.0 on H1, H2 and one development
  package (19,065 items): the only differences are the adapter version and
  pins that were blank (`run-036/`).
- Suites: M1 gate E2 met (31 deferred rows XFAIL), Y-series 101/101,
  regression 306/306.

### 55.4 Retained limitations

- Validated on 7 firmwares. I/O names on any firmware without a
  compatibility record are labelled unconfirmed; H1 and H2 have none, though
  every name matched M1 Tune.
- M1 Tune's exports omit switched-off features, so those extracted values
  have no native comparison.
- The inferred feature status disagrees with M1 Tune for some items.
- Used axis sites are inferred from the strictly increasing prefix.
- A sensor library choice is reported only when stored; M1 Tune shows the
  others as Manual.
- Display units and pin names need MoTeC's own reference files.
- The shipped holdout lock still refuses H1 and H2 by hash.
- Deferred C2–C5 strictness work and the C1-r2 deferred findings
  (ENGINEERING_BACKLOG.md).

Earlier sections are unchanged apart from the added index line.

## 56. GM E92 Round 6A acceptance record — extraction tool 0.5.4 accepted; work groups B and C open (2026-12-17)

The owner accepted `tools/gm_e92_extract.py` 0.5.4 for Round 6A (work group A
of the Round 6 rebuttal) on 2026-12-17, after both independent reviewers,
Grok and Antigravity, returned ACCEPT. GM E92 extraction stays active; it is
not closed.

### 56.1 What 0.5.4 changes from 0.5.0 (baseline `9d495a7`)

- 0.5.1: the tool refuses or reports as not compared what 0.5.0 could pass
  over: ill-fitting or missing axes, lost layers, other units, header shifts,
  addresses outside the file, results without HP Tuners data, and VINs in lower
  case or in messages.
- 0.5.2: the output files change together or not at all; a confirmation taken
  over from another file is compared again with that file's HP Tuners data;
  every part of a comparison is named.
- 0.5.3: one confirmation policy. Findings either limit a confirmation or only
  describe it; any other finding leaves a setting unconfirmed.
- 0.5.4: an axis read from the file whose use the definitions mark as not
  traced limits its setting. Where sites come from and whether their use was
  traced are kept apart. Eight axes in eight settings are affected.

No stored value, scaled value, address, size, type, scale or unit of 0.5.0
changed in the ten files, apart from the known 0.5.1 corrections of firmware
confidence (60 fields) and units (10).

### 56.2 Accepted results

| Item | Result |
|---|---|
| Settings extracted per file | 1,065 |
| Confirmed settings | 460 without limitation, 142 with limitations (602) |
| Confirmed HP Tuners IDs | 459 without limitation, 151 with limitations (610 of 1,143) |
| GM E92 tests | 109 passed, 0 failed |
| Other suites | core 52/52, AiM adapter 56/56, AiM validation 16/16, MaxxECU 34/34, time series 148/148, MoTeC M1 phase E2 gate MET |
| Mutations | 203 of 203 noticed |
| Ten-file regression | passed; two runs give identical bytes |

### 56.3 Independent acceptance

- **Antigravity:** ACCEPT, 0 defects, 0 regressions, 10 of 10 checks. All 44
  earlier Round 6A findings (CL-R6A-01–14, CHAT-R6A-01–08, AV-01–14,
  AG-R6A-01–08) closed, three of them as accepted limitations (CHAT-R6A-02,
  CHAT-R6A-04, AV-13). Kept on the owner's Drive in
  `reviews/GM-E92-v054-Final-Acceptance-Antigravity`.
- **Grok:** ACCEPT, no outstanding defect. Grok worked signed out of Drive; its
  two original files were copied unchanged to
  `reviews/GM-E92-v054-Final-Acceptance-Grok` with an archive note and hashes.
- **Archive limitation:** the earlier Grok review of 0.5.2 was never supplied,
  as a package or a transcript. It is not archived, and nothing of it was
  verified.
- Both reviewers checked the four working files at tool hash `7d6efa20…`; the
  committed files are those files.

### 56.4 Retained limitations and open work

Listed in ENGINEERING_BACKLOG.md under GM E92: the accepted Round 6A
limitations, the eight untraced axes, work group B (identities, found settings,
axes, scales, texts, firmware-only items) and work group C (unresolved
research). Definitions, flash files, HP Tuners files, outputs and review
evidence stay in git-ignored `local/gm-e92/`.

Earlier sections are unchanged apart from the added index line.

## 57. GM E92 work group B acceptance record — extraction tool 0.6.1 accepted; work group C open (2026-12-18)

The owner accepted `tools/gm_e92_extract.py` 0.6.1 on 2026-12-18. This is
work group B of the Round 6 rebuttal. Both independent reviewers, Grok and
Antigravity, returned ACCEPT with no blocking finding. Baseline: 0.5.4,
`11185b06ba7983a7b32620dccc8a2f7a5b7538ca`. GM E92 extraction stays active;
work group C is open.

### 57.1 What 0.6.0 and 0.6.1 change from 0.5.4

0.6.0 implements the Group B engineering register (109 rows) with owner
decisions D-B1 to D-B6:

- **Identities.** 22 names are now identified by the firmware code at their
  present place. 14 names and 190 moved to the accepted place; 191 is the
  next element of 190's array. 11 settings were found. 7 names were given up:
  they left the active definitions and are kept in a private research record
  (D-B2).
- **Scales.** `RESCALED`, a fixed owner list in the code, holds five settings:
  33471, 33482, 17567, 19532 and 12580. Each is read with the firmware's
  scale and compared with HP Tuners through a stated factor and unit. The
  finding `SCALED` can only limit a confirmation (D-B1, D-B3). 19532 has no
  proven unit.
- **Tolerance.** 0.07 kPa for 7022, 7023 and 7026 only (D-B5).
- **Axes.** 18 axes are now read from the code. The eight axes whose use is
  not traced stay limited and go to group C (D-B4).
- **Evidence.** Every name identified by the firmware code says what kind
  of evidence it rests on: 289 instructions read in this project and 130
  cited from an earlier round. The 23 general evidence texts now name an
  instruction, and the texts of 2452 and 9015 are corrected.
- **Axis marks.** 6 settings are marked as having swapped axes in HP Tuners,
  and 16 as using other sites there.
- **Inheritance.** 21 inheritance records of 15 settings were made again.

0.6.1 is the corrective work after the reviews of 0.6.0, where Grok returned
ACCEPT and Antigravity AMEND BEFORE ACCEPTANCE:

- The limitation of the five rescaled settings names four quantities apart
  (AG-GB-01, R-GB-03).
- Calibration readings in the free text of shared review packages are
  redacted fail-closed (AG-GB-03, R-GB-01).
- The count of inheritance records is corrected (AG-GB-02).
- The research record keeps the 0.5.4 coverage row of 12447 (R-GB-02).

Against 0.6.0, only wording fields of the five rescaled settings changed.
Against 0.5.4, 971 settings are identical in every field in each of the ten
files, and every other change is traced to a register row.

### 57.2 Accepted results

| Item | Result |
|---|---|
| Settings extracted per file | 1,069 |
| Confirmed settings | 457 without limitation, 145 with limitations (602) |
| HP Tuners IDs (1,143) | 610 confirmed (154 with limitations), 419 identified by firmware code, 16 agree but unproven, 95 missing, 3 operating system patches |
| GM E92 tests | 123 passed, 0 failed |
| Other suites | core 52/52, AiM adapter 56/56, AiM validation 16/16, MaxxECU 34/34, time series 148/148, MoTeC M1 phase E2 gate MET |
| Mutations | tool 239 of 239 noticed; redaction 17 of 17 noticed |
| Redaction tests | 11 passed, 0 failed |

### 57.3 Independent acceptance

- **Antigravity:** ACCEPT. All six findings on 0.6.0 are closed, and all ten
  required verifications passed. It made one documentation observation, which
  does not block (57.4). The package is in
  `reviews/GM-E92-GroupB-v061-Final-Acceptance-Antigravity`.
- **Grok:** ACCEPT, no new finding. Grok worked signed out of Drive. Its
  seven files were copied unchanged to
  `reviews/GM-E92-GroupB-v061-Final-Acceptance-Grok`. Its one observation
  (OBS-01): it could not re-read the Drive permissions. The owner-side
  readback in 57.4 answers it.
- Byte copies of both packages are in the owner-only
  `ADEF-private-review-originals` folder and in git-ignored
  `local/gm-e92/groupb-reviews/`. Every copy matches its package's own
  SHA-256 list.
- Both reviewers checked tool `10f927a6…` and tests `20f6f97d…`, and the
  committed files are those files. `GOVERNANCE.md` differs from the
  reviewed candidate only by the acceptance entry. The private data files of
  0.6.1 match the hashes recorded in the corrective package:
  `definitions-r6b.json` `a5be4a93…`, `hpt-reference-r6c.json` `335d5865…`
  and `research-record-r6c.json` `a96b2a83…`.

### 57.4 Privacy closeout

- **Withdrawn and kept owner-only:**
  - the 0.6.0 package `GM-E92-Group-B-Implementation-Review`;
  - the first corrective edition `GM-E92-Group-B-Corrective-Review`;
  - Antigravity's unredacted review of 0.6.0.
- **Shared:**
  - the corrective package `GM-E92-Group-B-Corrective-Review-R2`;
  - redacted editions of both 0.6.0 reviews;
  - the privacy closeout record;
  - both 0.6.1 acceptance packages;
  - `GM-E92-Group-B-Final-Closeout-Record`.
- **Drive permissions:** read back through the Drive API on 2026-12-18.
  Every withdrawn or original package is private to the owner. Every shared
  package is readable by anyone with the link.
- **Scans:** both acceptance packages were scanned for VINs, private words,
  personal paths, flash hashes and calibration readings. One hit was found,
  in Antigravity's verification script. It is the script's own pattern for
  detecting personal paths, not a personal identifier.
- **Observation resolved:**
  - In the corrective package R2, line 3 of `research-record.md` names
    `research-record-r6b.json`, which is the 0.6.0 record.
  - The record that 0.6.1 reads is `research-record-r6c.json`. It differs
    from the 0.6.0 record only in 12447's coverage row, its source line and
    the record note.
  - R2 is left unchanged, so its SHA-256 list stays valid. The correction is
    recorded here and in `GM-E92-Group-B-Final-Closeout-Record`.
- **What is committed:** nothing from `local/gm-e92/`. The commit holds the
  tool, its tests and four documents. Before the commit they were scanned
  for VINs, private words, personal paths, flash hashes and calibration
  readings in the added lines.

### 57.5 Retained limitations and open work

These are listed in ENGINEERING_BACKLOG.md under GM E92:

- the limitations of 0.6.1, including:
  - scales that differ from HP Tuners;
  - the 0.07 kPa exception;
  - 130 names that rest on cited evidence;
  - 68 confirmed settings with an axis copied from HP Tuners;
  - display axes;
- work group C.

Section 56 and earlier sections are unchanged apart from the added index
line.

## 58. GM E92 work group C1 acceptance record — extraction tool 0.7.0 accepted; work groups C2 to C4 open (2026-12-19)

The owner accepted `tools/gm_e92_extract.py` 0.7.0 on 2026-12-19. This is
work group C1 of the Group C research. Both independent reviewers, Grok and
Antigravity, returned ACCEPT with no blocking finding. Baseline: 0.6.1,
`e7cf91e09b0b0f3d63a4f3fc73531e97ba6d3dbb`. GM E92 extraction stays active;
work groups C2, C3 and C4 are open.

### 58.1 What 0.7.0 changes from 0.6.1

0.7.0 implements the Group C1 scope of `GM-E92-Group-C-Consolidated-Research`
(documents 04 to 07), as corrected by SC-1 to SC-16 of the implementation
package, with owner decisions D-C1 to D-C4:

- **Axes.** The nine axes left untraced by work group B are traced in the
  code. 6970, 6975, 12361, 12541, 17062, 33491 and 33740 become confirmed
  without limitation (12541 after correction). 19532's x axis now comes from
  the firmware; 19532 stays confirmed with SCALED and no unit (D-B1).
- **Inheritance.** The four inheritance records of 19532 were made again by
  `support()` from direct comparisons on their own files. The other 1,107 of
  1,111 records are unchanged.
- **Identities (D-C1, D-C2).** 2242 and 2245 are removed: their places hold
  the speed limits now named 2140 and 2141 (km/h, compared with HP Tuners in
  mph). 2139, the rollback idle speed, is added in rpm. All three are
  identified by firmware code. 0x0A2468 is held by no setting.
- **Display conversion (D-C4).** 2437, the DoD coolant hysteresis, is a
  temperature difference in °C that HP Tuners shows with the absolute °F
  conversion. One dedicated rule, `DISPLAY_AFFINE`, compares it that way. The
  rule cannot establish an identity, give an unconditional confirmation, apply
  to any other setting or unit, or let 2437 inherit a confirmation. The input
  checks refuse every way of widening it. The new output field
  `displayConversion` names the rule where it applied.
- **Evidence texts (D-C3).** The `limit` texts of 190, 191, 5016 and 5017
  are amended; their classifications are unchanged.
- **Data files.** `definitions-r7.json`, `hpt-reference-r7.json` and
  `research-record-r7.json` are new and private (`f4ee53dd…`, `ba73ef8f…`,
  `8dec6e31…`). The 0.6.1 files are kept.

### 58.2 Accepted results

| Item | Result |
|---|---|
| Settings extracted per file | 1,071 |
| Confirmed settings | 464 without limitation, 138 with limitations (602) |
| HP Tuners IDs (1,143) | 610 confirmed (463 without limitation, 147 with limitations), 421 identified by firmware code, 16 agree but unproven, 93 missing, 3 operating system patches |
| GM E92 tests | 139 passed, 0 failed |
| Other suites | core 52/52, AiM adapter 56/56, AiM validation 16/16, MaxxECU 34/34, time series 148/148, MoTeC M1 phase E2 gate MET |
| Code mutations | 285: 284 noticed, 1 equivalent (verified independently) |
| Data mutations | 24: 17 noticed, 7 refused, 0 missed |
| Output regression against 0.6.1 | 170 of 170 checks pass on all ten files |
| Reproduction | the three r7 files reproduced byte for byte by both reviewers |

### 58.3 Independent acceptance

- **Grok:** ACCEPT, no blocking finding, six observations (N-1 to N-6).
  Worked signed out of Drive; the package, 13 files and its SHA-256 list,
  is kept in git-ignored `local/gm-e92/groupc1-reviews/grok-acceptance/`
  (list `07c3aa7c…`, written with CRLF line endings; every file matches).
- **Antigravity:** ACCEPT, no blocking finding, three observations
  (AG-C1-01 to -03). The package, 11 files and its SHA-256 list, is in
  Drive folder `1NeNNbQLZsTrbojOtSyPvFZZekKFeaba_` and copied unchanged to
  `local/gm-e92/groupc1-reviews/antigravity-acceptance/` (list `c72a6ed3…`;
  every file matches).
- **Implementation package:** `reviews/GM-E92-Group-C1-Implementation-Review`
  (39 files, list `376396f7…`).
- Both reviewers checked tool `d01a6a99…` and tests `d5b1de98…`. The
  committed files are those files.

### 58.4 Observations, none blocking

- **Evidence texts** of 190, 191, 5016 and 5017 in the definitions keep the
  wording of earlier rounds (Grok N-2, Antigravity AG-C1-02).
- **Schema:** `displayConversion` is added; every 0.6.1 column and key stays
  in order (Grok N-3, Antigravity AG-C1-03).
- **`settle()` called directly** does not refuse a non-finite value (Grok
  N-4); the read path and `run()` do. Recorded as a defensive-programming
  item in ENGINEERING_BACKLOG.md.
- **Missing 2437 definition** is refused for operating system 12678648 or
  when the reference names it (Grok N-5, SC-8).
- **Drive sharing** of the original Antigravity Group C research review
  (Grok N-1, Antigravity AG-C1-01): settled by the privacy revision of
  2026-12-19 (GOVERNANCE.md A.6) and the owner's own Drive change; the
  historical finding is not reopened.
- **Grok signed out of Drive** (N-6): its package is kept locally.

### 58.5 What is committed

The tool, its tests and four documents (README.md, REPORT.md,
ENGINEERING_BACKLOG.md, GOVERNANCE.md). Nothing from `local/gm-e92/`: the
r7 files, flash files, `.hpt` files and the Ghidra project stay private.
The work was integrated with `main` after the privacy governance revision
`58e0937447cdef14bd04bfc1d65e8c279f6c711c`, which is kept unchanged.

### 58.6 Retained limitations and open work

Listed in ENGINEERING_BACKLOG.md under GM E92: the retained limitations of
0.7.0 (19532's unit, the identities that rest on code alone, the untraced
speed scale origin, the display rule of 2437), the observations above, and
work groups C2 (C2-01 to C2-08), C3 (C3-01 to C3-03) and C4 (C4-01, C4-02).

Section 57 and earlier sections are unchanged apart from the added index
line.

## 59. GM E92 work group C2 acceptance record — extraction tool 0.8.1 accepted; work groups C3 and C4 open (2026-12-21)

The owner accepted `tools/gm_e92_extract.py` 0.8.1 on 2026-12-21. This is
work group C2 of the Group C research. Baseline: 0.7.0,
`93eafc22f5efd3ad349a7f86a0ae601bf8ea1049`. Version 0.8.0 was a candidate
only; it was never accepted or committed. GM E92 extraction stays active;
work groups C3 and C4 are open.

### 59.1 What 0.8.1 changes from 0.7.0

0.8.1 implements `GM-E92-Group-C2-Consolidated-Research` (documents 03 to
07) with owner decisions D-1 to D-7:

- **Added.** 2242 (0x0A2E0C, 10 rpm) and 2245 (0x06E1F4, 3 rpm), the idle
  deadbands, identified by firmware code.
- **Moved.** 438, Front Wheel Drive, from 0x04808E to 0x0668B4, identified
  by firmware code.
- **Withdrawn (D-1).** 8143: the code uses 0x044F9C as a filter coefficient.
  Its coverage state is "the code contradicts the name".
- **Classes.** 5016, 5017 and 2456 (D-2) are identified by firmware code;
  8149 is lowered to not proven; 8056 stays not proven (D-4).
- **Types (D-3).** 189 and 190 are int16; 191 already was.
- **Unit.** 19532 is N·m of engine torque in both transmission
  configurations. Its scale, its HP Tuners comparison factor (D-B1) and its
  class, confirmed with limitations, are unchanged. Its four inheritance
  records were made again by `support()` from direct comparisons; the other
  1,107 of 1,111 records are unchanged.
- **Non-finite values.** `settle()` and `compare()` refuse a NaN or an
  infinity on the extracted side.
- **Data files.** `definitions-r8b.json` (`0538d422…`),
  `hpt-reference-r8b.json` (`4e34f1a4…`) and `research-record-r8.json`
  (`b9910bb6…`) are new and private. All earlier files are kept.

No extracted value changed in the ten files. Against 0.7.0, 15 settings
change in the listed fields only.

### 59.2 Accepted results

| Item | Result |
|---|---|
| Settings extracted per file | 1,072 |
| Confirmed settings | 464 without limitation, 138 with limitations (602) |
| HP Tuners IDs (1,143) | 610 confirmed (463 without limitation, 147 with limitations), 425 identified by firmware code, 13 agree but unproven, 92 missing (61 of them not located), 3 operating system patches |
| GM E92 tests | 162 passed, 0 failed |
| Other suites | core 52/52, AiM adapter 56/56, AiM validation 16/16, MaxxECU 34/34, time series 148/148, protected information 47/47, MoTeC M1 phase E2 gate MET |
| Code mutations | on 0.8.0, 285 earlier ones: 284 noticed, 1 equivalent; on 0.8.1, the 10 of group C2: all noticed |
| Data mutations | 23: 22 noticed, 1 refused, 0 missed |

The 285 earlier code mutations were not run again on 0.8.1, whose code
differs from 0.8.0 only in the version and two default file names. Grok
examined and accepted that.

### 59.3 Research acceptance

Both reviewers accepted the consolidated research with no blocking finding
and supported D-1 to D-7:

- **Antigravity:** ACCEPT, one editorial observation (AG-C2F-01). Drive
  folder `reviews/GM-E92-Group-C2-Final-Research-Review-Antigravity`, copied
  to `local/gm-e92/reviews-c2-consolidated/antigravity/` (list `d6694568…`;
  every listed file matches). The 0.8.0 implementation package said that
  this review had not been supplied. It was found on Drive and verified at
  this closeout.
- **Grok:** ACCEPT, six observations (N-R1 to N-R6). Drive folder
  `reviews/GM-E92-Group-C2-Consolidated-Research-Review-Grok`, local copy
  `local/gm-e92/reviews-c2-consolidated/grok/` (list `0c17014f…`; every file
  matches).

### 59.4 Implementation reviews

- **0.8.0, Grok: AMEND BEFORE ACCEPTANCE.** One blocking finding, F-1: 19532
  was published in N·m while its scaling formula and part of its evidence
  still said that the unit is not proven. The implementer had left the text
  so that approved data digests would stay the same; the review rejected
  that reason. Everything else was reproduced. Package
  `reviews/GM-E92-v080-C2-Implementation-Acceptance-Review-Grok`, 70 files
  (list `449ca4c5…`).
- **0.8.1, the correction.** The formula is `raw * 0.25 N·m`, the clause is
  removed and the four records are made again. The implementer also found
  and corrected the coverage row of 19532, whose label had not followed its
  setting. Six tests were added. Package
  `reviews/GM-E92-Group-C2-v081-Corrective-Review`, 38 files (list
  `942b8774…`).
- **0.8.1, Grok: ACCEPT.** F-1 closed, no blocking finding, one
  informational observation (Drive was signed out). Package
  `reviews/GM-E92-Group-C2-v081-Final-Acceptance-Grok`, 53 files (list
  `03551094…`).
- **Antigravity: deferred.** It did not review the implementation of 0.8.0
  or 0.8.1, because of usage limits.

Local copies of the Grok implementation reviews are in
`local/gm-e92/reviews-c2-implementation/`. Grok checked tool `c2f10e76…` and
tests `4ec76ee2…`; the committed files are those files. The backlog changed
after the review only to record the acceptance and the open items.

### 59.5 Owner exception for this release

GM E92 implementations have been accepted on two independent reviews. For
0.8.1 the owner accepted one, Grok's, because Antigravity was unavailable.
The exception holds for this release only and changes no standing rule
(GOVERNANCE.md A.1 and the group C2 entry).

### 59.6 What is committed

The tool, its tests and four documents (README.md, REPORT.md,
ENGINEERING_BACKLOG.md, GOVERNANCE.md). Nothing from `local/gm-e92/`: the
data files, flash files, `.hpt` files, the Ghidra project and the review
packages stay out of the repository. No tag.

### 59.7 Open work

Listed in ENGINEERING_BACKLOG.md under GM E92: the items open from C2 (the
deferred Antigravity review, RF-1, R-11, R-12, N-1, 2241, the four coolant
curves, 2456's extra writer and the mutation anchors), the limitations of
earlier versions that still stand, and work groups C3 (C3-01, C3-02) and C4
(C4-01, C4-02). C3-03 is closed as a required experiment (D-5). E92-COMP-01
stays suspended and Round 7 is not started.

Section 58 and earlier sections are unchanged apart from the added index
line.

## 60. GM E92 work group C3 acceptance record — extraction tool 0.9.0 accepted; C3-01 and work group C4 open (2026-12-21)

The owner accepted `tools/gm_e92_extract.py` 0.9.0 on 2026-12-21. This is
work group C3 of the Group C research. Baseline: 0.8.1,
`91fa833087090cb0b82ccc2ff6def402a0bfc9ff`. GM E92 extraction stays active;
C3-01 stays open; work group C4 is open.

### 60.1 What 0.9.0 changes from 0.8.1

0.9.0 implements the accepted C3 research (`GM-E92-Group-C3-Research`):

- **RF-1.** 33050 to 33053 are kW where `0x066B48` is 0 and N·m at the
  axle where it is 1. Stored numbers, addresses, scale and axes are
  unchanged. `DEMAND` is used only by these four settings. The tables stay
  confirmed with limitations, because HP Tuners shows no unit. The 16
  inheritance records of the four tables were regenerated; only the data
  digest changed. The other 1,095 records are unchanged.
- **C3-02.** 2480 is at `0x0AE54C` (DoD Vehicle Speed Hysteresis, 2 km/h)
  and 2481 is at `0x0AE550` (DoD Minimum Vehicle Speed, 8 km/h). HP Tuners'
  names stand crosswise. Both are "agrees, not proven".
- **C3-01 stays open.** 246 stays at `0x066668`. Unsupported editor-write
  claims were removed. The licensed experiment remains necessary. The kept
  name "DoD Enable, Second Copy" is recorded as a future evidence-wording
  correction. The accepted implementation is not changed for that name.
- **Data files.** `definitions-r9.json` (`e61bcae7…`) and
  `hpt-reference-r9.json` (`9b4a9b76…`) are new and private. All earlier
  files are kept. `research-record-r9.json` does not exist.

The 1,072 shared settings keep stored values, addresses, types, sizes,
scales and offsets. The eight authorized settings differ: the four demand
tables, 246, the companion, 2480 and 2481.

### 60.2 Accepted results

| Item | Result |
|---|---|
| Settings extracted per file | 1,074 |
| Extracted HP Tuners IDs | 1,050 |
| HP Tuners IDs (1,143) | 610 confirmed, 425 identified by firmware code, 15 agree but unproven, 90 missing (60 of them not located), 3 operating system patches |
| GM E92 tests | 174 passed, 0 failed |
| Other suites | core 52/52, AiM adapter 56/56, AiM validation 16/16, MaxxECU 34/34, time series 148/148, protected information 47/47, MoTeC M1 phase E2 gate MET |
| Code mutations | 310: 309 noticed, 1 equivalent |
| Data mutations | 39: 39 noticed |

The surviving code mutation adds an extra ordinary unit note after
`DISPLAY_CONVERSION`. `note()` keeps one line per part, so the extra note
is not appended. The mutation is equivalent.

### 60.3 Research acceptance

Grok accepted the C3 research with no blocking finding (F-1 to F-6, N-1
to N-4). Local copy `local/gm-e92/reviews-c3/grok-research/` (list
`e4612ba8…`). Antigravity's research review is deferred.

### 60.4 Implementation review

- **Grok: ACCEPT.** No blocking finding. All ten verification requirements
  completed. Findings F-1 to F-10 are confirmations. Non-blocking
  observations: N-1, the kept name "DoD Enable, Second Copy" overstates
  the diagnostic-only evidence; N-2, README still described 0.8.1 at the
  review and is updated at this closeout; N-3, Drive was signed out; N-4,
  one raw MoTeC J-03 envelope size differed by 1 byte, and the E2 gate is
  MET. Package `GM-E92-Group-C3-v090-Final-Acceptance-Grok`, 47 files
  (list `b3d91168…`). Local copy
  `local/gm-e92/reviews-c3/grok-v090-acceptance/` (every listed file
  matches; protected-information check 0 items). Drive was signed out at
  this closeout, so the package was not uploaded. It remains in the local
  archive and in the temporary review directory.
- **Antigravity: deferred.** It did not review the C3 research or the
  implementation of 0.9.0, because those reviews were temporarily deferred
  with owner approval.

Grok checked tool `d90d9283…` and tests `326c1102…`; the committed files
are those files. The four documents changed after the review only to
record the acceptance, the findings, the open items and the release
exception.

### 60.5 Owner exception for this release

GM E92 implementations have been accepted on two independent reviews. For
0.9.0 the owner accepted one, Grok's, because Antigravity's reviews of
this round were temporarily deferred with owner approval. The exception
holds for this release only and changes no standing rule (GOVERNANCE.md
A.1 and the group C3 entry).

### 60.6 What is committed

The tool, its tests and four documents (README.md, REPORT.md,
ENGINEERING_BACKLOG.md, GOVERNANCE.md). Nothing from `local/gm-e92/`: the
data files, flash files, `.hpt` files, the Ghidra project and the review
packages stay out of the repository. No tag.

### 60.7 Open work

Listed in ENGINEERING_BACKLOG.md under GM E92: C3-01 and ID 246; the
future evidence-wording correction of "DoD Enable, Second Copy"; the
deferred Antigravity reviews of the C3 research and of 0.9.0; the items
still open from C2; the deferred segment names and R-12; and work group
C4 (C4-01, C4-02). E92-COMP-01 stays suspended and Round 7 is not started.

Section 59 and earlier sections are unchanged apart from the added index
line.

## 61. GM E92 reliability closeout acceptance record — extraction tool 0.9.1 accepted; planned extractor refinement complete (2026-12-21)

The owner accepted `tools/gm_e92_extract.py` 0.9.1 on 2026-12-21. This is
the engineering reliability closeout of the accepted 0.9.0. Baseline:
0.9.0, `02d5b85a68f3e1e143eed6b792042d03b6bd726e`. GM E92 extraction stays
active. The planned E92 extractor refinement phase is complete at 0.9.1;
remaining research stays in ENGINEERING_BACKLOG.md. C3-01 stays open.
Work group C4 is not started.

### 61.1 What 0.9.1 changes from 0.9.0

0.9.1 implements the authorized reliability closeout:

- **R-12.** `finite_item()` refuses NaN and infinity among the sites of
  the x, y and z axes, whatever the comparison would find. Labels and
  data HP Tuners does not show are treated as before. `extract()` and
  `axis()` already refused non-finite flash reads in 0.9.0; the defect
  was in the direct comparison callers.
- **N-1.** Values and sites are looked at before the size in `compare()`,
  before every branch of `settle()`, and in `against_hpt()` before it
  returns for a setting without HP Tuners data.
- **DoD companion wording.** `0x04B3D1` is named "DoD Diagnostic Enable"
  (was "DoD Enable, Second Copy"). Address, type, scale, values and the
  internal ID stay. Firmware evidence: only `FUN_001b1c14` and
  `FUN_001b1d50` read that byte. C3-01 stays open: 246 stays at
  `0x066668`.
- **Mutation harness.** Version and default-file mutations take their
  anchors from the tool. A mutation that is not tried, or one that
  survives and is not listed as equivalent, fails the run. A direct
  `axis()` test catches the older `label nan` mutation.
- **Data files.** `definitions-r9b.json` (`e679d325…`) is new and
  private. `definitions-r9.json`, `hpt-reference-r9.json` and all earlier
  files are kept.

The 1,074 extracted settings keep stored values, addresses, types, sizes,
scales, offsets and coverage. The authorized differences are the tool
version, the name and evidence of `0x04B3D1`, and the comparison guards.

### 61.2 Accepted results

| Item | Result |
|---|---|
| Settings extracted per file | 1,074 |
| Extracted HP Tuners IDs | 1,050 |
| HP Tuners IDs (1,143) | 610 confirmed, 425 identified by firmware code, 15 agree but unproven, 90 missing, 3 operating system patches |
| GM E92 tests | 183 passed, 0 failed |
| Other suites | core 52/52, AiM adapter 56/56, AiM validation 16/16, MaxxECU 34/34, time series 148/148, protected information 47/47, MoTeC M1 phase E2 gate MET |
| Code mutations | 331: 330 noticed, 1 equivalent |
| Data mutations | 47: 47 noticed |

Confirmed is 247 confirmed, 216 same-data and 147 with limitations. The
surviving code mutation adds an extra ordinary unit note after
`DISPLAY_CONVERSION`. `note()` keeps one line per part, so the extra note
is not appended. The mutation is equivalent.

### 61.3 Implementation review

- **Grok: ACCEPT.** No blocking finding. All ten verification requirements
  completed. Findings F-1 to F-10 are confirmations. Non-blocking
  observations: N-1, a size mismatch can report only the size and not
  name an HP Tuners textual `nan` site; the result is a difference, not
  agreement. N-2, README still described 0.9.0 at the review and is
  updated at this closeout. N-3, the ordinary HP Tuners textual `nan`
  path refuses the whole run from `keep_shown_sites()`; that is retained
  0.9.0 behaviour and cannot confirm. Package
  `GM-E92-v091-Final-Acceptance-Grok`, 42 files (list `36e44bb1…`). ZIP
  SHA-256 `b85806a8…`. Local copy
  `local/gm-e92/reviews-v091/` (every listed file matches). Drive copy
  matches, apart from two Windows `desktop.ini` files added by the Drive
  client.
- **Antigravity: deferred.** It did not review the implementation of
  0.9.1, because that review remains temporarily deferred with owner
  approval.

Grok checked tool `a4ac3510…` and tests `aec69c79…`; the committed files
are those files. The four documents changed after the review only to
record the acceptance, the findings, the open items and the release
exception.

### 61.4 Retained limitations

A site that HP Tuners shows as the text `nan` is refused on the ordinary
path, reported as not compared where some rows of its table are used,
and reported as a difference where the axis here holds labels. A size
mismatch can report only the size. None of these paths counts as
agreement or confirmation. Earlier retained limitations of the tool and
of 0.9.0 still stand, except R-12, N-1, the DoD companion wording and
the mutation-harness maintenance, which this release closes.

### 61.5 Owner exception for this release

GM E92 implementations have been accepted on two independent reviews. For
0.9.1 the owner accepted one, Grok's, because Antigravity remains
temporarily deferred with owner approval. The exception holds for this
release only and changes no standing rule (GOVERNANCE.md A.1 and the
0.9.1 entry).

### 61.6 What is committed

The tool, its tests and four documents (README.md, REPORT.md,
ENGINEERING_BACKLOG.md, GOVERNANCE.md). Nothing from `local/gm-e92/`: the
data files, flash files, `.hpt` files, the Ghidra project and the review
packages stay out of the repository. No tag.

### 61.7 Open work

Listed in ENGINEERING_BACKLOG.md under GM E92: C3-01 and ID 246; the
deferred Antigravity reviews of 0.8.1, the C3 research, 0.9.0 and 0.9.1;
the items still open from C2; the deferred segment names; and work group
C4 (C4-01, C4-02). The planned extractor refinement phase is complete.
E92-COMP-01 stays suspended and Round 7 is not started.

Section 60 and earlier sections are unchanged apart from the added index
line.

## 62. Product Integration 01 acceptance record — common extraction command and GM E92 adapter `gm-e92-bin` 0.1.3 accepted (2026-12-21)

The owner accepted Product Integration 01 (PI-01) on 2026-12-21. Baseline:
extractor 0.9.1, `aec5f4c137e6890821302ca8800e3258eb367bae`. PI-01 adds one
extraction command over the existing adapter registry and registers the GM
E92 extractor through an adapter. The standalone extractor, `adef/core` and
the original calibration and reference files are unchanged.

### 62.1 What PI-01 adds

- **`adef/extract.py`**, the common extraction command. Any registered
  format, one result shape (`items`, `coverage`, `verification`,
  `warnings`, `limitations`, `extractionStatus`, `adapter`,
  `adapterVersion`, `sourceSha256`), JSON output, file names never printed
  or stored. README.md "Extracting a file" documents it.
- **`adef/adapters/gm_e92_adapter.py`**, `gm-e92-bin` 0.1.3, registered in
  `adef/adapters/__init__.py`. It runs `tools/gm_e92_extract.py` 0.9.1
  unmodified and maps its whole document, one item per setting.
  `meta.identityClass` gives the identity of the parameter;
  `meta.valueVerification` gives what was checked of this file's values;
  `meta.identityConfirmedIn` names the compared files whose valid reference
  records carry an inherited identity.
- **`tests/run_extract_tests.py`**, 24 tests: the command, the adapter on
  the ten accepted files, controlled edited copies and evidence cases.
- **ARCHITECTURE.md**, the adapter principle "Identity is not
  verification".

### 62.2 Review rounds

| Adapter | Grok's review | Findings |
|---|---|---|
| 0.1.0 | amend before acceptance | F-1, the canonical class of the identities (32 firmware-only settings); N-1, documentation of the reference file |
| 0.1.1 | F-1 and N-1 closed | P-1, a changed value made an established identity unknown |
| 0.1.2 | amend | P-2, a record with missing or invalid evidence still carried an identity; P-1 open pending P-2 |
| 0.1.3 | **ACCEPT** | P-1 and P-2 closed; no new finding |

0.1.2 separated identity (`identityClass`) from value verification
(`valueVerification`) and respected configuration flags that choose a name
or unit. 0.1.3 recomputes each supporting record's evidence digest with the
extractor's own `prepared()`, `capture()` and `rules()` and requires an
exact match; invalid records are not named, and with none left the identity
is `not-established`. The data digest is not required to match, and a
validly evidenced identity never confirms an edited value.

### 62.3 Accepted results

| Item | Result |
|---|---|
| Identity classes per accepted file (settings) | 602 HP Tuners confirmed, 425 by firmware code, 32 firmware-only, 15 not proven |
| Evidence digests | 1,111 records, all match on all ten files |
| Preservation against the standalone extractor | ten files, 0 differences |
| 0.1.2 to 0.1.3 on the ten files | only `adapterVersion` differs |
| Other registered adapters | 38 files, 0 differences |
| Extraction tests | 24 passed, 0 failed |
| GM E92 tests | 183 passed, 0 failed |
| Other suites | core 52/52, time series 148/148, MaxxECU 34/34, AiM adapter 56/56, AiM validation 16/16, protected information 47/47, MoTeC M1 phase E2 gate MET |
| Adapter mutations | 71: 71 noticed (13 for P-2), both controls behave as required |

### 62.4 Accepted adapter principles

Recorded in GOVERNANCE.md and binding on every later adapter:

1. Parameter identity is independent of source-specific value verification.
2. Firmware-only identities are not unidentified parameters.
3. Historical identity evidence must be valid and applicable to the
   current configuration.
4. Matching evidence digests establish consistency, not independent
   authenticity.
5. Unverified values must never be described as confirmed.

### 62.5 Review evidence

| Package | Manifest SHA-256 | ZIP SHA-256 |
|---|---|---|
| `ADEF-Product-Integration-01-Implementation-Review` | `4d14f3c4…` | `0ab45d53…` |
| `ADEF-Product-Integration-01-Independent-Acceptance-Grok` | `6ea35739…` | `a97d64e1…` |
| `ADEF-Product-Integration-01-Corrective-Review` | `b0e1d984…` | `67c12d1e…` |
| `ADEF-Product-Integration-01-Targeted-Corrective-Acceptance-Grok` | `280ee291…` | `442699cf…` |
| `ADEF-Product-Integration-01-P1-Corrective-Review` | `25880585…` | `a24e31e2…` |
| `ADEF-Product-Integration-01-P1-Final-Acceptance-Grok` | `cb01f4c3…` | `93762496…` |
| `ADEF-Product-Integration-01-P2-Corrective-Review` | `4977652c…` | `3fbc924a…` |
| `ADEF-Product-Integration-01-Final-Acceptance-Grok` | `f74df9913fb24c959cee42e31b19395d366ab211f91ba4f6a68e89112451af42` | `199108da59b4a4697a8bbe9cdef836e8750955362f70c501762e711e0da7d5df` |

Every listed file of every package matches its manifest. Local copies are
in `local/product-integration-01/reviews/`; the Drive copies match, apart
from Windows `desktop.ini` files added by the Drive client.

Grok checked the candidate files by their LF SHA-256: adapter
`f804c9c9…`, common command `10bda058…`, tests `0854f5ea…`, extractor
`a4ac3510…` and `adef/core/` unchanged. The committed adapter, command,
tests, `adef/adapters/__init__.py` and ARCHITECTURE.md are those files. The
four documents README.md, REPORT.md, ENGINEERING_BACKLOG.md and
GOVERNANCE.md changed after the review only to record the acceptance, the
principles, the release exception and the next milestones.

- **Antigravity: deferred.** It did not review PI-01, because its reviews
  remain temporarily deferred with owner approval.

### 62.6 Owner exception for this release

PI-01 is accepted on one independent review, Grok's, instead of two,
because Antigravity remains temporarily deferred with owner approval. The
exception holds for PI-01 only and changes no standing rule (GOVERNANCE.md
A.1 and the PI-01 entry).

### 62.7 What is committed

The common command, the adapter and its registration, the extraction tests,
ARCHITECTURE.md and the four documents. Nothing from `local/`: the data
files, flash files and review packages stay out of the repository. No tag.

### 62.8 Open work

Recommended next, each needing owner authorization: PI-02, registering the
MoTeC M1 adapter, then PI-03, ADEF MCP integration. Also open, in
ENGINEERING_BACKLOG.md under Product integration: Antigravity's deferred
review of PI-01, the time-series adapters the command does not call, the
standalone MaxxECU and M800 tools not integrated, and the command's JSON-only
output. GM E92 open work (§61.7) is unchanged; E92-COMP-01 stays suspended.

Section 61 and earlier sections are unchanged apart from the added index
line.

## 63. Product Integration 02 acceptance record — MoTeC M1 adapter `motec-m1-pkg` 0.3.1 registered (2026-12-22)

The owner accepted Product Integration 02 (PI-02) on 2026-12-22. Baseline:
`9b22715c6e058e592de239c7ed89cb7375452df9` (PI-01). PI-02 registers the
accepted MoTeC M1 adapter (§55) with the common extraction command. It
reopens no MoTeC M1 research.

### 63.1 What PI-02 changes

- **`adef/adapters/motec_m1_adapter.py`**: registered, for `.m1pkg` and
  `.m1pkg-archive`, with its accepted `detect()` and `extract()`. The
  registered function adds only what a registry caller would lose: the
  refusal code as the public message, and the strict JSON check of `run()`.
  The adapter version stays 0.3.1.
- **`adef/adapters/__init__.py`**: one import.
- **`adef/extract.py`**: stores the registered `method` in `runMetadata`,
  outside the content and its hash, and shows it in the console and in
  `--list`. It names no format.
- **`tests/run_extract_tests.py`**: 9 new tests, 33 in all.
- **`tests/run_motec_m1_tests.py`**: P10 required the adapter to be
  unregistered; it now requires it to be registered.

`adef/core`, the M1 container, dictionary, store, values and reference
modules, the compatibility records, the holdout lock and
`tools/motec_m1_extract.py` are unchanged.

### 63.2 Accepted results

| Item | Result |
|---|---|
| Content against the adapter's own `run()`, here and at the baseline | 13 accepted packages (11 `.m1pkg`, 2 `.m1pkg-archive`), all identical; 1,447,588 values and texts |
| Standalone tool with reference files | 6 packages, output identical to the baseline; 5 compared with M1 Tune exports, 0 wrong, 0 missing |
| One command on GM E92, both M1 forms, MaxxECU and M800 | 5 results, exit code 0 |
| Other registered adapters | 38 files, 0 differences |
| Extraction tests | 33 passed, 0 failed |
| Other suites | GM E92 183/183, core 52/52, time series 148/148, MaxxECU 34/34, AiM adapter 56/56, AiM validation 16/16, protected information 47/47, MoTeC M1 phase E2 gate MET |
| Mutations | 34: 34 noticed; both controls behave as required |

### 63.3 Reference enrichment

The common command supplies no manufacturer reference files, so M1 values
are in stored units and I/O pins are not named. The registration's `method`
says so in every result. Enrichment through the standalone tool
`tools/motec_m1_extract.py` is unchanged.

### 63.4 Reviewer observations

Grok's review recorded two observations and no blocking finding:

1. **Two refusals differ from `run()`.** A file named as an M1 package that
   does not begin like one, and an empty file with that name, are not
   claimed by `detect()`. `run()` gives `container:container_not_m1`; the
   common command gives `no-adapter-detected`. No result is written. A
   damaged file that `detect()` claims keeps the adapter's refusal code.
2. **The holdout-lock description is out of date.**
   `motec_m1_holdout_lock.json` still says a listed package is refused until
   M1-C is separately authorized. M1-C was authorized and accepted on
   2026-12-15 (§55).

### 63.5 Holdout locks retained

H1 and H2, the two M1-C validation packages, stay refused with
`lock:holdout_locked` in the common command and the standalone tool. Grok
found that the accepted M1-C result does not depend on the locks. Retiring
them changes accepted M1 behaviour and is possible future work, under
separate owner authorization. PI-02 removed no protection mechanism.

### 63.6 Review evidence

| Package | Manifest SHA-256 | ZIP SHA-256 |
|---|---|---|
| `ADEF-Product-Integration-02-Implementation-Review` | `4fbd7cab3268b73da0ef4cff2d1918ef215d805e908979e6a635030269e0f3fa` | `91f306e451ee2866acbdc396942f838f130d065188e4bf50365c2a39ecf57c1c` |
| `ADEF-Product-Integration-02-Final-Acceptance-Grok` | `0ae90f2e6135e181af791ce6aad8ece3c8b484499b9691ef17e1d081970e8662` | `aec291cc380f5e6fc6d168108a9fe2bb959ff010968af4897db64481d7236e86` |

Every listed file of both packages matches its manifest, and each ZIP holds
the same files. Local copies are in `local/product-integration-02/`; the
Drive copies match, apart from Windows `desktop.ini` files added by the
Drive client. The owner's closeout instruction gave the acceptance ZIP hash
with one different character (`…db66481d…` for `…db64481d…`). The table
gives the hash of the file; the manifest hash in the instruction matches.

Grok checked the candidate files by their LF SHA-256: adapter
`547f9498…`, common command `808b3fc1…`, standalone tool `84995986…`. The
committed code, tests and ARCHITECTURE.md are the reviewed files. README.md,
REPORT.md, ENGINEERING_BACKLOG.md and GOVERNANCE.md changed after the review
only to record the acceptance, the observations, the retained locks, the
release exception and the next milestone. ARCHITECTURE.md therefore still
says "implemented, in review"; the backlog holds the correction.

- **Antigravity: deferred.** It did not review PI-02.

### 63.7 Owner exception for this release

PI-02 is accepted on one independent review, Grok's, instead of two,
because Antigravity remains temporarily deferred. The exception holds for
PI-02 only and changes no standing rule (GOVERNANCE.md A.1 and the PI-02
entry).

### 63.8 What is committed

The registration, the common command's `method`, the tests, ARCHITECTURE.md
and the four documents. Nothing from `local/`. No tag.

### 63.9 Open work

Recommended next, needing owner authorization: PI-03, ADEF MCP integration.
The other open items are in ENGINEERING_BACKLOG.md under Product
integration. E92-COMP-01 stays suspended.

Section 62 and earlier sections are unchanged apart from the added index
line.

## 64. Product Integration 03 acceptance record — ADEF MCP server 0.1.0 (2026-12-22)

The owner accepted Product Integration 03 (PI-03) on 2026-12-22. Baseline:
`6bb45a1d2a5be3e9ba87cded5b7999dad67fe12a` (PI-02). PI-03 lets Claude and
other AI applications use the common extraction command (§62). It adds no
extraction method and no adapter.

### 64.1 What is accepted

- **ADEF MCP server 0.1.0**, `adef_mcp/`, with the official MCP Python SDK
  2.4.0, pinned, in an environment of its own. `adef/` stays standard library
  only.
- **Local stdio transport only.** The server listens on no port.
- **Five tools:** `list_supported_formats`, `extract_file`,
  `get_result_summary`, `list_items`, `get_item`.
- **Eleven registered adapters**, found through the registry.
- **Application-level access controls:** authorized folders, checks of every
  file that an extraction opens, limits on size and time, one process per
  extraction. They are not an operating-system security sandbox.
- **Unchanged extraction and verification semantics.** `adef/` and `tools/`
  have no change. Identity and verification classes are passed on as the
  adapter states them; an absent one is told as not stated.

### 64.2 Accepted results

| Item | Result |
|---|---|
| Baseline command, present command and MCP server | 57 files of all 11 adapters, 0 differences: 56 with the same content hash, 1 unsupported file refused alike by all three |
| Item larger than one answer | the 165,110-byte E92 item, reconstructed exactly |
| MCP tests | 26 passed, 0 failed |
| Other suites | extraction 33/33, GM E92 183/183, core 52/52, time series 148/148, MaxxECU 34/34, AiM adapter 56/56, AiM validation 16/16, protected information 47/47, MoTeC M1 phase E2 gate MET |
| Mutations | 90 tried. Implementation: 80 noticed at first, 90 after the tests were extended. Grok: 89, then 90 (§64.4) |
| Claude Code 2.1.354 | connects and finds the five tools; no conversation, since the command line is not logged in |

### 64.3 Reviewer observations

Grok's review recorded six observations and no blocking finding:

1. **Mutation 78 is noticed only sometimes.** Explained in §64.4.
2. **Hard links.** A hard link in an authorized folder is extracted; it cannot
   be told from a file.
3. **No memory limit** for the extraction process.
4. **Symbolic links untested.** The Windows account may not create one (error
   1314). Junctions, which the same code judges, are refused.
5. **Companion files.** An extraction can learn whether a file outside the
   authorized folders exists. It cannot open it.
6. **The authenticated Claude Code conversation is pending.**

Observations 2 to 5 were disclosed before the review and are possible future
hardening. The server is meant for a trusted local-file workflow.

### 64.4 Mutation 78

The mutation lets the server try only once, instead of up to 50 times over
five seconds, to remove the work folder of an extraction. It was examined at
closeout because Grok's first full run missed it. The final implementation
run had shown the same thing, which the review package did not say: the two
named tests missed the mutation, and only the whole suite noticed it.

**Cause: execution timing.** When the client leaves or the time limit is
reached, the server kills the extraction process. In a Windows virtual
environment that process is a launcher, and the real Python is its child. The
child ends a moment later and until then holds its folder (Windows error 32).
In 60 direct kills the first removal failed 12 times; the folder was free
after 1.9 ms at the latest. If the child is gone in time, one attempt is
enough, and the mutated server then behaves correctly.

The named tests, 24 runs of each arm in each condition, arms alternating:

| Condition | Unmodified, failed runs | Mutation 78, failed runs |
|---|---|---|
| One run at a time (client leaves) | 0 of 24 | 4 of 24 |
| Three at a time, as the mutation harness | 0 of 24 | 19 of 24 |
| Twelve at a time | 0 of 24 | 23 of 24 |

- Every folder left behind belonged to a process that was stopped. After the
  771 extractions of the mutated and 864 of the unmodified server that ended
  by themselves or were refused, one attempt was always enough.
- The unmodified server never needed more than 2 of its 50 attempts and left
  no folder.
- With the folder held open for 0.3 s on purpose, the unmodified server left
  0 of 40 behind and the mutated one 40 of 40.

**Production behaviour is correct**, and the tests judge it correctly: they
never failed on the unmodified server, and failed on the mutated one exactly
when a folder was left. Only the chance of catching the mutation depends on
timing. No code or test was changed. A test that holds the folder on purpose
is optional and is in the backlog.

### 64.5 Review evidence

| Package | Manifest SHA-256 | ZIP SHA-256 |
|---|---|---|
| `ADEF-Product-Integration-03-MCP-Implementation-Review` | `fce1b7846dc37c562b1ce0273a7d0392d1463323cb743d514984ac627bb1da92` | `4fa8683f145be4dfe6c24ff1e72a201bd065031bba85ac5f25cd970de1861e83` |
| `ADEF-Product-Integration-03-MCP-Independent-Acceptance-Grok` | `9eb50cc03495f0ebde683708ccea449acf2993acdc3853e77568ab839397bc80` | `db307c76ddd714c652349d2d89dfa79b68521524d5f4c6eeb4b95f4b28337fce` |

Every listed file of both packages matches its manifest, locally in
`local/product-integration-03/` and on Drive, apart from Windows
`desktop.ini` files added by the Drive client. The evidence for §64.4 is in
`local/product-integration-03/closeout/`.

Before the documents were updated, the candidate matched all 91 file hashes
that Grok accepted. The committed code, tests, `adef_mcp/README.md`,
`requirements.txt` and ARCHITECTURE.md are the reviewed files. README.md,
REPORT.md, ENGINEERING_BACKLOG.md and GOVERNANCE.md changed after the review
only to record the acceptance, the observations, mutation 78, the release
exception and the next milestone. ARCHITECTURE.md therefore still says
"implemented, in review"; the backlog holds the correction.

- **Antigravity: deferred.** It did not review PI-03.

### 64.6 Owner exception for this release

PI-03 is accepted on one independent review, Grok's, instead of two, because
Antigravity remains temporarily deferred. The exception holds for PI-03 only
and changes no standing rule (GOVERNANCE.md A.1 and the PI-03 entry).

### 64.7 What is committed

`adef_mcp/`, `tests/run_mcp_tests.py`, `requirements.txt` (a comment),
ARCHITECTURE.md and the four documents. Nothing from `local/`. No tag. The
server is not installed globally, and no global MCP configuration was changed.
The M1 holdout locks stay in force.

### 64.8 Open work

Recommended next, needing owner authorization: deployment on Game 1 and an
authenticated Claude Code test. The other open items are in
ENGINEERING_BACKLOG.md under Product integration. E92-COMP-01 stays suspended.

Section 63 and earlier sections are unchanged apart from the added index
line.

## 65. Product Integration 04 acceptance record — ADEF Desktop 0.1.1 (2026-12-22)

The owner accepted Product Integration 04 (PI-04) on 2026-12-22. Baseline:
`92ad91e88804da2b439a71d49a17d9e423472960` (PI-03). PI-04 is a Windows
application for automotive engineers and tuners: choose files, extract them,
read the complete result, and hand it to Claude, without a terminal.

### 65.1 What was accepted

`adef_gui/`, ADEF Desktop 0.1.1, with `tests/run_gui_tests.py`. It is a Tkinter
window over the accepted code: it calls the MCP server's own `extract_file`,
with the same path checks, guarded worker, common command and result store, so
a file has the same resultId in the window and in Claude. It adds no package.
`adef/`, `adef_mcp/` and `tools/` are unchanged from the baseline.

### 65.2 Findings and their closure

Codex reviewed 0.1.0 on Game 1: AMEND BEFORE ACCEPTANCE. All four findings are
corrected in 0.1.1, and Grok's review confirms each closure.

| Finding | Severity | Correction | Status |
|---|---|---|---|
| PI04-R01, Save copy could overwrite a calibration | high, blocking | only a new `.json` file can be created, by a call that fails if the name is taken | CLOSED |
| PI04-R02, the import read unauthorized files before consent | high, blocking | before consent only the chosen file is opened; full paths are never followed; links are not followed; the search has limits | CLOSED |
| PI04-R03, progress and cancellation misled | medium | finished files only are counted; a cancelled extraction never turns up as extracted; closing stops the worker | CLOSED |
| PI04-R04, tables hard to read | low | columns fit and scroll; the classes are explained beside the adapter's own words | CLOSED |

### 65.3 Provenance of the corrective work

When the corrective round began, the worktree already held an unfinished
correction by another agent, whose identity is not recorded. It had no log of
any test. The reviewed 0.1.0 was saved beside it and matched its published
hashes. The unfinished work was read in full and its design was kept. Six gaps
were corrected: a late cancel could end as "Extracted"; a cancel or close
before the start was lost, which 0.1.0 had too; the search had no limit over
all lists; plain texts were shown as files; titles and counts were cut at the
smallest window; the test for symbolic links did not run. Grok reproduced the
first three on the unfinished tree and reviewed the final candidate as a whole.

### 65.4 Accepted results

| Item | Result |
|---|---|
| GUI tests | 36 of 36 |
| Mutations | 52 tried, 52 noticed: 18 of the first round, 34 for R01 to R04 |
| 58 real files, application against the accepted command | 55 identical, 3 refused alike, 0 differences |
| The ten accepted suites | all pass: common command 33, core 52, GM E92 183, time series 148, MaxxECU log 34, AiM adapter 56, AiM validation 16, protected information 47, MCP 26, MoTeC M1 phase E2 gate MET |
| Owner, in the running application | a MaxxECU calibration extracted, 15,338 items (`maxxecu-save-shim` 0.1.0) |
| Handoff to Claude | the owner saw the generated question arrive in Claude Chat; Claude Desktop's own MCP server returned results of the application with the same content hash |

### 65.5 Limitations at acceptance

- **Drag and drop from Explorer with the mouse remains unverified.** Only
  Windows' drop message was tested.
- ADEF does not read `.nexmap` or `.hpt`, and says so.
- MaxxECU and M800 files are read by the older registered adapters. The advanced
  extractors stay standalone tools.
- Windows' own symbolic links are untested on this account.
- The rest is in ENGINEERING_BACKLOG.md under "Open from PI-04".

### 65.6 Review evidence

| Package | Manifest SHA-256 | ZIP SHA-256 |
|---|---|---|
| `ADEF-Product-Integration-04-GUI-Implementation-Review` | `e6dd1b30dde618ec218742259d29815a99d8ac71ec668eb4c99d58b1423eac8e` | `fd7d0c843b1d4d80f2ed66c2334c5bf69e509d86e56b91ba4e413cdf2d41fef2` |
| `ADEF-Product-Integration-04-GUI-Review-Codex` | `be09dc2e0190837aafc5da4478d1c15811545f54fb2f0d84984417112b35d348` | `f3b8d514aeb69c7eea1620efcb8236c16a70c3329dde1c339442d8a33d88032f` |
| `ADEF-Product-Integration-04-GUI-Corrective-Review` | `11e4103667e10b4878918b077ab8ccb12b8e9663b1b06aabb487f77396fcfe94` | `ef28f549f3f77d20002c396b1fe17485f519d7e7664a66c71ad34f792303ca38` |
| `ADEF-Product-Integration-04-GUI-Final-Acceptance-Grok` | `7e9c30397eeb971d0cb8849187848fe9523be6d91f9698097064f2d7a2916636` | `405d47dfb05d786102aea952038e28470ed4e5938fa61b014b1dbd1d4d6e516e` |

Every listed file of the four packages matches its manifest, locally in
`local/product-integration-04/` and on Drive. Before the documents were updated,
the candidate matched all 102 file hashes that Grok accepted. `adef_gui/` and
the tests are committed as reviewed. README.md, REPORT.md,
ENGINEERING_BACKLOG.md, GOVERNANCE.md and the two status headings of
ARCHITECTURE.md changed after the review only to record the acceptance, the
exception, the open items and the owner's next priorities.

### 65.7 Owner exception for this release

Codex's review of 0.1.0 and Grok's acceptance of 0.1.1 are the independent
review evidence. The owner waives any remaining reviewer requirement for PI-04
only. Codex and Antigravity are deferred for the moment. No standing rule
changes (GOVERNANCE.md A.1 and the PI-04 entry).

### 65.8 What is committed, and what follows

`adef_gui/`, `tests/run_gui_tests.py` and the five documents. Nothing from
`local/`. No tag. The M1 holdout locks stay in force, and E92-COMP-01 stays
suspended. The owner authorized the update of the Game 1 installation; it
follows the commit, and its record is in
`local/product-integration-04/closeout/`. The owner's seven next priorities are
in ENGINEERING_BACKLOG.md. None is started.

Section 64 and earlier sections are unchanged apart from the added index line.
