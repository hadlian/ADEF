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

6. **Privacy: protect people, not engineering information.** ADEF is a
   private engineering project working from openly available source files
   and technical information. The policy applies equally to every
   engineer and agent (Claude, ChatGPT, Grok, Antigravity and any later
   one). Source: owner decision of 2026-12-19, which replaced the stricter
   practice of 2026-12-18 and earlier; REPORT.md §32 for tool output.
   - **Protected.** These are never put in reports, packages, scripts,
     logs or other evidence that leaves the git-ignored `local/` tree:
     - VINs, and any other vehicle identifier that could identify a
       person;
     - personal names and personal identifiers found in source data;
     - personal e-mail addresses and account information;
     - passwords, credentials, API keys and access tokens;
     - personal directory names and other computer paths that identify a
       person;
     - anything the owner designates confidential.

     In emitted tool output, a detected PII-shaped value (e-mail, VIN and
     the like) is redacted, not merely flagged.
   - **Permitted.** These may appear without redaction in engineering
     reports, research and review packages, scripts, logs and supporting
     evidence:
     - vehicle manufacturers, models and platforms;
     - ECU manufacturers, models and firmware versions;
     - calibration file names;
     - calibration values, tables, curves and axes;
     - firmware addresses and disassembly;
     - units, scaling factors and conversion rules;
     - file hashes and checksums;
     - research methods, technical evidence, source code and findings;
     - software installation paths that identify no one;
     - openly available technical documentation.

     Nothing is confidential merely because it is manufacturer-specific
     or technically detailed. The licensing and redistribution rights of
     each source still apply: a source file itself (a flash image, a
     tune file, a vendor DLL) is shared only where its rights allow.
   - **Review packages** may carry complete engineering evidence.
     - Calibration readings, technical file names, platforms and firmware
       hashes are not redacted.
     - Separate original and redacted editions are made only when a
       package holds protected information.
     - Before a package leaves `local/`, run
       `python -I tools/protected_info_check.py PACKAGE --vins <private list>
       --words <private list>`. Its tests are
       `tests/run_protected_info_tests.py`. It looks only for the protected
       categories and never prints what it finds.
     - Historical packages and their manifests are kept as they are. They
       are not regenerated to reverse a past redaction.
   - **Unchanged by this rule.** It does not relax extractor validation,
     evidence requirements, independent acceptance (A.1, A.5), firmware
     integrity, operational safety, or GPS location privacy (A.9).
   - **Keep it small.** Privacy administration must not become an
     engineering project of its own.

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
   recorded as new sections, not edits to old ones. One owner-authorized
   exception exists: on 2026-12-10, the personal name in REPORT.md §25.9
   was replaced with `(withheld)`, recorded in REPORT.md §54.9. Any other
   exception needs its own explicit owner authorization, and Git history
   is never rewritten.

9. **GPS preservation and disclosure (any manufacturer or format).**
   - Recorded GPS data is preserved locally at full precision, including
     positions away from any circuit. It is never filtered by track or
     geofence, truncated or rounded.
   - Shared evidence (REPORT.md, review packages, anything leaving the
     git-ignored `local/` tree) contains no GPS coordinate values, raw or
     derived. It also contains no identifiable routes, maps or plots that
     reveal private locations, and no metadata that reveals private
     locations.
   - Aggregates, distances, counts and hashes are permitted.

   This complements A.6, which protects personal information. Source: E3.4-A
   reviewer decisions 1 and 4 and clarification C05 (2026-12-09; REPORT.md
   §44).

## B. Current milestone authorization status (changes as new instructions arrive — check before relying on this)

As of 2026-12-10 (REPORT.md §36, §37, §43, §44–§54; E3.3 accepted and
closed 2026-12-09; E3.4-A and E3.4-B accepted 2026-12-09; E3.4-C,
including F02 and the H4–H7 final holdout evaluation, accepted with
documented limitations 2026-12-10, REPORT.md §54; E3.4 committed and
pushed to `origin/main` as `8bf3c66`, the accepted baseline; MoTeC M1-A
authorized 2026-12-10), with the MoTeC M1-B entries updated 2026-12-15:

