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
project found and verified, cell-for-cell, against Garage's own evidence.

**Status: E1 implemented and measured; E1.1 corrected and re-measured; E2
in progress (application-driven adapter demonstrated, independently
reviewed and corrected, Windows UI Automation investigated for E2.3, a
reusable capture workflow demonstrated live, not yet tagged complete — the
Fuel Tuning subtree is not fully extracted).** This is not a finished
framework. See **[REPORT.md](REPORT.md)** for the full account — what was
built, what 23 measured tests (T1–T14, plus nine negative/mutation tests
N1–N9) show, real bugs found and fixed along the way, places an
engineering proposal's own "observed" facts didn't hold up under checking,
and what was deliberately not attempted yet (time-series logs, further
specification work, the rest of E2's objectives — see
**[ENGINEERING_BACKLOG.md](ENGINEERING_BACKLOG.md)**).

`hadlian/Garage` and `hadlian/Automotive-Engineering-Lab` (AEL) are separate
repositories and were not modified by this work.

## Layout

```
adef/core/        envelope.py, registry.py — no manufacturer or format name
                   anywhere (mechanically checked, see REPORT.md T3)
adef/adapters/     6 shims: motec_e35, maxxecu, hp_tuners_htt, motec_pdm, a
                   synthetic fifth, and haltech_nsp (E2: application-driven,
                   reads a clipboard-copy format, not a file parser)
adef/consumer.py   reads only canonical content + run metadata
adef/run_slice.py  orchestrator: dispatches every target file through the
                   generic adapter registry, no per-manufacturer branching
tests/run_tests.py T1–T14 + N1–N9, measured and printed, no framework
fixtures/          one invented, non-automotive fixture for the synthetic
                   adapter; one invented, non-sensitive Haltech NSP fixture
                   (fixtures/haltech_nsp_synthetic/) for T14
local/             real, application-captured evidence (Haltech NSP
                   clipboard copies) — git-ignored, machine-local; see below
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
python -I tests/run_tests.py    # T1-T14 + N1-N9
```

`vendor/garage-snapshot/` and `out/` are git-ignored: the first because it is
someone else's repository checked out locally, not this project's code; the
second because its contents are derived from real, private automotive files
(the car's own tune and configuration data) and from the privacy design this
slice tests (REPORT.md §6) — regenerating it locally, instead of shipping it,
is the point.

### Haltech NSP evidence (E2, optional)

The Haltech adapter (`adef/adapters/haltech_nsp_adapter.py`) needs real
clipboard-copy text, which is not a Garage file and is not shipped here —
see REPORT.md's Haltech NSP section for why, and `local/.gitignore` in
spirit with `vendor/` and `out/`. `tests/run_tests.py`'s T13 and
`run_slice.py` both skip it gracefully if absent (T13 reports SKIPPED, not
a failure, on a machine that has not captured it) — T14 exercises the same
adapter unconditionally against a committed, invented, non-sensitive
fixture (`fixtures/haltech_nsp_synthetic/`), so the adapter's own
correctness is still checked on every machine. To recreate the real
evidence against the Maserati calibration already in Garage:

```
local/haltech-nsp/maserati/maserati.nsp-axis-table-copies.json   (manifest)
local/haltech-nsp/maserati/target-lambda.copytable.txt
local/haltech-nsp/maserati/base-fuel.copytable.txt
local/haltech-nsp/maserati/base-ignition.copytable.txt
local/haltech-nsp/maserati/fuel-prime-pulse.copytable.txt
local/haltech-nsp/maserati/fuel-cranking.copytable.txt
```

In Haltech NSP, open `vendor/garage-snapshot/cars/maserati-biturbo/source/
dyno run.e750-3-07-1.nexmap` as a working copy, offline (no ECU connected).
For each table (Target Lambda; Fuel Tuning → Base; Ignition Tuning → Base;
Fuel Tuning → Fuel Prime Pulse; Fuel Tuning → Cranking): right-click a cell
→ **Copy Entire Table (Including Axis Setup)** → paste into a plain-text
editor → save as the file named above (UTF-8). Typing a table's name into
the nav tree's own search box is a more reliable way to find it than
counting arrow-key presses (REPORT.md §15.1); a single-row table's copy
(e.g. Fuel Prime Pulse, Cranking) has no `AxisChannel1:` section at all —
this is expected, not a capture error (REPORT.md §15.4). The manifest
already points at Garage's existing `map-ids.json`/`map.xml`/`.nsptables`
for this car for unit resolution and independent cell-for-cell
verification.

## What this is not

Not Garage, not AEL, not a tuning or flashing tool, and not an approved
specification — ADEF-A/B/C remain v0.3.1 drafts, unchanged by this milestone.
