# ADEF — engineering backlog

Lightweight, evolving. Not a plan, not a spec — a list of what is actually
unresolved, deferred, or worth trying next, so it isn't re-discovered or
silently dropped between sessions. Delete an item once it's resolved;
REPORT.md keeps the history, this file doesn't need to.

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
- **Datalog's 7-channel selection list is confirmed by Garage's
  transcription but not independently re-verified by this project's own
  capture** (REPORT.md §24.1): `Capture-NspScalarPage.ps1` only reads
  Edit/ComboBox/CheckBox controls, and the channel list is a ListBox,
  outside what the script recognises today. A fix would add ListBox/
  `SelectionPattern` support to the capture script.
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