- **MoTeC M1-A is AUTHORIZED** (2026-12-10, owner) for investigation,
  validation and adapter design ONLY, from baseline `8bf3c66`. Binding
  amendments:
  1. the official MoTeC TuneAPI is the prioritized native extraction
     route;
  2. establish whether the API returns actual offline package calibration
     values rather than defaults or ECU-side values;
  3. controlled calibration changes are permitted on disposable offline
     working copies only (scalars, enumerations, table cells, axes, I/O
     assignments); original sources remain unchanged;
  4. independent decoding is distinguished from corroboration through
     several interfaces of the same underlying application;
  5. Garage's firmware dictionary is validated before it is used as a
     completeness denominator;
  6. equivalent calibration identity is established before any
     cross-container comparison; byte-identical duplicates show
     repeatability, not accuracy;
  7. genuinely distinct holdout packages are reserved before development;
  8. third-party packages are used only where analysis is authorized, with
     confidentiality and source integrity preserved;
  9. no live ECU connection, ECU writing or flashing;
  10. REA/Ghidra only for technically justified investigation of file
      structures, authorized application behaviour and data
      representations; no circumvention of access controls or passwords;
  11. every extraction snapshot is bound to source sha256, firmware
      identity, extraction provider and version, and native software
      version;
  12. milestone-status documentation is corrected through independent
      review;
  13. the manufacturer-independent architecture and all established
      safeguards are preserved;
  14. no production adapter, core change, adapter registration, or
      modification of Garage, AEL or DSSS;
  15. accepted AiM engineering is not reopened.

  Claude Code is the sole repository writer. Results go to ChatGPT
  (technical review) and Grok (independent audit). M1-A stops at its
  review gate; M1-B needs separate owner authorization.
  - **M1-A first review: AMEND BEFORE FINAL ACCEPTANCE** (ChatGPT
    M1-F01–F15; Grok audit). The owner then authorized one **consolidated
    corrective round** (corrective investigation and design only; 20
    binding items). Holdouts H1/H2 get hash-only checks until M1-C, after
    production implementation freeze. Antigravity may research separately;
    its findings authorize no repository change. The round's results are at
    the M1-A review gate.
  - **M1-A final reconciliation complete** (2026-12-10). ChatGPT round 2:
    CONDITIONAL ACCEPT (C01–C17). Antigravity AG-01–AG-16 dispositioned.
    Owner decisions D-1–D-10 made; D-5 (the committed-store rule) supersedes
    the earlier "differing copies non-definitive" policy, within the
    demonstrated scope only. Grok corrective-round audit: CONDITIONAL ACCEPT,
    with G01/G02/G03/G05 closed and G04 binding on M1-B. No blocker
    (`local/motec-m1/work/run-019/GROK-R2-RECONCILIATION.md`).
- **MoTeC M1-B is AUTHORIZED** (2026-12-10, owner, conditional on that
  reconciliation, which is now met): production implementation of the
  `motec-m1-pkg` adapter under plan revision 4 and test specification
  revision 3. Requirements:
  - mandatory stored-value extraction, plus optional manufacturer-reference
    enrichment;
  - all positive, negative and corpus tests;
  - D-1–D-10, C01–C17, AG-01–AG-16 and Grok G01–G05 incorporated;
  - 306/306 regression preserved;
  - strict numerical accuracy, provenance, privacy and fail-closed behaviour.

  **Restrictions:**
  - no change to `adef/core`;
  - no change to Garage, AEL or DSSS;
  - no reopening of AiM;
  - no adapter registration;
  - no H1/H2 holdout evaluation (until M1-C, authorized 2026-12-15; below);
  - no live ECU connection or flashing;
  - no commit, push or tag without specific owner authorization. Four have
    been given. Two on 2026-12-14: the C1-r2 implementation checkpoint
    (`d3b1b06`, branch `m1-b/c1-r2-implementation`), and then its merge
    into `main` with this documentation update, pushed to `origin/main`.
    Two on 2026-12-15: adapter 0.3.0 and the extraction tool (`da60995`),
    and then the M1 closeout with adapter 0.3.1, both pushed to
    `origin/main`. No tag is authorized.

  M1-B stops at its independent implementation review gate, with a
  review package in the Drive reviews directory.
  - **C1 review verdict: AMEND BEFORE C2.** The owner approved the final
    corrective plan (r3 decision register) and authorized the C1-r2
    corrections.
  - **C1-r2 is implemented** (2026-12-14; combined gate ACCEPT on
    implementation-author evidence only). The exit package is in
    `reviews/M1-B-corrective-C1-r2-implementation`. The owner accepted it
    for focused independent implementation review, and merged it into `main`
    ahead of that review (2026-12-14, owner instruction).
  - **C1-r2 is ACCEPTED WITH DOCUMENTED LIMITATIONS** (2026-12-15, owner).
    Accepted implementation: `d3b1b06`, in `main` as `9727230`. The
    limitations are the exit package's `KNOWN-LIMITATIONS.md` and the
    deferred findings in ENGINEERING_BACKLOG.md.
  - **Extraction engineering is AUTHORIZED** (2026-12-15, owner): run the
    parser on genuine development packages, compare with M1 Tune reference
    data, fix demonstrated extraction defects and work toward a usable
    product. No further engineering plans, review packages or resource
    hardening; nonessential improvements are deferred. Holdout isolation
    (H1/H2) and every other restriction above still apply.
  - **Adapter 0.3.0 is ACCEPTED** (2026-12-15, owner), with
    `tools/motec_m1_extract.py`. Accepted implementation: `da60995` in
    `main`. Its known gaps are in ENGINEERING_BACKLOG.md. This does not
    authorize registration or a tag.
  - **M1-C is AUTHORIZED** (2026-12-15, owner) for blind extraction of H1
    and H2 with the frozen 0.3.0 parser and comparison with M1 Tune. The
    parser is not modified during validation; defects are reported only.
    The shipped holdout lock file is unchanged; the lock was lifted in the
    run's process only.
  - **M1-C is ACCEPTED WITH DOCUMENTED LIMITATIONS** (2026-12-15, owner).
    The owner then authorized correcting its two defects (adapter 0.3.1),
    and nothing else.
  - **MoTeC M1 (M1-A, M1-B, M1-C) is CLOSED WITH DOCUMENTED LIMITATIONS**
    (2026-12-15, owner; REPORT.md §55). Reopening it, registration and a
    tag each need separate owner authorization.

