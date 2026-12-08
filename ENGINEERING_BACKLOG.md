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
  (E2.3 continuation, round 2 — REPORT.md §16.5) — two candidates were
  examined closely and both turned out NOT to be examples: `Transient
  Throttle - Stage 1` is a collapsed tree group, not a conditional one
  (expanding it revealed three ordinary, fully-populated tables, nothing
  disabled); `Lambda Corrections` has a real anomaly (see below) but it's a
  control-fidelity question, not fields appearing/disappearing based on
  another value. Worth a deliberate, wider search specifically for
  enable/disable relationships between fields before calling "conditional
  configuration pages" investigated.
- **`Fuel Tuning - Lambda Corrections`'s `CheckBox.ToggleState` does not
  reflect its visible selection** (REPORT.md §16.3) — both of its two
  apparent options report `ToggleState: Off` via UI Automation even when a
  screenshot shows one selected; `ComboBox.ValuePattern` is independently
  confirmed reliable on the same session, so this looks specific to this
  control, not to UI Automation generally. Deliberately left uncaptured
  rather than recorded as if reliable. Whether this is resolvable from
  outside NSP (a different pattern, a different property) is unexamined.
- **"kelvin x10, shown in F" now has two corroborating data points** (Fuel
  Prime Pulse's and Cranking's shared axis-2 breakpoints, both channel 229)
  but no verified `_AXIS_CONVERT` entry was added for it yet — still
  provisional pending a third independent check, per this project's
  practice of not converting until adequately verified.

## Deferred E2 objectives

- **E2.3 — a whole configuration subtree.** Resolved as far as capture goes
  (REPORT.md §16.6): Fuel Tuning's own tree is now fully enumerated (25
  leaf pages, 6 groups), 24/25 leaves have captured evidence, 1/25 (Lambda
  Corrections) was investigated and deliberately left uncaptured, 0/25 are
  inaccessible. Still open: only 8/24 captured leaves are independently
  cell-for-cell verified (REPORT.md §16.7); function states and the
  relationships *between* pages (as opposed to each page's own content)
  are unstarted; and whether NSP can enumerate its own expected content
  (vs. only showing what a human has already navigated to) is still
  unestablished — this round's inventory came from manually expanding every
  node and reading the tree, not from any such enumeration API.
- **E2.4 — the full Maserati calibration**, with enabled-vs-disabled vs.
  conditional-page accounting. Needs the F4 function list (already read for
  the OLD copy method, `nsp-functions.json` in Garage) cross-referenced
  against what the new copy method can reach.
- **E2.5 — FP Miata (Elite 1000, firmware 3.01.2), cross-model.** Not
  attempted at all this pass. Existing Garage research for this car (37
  located tables, 1,692 agreeing cells, 50 agreeing axes, 13 not located)
  used the OLD copy method only — redoing even a few of its tables with
  "Copy Entire Table" would show whether the new method, the row-order
  finding, and the per-table-channel-id finding all generalize across
  firmware versions, or are specific to the 750/V3.07.1 build checked so
  far.
- **OCR/vision and disabled/hidden-function enumeration** (named in the
  E2.1 objective list) — not investigated; UI Automation (below) was
  investigated instead and answered part of this list more cheaply.
- **A REA/Ghidra research prompt** — no concrete need surfaced yet
  (everything resolved through NSP's own UI plus Garage's already-vendored
  evidence). Revisit if reverse-engineering the `.nexmap`/`.hdef` container
  itself ever becomes necessary (e.g. to get TableUnits' real legend
  without more NSP screenshots).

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
- **Not usable, now confirmed two independent ways (§15.3)**: the left
  navigation tree (where every tuning table actually lives) is entirely
  custom-drawn — no `Tree`/`TreeItem` control anywhere in the UI Automation
  tree, AND (checked this continuation, since the first finding alone
  wasn't treated as proof) no native `TreeView`/`ListView` HWND underneath
  the custom painting either, confirmed via raw Win32 `EnumChildWindows`.
  Programmatic, non-pixel tree-item selection by *position* is not
  achievable either way for this NSP build. The tree's own **search/filter
  box**, however, IS a real, UIA-addressable `Edit` control and filters the
  tree deterministically by name (§15.1) — a reusable, reliable navigation
  primitive discovered this continuation, better than counting `Down`×N or
  using pixel coordinates.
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
  outside Fuel Tuning** is unchecked (REPORT.md §16.6) — needed to relate
  this project's new Fuel-Tuning-scoped inventory (25 leaves) to
  map-ids.json's own calibration-wide 50/28 figures; right now they are two
  separate, non-comparable numbers.
- **The 16 `typed-unknown` tables captured this round have no independent
  cell-for-cell check**, only shape agreement where map-ids.json happens to
  name them (REPORT.md §16.10) — a real accuracy claim for them would need
  either a map-ids.json update (adding their specs) or a different
  independent source entirely.
