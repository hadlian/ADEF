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

**Current status (2026-12-10):** E1/E1.1 implemented and measured; E2
(Haltech NSP, cross-model to FP Miata) closed as a validated engineering
research milestone with documented limitations, tagged `v0.2.1-e2`; E3.1's
canonical-core correction and time-series architecture (Part B) are
accepted; **E3.2's generic time-series primitives
(`adef/core/timeseries.py`) are implemented and independently ACCEPTED
WITH DOCUMENTED LIMITATIONS** (three independent corrective review
rounds, all addressed). **Combined suite: 115/115 passing** (63/63
time-series + 52/52 existing). Three narrow defensive-validation gaps are
recorded as E3.3 backlog items. **E3.3-A** (MaxxECU investigation,
validation and adapter design) is independently ACCEPTED WITH DOCUMENTED
LIMITATIONS (REPORT.md §38). **E3.3-B** was delivered in REPORT.md §39:
- the MaxxECU log adapter `maxxecu-log-shim`;
- validation-tool corrections F06–F10;
- the three deferred time-series fixes.

**E3.3 is complete.** E3.3-A, E3.3-B and E3.3-C are ACCEPTED WITH
DOCUMENTED LIMITATIONS and closed (`maxxecu-log-shim` 0.1.2; REPORT.md
§38–§43). Validation covers one verified recording; there is no claim
of universal MaxxECU compatibility. The combined suite is 152/152 (52 + 66 + 34
MaxxECU tests).
**E3.4-A** (AiM investigation, independent validation and adapter
design) is ACCEPTED WITH DOCUMENTED LIMITATIONS (REPORT.md §44–§46).
**E3.4-B** is ACCEPTED WITH DOCUMENTED LIMITATIONS (REPORT.md §46,
§47): the AiM adapter `aim-xrk-shim` 0.2.0
(`adef/adapters/aim_xrk_adapter.py`, unregistered) and a minimal core
`rowAlignedWith` verification. The combined suite is 214/214 (52 + 79
time-series + 34 MaxxECU + 12 AiM validation + 37 AiM adapter).
**E3.4-C** (expanded validation on twelve further recordings plus three
reserved holdouts, and final engineering; REPORT.md §48) brought
`aim-xrk-shim` 0.3.0 and three evidence-backed decoding rules. The
review returned it AMEND BEFORE ACCEPTANCE, and **round 2** (REPORT.md
§49) brought `aim-xrk-shim` 0.4.0 (stored units only from discriminating
agreement). Sample validity (F02: per-sample validity companions in the
core, `aim-xrk-shim` 0.5.0; REPORT.md §51, corrected §52) was accepted
with documented limitations. The final independent holdout evaluation of
H4–H7 on that frozen tree (REPORT.md §53) exposed no implementation
defect, and an independent reproducibility run matched the original run.
The holdouts stay validity-unassessed, and `(M` 6/4 remains provisional
because those recordings do not contain it.
**E3.4 is ACCEPTED WITH DOCUMENTED LIMITATIONS** (2026-12-10, ChatGPT and
Grok; final acceptance record REPORT.md §54): `aim-xrk-shim` 0.5.0,
unregistered, with a combined suite of 306/306 (52 + 148 time-series +
34 MaxxECU + 16 AiM validation + 56 AiM adapter), committed and pushed
as `8bf3c66` (not tagged). Compatibility is claimed only for the
recordings this work has tested. There is no claim of general XRK
compatibility. This is not a finished framework. **MoTeC M1-A** (investigation,
validation and adapter design only; GOVERNANCE.md §B) was authorized
2026-12-10 and finally reconciled after two review rounds. **M1-B**
(production adapter `motec-m1-pkg`, registered later by Product
Integration 02) was authorized
2026-12-10. Its C1-r2 corrections (adapter 0.2.0) are implemented:
checkpoint `d3b1b06`, merged into `main` on 2026-12-14 on the owner's
instruction, and **accepted with documented limitations** on 2026-12-15
(owner; GOVERNANCE.md §B). Adapter 0.3.0 added sensor library selections, firmware-fixed I/O and axis-only
display tables, and `tools/motec_m1_extract.py`, which writes a package out as a
readable report, CSV and JSON. Against all 8 M1 Tune exports of 5 firmwares
it has 0 wrong and 0 missing values (test K-15).
0.3.0 is accepted (`da60995`). The **M1-C** blind holdout run with it also
has 0 wrong and 0 missing values, and is accepted with documented
limitations. Adapter 0.3.1 corrects the two defects that run found.
**MoTeC M1 is CLOSED with documented limitations** (2026-12-15, owner;
REPORT.md §55). **Legacy MoTeC ECU Manager (M800) extraction is CLOSED with
documented limitations** (2026-12-16, owner; `tools/motec_m800_extract.py`
0.2.0). It was compared with ECU Manager on genuine files, except the 4D
table levels, which were checked only on controlled test copies
(ENGINEERING_BACKLOG.md). **MaxxECU calibration extraction is CLOSED with
documented limitations** (2026-12-16, owner; `tools/maxxecu_extract.py`
0.2.0). It was compared with MTune on two files from one Porsche 914
(ENGINEERING_BACKLOG.md). **GM E92 calibration extraction is active**
(started 2026-12-16; `tools/gm_e92_extract.py` 0.9.1; Round 6A accepted
2026-12-17, REPORT.md §56; work group B accepted 2026-12-18, REPORT.md §57;
work group C1 accepted 2026-12-19, REPORT.md §58; work group C2 accepted
2026-12-21, REPORT.md §59; work group C3 accepted 2026-12-21, REPORT.md §60;
reliability closeout 0.9.1 accepted 2026-12-21, REPORT.md §61;
each after independent review, C2, C3 and 0.9.1 each by one reviewer under an owner
exception for that release). It writes 1,074 calibrations and
was compared with HP Tuners on seven Corvette LT1 and LT4 files; 610 of the
1,143 HP Tuners parameters are confirmed (463 without limitation), 425 are
identified by firmware code, 15 agree but are not proven and 93 are not
extracted (90 missing, 3 operating system patches). The planned E92
extractor refinement phase is complete at 0.9.1; remaining research stays
in ENGINEERING_BACKLOG.md. C3-01 stays open. Work group C4 is not started.
**Product Integration 01 is ACCEPTED** (2026-12-21, owner; REPORT.md §62,
by one reviewer under an owner exception for that release): one command,
`adef/extract.py`, extracts every registered format, and GM E92 flash files
are registered through adapter `gm-e92-bin` 0.1.3, which runs the accepted
extractor 0.9.1 unchanged (see "Extracting a file" below).
**Product Integration 02 is ACCEPTED** (2026-12-22, owner; REPORT.md §63,
by one reviewer under an owner exception for that release): the closed MoTeC
M1 adapter `motec-m1-pkg` 0.3.1 is registered with the same command, and all
13 accepted packages keep their content exactly. The common command supplies
no manufacturer reference files; the standalone tool still takes them.
**Product Integration 03 is ACCEPTED** (2026-12-22, owner; REPORT.md §64, by
one reviewer under an owner exception for that release): ADEF MCP server 0.1.0,
`adef_mcp/`, a local stdio server with five tools through which Claude and
other AI applications extract and read files with the same command, for all 11
registered adapters and with unchanged results (see "Using ADEF from an AI
application" below).
**Product Integration 04 is ACCEPTED** (2026-12-22, owner; REPORT.md §65,
after Codex's and Grok's reviews, under an owner exception for that release):
ADEF Desktop 0.1.1, `adef_gui/`, a Windows application over the same
extraction and MCP code (see "Using ADEF as a Windows application" below).
Deployment on Game 1 is authorized with it. The owner's next priorities are in
ENGINEERING_BACKLOG.md; none is started.

For governing rules, see **[GOVERNANCE.md](GOVERNANCE.md)**. For the
accepted architecture, see **[ARCHITECTURE.md](ARCHITECTURE.md)**. For
the full milestone-by-milestone status history (every superseded status
statement this paragraph replaces, preserved verbatim), see
**[REPORT.md §37](REPORT.md)**. For open and deferred engineering work,
see **[ENGINEERING_BACKLOG.md](ENGINEERING_BACKLOG.md)**.

`hadlian/Garage` and `hadlian/Automotive-Engineering-Lab` (AEL) are separate
repositories and were not modified by this work.

## Layout

```
adef/core/        envelope.py, registry.py — no manufacturer or format name
                   anywhere (mechanically checked, see REPORT.md T3)
adef/extract.py    the common extraction command: any registered format, one
                   result shape (see "Extracting a file" below)
adef_mcp/          the MCP server for AI applications (PI-03); the only part that
                   needs a third-party package, in an environment of its own
adef_gui/          the Windows application (PI-04); uses the MCP
                   server's environment and adds no package
adef/adapters/     11 registered shims: motec_m1 (`motec-m1-pkg`, PI-02), gm_e92 (runs the accepted
                   tools/gm_e92_extract.py unmodified), motec_e35, maxxecu, hp_tuners_htt, motec_pdm, a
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
                   §28/§29). Not among the 11, because they are standalone and
                   unregistered: maxxecu_log (E3.3, accepted) and aim_xrk (E3.4,
                   accepted)
adef/consumer.py   reads only canonical content + run metadata
adef/run_slice.py  orchestrator: dispatches every target file through the
                   generic adapter registry, no per-manufacturer branching
tests/run_tests.py T1-T28 + N1-N22, measured and printed, no framework
tests/run_extract_tests.py  the common command, the GM E92 adapter and the
                   registration of the MoTeC M1 adapter
tests/run_mcp_tests.py  the MCP server, through a real MCP client; needs the
                   environment of adef_mcp/requirements.txt
tests/run_gui_tests.py  the Windows application, in its real window; the same
                   environment
tests/run_timeseries_tests.py, run_maxxecu_log_tests.py,
                   run_aim_xrk_adapter_tests.py, run_aim_xrk_validation_tests.py
                   the rest of the 306-test regression suite
tests/run_motec_m1_tests.py (--phase E2), m1_c1r2_gate.py  the M1-B suite and its C1-r2
                   combined gate; both need the git-ignored local M1 corpus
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
empty, documenting that fact rather than omitting it. The one exception is the
optional MCP server: `adef_mcp/requirements.txt`, installed apart.

## Extracting a file

One command extracts any registered format. You do not name the format; the
file decides which adapter reads it.

```
python -I adef/extract.py --list
python -I adef/extract.py "my tune.bin" "my tune.MaxxECU-save" "my car.m1pkg" --out results
```

Each file gives `results/<adapter>/<source sha256, first 16>.json` and a
summary on the console: what was extracted, how sure it is and what is
missing. The exit code is 0 when every file was extracted, otherwise 1. File
names are never printed or stored, because they can hold a VIN or a name;
files are numbered in the order given. Source files are only read.

`method` says how the adapter got the data and what it did without. `--list`
shows it for each format, the console shows it for each result, and the
result holds it in `runMetadata`, outside the content and its hash.

From Python:

```python
from adef.extract import extract_file
content = extract_file("my tune.bin")["content"]
for item in content["items"]:
    if item["level"] == "calibrations" and "Spark" in item["meta"]["name"]:
        print(item["meta"]["name"], item["value"], item["unit"], item["meta"]["axes"], item["warnings"])
```

`content` has the same parts for every format: `items`, `coverage`,
`verification`, `warnings`, `limitations`, `extractionStatus`, `adapter`,
`adapterVersion` and `sourceSha256`. An item has an `id`, `kind`, `value`,
`unit`, `provenance` and `warnings`. What only one format has is in `meta`,
under that extractor's own names.

| Format | Through the common command | Otherwise |
|---|---|---|
| GM E92 full flash `.bin`, operating system 12678648 | yes | `tools/gm_e92_extract.py` (HTML, CSV, JSON) |
| MaxxECU `.MaxxECU-save` | yes, with internal names | `tools/maxxecu_extract.py` (MTune names and units) |
| MoTeC M800 `.e35` | yes, 8 named tables | `tools/motec_m800_extract.py` (names from ECU Manager) |
| MoTeC PDM `.pdm`, HP Tuners `.htt` | yes | |
| Haltech NSP | yes, from a captured manifest (`.json`) | |
| MoTeC M1 `.m1pkg`, `.m1pkg-archive` | yes, in stored units, I/O pins not named | `tools/motec_m1_extract.py` (HTML, CSV; display units and pin names from MoTeC's reference files) |
| MaxxECU log, AiM `.xrk` | no, time series, not registered | `build_dataset()` of the adapter |

**MoTeC M1** needs no other file. The common command gives what the adapter
reads from the package alone: calibration values, tables, axes and units as
stored, sensor library selections (`calibration-selections`), I/O assignments
(`io-resources`) and those the firmware fixes (`io-fixed`), the tags of items
that switch a feature or resource (`meta.enableTags`), what is declared but not
stored in the package, and the provenance of the package (`snapshot`,
`stores`). It takes no manufacturer reference files and says so in `method`.
For display units and pin names, use the standalone tool:

```
python -I tools/motec_m1_extract.py "my car.m1pkg" --out report --units units.xml --system VERSION.m1sys
```

A name comes from the firmware's own dictionary in the package. It says
nothing of the value: `verification` is `none-supplied`, and `meta.status`
tells a value outside its declared range, not finite or not readable. A
package that the adapter refuses gives the adapter's own code, such as
`container:archive_truncated`. The two holdout packages of M1-C stay locked
(`lock:holdout_locked`), here as in the standalone tool. A file that does not
begin like an M1 package is "not recognized", without a code.

**GM E92** needs two private files: the definitions and the HP Tuners
reference. Both are looked for in `local/gm-e92`; set `ADEF_GM_E92_DATA` to
use another folder. The reference is not only for the comparison: it also
holds corrections that the current definitions depend on, to axes among
others. Without it the extractor refuses the file ("rpm_limit_fuel_cut_by_gear:
x axis with 11 sites, size [13]"), and so does the common command. A flash
file of another operating system is refused too. One item is one setting: a number, a row, a table
or layers of tables, with its axes, address, stored numbers, scaling and
evidence in `meta`. Two fields tell apart what the name rests on and whether
this file's values were checked. `meta.identityClass` is the identity of the
parameter:

| `identityClass` | Meaning | `provenance` | HP Tuners parameters | Settings |
|---|---|---|---|---|
| `hp-tuners-confirmed` | HP Tuners identity, confirmed (see below) | `named` | 610 | 602 |
| `hp-tuners-by-firmware-code` | HP Tuners identity, identified by firmware code | `named` | 425 | 425 |
| `firmware-only` | named by the firmware; HP Tuners has no such parameter | `named` | none | 32 |
| `not-proven` | proposed HP Tuners identity, not proven | `typed-unknown` | 15 | 15 |
| `not-established` | any other result, such as "not compared" | `typed-unknown` | 0 | 0 |
| `not-extracted` | HP Tuners parameter that is not extracted | `unknown` | 93 | none |

The counts are those of the ten files checked. `named` alone does not mean
confirmed by HP Tuners; `identityClass` tells the difference.

`meta.valueVerification` says what was checked of this file's values, from the
extractor's result `meta.hpTuners`: `compared-confirmed`,
`identical-to-compared-data`, `compared-agrees` (agrees, but the values do not
prove the name), `compared-differs`, `comparison-incomplete`, `not-compared`,
`no-hp-tuners-parameter`, `unknown-result`, or `not-extracted`.

In a tune that was not compared, an edited setting is "not compared with HP
Tuners". Its HP Tuners identity stays `hp-tuners-confirmed` where the reference
records a confirmation of it in a compared file that was read with the same
setting of every flag that chooses its name or unit (`meta.identityConfirmedIn`
names those files); the warning then says that the value was not compared.
A record counts only if its evidence is valid: the adapter recomputes it, with
the extractor's own `capture()` and `rules()`, from what HP Tuners showed in
that file and the rules by which the setting is compared, and requires an exact
match, as the extractor does before it inherits a confirmation. A record whose
evidence is missing, blank, malformed or different, or whose HP Tuners capture
is missing, is not named; if no record remains, the identity is
`not-established` and the warning says so. The data digest of a record is not
required to match, since the data of this file may have been edited. A match
shows only that the record agrees with the reference file that holds it; it
does not make that reference file genuine.
Where a flag such as Driver Demand: Use Axle Torque gives a reading that no
compared file had, the identity is `not-established`, and the unit is the one
the flag gives in this file. An established identity never makes a value
confirmed.

## Using ADEF as a Windows application

`adef_gui/` is a window for the same extraction: choose or drop
files, extract them, read the complete result, and hand it to Claude without
typing a path. Installation, use and limits:
**[adef_gui/README.md](adef_gui/README.md)**.

## Using ADEF from an AI application

`adef_mcp/` is a local MCP server. Registered once with Claude Code or another
MCP client, it lets you ask in plain language: "Read this calibration file,
tell me its format and explain its fuel tables, units and limitations." It runs
the common command above and gives its results unchanged, over stdin and stdout
only, and reads only the folders you authorize. These are access checks of the
application, not an operating-system security sandbox. The adapters are not registered
with the AI application; the server asks ADEF's registry for them. Installation,
registration, examples and limits: **[adef_mcp/README.md](adef_mcp/README.md)**.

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
