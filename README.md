# ADEF — manufacturer-blind automotive data extraction

A manufacturer-blind core, plus thin shims over three existing,
**unmodified** `hadlian/Garage` parsers (MoTeC M800 `.e35`, MaxxECU
`.MaxxECU-save`, HP Tuners `.htt`) and one optional fourth (MoTeC PDM
`.pdm`), run against real, committed automotive files to produce canonical,
privacy-clean, honestly-partial extraction results with measured coverage
and accuracy. A fifth, synthetic adapter (invented, non-automotive format)
demonstrates that the core needs zero changes to add a format it has never
seen. A sixth adapter (E2) reads tables out of Haltech NSP itself —
application-driven, not a file parser — via a clipboard-copy command this
project found and verified, cell-for-cell, against Garage's own evidence. A
seventh adapter (E2.3 continuation) reads scalar/enum/checkbox settings
fields off the same live NSP session via Windows UI Automation, no
clipboard step at all.

**Status: E1 implemented and measured; E1.1 corrected and re-measured; E2
in progress; E2.4 (full Maserati calibration extraction) under way. The
Fuel Tuning subtree's own navigation tree is fully enumerated (30 leaves —
24 visible + 6 found only via the tree's own search box, 6 group nodes —
confirmed by live expansion, not assumed) and 30/30 (100%) of those
identified leaf *pages* have captured evidence — 28 tables via the
clipboard adapter plus 2 scalar/enum/checkbox pages via UI Automation (a
3rd scalar page, the Lambda Corrections group page itself, is also
captured). This 30/30 is coverage of the leaf pages this project has found
and enumerated, not a claim that every individual configuration field on
every page has been extracted and verified — composite/grid-shaped
controls (e.g. Engine Configuration's bank-assignment ComboBoxes) are a
known case where a page's own capture can still mislabel some of its
sub-fields (REPORT.md §19.2). Base Ignition Angle was found to belong to a
separate Ignition Tuning subtree, not Fuel Tuning (REPORT.md §17.2), and is
no longer counted here. E2.4 has now captured and reconciled every
originally-prioritised subtree — Ignition Tuning, Engine Configuration,
Sensors, Engine Functions, Vehicle Functions, Electrical, Transmission,
and the remaining configuration/CAN pages (Vehicle Information, Generics,
Haltech CAN System, OBDII CAN System, Datalog — REPORT.md §18–§24) — plus
discovered several genuinely hidden pages Garage's own evidence never
documented (six per-injector Dead Time pages, a Fuel Tuning "Stage 2"
injector-staging page absent from the visible nav tree entirely, and
Engine Functions' Decel). 50 of the 68 captured tables (74%) are
independently corroborated against a second, independent Garage source
(human-read OLD-method evidence plus `nsp-functions.json`'s F4 function
list, shape + implied-divide_by identity proof, 0 mismatches throughout —
REPORT.md §17.1/§17.6/§18.4/§19.3/§20.3/§21/§23), 8 of those also via
Garage's own unlocked map.xml (exact-integer); separately, every scalar
value captured on Vehicle Information/Generics/Haltech CAN System/OBDII
CAN System/Datalog matches a newly-used, independent Garage source
exactly, 0 discrepancies (REPORT.md §24.1 — a direct value comparison, the
right check for scalar settings rather than the table reconciler's
divide_by discipline). Not yet tagged complete: 9 newly-discovered tables
with no Garage documentation at all to reconcile against, plus 5 tables
genuinely all-zero on both independent sources (no ratio derivable) and 4
resolved to a path only, not a cell-level check (REPORT.md §17.6/§20.3).
Electrical's own scalar pages are captured but not yet cross-checked
against any second source at all (Garage documents no evidence for that
subtree). Still open: Generics' 21 hidden child pages and Sensors' own
Filter/Diagnostics sub-pages were deliberately left to Garage's own
already-thorough evidence rather than re-captured (REPORT.md §24.1/§19.4),
and E2.5 (a second vehicle, cross-model) has not been attempted.**
**E2.5 is now under way: the Haltech adapters generalize to a second
vehicle/ECU/firmware (FP Miata, Elite 1000 V3.01.2) with zero code change**
— only a new, car-named manifest under `local/haltech-nsp/fp-miata/`
(REPORT.md §25.1). 11 axis tables (including Base Fuel 19×21 and Base
Ignition Angle 19×20 — genuinely different shapes from Maserati's
19×16/19×22) and a 74-field Sensors-overview scalar page are captured;
since this car has no unlocked map.xml at all (deleted, not in the pinned
Garage snapshot), the adapter honestly reports no exact-integer
verification claim (`{"scope": "none-supplied"}`) rather than fabricating
one. `tools/reconcile_garage_evidence.py`'s former Maserati-only hardcoding
(fixed paths, fixed `NAME_MAP`) is now a per-car JSON config file under
`tools/reconcile_configs/` (REPORT.md §25.4/§25.12) — a third car needs
only its own config file plus its own evidence, no Python edit — re-
verified to reproduce Maserati's exact pre-refactor numbers,
then improved further: both cars' legacy `.nsptables` entries for their
NEW-method tables turned out to carry a real, independently-transcribed
cell-data file, not just a path (§25.10) — Maserati is now **53 confirmed**
(was 50). `table_known_conversion` (a generic check that reuses an
already-established Haltech conversion rule rather than fitting one to
the data being checked — REPORT.md §25.4/§25.6) now also covers 5 of
those newly-upgraded tables.
**A priority-1 subtree sweep (REPORT.md §25.13) then captured 12 more FP
Miata tables live from NSP — the whole Ignition Tuning tree (previously
uncaptured for this car), the Fuel Tuning remainder, and two more
Sensors tables — taking FP Miata to 23 total tables, 22 confirmed, 0
path-only, 0 mismatch, 0 no-ground-truth** (was 10/0/1/0/0 after §25.10).
**A second sweep (REPORT.md §25.20) then captured a representative 14
tables across the previously entirely-uncaptured Engine Functions
subtree, all 5 of Vehicle Functions (completing that subtree), and two
more Engine Configuration single-cell settings — taking FP Miata to 47
total tables, 41 confirmed, 0 path-only, 3 inconclusive, 0 mismatch, 3
no-ground-truth.** FP Miata's `INCONCLUSIVE` entries (Transient Throttle
Ignition Correction, plus two new ones this round — Idle Control
Proportional Gain and Knock Control Bank 1 Long Term Trim) are all
genuinely all-zero on both independent sources, which cannot determine a
scaling factor either way (§25.10/§25.17/§25.20), not unresolved. **A Fuel
Tuning Stage 2 subtree was found live in NSP that is confirmed absent
from every Garage FP Miata source file** (§25.14) — concrete evidence,
not an assumption, that Garage's own inventory is not exhaustive,
mirroring Maserati's own Stage 2 discovery in E2.4 — **and was captured
this round as new evidence Garage does not have** (§25.22; all-zero,
consistent with this car's own "Number Of Stages: 1" setting), left
deliberately unmapped (the 3 no-ground-truth entries above) rather than
compared against anything that doesn't exist. (Three other live pages
found while searching, Nitrous Controller 1/Boost Control Corrections/EVAP
Coolant Temp Correction, plus this round's Cam Control, were checked
against `nsp-functions.json` and turned out to already be honestly
documented there as disabled functions, not a gap.) **ListBox extraction
is now implemented and independently verified** (§25.21): read against
NSP's live Datalog page, it reproduced Garage's own hand-transcribed
8-channel list exactly, word-for-word. **A read-only pre-click focus/
safety check (`Confirm-NspFocus.ps1`, §25.19)** now guards every live
navigation against both of this project's own capture-tooling incidents
(a stray second NSP instance stealing focus; a composite overview page
that toggles state on a click meant only to navigate). The remaining
~13 Engine Functions tables (same already-proven shapes), Generics,
Haltech CAN System, OBDII CAN System and Datalog beyond its channel lists
(settings/wiring-only — no numeric table data there, confirmed by
checking) remain open for FP Miata. (Electrical and CAN were re-checked
live this round and ARE genuinely settings-only — but Transmission was
NOT: five real calibration tables existed under its own `Function:`
child pages that neither Garage's transcription nor this project's
earlier analytical pass had found — §25.27. Don't read "settings/
wiring-only" as a safe assumption for an unchecked subtree; it is a
per-subtree finding, re-verified live each time, not a rule.) A
structured Elite 750 vs. Elite 1000
comparison is in §25.16. A concrete REA/Ghidra/Antigravity research
question list, grounded in this project's own actual unresolved gaps, is
in §25.18 — the actual handoff document is
**[ANTIGRAVITY_RESEARCH_PROMPT.md](ANTIGRAVITY_RESEARCH_PROMPT.md)**
(§25.24), delivered this round for the owner's own separate use.
**ListBox extraction is now production-quality, not just a verified
diagnostic** (§25.25): `-OutFile`/active-page verification, a canonical
`haltech_nsp_listbox_snapshot` format, a new Python adapter, and two new
regression tests (T21/T22). Group labelling is an explicitly-marked
position-based heuristic (NSP exposes no "Available Channels"/"Channels in
Group N" header text to UI Automation), cross-checked against each
group's own on-screen counter — a cross-check that itself caught and fixed
a real false-match bug this round. **The focus/overview-page safety checks
are now inlined directly into `Capture-NspTable.ps1` and
`Capture-NspScalarPage.ps1` themselves** (§25.26), not left to a separate
diagnostic an operator could forget to run. **A live spot-check of
Electrical/Transmission/CAN/remaining Sensors (§25.27) found Garage's own
inventory was not exhaustive for Transmission after all**: 5 genuine,
previously-uncaptured calibration tables exist under Transmission
Control's own child pages, taking FP Miata to **41 confirmed, 0
path-only, 3 inconclusive, 0 mismatch, 8 no-ground-truth**; Electrical and
CAN were re-confirmed genuinely settings-only. Three further
composite-control shapes (a dynamic condition-builder page, a grid of
ComboBoxes, button-triggered calibration controls) were found and
documented, not yet captured (§25.28). The instruction's five measurement
terms (captured/corroborated/exactly verified/inconclusive/unverified) are
now explicitly mapped onto this project's existing mechanisms (§25.29) —
FP Miata's own 41 "confirmed" tables are corroborated (ratio-consistent
against Garage's transcription), never exactly verified (cell-for-cell
against a binary map.xml, a tier only Maserati can reach, having an
unlocked map). E2 is not tagged complete.**
**A parallel reverse-engineering research track (Antigravity's R001) was
independently evaluated, not assumed** (§27): its headline claims were
reproduced directly on this machine (258/258 Maserati tables, 68/68
clipboard cross-check), one assigned discrepancy was resolved (a
"4×6 vs. 4×8" dimension question turned out to be active-vs-maximum axis
size, not a contradiction), and the EULA was read directly rather than
taken on the research report's paraphrase. **A fourth, definition-driven
Haltech adapter (R002-A, §28) now exists as a genuine production adapter**
— `adef/adapters/haltech_definition_adapter.py`, with its own regression
tests (T23 synthetic, T24 real-Maserati) — that reproduces the same
258-table/142-function/49-unique/19-ambiguous result through ADEF's own
code, and independently confirmed Haltech's channel `DataId`s are global
(channel `384` reused by 96 different tables, `224` by 48), not per-table
as the original table adapter's docstring claimed. Nothing Haltech-
proprietary is bundled anywhere in this repository; the new adapter's own
module docstring explains why that boundary does not depend merely on
keeping files out of Git. **A follow-up research round (R002-B, §29)
closed FP Miata's value-level gap**: a new, externally-produced
`map_entries` companion reads the original `.nexmap` directly (no
unlocked `map.xml` needed), reaching 334/334 tables, 161/161 function
enablers and 52/52 clipboard-capture exact matches for FP Miata too —
including a real bug (3 `FixedValue`-locked transmission-table axes)
found and fixed along the way. `EnableOn` evaluation was generalized to a
full AND/OR/NOT tree, with its real coverage limit measured and reported
rather than assumed complete (an initial ~14–17% of tables fully
resolved, against the external tool's own claimed 100%), and the adapter
now refuses any tuner-protected map unconditionally. **A third round
(R002-C, §30) found and fixed the root cause of that ~14–17% figure**: a
schema-generator bug, not a fundamental limit — most "unresolved"
conditions were simply never attempted. A generic arithmetic/comparison/
ternary/indexed-reference grammar, cross-validated leaf-by-leaf against
the external tool's own evaluator over every real table on both cars
(0 disagreements, 0 parse failures), now resolves **every** EnableOn
condition on both cars to a definite True/False — verified through ADEF's
own adapter code, not just the cross-validation script. That round also
applied the previously-deferred pressure-axis and channel-identity
corrections to the legacy clipboard adapter, surfaced table padding
semantics, added an optional firmware/car provenance cross-check between
a schema and its map data (refusing outright on a detected mismatch), and
sharpened the definition-identity-vs-ambiguous-value-match distinction
with named candidate DataIds. Production-distribution licensing remains
an explicitly open question (§29.6), not resolved by any research round.
**An independent ChatGPT engineering review of that committed state
(baseline `f296285`) raised eight findings (E2.6, §31), all investigated
and corrected**: completeness accounting now requires a full, byte-complete
read before counting a value as extracted, not merely a present DataId;
axis enablement is tri-state (confirmed enabled/disabled vs. genuinely
undetermined, no longer conflated); the provider contract gained explicit
provenance fields with an honest `verification.provenance` block (a
matching firmware identifier is stated as proof the two files agree with
each other, never as proof of original calibration identity); three
latent conditional-evaluator gaps (unknown group operators, a ternary
missing its condition, a type-less element guessing its width) were closed,
none of which had affected either car's proven result; the validation
cross-check now shares one implementation with `extract()` itself and
gained an axis-channel comparison (one FP Miata capture newly
disambiguated); a `TableUnits`-code comparison was tried and left unused
after being shown, on real data, to disagree with the schema's own
`unit_type` on every genuine match; a capture's on-disk filename was
removed from canonical output, and a real direct-vs-orchestrated identity
inconsistency in `run()` was fixed; and `is_protected` must now be an
explicit boolean — a missing one previously defaulted to "unprotected".
**A second independent ChatGPT review of that correction commit
(E2 final closure, §32) asked for five further, narrowly scoped fixes,
again with no additional Haltech research**: a table whose active
row/column count was genuinely substituted (never confirmed) is no longer
reported as a complete value extraction, even though its raw bytes at
maximum size are still preserved, not dropped — the real-data effect was
confined to 5 tables under T24's own older, deliberately-untouched v1
Maserati schema (now honestly 253/258 tables extracted, corrected from an
incorrect 258/258); a validation manifest's own on-disk filename no
longer appears in canonical output, and a detected email/VIN-shaped
pattern is now redacted in the emitted value itself, not merely warned
about while left unchanged; T26/T27 now explicitly report "NOT VERIFIED"
rather than falsely claiming per-DataId agreement when the external
reference evidence is simply absent from a machine; and the TableUnits
discrepancy above is now recorded as an **unresolved** conditional-unit
interpretation question — this project's own earlier work already shows
a single `unit_type` code maps to multiple variants and that other
Haltech identifiers are dynamically reassigned via `CondProperties`, so
the mismatch does not by itself prove a different numbering scheme, and
E2.6's own "REJECTED" wording overstated what its evidence had shown.
**E2 is now closed as a validated engineering research milestone with
documented limitations, tagged `v0.2.1-e2`.** This is not a finished
framework. See **[REPORT.md](REPORT.md)** for the full account —
what was built, what 50 measured tests (T1–T28, plus twenty-two
negative/mutation tests N1–N22) show, real bugs found and fixed along the
way, places an engineering proposal's own "observed" facts didn't hold up
under checking, and what was deliberately not attempted yet (time-series
logs, further specification work — see
**[ENGINEERING_BACKLOG.md](ENGINEERING_BACKLOG.md)**). The next
engineering objective is **E3 — AiM and MaxxECU time-series extraction**.

**E3 has started with one accepted, independently-reviewed correction**
(REPORT.md §33): the canonical core's `"complete"` extraction status
previously required only zero `unknown` against a known `expected`
denominator, never actually checking that a level's `extracted` count
equalled `expected` — a level could silently undercount (or overcount)
against its own declared denominator and still read `"complete"`. Fixed
generically in `adef/core/envelope.py::_extraction_status()`, per level
rather than on totals summed across levels (closing an equal-and-opposite
case an aggregate comparison would have missed), independently tested
(N23), and verified not to change any currently-registered adapter's
result. **Full suite: 51/51 passing, 0 skipped.** No time-series adapter
or storage layer exists in this repository yet — a proposed architecture
for that is under separate, ongoing independent review and is not part of
this commit. Haltech development was not reopened.

**E3.2's generic time-series primitives (`adef/core/timeseries.py`) are
implemented and independently ACCEPTED WITH DOCUMENTED LIMITATIONS**
(REPORT.md §36), after three independent corrective review rounds
(ChatGPT, then Grok Code twice — a broad second pass, then a targeted
negative-probe third pass), all addressed: binding of all manifest
sample metadata to the envelope (not only file+hash), persisted-count
reconciliation against the envelope's own claimed extraction, numeric
tokens checked against the canonical serializer, physical-file identity
(including hard links, via `(st_dev, st_ino)`, not just path spelling)
for duplicate-file detection, mandatory per-channel clock identity with
"unknown" remaining explicitly representable, an optional validated
generic-metadata vocabulary, a dataset file-inventory check, an
unambiguous (falsy-on-failure) publication-result contract, independent
structural-completeness vs. value-quality reporting (non-finite values
their own category), mandatory coverage/extraction-status structure
before publication with both internally cross-checked, channel-count
reconciliation, structured handling of an unhashable channel identifier,
and canonical LF record termination enforced. **Combined suite: 115/115
passing** (63/63 time-series + 52/52 existing); the independent reviewer
separately ran 62/62 applicable tests on Linux (T25's Windows-junction
check excluded there, falling back on any platform that cannot create
one) plus its own symbolic-link containment probe. Three narrow
defensive-validation gaps (an empty `coverage.samples` dict, integer
channel metadata, a boolean `embeddedCalibration` — each an uncaught
exception, never an invalid publication) are recorded as E3.3 backlog
items, not reopened here. No AiM or MaxxECU adapter exists or is
authorized.

`hadlian/Garage` and `hadlian/Automotive-Engineering-Lab` (AEL) are separate
repositories and were not modified by this work.

## Layout

```
adef/core/        envelope.py, registry.py — no manufacturer or format name
                   anywhere (mechanically checked, see REPORT.md T3)
adef/adapters/     9 shims: motec_e35, maxxecu, hp_tuners_htt, motec_pdm, a
                   synthetic fifth, haltech_nsp (E2: application-driven,
                   reads a clipboard-copy format, not a file parser),
                   haltech_nsp_scalar (E2.3 continuation: application-driven,
                   reads scalar/enum/checkbox fields via UI Automation, no
                   clipboard step), haltech_nsp_listbox (E2.5: application-
                   driven, reads Datalog channel-selection lists via UI
                   Automation, no clipboard step) and haltech_definition
                   (R002-A/R002-B: definition-driven - reads an externally-
                   supplied, never-bundled schema + either an unlocked
                   calibration XML or a generic externally-decoded
                   map_entries JSON, instead of NSP's live UI; REPORT.md
                   §28/§29)
adef/consumer.py   reads only canonical content + run metadata
adef/run_slice.py  orchestrator: dispatches every target file through the
                   generic adapter registry, no per-manufacturer branching
tests/run_tests.py T1-T28 + N1-N22, measured and printed, no framework
tools/haltech_nsp_capture/  repository-controlled PowerShell scripts that
                   drive the live, offline NSP session via UI Automation +
                   Win32 (bring the window forward, read the active page,
                   fill the tree's search box, capture a table via
                   right-click + clipboard with freshness/identity checks,
                   capture a scalar page) — see REPORT.md §16.1/§17.7 and
                   the "Haltech NSP evidence" section below
tools/reconcile_garage_evidence.py  cross-checks ADEF's captured tables
                   against Garage's own independent OLD-method evidence
                   (shape + implied divide_by, not a name alias) for
                   whichever car is named — per-car config lives in
                   tools/reconcile_configs/<car>.json, not hardcoded here
                   (REPORT.md §25.4/§25.12); run by T17 (Maserati) and T20
                   (FP Miata)
tools/reconcile_configs/  per-car reconciliation config (which Garage
                   source files to load, legacy .nsptables filename,
                   captured-name -> Garage-name mapping) — adding a car
                   needs only a new file here plus its own evidence under
                   local/haltech-nsp/<car>/, never a Python change
fixtures/          one invented, non-automotive fixture for the synthetic
                   adapter; four invented, non-sensitive Haltech NSP fixtures
                   (fixtures/haltech_nsp_synthetic/ for T14,
                   fixtures/haltech_nsp_scalar_synthetic/ for T16,
                   fixtures/haltech_nsp_listbox_synthetic/ for T22,
                   fixtures/haltech_definition_synthetic/ for T23 - no real
                   Haltech DataIds or table names anywhere in it)
local/             real, application-captured evidence (Haltech NSP
                   clipboard copies and scalar-page snapshots) — git-ignored,
                   machine-local; see below
REPORT.md          the results note — read this first
ENGINEERING_BACKLOG.md  open questions, deferred E2 objectives, next experiments
```

This repository does **not** include: a clone of Garage, any real automotive
source file, or any generated output derived from one. Those stay local —
see "Running it" below.

## Dependencies

Python 3.11+ (developed and run against 3.13), standard library only. No
`pip install` is needed — `requirements.txt` is present and intentionally
empty, documenting that fact rather than omitting it.

## Running it

This repo is the implementation only; it does not vendor Garage or any car
data. To reproduce the results in REPORT.md:

```
git clone https://github.com/hadlian/Garage.git vendor/garage-snapshot
cd vendor/garage-snapshot && git checkout c10fcb13383a873ff591b8ab302998dc2facc661
cd ../..
python -I adef/run_slice.py     # -> out/<adapter>/<sha256-prefix>.json
python -I tests/run_tests.py    # T1-T28 + N1-N22
```

`vendor/garage-snapshot/` and `out/` are git-ignored: the first because it is
someone else's repository checked out locally, not this project's code; the
second because its contents are derived from real, private automotive files
(the car's own tune and configuration data) and from the privacy design this
slice tests (REPORT.md §6) — regenerating it locally, instead of shipping it,
is the point.

### Haltech NSP evidence (E2 / E2.3, optional)

Three of the four Haltech adapters (`adef/adapters/haltech_nsp_adapter.py`,
the clipboard-table shim; `adef/adapters/haltech_nsp_scalar_adapter.py`,
the UI-Automation scalar/enum/checkbox shim; `adef/adapters/
haltech_nsp_listbox_adapter.py`, the Datalog channel-list shim) need real
evidence captured against a live NSP session, which is not a Garage file
and is not shipped here — see REPORT.md's Haltech NSP sections for why,
and `local/.gitignore` in spirit with `vendor/` and `out/`. The fourth
(`adef/adapters/haltech_definition_adapter.py`, R002-A/R002-B, §28/§29)
instead needs an externally-supplied schema + unit-type JSON this project
never ships at all, plus either an unlocked calibration XML or a generic
externally-decoded map-entries JSON — see "Definition-driven Haltech
evidence" below. `tests/run_tests.py`'s T13/T15/T17/T24/T25 (Maserati and
FP Miata definition-driven) and T18/T19/T20/T21 (FP Miata, E2.5), plus
`run_slice.py` itself, all skip the real-evidence path gracefully if
absent (reported SKIPPED, not a failure, on a machine that has not
captured anything, car by car) — T14/T16/T22/T23 exercise the same four
adapters unconditionally against committed,
invented, non-sensitive fixtures (`fixtures/haltech_nsp_synthetic/`,
`fixtures/haltech_nsp_scalar_synthetic/`, `fixtures/
haltech_nsp_listbox_synthetic/`, `fixtures/haltech_definition_synthetic/`),
so all four adapters' own correctness is still checked on every machine.

**Recreating it uses `tools/haltech_nsp_capture/`, not manual copy/paste**
(superseding this project's earlier, purely-manual instructions — see
REPORT.md §16.1 for why the manual method doesn't scale past a handful of
tables). In Haltech NSP, open `vendor/garage-snapshot/cars/
maserati-biturbo/source/dyno run.e750-3-07-1.nexmap` as a working copy,
offline (no ECU connected). The nav tree's own search/filter box is the
most reliable way to reach a page (REPORT.md §15.1) — there is no
UI-Automation `Tree` control to drive directly, confirmed three independent
ways (REPORT.md §15.3, §17.7), so selecting the right leaf among the
filtered results is still a manual, interactive step; everything else,
including filling the search box itself, is scripted:

```powershell
# find NSP's process id first, e.g.:
Get-Process NSP | Select-Object Id, MainWindowTitle

# fill the tree's search box via UI Automation (no guessed pixel coordinate):
powershell -File tools\haltech_nsp_capture\Search-NspTree.ps1 `
    -ProcessId <pid> -Query "Generic 1"
# then click the one desired leaf among the filtered results

# a table page (right-click + "Copy Entire Table", clipboard-freshness and
# active-page checked together):
powershell -File tools\haltech_nsp_capture\Capture-NspTable.ps1 `
    -ProcessId <pid> -ExpectedPageSubstring "Fuel Tuning - <path>" `
    -OutFile local\haltech-nsp\maserati\<name>.copytable.txt

# a scalar/enum/checkbox page (no clipboard step at all):
powershell -File tools\haltech_nsp_capture\Capture-NspScalarPage.ps1 `
    -ProcessId <pid> -ExpectedPageSubstring "Fuel Tuning - <path>" `
    -OutFile local\haltech-nsp\maserati\<name>.scalarpage.json
```

Add the new file's name to the relevant manifest
(`local/haltech-nsp/maserati/maserati.nsp-axis-table-copies.json` or
`maserati.nsp-scalar-pages.json`) under `"tables"`/`"pages"`. A single-row
table's copy has no `AxisChannel1:` section at all, and a true single-value
page copied as a 1x1 "table" has neither `AxisChannel1:` nor
`AxisChannel2:` — both are expected, not capture errors (REPORT.md §15.4,
§16.4). Both table manifests already point at Garage's existing
`map-ids.json`/`map.xml`/`.nsptables` for this car for unit resolution and
independent cell-for-cell verification against map-ids.json/map.xml, and
`tools/reconcile_garage_evidence.py` cross-checks against a second,
independent Garage source (human-read OLD-method evidence) using shape +
implied divide_by as the identity proof, not a name alias (REPORT.md
§17.1/§17.5–§17.6 explain which of the 28 currently-captured tables each
method covers, and why).

### Definition-driven Haltech evidence (R002-A/R002-B/R002-C/E2.6/E2 final closure, optional)

`adef/adapters/haltech_definition_adapter.py` needs a
`local/haltech-nsp/<car>/<car>.nsp-definition-extraction.json` manifest
pointing at a few things, **none of them shipped with ADEF and none of
them to be committed** (the adapter's own module docstring is the full,
authoritative contract — this is a pointer to it, not a restatement):

1. `schema_metadata` — a JSON file in this project's own documented
   `adef_haltech_definition_schema` shape (table identities, dimensions,
   axes, `EnableOn` conditions — the v1 single-OR-block shape, the v2
   narrow AND/OR/NOT tree shape (§29.4), or the v3 generalized
   ValueNode/BoolNode grammar (§30.2–30.3: arithmetic, bitwise, shift,
   ternary, indexed element references — proven to resolve every
   EnableOn condition on both tested cars) — and function enablers).
   `schema_version` must be `1`, `2`, or `3` — any other value is refused
   (E2.6 F08, §31.8). An optional `"source_hdef_md5"` field (§30.8) names
   the `.hdef` this schema came from, for the provenance cross-check
   below; optional `"provider_id"`/`"provider_version"`/
   `"extraction_method"` fields (E2.6 F03, §31.3) are surfaced verbatim in
   this run's `verification.provenance` block. ADEF does not produce this
   file itself; it is something a user generates with their own,
   separately-scoped reverse-engineering tooling against a locally-held
   `.hdef` file, then points this manifest at.
2. `unit_types` — a JSON file in the `adef_haltech_unit_types` shape
   (same one `tools/experimental/definition_driven_unit_decode.py` reads).
3. `map_xml` **or** `map_entries` (either is optional on its own, but one
   of them is needed for any stored value, not just schema; `map_entries`
   takes priority if both are given). `map_xml` is an unlocked calibration
   XML, e.g. Garage's own already-vendored `vendor/garage-snapshot/cars/
   <car>/source/<file>.map.xml`. `map_entries` (R002-B, §29.2/§29.3) is a
   generic, externally-produced `{"format": "adef_haltech_map_entries",
   "is_protected": bool, "source_hdef_md5": str|null,
   "source_calibration_sha256": str|null, "provider_id": str|null,
   "provider_version": str|null, "extraction_method": str|null,
   "verification_scope": str|null, "entries": {dataId: hexBytes}}` JSON —
   the path that closed FP Miata's own gap, since it needs no previously-
   unlocked `map.xml` at all, only the original `.nexmap`. `is_protected`
   must be an explicit JSON boolean — missing, or any non-boolean value,
   is refused exactly like a confirmed-protected file (E2.6 F08, §31.8:
   missing protection evidence must not be treated as confirmed-
   unprotected). A `map_entries` file whose own `is_protected` is `true`
   is refused unconditionally; if both this file's and `schema_metadata`'s
   `source_hdef_md5` are given and disagree, extraction is refused too
   (§30.8) — a mismatched firmware/car definition, not a tuner lock, but
   the same unconditional-refusal discipline. The five new provenance
   fields (E2.6 F03, §31.3) are free-text/hash, never interpreted as
   authorization — surfaced verbatim in `verification.provenance`, which
   also states plainly that a matched `source_hdef_md5` proves only that
   the two supplied files agree with each other, never that either is the
   genuine original calibration.

`validation_manifest` (optional) points at an existing
`*.nsp-axis-table-copies.json` manifest to cross-check the definition-
driven extraction against this project's own prior clipboard captures.
See REPORT.md §28 for what this produced on Maserati, and §27.1 for why
none of these three inputs ever appear in this repository, and why that
boundary does not rest merely on `local/` being git-ignored.

## What this is not

Not Garage, not AEL, not a tuning or flashing tool, and not an approved
specification — ADEF-A/B/C remain v0.3.1 drafts, unchanged by this milestone.
