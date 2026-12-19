# ADEF — agent entry point

Read, in order, before starting any engineering task in this repository:

1. **[GOVERNANCE.md](GOVERNANCE.md)** — standing rules and current
   milestone authorization status. Always read this first; it is short
   and does not change often.
2. **README.md**'s "Current status" paragraph (near the top) — what's
   accepted and what isn't, right now.
3. **ENGINEERING_BACKLOG.md**'s `# Active` section for the current
   initiative — what's actually open to work on.
4. **[ARCHITECTURE.md](ARCHITECTURE.md)** — only the section relevant
   to the component you're touching, if any.

That's the minimum. Load more only when the task needs it:

- **REPORT.md** — the full historical record and acceptance evidence.
  Has its own index near the top; jump to the section you need rather
  than reading linearly. Load it when you need cited proof of a past
  decision, not by default.
- **ENGINEERING_BACKLOG.md**'s `# Deferred` section — only when the
  task is E2/Haltech-related.
- **ANTIGRAVITY_RESEARCH_PROMPT.md**, **tools/experimental/README.md**
  — only when touching those specific, self-contained areas.
- **GOVERNANCE.md A.6** — before anything leaves the git-ignored
  `local/` tree (a report, a review package, a shared log). It says what
  stays protected and what engineering information may be shared, for
  every agent alike.

Do not duplicate governing instructions here or anywhere else — if a
rule is missing from GOVERNANCE.md, add it there, don't restate it in
a new place.
