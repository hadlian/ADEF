# Experimental tools (not production, not tested, not wired in)

Nothing in this directory is part of ADEF's production capture/extraction
pipeline. Nothing here is imported by `adef/`, registered in
`adef/run_slice.py`, or covered by `tests/run_tests.py`. Treat everything
here as a standalone proposal/demonstration that may later graduate into a
real adapter, or may not.

## `definition_driven_unit_decode.py`

A small, standalone demonstration of the **definition-driven extraction**
approach evaluated in REPORT.md's R001 section (2026-12-08 instruction):
decoding a clipboard capture's `TableUnits` integer directly via Haltech
NSP's own `NSP.UnitConversion.UnitType` enum (119 codes, 228 display-unit
conversion variants), instead of requiring a per-table, per-name lookup in
Garage's `map-ids.json`.

**This script bundles nothing Haltech-proprietary.** It takes the path to
a unit-schema JSON file (`NSP.UnitConversion.UnitType` dump — the exact
shape Antigravity's R001 research produced as
`results/haltech_table_units.json` in its own separate,
untracked-by-ADEF research workspace) as a required, external,
user-supplied argument. ADEF's own repository ships no such file and never
will: see REPORT.md's R001 section for why (Haltech EULA Clauses 8–11
prohibit redistributing or incorporating Haltech's software/derived schema
into another program; the interoperability research itself is carved out
under Copyright Act 1968 (Cth) s.47D, but shipping the derived artifact
inside ADEF's public repository is not the same act and is deliberately
avoided).

Run it against your own locally-held copy of that schema:

```
python3 tools/experimental/definition_driven_unit_decode.py \
    --schema-path /path/to/your/local/haltech_table_units.json \
    --copytable local/haltech-nsp/fp-miata/transient-enrich-ign-corr.copytable.txt
```

It prints the resolved `UnitType` name, display unit, and `divide_by` for
that capture's `TableUnits` code — the same thing `reconcile_garage_evidence.py`
currently has to infer from a shape+ratio match against Garage's hand
transcription, or leave as `NO_GROUND_TRUTH` when Garage never transcribed
that table at all. This is a proof of concept only: it does not modify,
call, or replace `adef/adapters/haltech_nsp_adapter.py`, which remains the
production adapter unchanged.
