# ADEF-E1 — results note

**Status: implemented and run. This is a measured report, not a proposal.**
Date: 2026-12-06. Workspace: `C:\Users\hadal\Documents\ADEF` — a new, independent
folder. Garage (`hadlian/Garage`, GitHub, commit `c10fcb1`) and AEL
(`hadlian/Automotive-Engineering-Lab`) were not touched: Garage was read via a
local, read-only `git clone --depth 1` into `vendor/garage-snapshot/`
(`git status` there is clean; nothing was committed or pushed). AEL was not
opened at all — this slice leverages Garage's parsers only, per the proposal.

## 1. What was built

```
ADEF/
  vendor/garage-snapshot/     read-only clone of hadlian/Garage @ c10fcb1
  adef/core/envelope.py       canonical item, deterministic encoding, coverage math (134 lines)
  adef/core/registry.py       adapter registration, nothing manufacturer-specific (41 lines)
  adef/adapters/              5 shims, ~500 lines total (see below)
  adef/consumer.py            reads canonical content + run metadata only (26 lines)
  adef/run_slice.py           orchestrator: runs every adapter on every target file
  tests/run_tests.py          T1-T12, measured, printed below (438 lines)
  fixtures/sample.synthwidget the one non-real, invented input (synthetic adapter)
  out/                        26 canonical JSON envelopes + a run-log manifest
```

Core (`envelope.py` + `registry.py`) is 175 lines and contains no manufacturer,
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

## 3. Measured test results (T1-T12)

All 12 pass, after two real bugs were found and fixed during this exercise
(not before — see section 5). Numbers below are from the actual run
(`python tests/run_tests.py`), not estimates.

| # | Result | Measured |
| --- | --- | --- |
| T1 | PASS | all 5 Garage suites unchanged: 178/55/37/15/270 |
| T2 | PASS | 25 source files hashed before+after; 0 changed |
| T3 | PASS | 0 forbidden tokens in core (word-boundary check); core byte-hash identical across 1/2/3/4/5-adapter combinations |
| T4 | PASS | identical content hash across 3 runs x 3 adapters; identical per-file hash across 2 processing orders, 20 files |
| T5 | PASS | **41,246** numeric items checked item-by-item against the parser's own in-memory value; 0 mismatches, 100.000% exact |
| T6 | PASS (two different claims — see §4) | structural: 20/20 files read 8/8 tables with 0 warnings. Accuracy: 6 screenshot-pinned values across the 3 files that actually have a screenshot anchor (baseline, factory, 4.0-litre) match exactly |
| T7 | PASS | 43,188/73,728 bytes = 58.58% (schema declares 58.6%, rounds equal); 25 conflicts_anchor records excluded; 0 of them promoted into an extracted item |
| T8 | PASS | settings 9,699/9,699 and 8,918/8,918; tables 279/279 and 271/271 — independent XML element count equals the parser's own count exactly, both files, 0 divergence |
| T9 | PASS | enumerations/scalars/tables extracted = declared = (14, 38, 257); catalog has 309 rows, 0 bound by position |
| T10 | PASS | 0 of 25 files under `out/` — canonical JSON, `manifest.json`, and output filenames alike — contain the MaxxECU unit serial, a personal name, or any source filename. This was not true on the first build; see §6 |
| T11 | PASS | canonical settings diff (2023→2024 MaxxECU) = +1,274 / −493 / ~160, exactly matching an independent diff computed straight off the raw XML text, bypassing the parser's own value coercion |
| T12 | PASS | 25/25 files produce a working consumer view (what/how-sure/what's-missing) from canonical content + run metadata alone |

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

- `run_slice.py` (all 25 files, all 5 adapters): **0.74 s** wall time.
- `tests/run_tests.py` (12 tests, including re-running Garage's 5 suites as
  subprocesses and a 20-file double-order repeatability sweep): **2.93 s**.
- Canonical JSON output: 26 files, **12 MB** total. Expansion ratio: `.e35`
  (73,728 bytes binary) → ~377 KB canonical JSON (~5.1x, driven by 575
  schema-record blocks at cell granularity). MaxxECU (786–848 KB XML) →
  2.06–2.18 MB canonical JSON (~2.6x, driven by cell-level items for up to
  279 tables and ~9,700 named settings per file).
- Core itself: 175 lines. All 5 adapters: ~500 lines. Whole slice including
  the test harness: 1,222 lines.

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
- No specification was changed. ADEF-A/B/C remain v0.1 drafts, untouched.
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

## 11. Reproduce

```
cd C:\Users\hadal\Documents\ADEF
python -I adef/run_slice.py     # writes out/<adapter>/*.json + out/manifest.json
python -I tests/run_tests.py    # T1-T12, prints every measured number
```