- **GM E92 work group B is AUTHORIZED** (2026-12-18, owner) on branch
  `gm-e92/group-b` from the accepted 0.5.4 baseline `11185b0`, as extractor
  0.6.0 with separate versioned definitions and reference files. Scope: the
  approved rows of the Group B engineering register
  (`local/gm-e92/groupb-register/`) with owner decisions D-B1 to D-B6:
  19532 keeps its supported factor without a unit (D-B1); the four
  contradicted curves leave the active definitions and are kept in a
  research record (D-B2); 33471, 33482 and 17567 are confirmed with
  limitations where the scale differs from HP Tuners by a documented factor
  (D-B3); the eight untraced axes go to group C (D-B4); a 0.07 kPa
  tolerance for 7022, 7023 and 7026 only (D-B5). The 16 unresolved
  identities stay in group C. The Round 6A evidence and confirmation policy
  stays. Not authorized: changes to `main` or to the suspended E92-COMP-01
  work, HTML work, group C, Round 7, commit, merge, push or tag. The work
  stops at the independent implementation acceptance gate.
  Corrective work AUTHORIZED (2026-12-18, owner) after the reviews of
  0.6.0 (Grok: accept; Antigravity: amend before acceptance), as extractor
  0.6.1: the scaling wording of the five rescaled settings (AG-GB-01,
  R-GB-03), fail-closed redaction of calibration readings in the free text
  of shared review packages (AG-GB-03, R-GB-01), the count of regenerated
  inheritance records (AG-GB-02) and the 0.5.4 coverage state of 12447 in
  the research record (R-GB-02). No new calibration research, no change to
  the accepted scaling arithmetic. Same exclusions as above; the work stops
  at the targeted independent acceptance gate.
  **Work group B is ACCEPTED** (2026-12-18, owner) as extractor 0.6.1, after
  ACCEPT from Grok and Antigravity with no blocking finding, and committed
  and merged into `main` (REPORT.md §57). Work group C, Round 7, resuming
  E92-COMP-01 and a tag each need separate owner authorization.
  **GM E92 work group C1 is ACCEPTED** (2026-12-19, owner) as extractor
  0.7.0, after ACCEPT from Grok and Antigravity with no blocking finding
  (REPORT.md §58). It was implemented on branch `gm-e92/group-c`
  from `e7cf91e`, with owner decisions D-C1 to D-C4 and
  specification `GM-E92-Group-C-Consolidated-Research` as corrected by
  SC-1 to SC-16. Work groups C2 (firmware research), C3 (controlled
  application experiments) and C4 (corpus expansion), Round 7, resuming
  E92-COMP-01 and a tag each need separate owner authorization.
  **GM E92 work group C2 is ACCEPTED** (2026-12-21, owner) as extractor
  0.8.1 (REPORT.md §59), implemented on branch `gm-e92/group-c2` from
  `93eafc2` with owner decisions D-1 to D-7. Grok and Antigravity both
  accepted the research. Grok reviewed the implementation: 0.8.0, amend
  before acceptance (F-1), then 0.8.1, ACCEPT with no blocking finding.
  **Release-specific exception** (2026-12-21, owner): 0.8.1 is accepted on
  one independent implementation review instead of two, because Antigravity
  was unavailable due to usage limits. Its implementation review is
  deferred, not cancelled. The exception holds for 0.8.1 only. It
  changes neither A.1 nor the two-reviewer practice for later releases.
  **The research of GM E92 work group C3 is ACCEPTED** (2026-12-21, owner),
  after ACCEPT from Grok with no blocking finding, and its implementation is
  AUTHORIZED (2026-12-21, owner) as extractor 0.9.0 on branch
  `gm-e92/group-c3` from `91fa833`: RF-1 (33050 to 33053 in kW where
  0x066B48 is 0, the driver demand exception extended to kW for these four
  settings only, their inheritance records regenerated) and C3-02 (2480 and
  2481, agrees, not proven). C3-01 stays open: 246 is not relocated.
  Deferred: the segment names, R-12 and unrelated changes.
  **Round-specific exception** (2026-12-21, owner): for this round, the C3
  research and the implementation of 0.9.0, Antigravity's reviews are
  temporarily deferred and Grok reviews alone. The exception holds for this
  round only. It changes neither A.1 nor the two-reviewer practice.
  **GM E92 work group C3 is ACCEPTED** (2026-12-21, owner) as extractor
  0.9.0 (REPORT.md §60), after Grok's implementation review ACCEPT with no
  blocking finding. The owner authorized commit, merge and push to GitHub
  `main`. No tag. C3-01 stays open: 246 is not relocated. The kept name
  "DoD Enable, Second Copy" is recorded as a future evidence-wording
  correction; the accepted implementation is not changed for that name.
  **Release-specific exception** (2026-12-21, owner): 0.9.0 is accepted on
  one independent implementation review instead of two, because
  Antigravity's reviews of this round were temporarily deferred with owner
  approval. Its implementation review is deferred, not cancelled. The
  exception holds for 0.9.0 only. It changes neither A.1 nor the
  two-reviewer practice for later releases.
  **GM E92 extractor 0.9.1, engineering reliability closeout, is
  AUTHORIZED** (2026-12-21, owner) from the accepted 0.9.0 `02d5b85`:
  R-12 (non-finite axis values), N-1 (validation order), the wording of the
  setting at 0x04B3D1, and maintenance of the mutation harness. Coverage,
  extracted values, addresses and scaling stay; C3-01 stays open and 246
  is not relocated. Not authorized: commit, merge, push, tag or flashing an
  ECU. The work stops at the independent implementation acceptance gate;
  Grok reviews the candidate.
  **GM E92 extractor 0.9.1 is ACCEPTED** (2026-12-21, owner; REPORT.md §61),
  after Grok's implementation review ACCEPT with no blocking finding. R-12,
  N-1, the DoD companion wording correction and the mutation-harness
  maintenance are closed. The owner authorized commit, merge and push to
  GitHub `main`. No tag. C3-01 stays open: 246 is not relocated. The planned
  E92 extractor refinement phase is complete at 0.9.1; remaining research
  stays in ENGINEERING_BACKLOG.md.
  **Release-specific exception** (2026-12-21, owner): 0.9.1 is accepted on
  one independent implementation review instead of two, because
  Antigravity remains temporarily deferred with owner approval. Its
  implementation review is deferred, not cancelled. The exception holds
  for 0.9.1 only. It changes neither A.1 nor the two-reviewer practice
  for later releases.
  C4, Round 7, resuming E92-COMP-01 and a tag each need separate owner
  authorization.

