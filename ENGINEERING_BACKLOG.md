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
- **Axis-2 (pressure) psi conversion is provisional**, not read from any
  file: `(raw/10 - 101.3) / 6.89476`, matching Garage's own
  `haltech_map_xml.CONVERT` constants for the identical units label, and
  landing on both tables' documented psi ranges to 4 decimals — strong
  corroboration, not proof. Would be resolved by a working "Table Axis
  Setup" dialog (didn't render this pass) or a Haltech-published channel
  reference.
- **The one reproduced "wrong table copied" anomaly** happened once, during
  a confused run of UI troubleshooting, and did not reproduce across 4
  clean controlled trials afterward. Not characterized well enough to say
  whether it's a genuine intermittent NSP bug or an artifact of the
  troubleshooting state at the time. Worth another deliberate attempt (fast
  repeated switch+copy cycles, no delay, many iterations) if it matters for
  an unattended/automated extraction pipeline later.

## Deferred E2 objectives (not started)

- **E2.3 — a whole configuration subtree.** Scalars, enumerations, function
  states, and the relationships between them, for one NSP page tree (e.g.
  all of Fuel Tuning), not just three tables. Would also need to establish
  whether NSP can enumerate its own expected content (vs. only showing what
  a human has already navigated to).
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
- **Windows UI Automation, OCR/vision, and disabled/hidden-function
  enumeration** (named in the E2.1 objective list) — not investigated.
  UI Automation in particular could resolve the tree-selection click
  reliability question programmatically rather than by pixel coordinates.
- **A REA/Ghidra research prompt** — no concrete need surfaced yet
  (everything resolved through NSP's own UI plus Garage's already-vendored
  evidence). Revisit if reverse-engineering the `.nexmap`/`.hdef` container
  itself ever becomes necessary (e.g. to get TableUnits' real legend
  without more NSP screenshots).

## Proposed experiments, not yet run

- Programmatic (non-pixel) tree-item selection, if Windows UI Automation
  confirms NSP exposes a standard tree control — would remove the
  coordinate-click fragility entirely for any future bulk extraction.
- A deliberate controlled-edit pass on a table copied with the NEW method
  (change one cell in NSP, re-copy, diff), mirroring
  `formats/haltech_nsp_map.json`'s existing controlled-edit evidence for
  the OLD method — would add a second, independent confirmation of the new
  format's orientation and resolution beyond the map.xml cross-check
  already done.

## Deferred improvements

- `haltech_nsp_adapter.py` currently reads only the 3 tables named in its
  manifest; nothing structural stops adding more table entries to the same
  manifest as more are captured (Base Ignition's companion tables, the
  Corrections subtree, etc.) — this is capacity, not a design limit.
