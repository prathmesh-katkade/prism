# PRISM — one-month delivery sprint

## Objective (locked)

A user can ask a business question in natural language and receive a
reproducible forecasting investigation:

Question → validated time series → baseline/model evaluation → forecast →
trend/seasonality interpretation → target-gap analysis → explicit
scenarios → report, with Atlas providing the agreed contextual assistance.

First polished demonstration: retail/product sales (dataset selected, see
below). Engine stays reusable for user uploads and existing SQL results.
Second demonstration: a banking/operational aggregate series (Slice 5).
Bounded stretch: market-microstructure research (Slice 6) — must not
displace the primary investigation.

## Schedule

- Start date: **2026-12-09** (Asia/Kolkata)
- **Provisional deadline: `2027-01-08` — unchanged, not restarted.**
- Timeboxes are planning allocations, not completion claims.

## Scope exclusions (this month)

- Model recruitment, promotion-policy changes, new agent orchestration for Atlas.
- Arbitrary desktop control or cloud integration for Atlas.
- A parallel CSS framework or frontend-language rewrite.
- Merging to `main` or tagging a release without explicit landing authorization.
- Credit scoring, individual lending decisions, fraud detection (explicitly
  outside Slice 5's banking reuse).
- Live trading, broker connectivity, production HFT (explicitly outside
  Slice 6).
- Fake target-attainment probabilities; invented elasticities; causal
  claims from observational data alone.
- Architectural storage rewrites for very-large-file support beyond the
  measured supported boundary (~500 MB / 3M rows, proven this sprint),
  unless the user explicitly trades that against the deadline.

## Locked implementation order and status

| Slice | Content | Status | Effort remaining (estimate) |
|---|---|---|---|
| 1 | Complete prompt-to-forecast workflow | **Core done** — validation, naive/seasonal baseline, leakage-free holdout, data-treatment disclosure, evaluation window, NL entry point reusing `/workspace-proposals` (`c1b7957`). Remaining: accuracy-by-horizon breakdown. | 0.5–1 day |
| 2 | Explanation + goal gap | Decompose/changepoints backend exists and is tested; goal definition (metric/target/deadline/scope), forecast-vs-target arithmetic, and the forecast/arithmetic/scenario/causal distinction are **not implemented**. | 3–5 days (new contract types, new endpoint, new UI panel) |
| 3 | Scenarios + reports | **Not implemented.** Needs a bounded assumption-editing UI, scenario contract, and export covering chart/values/evaluation/gap/assumptions/limitations/repro settings. | 3–5 days, depends on Slice 2's goal contract |
| 4 | Atlas experience + shared polish | AtlasDockPanel pattern exists for Clean; **not yet extended to Forecasting's investigation** (entry/clarification/history/evidence around the chart-led layout this slice specifies). Shared-component audit not started. | 4–6 days |
| 5 | Banking demonstration | Not started. Engine reuse should be straightforward given Slice 1's design (any regular time series works); needs a suitable public dataset and compatibility verification. | 1–2 days once Slices 1–2 are stable |
| 6 | Bounded microstructure research | Not started. First needs a feasibility assessment (data availability, reconstruction requirements) before any implementation — explicitly a research slice, not a committed build. | 2–3 days research, implementation unscoped until then |

Estimates are from inspecting the actual current code this sprint, not
assumed — see `HANDOFF.md` for the session-by-session detail each one is
based on.

## Demonstration dataset — selected and documented (2026-12-09)

**UCI "Online Retail"** (Chen, D., 2015, UCI Machine Learning Repository,
https://doi.org/10.24432/C5BW33) — chosen for verifiable provenance (a
long-standing, citable academic repository entry, not an unverified
community upload), explicit **CC BY 4.0** reuse terms, sufficient history
(541,909 transaction rows, 2010-12-01 to 2011-12-09, a UK-based online
gift retailer), and granularity that aggregates cleanly to daily/weekly
revenue (`Quantity × UnitPrice`) for forecasting.

**Documented limitations** (to carry into the actual demo, not hide):
some `Quantity` values are negative (returns/cancellations — needs an
explicit, disclosed treatment decision, not silent dropping); some rows
have no `CustomerID` (wholesale/guest orders); the series covers ~1 year
only (enough for weekly/monthly seasonality, not multi-year trend
claims); single-country-dominant (mostly UK), so cross-country
generalization claims would be unsupported.

**Not yet done**: actually downloading, aggregating, and running this
dataset through the engine end-to-end as the polished demo. That's the
concrete next step for Slice 1's demonstration requirement.

## Native build status

See `HANDOFF.md` — **unchanged across all sessions so far**: the user's
PRISM window has stayed open continuously, so none of this sprint's fixes
(large-file reliability, forecasting baseline/disclosure/leakage-test/NL
entry point) have reached the actual desktop app yet. The sidecar binary
is rebuilt and staged each session; the matching Tauri rebuild is blocked
by the same running-app file lock every time.

## CI status

Checked and green at every pushed SHA this sprint except one real failure
(`1fcd0cf`'s `phase-1-web`, fixed in `5627fb1`, reverified green). See
`HANDOFF.md` for the exact run URLs.

See `HANDOFF.md` for the exact resumption command and `BACKLOG.md` for
deferred items and their tradeoffs.
