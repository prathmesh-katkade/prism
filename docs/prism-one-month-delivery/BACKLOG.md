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
