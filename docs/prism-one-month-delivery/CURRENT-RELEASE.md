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
| 1 | Complete prompt-to-forecast workflow | **Proven end-to-end against the real local model and a real public dataset** (`a78c96d`) — the exact milestone demonstration prompt succeeds live, including trend/seasonality and a cumulative target gap in the same response. See `HANDOFF.md` for the full transcript. Remaining: accuracy-by-horizon breakdown (small); the model's own horizon-unit translation from vague time phrases ("three months") is imperfect on small local models — documented as a limitation, not blocking. | 0.5 day |
| 2 | Explanation + goal gap | Trend/seasonality and bare numeric target-gap arithmetic now ship as part of Slice 1's forecast response (`54c2ba3`) — reusing `decompose_series()` exactly, and pure cumulative-sum arithmetic for the gap. **Not yet implemented**: a visible *structured* goal definition (metric/deadline/scope/constraints beyond a bare number), and the explicit forecast/arithmetic/scenario/causal distinction as its own UI concept. | 2–4 days (narrowed from the original 3–5, since the core arithmetic already exists) |
| 3 | Scenarios + reports | **Explicit assumption-driven scenarios shipped** (`591263e`) — one or more user-stated percentage adjustments applied as pure arithmetic to the preserved baseline forecast, with a per-outcome target gap and a required-change-to-target figure, all explicitly disclosed as non-causal/non-probabilistic. Live-verified against the real packaged native sidecar binary. **Not yet implemented**: the full report export (chart/values/evaluation/gap/assumptions/limitations/repro settings bundled as one artifact) and scenario NL support. | 1–2 days (report export only) |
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

**Done** (fourth session): downloaded, aggregated (to 305 days of net
daily revenue, disclosed preparation steps), and run end-to-end through
the real packaged sidecar via the exact milestone demonstration prompt,
against the real installed local model — see `HANDOFF.md` for the full
transcript and numbers, which remains the standing proof. **Note**: the
prepared CSV and raw transcript files themselves were in a scratch
directory that a machine restart cleared before the fifth session began;
the documented proof is unaffected, but re-running the literal prompt
again would need the dataset re-fetched from UCI first. **Not yet done**:
the user has not personally opened this in their own native app window
(all proof so far is via isolated test instances driven directly, since
computer-use/GUI control is unavailable in this session type).

## Native build status

Both `app.exe` and the sidecar have been rebuilt from the current HEAD
(`591263e`, fifth session) — see `HANDOFF.md` for hashes and build times.
The user's own PRISM window has not been open at any point since the
fourth session (a machine restart during the intervening 17-day gap
cleared every previously-running instance); all native verification
since has been via isolated test sidecar instances driven directly over
HTTP. Next session, or the user directly, should launch
`apps\desktop-shell\src-tauri\target\release\app.exe` against their own
real workspace.

## CI status

Checked and green at every pushed SHA this sprint except two incidents,
both found and resolved the same session they occurred: `1fcd0cf`'s
`phase-1-web` (a real defect, fixed in `5627fb1`), and one confirmed-flaky
`phase-1-web` failure at `591263e` requiring exactly one `gh run rerun`
(not a regression — a pre-existing `localStorage`-leak test-isolation gap,
see `HANDOFF.md`/`BACKLOG.md`). `591263e` (current HEAD) confirmed green
after that rerun. See `HANDOFF.md` for the exact run URLs.

See `HANDOFF.md` for the exact resumption command and `BACKLOG.md` for
deferred items and their tradeoffs.