- **Product Integration 01 is AUTHORIZED** (2026-12-21, owner) from the
  accepted `aec5f4c`, on branch `product/integration-01`: a common extraction
  command over the existing adapter registry, and an adapter for the accepted
  GM E92 extractor 0.9.1, registered, which reuses the extractor unchanged.
  For this scope only, it lifts "any further change to `adef/`" below.
  Not authorized: registering another adapter, firmware research, C4, Round 7,
  resuming E92-COMP-01, an MCP server, changes to Garage or AEL, commit,
  merge, push or tag. The work stops at the independent implementation
  acceptance gate.
  Corrective work AUTHORIZED (2026-12-21, owner) after Grok's review (amend
  before acceptance): F-1, the canonical class of the identities, with the 32
  firmware-only settings named as such, and N-1, the documentation of the
  reference file. The extractor, its evidence classifications and `adef/core`
  stay unchanged. Same exclusions; the work stops at the targeted independent
  acceptance gate.
  P-1 correction AUTHORIZED (2026-12-21, owner) after Grok's targeted review
  (F-1, N-1 closed): parameter identity kept apart from the verification of
  one file's values, consistently for settings and HP Tuners parameters, with
  configuration-dependent names and units respected; recorded as an adapter
  principle in ARCHITECTURE.md. Same exclusions; no other adapter registered,
  no MCP; the work stops at the targeted independent acceptance gate.
  P-2 correction AUTHORIZED (2026-12-21, owner) after Grok's review of 0.1.2
  (F-1, N-1 closed; P-1 open pending P-2): an inherited identity requires a
  supporting record whose evidence digest, recomputed with the extractor's
  own capture() and rules(), matches exactly; invalid records are not named;
  a modified value keeps a validly evidenced identity but is not confirmed.
  Extractor, core and common command unchanged. Same exclusions; the work
  stops at the targeted independent acceptance gate.
  **Product Integration 01 is ACCEPTED** (2026-12-21, owner; REPORT.md §62)
  as `adef/extract.py` and the registered adapter `gm-e92-bin` 0.1.3, over
  the unchanged extractor 0.9.1, after Grok's final review ACCEPT. F-1, N-1,
  P-1 and P-2 are closed; no blocking finding is outstanding. The owner
  authorized commit, merge and push to GitHub `main`. No tag.
  **Accepted adapter principles** (2026-12-21, owner; binding on every later
  adapter; the wording in ARCHITECTURE.md "Identity is not verification"):
  (1) parameter identity is independent of source-specific value
  verification; (2) firmware-only identities are not unidentified
  parameters; (3) historical identity evidence must be valid and applicable
  to the current configuration; (4) matching evidence digests establish
  consistency, not independent authenticity; (5) unverified values are
  never described as confirmed.
  **Release-specific exception** (2026-12-21, owner): PI-01 is accepted on
  one independent review, Grok's, instead of two, because Antigravity
  remains temporarily deferred with owner approval. Its review is deferred,
  not cancelled. The exception holds for PI-01 only. It changes neither A.1
  nor the two-reviewer practice for later releases.
  Recommended next, not authorized: PI-03, ADEF MCP integration. It needs
  separate owner authorization; until then any MCP server stays not
  authorized. PI-02 was authorized next (below).

