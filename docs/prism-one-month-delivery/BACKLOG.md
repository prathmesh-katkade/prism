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
