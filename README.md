# ADEF — E1 vertical slice (first engineering milestone)

A manufacturer-blind core, plus thin shims over three existing,
**unmodified** `hadlian/Garage` parsers (MoTeC M800 `.e35`, MaxxECU
`.MaxxECU-save`, HP Tuners `.htt`) and one optional fourth (MoTeC PDM
`.pdm`), run against real, committed automotive files to produce canonical,
privacy-clean, honestly-partial extraction results with measured coverage
and accuracy. A fifth, synthetic adapter (invented, non-automotive format)
demonstrates that the core needs zero changes to add a format it has never
seen.

**Status: E1 implemented and measured; E1.1 corrected and re-measured.**
This is the first milestone, not a finished framework. See
**[REPORT.md](REPORT.md)** for the full account — what was built, what 16
measured tests (T1–T12, plus four negative/mutation tests N1–N4 added
during the E1.1 correction) show, real bugs found and fixed during the
build and the correction, places the original engineering proposal's own
"observed" facts didn't hold up under checking, and what was deliberately
not attempted yet (time-series logs, application-driven adapters, further
specification work). E2 has not started.

`hadlian/Garage` and `hadlian/Automotive-Engineering-Lab` (AEL) are separate
repositories and were not modified by this work.

## Layout

```
adef/core/        envelope.py, registry.py — 226 lines, no manufacturer or
                   format name anywhere (mechanically checked, see REPORT.md T3)
adef/adapters/     5 shims (605 lines total): motec_e35, maxxecu,
                   hp_tuners_htt, motec_pdm, and a synthetic fifth
adef/consumer.py   reads only canonical content + run metadata
adef/run_slice.py  orchestrator: dispatches every target file through the
                   generic adapter registry, no per-manufacturer branching
tests/run_tests.py T1–T12 + N1–N4, measured and printed, no framework
fixtures/          one invented, non-automotive fixture for the synthetic adapter
REPORT.md          the results note — read this first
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
python -I tests/run_tests.py    # T1-T12 + N1-N4
```

`vendor/garage-snapshot/` and `out/` are git-ignored: the first because it is
someone else's repository checked out locally, not this project's code; the
second because its contents are derived from real, private automotive files
(the car's own tune and configuration data) and from the privacy design this
slice tests (REPORT.md §6) — regenerating it locally, instead of shipping it,
is the point.

## What this is not

Not Garage, not AEL, not a tuning or flashing tool, and not an approved
specification — ADEF-A/B/C remain v0.3.1 drafts, unchanged by this milestone.
