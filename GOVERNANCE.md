# ADEF — governing instructions

Standing rules for anyone (human or AI agent) doing engineering work in
this repository. This file didn't exist before 2026-12-09; everything
below is extracted from instructions already given across many chat
sessions and from existing project documentation, never previously
collected in one place. See [CLAUDE.md](CLAUDE.md) for where to start.

Two kinds of rule are separated below because they don't expire the same
way: **standing rules** hold until someone explicitly changes this file;
**current milestone restrictions** hold only until the next engineering
instruction for that milestone is issued, and this file must be updated
when that happens — don't assume a restriction listed here is still
current without checking the live status in
[README.md](README.md) or [ENGINEERING_BACKLOG.md](ENGINEERING_BACKLOG.md).

## A. Standing rules (apply regardless of milestone)

1. **Independent review before every commit, push, or tag.** No commit,
   push, or release tag happens on this repository without an
   independent reviewer (a separate AI session or the project owner,
   depending on the instruction) having reviewed the change first.
   Source: observed throughout every engineering round in this
   project's history (REPORT.md §13 onward); formalized here for the
   first time.

2. **`hadlian/Garage`, `hadlian/Automotive-Engineering-Lab` (AEL), and
   DSSS are read-only.** Garage and AEL are separate repositories; this
   project reads from a pinned, local snapshot of Garage and must never
   modify either repository or any DSSS resource. Source: README.md
   ("Garage and AEL are separate repositories and were not modified by
   this work"); REPORT.md (e.g. lines 535, 690, 3020, 3836, 4147 — DSSS
   is otherwise undocumented outside these scattered mentions, which is
   itself why this rule is being formalized here).

3. **Manufacturer-independent core.** `adef/core/` must contain no
   manufacturer or format name anywhere — mechanically checked (see
   REPORT.md §1, test T3). Format-specific logic belongs only in
   `adef/adapters/`.

4. **Standard library only.** No third-party Python dependency.
   Source: README.md "Dependencies" section; REPORT.md §1.

5. **No fabricated verification claims.** A verification result (an
   exact match, a hash match, a reconciliation) must be backed by an
   actual check against real evidence; an absence of evidence must be
   reported as such (e.g. `{"scope": "none-supplied"}`), never silently
   upgraded to a positive claim. Source: this discipline runs through
   every adapter's provenance handling (REPORT.md §25.1, §31).

6. **Privacy discipline.** Any detected PII-shaped value (email, VIN,
   etc.) is redacted in emitted output, not merely flagged. Source:
   REPORT.md §32.

7. **Proportional response.** Engineering changes should be scoped to
   what a finding or instruction actually requires — no speculative
   abstraction, no re-opening a closed milestone to fix something it
   didn't ask about. Source: repeated explicit instruction across
   review rounds (e.g. "do not reopen E3.2 for another broad corrective
   cycle," REPORT.md §36; "keep it proportionate," this reorganization's
   own authorization).

8. **Preserve historical evidence.** Finding identifiers, acceptance
   decisions, section numbers, and evidence references in REPORT.md are
   never renumbered, reworded, or deleted once written. Corrections are
   recorded as new sections, not edits to old ones.

## B. Current milestone authorization status (changes as new instructions arrive — check before relying on this)

As of 2026-12-09 (REPORT.md §36, §37):

- **No AiM or MaxxECU production adapter is authorized.** E3.2 built
  only the generic, format-agnostic time-series core
  (`adef/core/timeseries.py`); no manufacturer-specific time-series
  adapter exists or may be started without a separate, explicit
  authorization.
- **E3.3 implementation has not begun and is not authorized to begin**
  until its own engineering instructions are issued (ENGINEERING_BACKLOG.md,
  "E3.3 — production integration").
- **No new release tag beyond `v0.2.1-e2`** is authorized yet; that tag
  and its underlying commit must remain unchanged.
- E3.1's accepted architecture (Part B) carries eight mandatory
  engineering safeguards for any future time-series work, E3-S01
  through E3-S08 — dataset generation integrity, comprehensive
  integrity verification, publication safety, clock identity, GPS data
  preservation, sample validity, coverage correctness, and integrated
  (not siloed) infrastructure testing (REPORT.md §35). These are
  binding on E3.3 once it begins, not merely historical.
