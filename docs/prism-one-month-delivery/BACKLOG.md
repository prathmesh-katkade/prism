# Backlog — deferred ideas and explicit scope tradeoffs

Append-only within a dated section; don't rewrite history, add a new dated
entry when an item's status changes.

## 2026-12-09

- **Large-file architectural rework** (e.g. moving dataset-revision storage
  off a single `frame_json` text blob and onto a chunked/columnar format) —
  deferred. The streaming-upload and sampled-heuristics fixes already landed
  (`fedb0c7`, `0a337d7`) remove the two measured ~50-100s/multi-GB-copy
  bottlenecks for a ~500 MB file; a full rework is only worth doing if the
  conservative supported boundary (to be measured and recorded this
  session) turns out too small for real usage. Effort: large (multi-day),
  touches `durable_dataset_store.py`'s schema. Blocks: nothing in the
  current month's priorities unless the boundary proves inadequate.
- **Atlas feature branches** (`atlas/vnext-surface`, `atlas/vnext-step2`,
  `atlas/production-investigation-v1`, `atlas/investigation-collaboration-ui`,
  `atlas/async-deep-refinement`, `atlas/base-model-upgrade-2026-09`,
  `atlas/bench-harness-fix`) are all dormant since Sept–Oct 2026, last
  commit before `origin/main`'s own most recent commit (2026-11-14). Not
  yet determined whether their work already landed on `main` by another
  route or is still outstanding. Needs inspection before the Atlas audit
  (Phase 2C) claims anything about what's "already agreed" — don't assume.

## 2026-12-09 (second session — locked product direction)

- **Accuracy-by-horizon breakdown** for forecasts (currently one aggregate
  MAE/RMSE/MAPE for the whole holdout, not broken down per forecast step).
  Deferred from the forecasting disclosure work this session — small,
  well-scoped, not blocking anything else. Effort: ~0.5 day.
- **Decompose/changepoints NL entry points** ("Show the trend, seasonality
  and residual variation" from the locked examples) — deliberately deferred
  to Slice 2, which explicitly owns trend/seasonality explanation. The NL
  engine this session only supports `kind="forecast"`; extending the same
  `/workspace-proposals` pattern to decompose/changepoints is a small
  follow-on (the schema-constrained-prompt pattern is now established) once
  Slice 2's own scope is being built anyway. Effort: ~0.5–1 day, bundle with
  Slice 2.
- **Goal-gap and scenario NL support** ("Are we on track...", "What
  improvement would be required...") — explicitly Slice 2/3 scope, not
  Slice 1. Do not build ahead of the goal/scenario contracts those slices
  define.
- **Demonstration dataset download + end-to-end run** for the selected
  UCI Online Retail dataset (see `CURRENT-RELEASE.md`) — selection and
  license/limitation documentation is done; actually fetching, aggregating
  to daily/weekly revenue, and running it through the forecasting engine
  as the polished demo is still open. Effort: ~0.5–1 day (data prep +
  running the real native workflow + capturing evidence), depends on the
  native build actually being reachable (see the standing native-build
  blocker in `HANDOFF.md`).
- **Banking demonstration dataset** (Slice 5) — not yet researched. Needs
  the same verifiable-provenance/license/history bar as the retail one.
  Candidates to check first: central-bank-published aggregate payment/cash
  series (verifiable provenance, usually permissive terms), rather than a
  crowd-sourced Kaggle banking dataset (individual-transaction banking data
  also raises the credit-scoring/fraud exclusion risk if not clearly
  aggregate).

## 2026-12-26 (fifth session — Slice 3 landed)

- **Scenario NL support** ("What if sales grew 10%...") was deliberately
  *not* wired into `workspace-proposals.py` this session — Slice 3 shipped
  with a manual percentage-input UI only. Given the local Ollama model's
  already-documented latency (~94ms/token) and the horizon-unit-translation
  accuracy limit (see `HANDOFF.md`), adding a second schema-constrained NL
  path before Slice 1's existing one is fully solid seemed like the wrong
  next bet. Effort if picked up: ~0.5 day (the `kind="forecast"` pattern in
  `workspace_proposals.py` generalizes directly to `kind="scenario"`).
- **Two pre-existing backend test failures**, found while running the full
  suite this session, in modules untouched by Slice 3:
  `test_atlas_combined_sft_dataset.py::test_combined_sft_dataset_route_includes_synthetic_teacher_end_to_end`
  (a real cross-split near-duplicate leakage error, not a fixture issue) and
  `test_phase8c_lineage_traversal.py::test_ancestors_never_cross_into_a_different_fingerprint_sharing_the_same_revision_number`
  (`ValueError: Analytical object 'fp_child' is already registered.`). Both
  reproduce even run completely alone, confirming they are not new/caused by
  this session (nothing in `durable_registry.py`, `atlas_combined_sft_dataset.py`,
  `atlas_foundry_routes.py`, or `lineage.py` was touched). Not investigated
  further — out of this session's bounded scope — but worth a dedicated look
  before any Atlas-dataset or lineage-traversal work (Slice 4) relies on
  either path.
- **One confirmed-flaky CI job**, not a regression: `phase-1-web` failed once
  at this session's push (`591263e`) on
  `clean-workspace.test.tsx > never overwrites one dataset's stored Atlas
  conversation with another's when switching between them` — leftover
  localStorage entries from other tests in the same file leaked in
  (`localStorage` is never cleared in the shared `apps/web/src/test/setup.ts`
  global `afterEach`, only per-file where each file remembers to do it).
  Reran clean on the identical SHA (`gh run rerun <id> --failed`) — passed.
  Reproduced locally 7× (isolated + full-file + full-suite) with zero
  failures, consistent with CI-only worker/order sensitivity. A real fix
  (a global `localStorage.clear()` in `setup.ts`'s `afterEach`) would remove
  this class of flake outright — small, not attempted this session since it
  touches shared test infrastructure outside Slice 3's bounds.
- **Stray local build artifact**, not committed, not CI-visible: a doubled
  path `apps/desktop-shell/src-tauri/apps/desktop-shell/src-tauri/target-*`
  (Rust `.fingerprint`/`target` output nested one extra `apps/desktop-shell/
  src-tauri/` level deep) was found untracked in the worktree at the start of
  this session — predates this session's work, harmless for git/CI (not
  matched by `.gitignore`'s literal `target/` pattern because of the extra
  nesting, but never staged), only noticed because it broke a local
  `eslint apps packages` run until excluded with `--ignore-pattern`. Safe to
  delete whenever convenient; left untouched this session since cleaning it
  up wasn't asked for and it isn't blocking anything real.