- **Product Integration 02 is AUTHORIZED** (2026-12-22, owner) from the
  accepted `9b22715`, on branch `product/integration-02`: registration of the
  accepted MoTeC M1 adapter `motec-m1-pkg` 0.3.1 with the common command,
  reusing its `detect()` and `extract()`, under the five adapter principles
  above. For this scope only, it lifts "any further change to `adef/`" and
  "registering its adapter" below. Optional reference enrichment stays with
  the standalone interface; the common command discloses that none was
  supplied. Not authorized: reopening MoTeC M1 reverse engineering, a core
  change, PI-03, changes to Garage or AEL, commit, merge, push or tag. The
  work stops at the independent implementation acceptance gate.
  **Product Integration 02 is ACCEPTED** (2026-12-22, owner; REPORT.md §63):
  `motec-m1-pkg` 0.3.1 is registered, after Grok's implementation review
  ACCEPT with no blocking finding. The owner authorized commit, merge and
  push to GitHub `main`. No tag.
  **Holdout locks retained** (2026-12-22, owner): H1 and H2 stay refused by
  `motec_m1_holdout_lock.json`. Retiring the locks is possible future work
  and needs separate owner authorization.
  **Release-specific exception** (2026-12-22, owner): PI-02 is accepted on
  one independent review, Grok's, instead of two, because Antigravity
  remains temporarily deferred. Its review is deferred, not cancelled. The
  exception holds for PI-02 only. It changes neither A.1 nor the
  two-reviewer practice for later releases.
  Recommended next, not authorized: PI-03, ADEF MCP integration. It needs
  separate owner authorization.

