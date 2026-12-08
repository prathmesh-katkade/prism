# PRISM — one-month delivery sprint

## Objective

Import → inspect → clean → SQL/statistics → visualize/forecast → report,
with Atlas providing contextual assistance, polished consistently across
workspaces, packaged as a release suitable for a data-science portfolio demo.

## Schedule

- Start date: **2026-12-09** (Asia/Kolkata)
- Provisional deadline: **2027-01-08** (30 calendar days later)
- Timeboxes below are planning allocations, not completion claims.

| Days | Focus |
|---|---|
| 1 | Close/contain the large-file interruption |
| 2–3 | Close SQL/Visualize; audit forecasting + Atlas |
| 4–13 | Forecasting — main implementation investment |
| 14–19 | Atlas workspace experience completion |
| 20–24 | Shared presentation + workspace-specific polish |
| 25–27 | Integrated native workflows, performance, defect fixes |
| 28–30 | Release verification, packaging, demo, contingency |

## Scope exclusions (this month)

- Model recruitment, promotion-policy changes, new agent orchestration for Atlas.
- Arbitrary desktop control or cloud integration for Atlas.
- A parallel CSS framework or frontend-language rewrite.
- Regenerating mascot/concept art from scratch (use approved assets only).
- Merging to `main` or tagging a release without explicit landing authorization.
- Architectural storage rewrites for very-large-file support beyond the
  conservative supported boundary recorded in this doc, unless the user
  explicitly trades that against the deadline.

## Ranked acceptance checklist

1. **Large-file reliability (Day 1)** — real native import of the user's
   492 MB / 3,002,458-row CSV, with honest stage timing, memory
   observations, and restart persistence. *(status: see Current milestone)*
2. **SQL Lab / Visualize closeout** — finish already-started presentation
   work against `docs/sql-visualize-finish-v1`'s own acceptance material;
   no redesign. *(status: not yet audited this sprint — prior rounds left
   it at "ready for visual acceptance", not yet owner-accepted)*
3. **Forecasting — main investment** — time-axis validation, baselines,
   honest backtested evaluation, uncertainty, reproducibility, tests.
   *(status: audited — time-axis validation, uncertainty intervals,
   reliability caveats, provenance, and tests were already solid going in;
   naive/seasonal-naive baseline comparison was confirmed absent and is now
   implemented and tested (`2c6eada`). Still absent: accuracy-by-horizon
   breakdown, explicit disclosure of duplicate-timestamp averaging /
   missing-period interpolation in `prepare_series()`.)*
4. **Atlas workspace completion** — entry/open/close, context, plan/review
   hierarchy, approval for mutations, honest fallback behavior.
   *(status: not yet audited this sprint; prior Atlas feature branches are
   all dormant since Sept–Oct 2026 and appear to predate/feed `main`)*
5. **Cross-workspace polish** — shared layer first, then workspace-specific.
6. **Connected verification + release packaging** — representative
   end-to-end workflows, full gates at a named SHA, native executable
   proof, portfolio evidence (2 demos).

## Current milestone and blocker

**Milestone:** Day 1 — large-file reliability. Found and fixed a **third**
bottleneck this session (frame re-deserialization cost on every repeat
read, not just upload) that neither prior fix touched — found specifically
*because* this session insisted on testing the real native restart cycle
instead of trusting the earlier endpoint-level proof. See `HANDOFF.md` for
the measured numbers.

**Blocker:** the user's PRISM window is currently open, running the
pre-cache-fix sidecar (`target/release/prism-api.exe` predates `e44f135`).
Swapping in the fixed binary needs the app closed first — this session
does not force-close a user's running app. Exact next command is in
`HANDOFF.md`.

**Second session (same day):** completed the forecasting end-to-end
workflow's remaining REQUIRED CORRECTNESS items — data-treatment
disclosure, evaluation-window display, a structural leakage regression
test (`1fcd0cf`) — then, following this round's own "check CI first"
instruction, found and fixed a real `phase-1-web` CI failure at `1fcd0cf`
(`5627fb1`): a possibly-undefined TS field the local `apps/web`-scoped
typecheck had missed but CI's root-level one caught. See `HANDOFF.md`.

**Also delivered (Phase 3 start):** forecasting now compares
every result against a naive/seasonal-naive baseline on the same holdout
(`2c6eada`) — the first concrete increment of the month's main investment,
not just an audit.

## Implementation / verification / remote / desktop-build status

- **Branch:** `prism/sql-visualize-finish-v1`
- **HEAD:** `0a337d7ff3615a753ef6a8acc05b1c0652186e4d` (matches origin, matches
  the prompt's own "last audited branch HEAD" — confirmed via `git fetch` +
  `git rev-parse` this session)
- **origin/main:** `a2a75f9946606f3eb65166cd827606a83a51d5d3` (unchanged
  since 2026-11-14; this branch is the active line of work, not main)
- **Desktop build:** `app.exe` at
  `apps/desktop-shell/src-tauri/target/release/app.exe`, built 2026-12-03
  14:06 IST from source `fedb0c7` — **predates** `0a337d7`'s analytics fix
  at the Rust/frontend layer, but neither of those two commits touched
  Rust or frontend code, only `apps/api` and `packages/overview-analytics`
  (Python), so the existing `app.exe` remains valid; only the **sidecar
  binary** needed rebuilding, which is done
  (`apps/desktop-shell/src-tauri/binaries/prism-api-x86_64-pc-windows-msvc.exe`,
  rebuilt 2026-12-03 14:31 IST, contains both fixes).
- **Not yet done this sprint:** relaunching the app so it actually spawns
  the rebuilt sidecar, and proving the full real-file workflow end to end
  through that live pairing.

See `HANDOFF.md` for the exact resumption command and `BACKLOG.md` for
deferred items.