- **Product Integration 03 is AUTHORIZED** (2026-12-22, owner) from the
  accepted `6bb45a1`, on branch `product/integration-03`: a local MCP server
  over the common extraction command and the adapter registry, stdio only,
  with the official MCP Python SDK. For this server only, that SDK is an
  owner-authorized exception to A.4; its dependencies stay apart from `adef/`,
  which remains standard library only. The accepted adapter principles above
  bind the server: it may not upgrade, suppress or reinterpret a class of the
  extractor. Not authorized: registering another adapter, changing an accepted
  extraction algorithm or `adef/core`, retiring the M1 holdout locks, resuming
  E92-COMP-01, C4, Round 7, changes to Garage or AEL, remote hosting,
  calibration modification, ECU writing or flashing, a change of the user's
  global MCP configuration, commit, merge, push or tag. The work stops at the
  independent implementation acceptance gate.
  **Product Integration 03 is ACCEPTED** (2026-12-22, owner; REPORT.md §64):
  ADEF MCP server 0.1.0, after Grok's independent review ACCEPT with no
  blocking finding, and after the intermittent detection of mutation 78 was
  explained (§64.4; no correction needed). The owner authorized commit and
  push to GitHub `main`. No tag.
  **Release-specific exception** (2026-12-22, owner): PI-03 is accepted on
  one independent review, Grok's, instead of two, because Antigravity
  remains temporarily deferred. Its review is deferred, not cancelled. The
  exception holds for PI-03 only. It changes neither A.1 nor the
  two-reviewer practice for later releases.
  Recommended next, not authorized: deployment on Game 1 and an
  authenticated Claude Code test. Installing the server globally and
  changing the global MCP configuration need separate owner authorization.

- **Product Integration 04 is AUTHORIZED** (2026-12-22, owner) from the
  accepted `92ad91e`, on branch `product/integration-04`: a standalone Windows
  application (`adef_gui/`) over the accepted extraction and MCP code, with a
  desktop shortcut. It uses Tkinter, part of Python, and the environment that
  the MCP server already has; it adds no dependency. The accepted adapter
  principles above bind what it shows. Not authorized: manufacturer-specific
  logic in the application, changes to accepted extractors, reference data,
  original calibration files or unrelated worktrees, combining it with a
  revision of the VIN policy, commit, merge, push or tag. The work stops at
  the independent implementation acceptance gate.
  - **Codex's independent review: AMEND BEFORE ACCEPTANCE**, accepted by the
    owner (2026-12-22), who authorized a targeted corrective implementation of
    PI04-R01 (export safety) and R02 (import authorization), both blocking, R03
    (cancellation and progress) and R04 (interface). Not authorized: changes to
    extraction algorithms, the MCP core or evidence classifications, another
    integration milestone, commit or push. The work stops at the targeted
    independent acceptance. Grok conducts it: Codex and Antigravity are
    deferred for the moment (usage limits), which changes no standing rule.

  **Product Integration 04 is ACCEPTED** (2026-12-22, owner; REPORT.md §65):
  ADEF Desktop 0.1.1, after Grok's independent review ACCEPT with no blocking
  finding. PI04-R01 to R04 are closed. The owner authorized commit and push to
  GitHub `main` and the update of the Game 1 installation. No tag.
  **Release-specific exception** (2026-12-22, owner): Codex's review of 0.1.0
  and Grok's acceptance of 0.1.1 are the independent review evidence of PI-04.
  The owner waives any remaining reviewer requirement for PI-04 only. Codex
  and Antigravity are deferred for the moment. A.1 and the practice for later
  releases do not change.
  Not authorized: any of the priorities listed in ENGINEERING_BACKLOG.md.

- **Privacy governance revision** (2026-12-19, owner): A.6 now protects
  personal, confidential and security-sensitive information only, and
  permits engineering information. This supersedes, from that date on, the
  stricter package practice of the GM E92 rounds: the redaction of
  calibration readings, calibration names, platform labels and flash
  hashes, including the "fail-closed redaction of calibration readings"
  named in the group B corrective entry above. That entry and the packages
  built under it stay as historical record. Reviewer access to earlier
  withheld packages is restored where they hold no protected information.
  The suspended E92-COMP-01 plan decision D8 ("shared packages carry no
  calibration values") is to be revisited under A.6 if that work resumes.
  No extraction result, acceptance decision or completed research is
  reopened by this revision.

- **E3.3-A is ACCEPTED WITH DOCUMENTED LIMITATIONS** (2026-12-09):
  MaxxECU investigation, validation and adapter design (REPORT.md §38).
  Binding decisions: preserve the lambda status codes, but map all three
  (`---`, `Warmup`, `ERROR`) to `MISSING` in the derived measurement
  channels and never count them in physical statistics; MX-01 and MX-04
  are referred to Garage's owner, and E3.3 does not depend on them; exact
  integer 10 µs timestamps, verified against every token; the outer
  filename is omitted and internal member names are pattern-checked;
  derived channels are allowed, with source and derived coverage kept
  distinguishable.
- **E3.3-B is ACCEPTED WITH DOCUMENTED LIMITATIONS** (2026-12-09):
  production implementation (REPORT.md §39–§41). `maxxecu-log-shim`
  0.1.2 is accepted for progression. Findings B-F01 (exact,
  type-specific numeric preservation) and B-F02 (no denominator when
  declared channel counts conflict) are accepted and closed.
- **E3.3-C is ACCEPTED WITH DOCUMENTED LIMITATIONS** (2026-12-09; REPORT.md
  §42, §43). E3.3-A, E3.3-B and E3.3-C, and every associated review
  finding, are closed. Commit and push of the E3.3 milestone to
  `origin/main` (no force) are authorized. Scope as accepted:
  - Re-confirm, on the accepted adapter:
    - the regression suites;
    - source and Garage integrity;
    - channel and sample-position counts;
    - exact type-specific value reconciliation;
    - MTune comparison;
    - the final timestamp;
    - lambda status handling, calibration linkage, coverage, privacy
      and deterministic publication;
    - E3-S01–S08.
  - Reuse existing evidence where sufficient, and keep the established
    limitations.
  - Prepare the closeout report and evidence.
- **E3.4 "AiM telemetry integration" is ACCEPTED WITH DOCUMENTED
  LIMITATIONS** (2026-12-10; REPORT.md §54). It ran in three phases, each
  with its own review gate: E3.4-A (investigation, independent validation
  and adapter design), E3.4-B (production adapter), E3.4-C (final accuracy
  validation and closeout). All three are accepted. The limitations of
  REPORT.md §52.7 and §53.13 stand, and no further decoding coverage is
  pursued. The closeout was committed and pushed as `8bf3c66` (no tag).
  - **E3.4-A is ACCEPTED WITH DOCUMENTED LIMITATIONS** (2026-12-09;
    REPORT.md §44, §45, §46.1). F01–F06 are accepted; F04 is subject to
    the source-specific restriction below.
  - **E3.4-B is ACCEPTED WITH DOCUMENTED LIMITATIONS** (2026-12-09;
    REPORT.md §46, §47, §48.1): the AiM adapter `aim-xrk-shim` 0.2.0,
    validation tool 0.4.0, the minimal core `rowAlignedWith` verification
    and 214 passing regression tests. It is E3.4-C's comparison baseline.
    Binding on E3.4-B, and carried into E3.4-C:
    - a standalone, unregistered `build_dataset()` over the validated
      byte reader, shared with the validation tool;
    - no AiM DLL, RaceStudio 3 or third-party dependency;
    - repeated-run exclusion ONLY for source sha256 `b50764ff…446b5f`,
      after its established boundaries and structural evidence are
      reproduced; every other source keeps repeated records, reported
      as an observation;
    - native record timestamps, record offsets, in-record ordinals,
      states and labels preserved, with row-aligned companions; no
      synthesized timestamp; vendor interpretations kept apart; disputed
      values as recorded; undecoded records in coverage; GPS per A.9;
    - `rowAlignedWith` manufacturer-independent, the two-column TSV
      unchanged, backward compatible;
    - the canonical unit describes the published (stored) number; vendor
      display units, conversions and confidence are kept separate, and
      an unestablished stored unit is unknown (F01);
    - the approved source is refused whenever its established exclusion
      is not reproduced, including when no run is detected (F04);
    - the two existing recordings remain the acceptance corpus; no new
      decoding rules without separate authorization.
  - **E3.4-C is ACCEPTED WITH DOCUMENTED LIMITATIONS** (2026-12-10,
    ChatGPT and Grok; REPORT.md §54). History: authorized 2026-12-09
    (REPORT.md §48) for expanded validation and final engineering, and
    submitted for independent review (§48.10). The
    review returned **AMEND BEFORE ACCEPTANCE** (F01–F12, GRO-01–GRO-12).
    **Round 2** corrective engineering is complete and **SUBMITTED FOR
    INDEPENDENT REVIEW** (§49). F02 (sample validity, E3-S06) is
    **stopped at the core design gate**: the manufacturer-independent
    validity proposal awaits review, and **no core change is authorized
    until the owner says so**. 2026-12-10: the reviewers accepted the
    direction subject to binding amendments V-A01–V-A08; the amended
    proposal (REPORT.md §50) was **accepted for implementation**
    (V-A01–V-A08 binding, safeguards S01–S05). The implementation
    (REPORT.md §51: core validity companions in `adef/core/timeseries.py`
    only, `aim-xrk-shim` 0.5.0, tool 0.7.0) was reviewed: **AMEND**
    (one verification-reporting defect). The correction (REPORT.md §52:
    a declared but failed validity assessment now fails the parent and
    is never reported as assessed) was independently reviewed (ChatGPT,
    Grok) and **F02 is ACCEPTED WITH DOCUMENTED LIMITATIONS**
    (2026-12-10); the engineering baseline is 306/306. The final
    independent holdout evaluation of H4–H7 (REPORT.md §53: the
    original frozen run plus an independent audit and reproducibility
    run; Claude Code owns the evaluation and the milestone
    documentation) exposed no acceptance-blocking defect and is
    **ACCEPTED WITH DOCUMENTED LIMITATIONS** (2026-12-10, ChatGPT and
    Grok; REPORT.md §54). No decoding rule, validity rule, provenance
    entry, implementation file or test was changed from it. The
    holdouts stay validity-unassessed. `(G` 20/2, `(G` 4/2 and `(M` 6/4
    were not present (not evaluated); `(M` 6/4 remains provisional.
    H1–H3 stay labelled regression. The accepted implementation is the
    30-file freeze recorded in REPORT.md §54.7. No commit, push, tag or
    adapter registration until the owner authorizes it. The §25.9
    historical personal name was redacted under a specific
    owner-authorized exception to A.8 (REPORT.md §54.9); Git history
    and tags are not rewritten. The
    following stays binding on the accepted E3.4-C work:
    - the approved corpus is frozen by sha256
      (`local/aim-xrk/e3.4c/CORPUS-MANIFEST.json`): V01–V12 working,
      H1–H3 reserved holdouts. No substitution without a documented
      reason and authorization. Other recordings from the holdout logger
      units (identified in the local manifest) are excluded from development use;
    - phases in order: C1 unmodified baseline evaluation of V01–V12
      (results retained before any correction); C2 targeted,
      evidence-supported engineering with positive and negative tests;
      C3 first evaluation of H1–H3 only after the implementation files
      are frozen and hashed. A holdout that exposes a defect stops the
      work for review; holdouts are never tuned against;
    - decoding rules only from source structure plus independent
      reference evidence, never from width alone; insufficient evidence
      keeps a record undecoded; no synthesized timestamps or reordered
      samples;
    - the 914 repeated-run exclusion stays bound to its sha256; no
      generalized exclusion rule without independent evidence and
      separate approval;
    - recorded values, stored units, vendor display units, conversions
      and physical accuracy stay distinct; original track metadata is
      preserved even when wrong (GPS-derived track identification is a
      future capability);
    - classification of a recording comes from its native format and
      internal metadata, never a folder name (`simdata` is misleading;
      simulator recordings in these archives are `.ibt`); conflicting
      metadata is preserved and uncertainty reported;
    - the vendor DLL remains an independent validation reference under
      the accepted execution controls (§44.3); MATLAB is not required and
      MATLAB exports are not a requirement or selection criterion;
    - XRZ, DRK, GPK, RRK, MoTeC, VBOX and MATLAB support are out of
      scope; no adapter registration; no core redesign (a needed core
      change is documented and stops the work for authorization).
  - Binding on E3.4: native per-channel timestamps and rates, with no
    common grid; five independent verdicts per channel; both verified
    recordings, with the third e46-canada recording excluded; the vendor
    DLL only in a standalone, offline, controlled tool, never in `adef/`,
    the repository or shared packages; GPS per A.9.
- **Still not authorized**: any further change to `adef/`; additional
  AiM decoding coverage or reopening accepted E3.4 engineering;
  registering the AiM adapter; reopening E3.1, E3.2 or E3.3 (including
  MaxxECU engineering); modifying Garage, AEL or DSSS; new architecture;
  any further REPORT.md redaction; rewriting Git history; any new
  release tag; reopening closed MoTeC M1 engineering or registering its
  adapter; reopening closed legacy ECU Manager (M800) engineering;
  reopening closed MaxxECU configuration and calibration extraction (closed
  2026-12-16; standalone tool only, the MaxxECU adapters stay unchanged).
  The owner-directed priorities, recorded in ENGINEERING_BACKLOG.md, are:
  (1) MoTeC M1 ECU configuration and calibration extraction (closed
  2026-12-15); (2) legacy MoTeC ECU Manager configuration and calibration
  extraction (closed 2026-12-16); (3) additional data-logging formats afterward. Both MoTeC
  families are to be developed toward reliable, independently validated
  extraction.
- **No new release tag beyond `v0.2.1-e2`** is authorized yet; that tag
  and its underlying commit must remain unchanged.
- E3.1's accepted architecture (Part B) carries eight mandatory
  engineering safeguards for any future time-series work, E3-S01
  through E3-S08 — dataset generation integrity, comprehensive
  integrity verification, publication safety, clock identity, GPS data
  preservation, sample validity, coverage correctness, and integrated
  (not siloed) infrastructure testing (REPORT.md §35). These are
  binding on E3.3 once it begins, not merely historical.
