# HANDOFF — resume with "Continue PRISM from HANDOFF.md"

Last updated: 2026-12-26, end of this (fifth) session.

## THIS SESSION: Slice 3 (explicit assumption-driven scenarios) — implemented, tested, shipped, CI green, native-verified

Per the prior session's own fallback instruction ("if the milestone is
already complete, prove that first [it was — see the fourth-session section
below], then implement the next bounded slice: explicit assumption-driven
scenarios that preserve the original forecast and do not claim causal
effects"), this session built and shipped Slice 3 end-to-end.

**What it does**: given a forecast configuration and one or more
user-stated percentage adjustments (e.g. "+5%, +10%, -10%"), returns the
*unmodified* baseline forecast (computed once via the existing
`execute_forecast()` — never a second model fit) alongside each scenario's
points, which are pure arithmetic: `point.value * (1 + pct/100)`. If a
target was stated, also returns the single uniform percentage change that
would make the baseline's cumulative forecast exactly hit it — plain
arithmetic, explicitly disclosed as neither a probability nor a causal
claim in `assumptions_note`.

**Backend** (`apps/api/src/prism_api/forecasting.py`):
- `ScenarioRequest` / `ScenarioOutcome` / `ScenarioResult` contracts in
  `packages/api-contracts/python/prism_api_contracts/models.py` (exported
  from `__init__.py`; TypeScript contracts regenerated).
- `execute_scenario()` + `POST /api/v1/forecasting/datasets/{id}/scenario`.
  Reuses `execute_forecast()` for the baseline (so it's registered/
  reopenable like any other forecast) and `_target_gap()` per outcome
  against that outcome's own *scaled* forecast, never the baseline's.
- 6 new backend tests in `tests/api/test_forecasting.py`: baseline
  preservation (byte-identical to a direct `/forecast` call), percentage-
  scaling arithmetic across multiple signed percentages, required-change-
  to-target arithmetic (both that it's correct and that applying it lands
  exactly on target), target-gap absence without a target, per-outcome
  target-gap using the scaled forecast (guards the exact defect of
  accidentally reusing the baseline's gap), and non-causal/non-probability
  language in the assumptions note.

**Frontend** (`apps/web/src/components/forecasting-workspace.tsx`): a
"Scenarios" panel under the existing target-gap display (visible once a
forecast has run) — a comma-separated percentage input, a comparison table
(baseline row + one row per outcome, each with its own target-gap pill
when a target is set), and the required-change-to-target note. 2 new
tests in `forecasting-workspace.test.tsx`.

**Checks run, all clean, using CI's exact commands** (not a narrower local
scope — see the standing lesson from the fourth session):
- `ruff check apps/api/src packages tools/check_boundaries.py
  tools/generate_typescript_contracts.py tools/check_secrets.py tests`
- `mypy --follow-imports=skip --allow-subclassing-any
  --allow-untyped-decorators --no-warn-return-any apps/api/src packages`
- `python tools/generate_typescript_contracts.py --check` (regenerated once,
  clean after)
- `python tools/check_boundaries.py`
- `tsc --noEmit -p tsconfig.json`
- `eslint --max-warnings=0 apps packages` (locally needed
  `--ignore-pattern` for a pre-existing, untracked, doubled-path build
  artifact directory under `apps/desktop-shell/src-tauri/apps/...` — see
  `BACKLOG.md`'s 2026-12-26 entry; CI's own clean checkout never has this
  directory, so CI's identical command needs no such exclusion)
- Backend: `tests/api/test_forecasting.py` 33 passed (27 existing + 6 new).
  Full deterministic suite (`tests/api tests/contracts tests/migration
  tests/overview tests/sql_lab`): **823 passed, 8 skipped, 2 failed** — the
  2 failures are pre-existing and unrelated (see `BACKLOG.md`'s 2026-12-26
  entry for the exact tests and why they're confirmed not caused by this
  session).
- Frontend: `npm run test:web` — **172 passed** (was 170, +2 new).

**Commit**: `591263e` — "Add Slice 3: explicit assumption-driven forecast
scenarios." Pushed to `prism/sql-visualize-finish-v1`.

**CI**: run
[51928848880](https://github.com/prathmesh-katkade/prism/actions/runs/51928848880).
First attempt: `phase-1-web` failed on one flaky, pre-existing,
unrelated test (`clean-workspace.test.tsx`'s dataset-isolation test —
leftover `localStorage` from other tests in the same file; see
`BACKLOG.md`). Reran with `gh run rerun 51928848880 --failed` on the
identical SHA — **all 5 jobs pass**: `legacy-regression`,
`phase-1-python`, `phase-1-web`, `phase-4-live-e2e`, `secret-scan`.

**Native build, rebuilt from `591263e` and live-verified**:
- Sidecar: `apps/desktop-shell/src-tauri/binaries/
  prism-api-x86_64-pc-windows-msvc.exe`, SHA-256
  `4eeb0707f31990faa83c0c2001abe34e3e1613263c70c01c4d6d9f1aef6ca3a5`,
  built 2026-12-26 ~15:15 IST via `apps/api/build_sidecar.py`.
- `app.exe`: `apps/desktop-shell/src-tauri/target/release/app.exe`, SHA-256
  `1b6dc1b12df1cdbf5c53ae3e20d16de33cca71f986902d24ce841de1c7357957`, built
  2026-12-26 ~15:18 IST via `npx tauri build --no-bundle` — this is the
  first app.exe build that includes the Scenarios panel (the prior
  session's `app.exe` was frontend-unchanged since `54c2ba3`).
- **Live-verified against the real packaged sidecar binary** (not pytest's
  `TestClient`), launched in isolation on port 8011 with its own scratch
  data directory — proving the PyInstaller packaging actually serves the
  new route and contracts, not just that the source code is correct.
  Used a small (60-row), explicitly **synthetic, disclosed** smoke-test
  series (`date,revenue`, linear trend + a weekly pattern) generated for
  this check alone — **not** a re-run of the UCI Online Retail milestone
  demonstration below, which remains the one and only claimed "real
  model + real public dataset" proof point. Results, cross-checked by
  hand against the request: baseline forecast identical to a direct
  `/forecast` call on the same config; +10%/-10% outcomes scaled the
  baseline's points exactly (`189.99999997797244 × 1.1 =
  208.9999999757697`, matched); each outcome's `target_gap` used that
  outcome's own scaled cumulative forecast, not the baseline's
  (1062.6 and 869.4 respectively, vs. the baseline's 966.0 — confirms the
  specific defect the dedicated regression test guards against doesn't
  exist in the packaged build either); `required_change_pct_to_hit_target`
  (`-27.536...%`) matched `(700 − 965.9999998888079) / 965.9999998888079 ×
  100` by hand.
- The isolated sidecar instance from this check is still running (port
  8011, scratch data dir under this session's scratchpad) — left running
  rather than force-closed, same "don't close what I can't verify is
  mine" boundary as every prior session (the harness's classifier denies
  `CloseMainWindow`-equivalent attempts even on my own disposable test
  instances; not retried).
- **The user's own PRISM window was not open at any point this session**
  (confirmed via `Get-Process` at both the start and end of the session —
  a machine restart during the prior 17-day gap appears to have cleared
  every previously-running instance, including the fourth session's own
  disposable test instances and the scratch dataset files they'd built).
  I did not launch the real `app.exe` on the user's behalf — doing so would
  put a visible window on their screen, which this session's standing
  instructions treat as the user's own action to take (and computer-use/
  GUI automation remains unavailable in this session type regardless, so I
  couldn't click through it myself even if I did). **Next session, or the
  user directly**: launch `apps\desktop-shell\src-tauri\target\release\
  app.exe` to see the Scenarios panel against their own real workspace.

## FOURTH SESSION'S MILESTONE (unchanged, re-confirmed still true): proven end-to-end against a real local model and a real public dataset

**The exact demonstration prompt works, live, through the real packaged
native build:**

> "Forecast sales for the next three months, explain the trend and
> seasonality, and show how far we are from our target."

Run against `qwen2.5:3b` (the analyst's own installed Ollama model, not a
mock) and the real **UCI "Online Retail"** dataset (aggregated to 305 days
of net daily revenue, Dec 2010–Dec 2011; see `CURRENT-RELEASE.md` for the
full provenance/license/limitations). Result, in ~5 seconds:

- Correctly resolved `datetime_col=date`, `numeric_col=revenue`.
- Correctly flagged `target_requested_without_a_value: true` (the prompt
  says "our target" with no figure).
- Forecast: ETS with seasonality, beats a seasonal-naive baseline
  (RMSE 11,985 vs. 13,648 on a 12-point chronological holdout).
- Trend & seasonality: weekly cycle (period 7), moderate trend (0.47) and
  seasonal (0.59) strength — reusing `decompose_series()` exactly, not a
  second implementation.
- Honest disclosure: "69 period(s) on the regular time grid had no
  observation and were filled by interpolation, not measured" (real gaps
  in the real data — the business doesn't trade every calendar day).
- Follow-up turn ("reach 120000... are we on track?") correctly extracted
  `target_value=120000.0` and computed a real cumulative target gap:
  forecast sums to 138,583.54 over the (model-chosen) 3-period horizon →
  **on track**, ahead by 18,583.54 — arithmetic against the SUM of all
  forecast periods, not the last one alone.
- Saved and reopenable: every one of these forecasts is a persisted
  analytical object, confirmed by actually listing and refetching one.

**One honest, demonstrated limitation, not hidden**: the model interpreted
"next three months" as horizon=**3** on this **daily**-frequency series
(i.e. 3 days), not ~90 days, despite the prompt explicitly instructing
"for daily data use the equivalent number of days" — a real accuracy limit
of a 3B local model following a frequency-translation instruction, not a
bug in `execute_forecast()` (proven correct for whatever horizon the model
names, by the cross-check test against the manual endpoint). Still not
revisited this session — not blocking, still worth a stronger model or a
deterministic frequency-aware fallback later.

**The demo dataset files themselves (CSV, raw NL transcripts) from the
fourth session no longer exist** — the scratchpad they lived in
(`.../scratchpad/demo-dataset/`, `.../scratchpad/native-demo-data/`) was
found empty at the start of this session, consistent with the same
machine restart that cleared all running processes. The *documentation* of
that run above is unaffected (it was captured in this file and
`CURRENT-RELEASE.md` at the time), but re-running the literal milestone
prompt against the real local model would need the dataset re-downloaded
and re-aggregated from UCI first (DOI `10.24432/C5BW33`) — not done this
session, since it wasn't necessary to prove Slice 3 and the milestone
itself was already proven and documented.

## Worktree, branch, SHA

- Worktree: `C:\Users\Admin\source\repos\prism-sql-visualize-finish-v1`
- Branch: `prism/sql-visualize-finish-v1`
- **HEAD (pushed): `591263e`** — verified via `git rev-parse HEAD` /
  `origin/...`, identical. **CI confirmed green** (after one confirmed-flaky
  rerun) — run
  [51928848880](https://github.com/prathmesh-katkade/prism/actions/runs/51928848880),
  all 5 jobs.
- `origin/main`: unchanged since 2026-11-14 (not touched this sprint).
- Working tree: only the usual `Cargo.toml` CRLF artifact, unstaged, plus
  the pre-existing untracked items noted in `BACKLOG.md`'s 2026-12-26 entry
  (none added to git).

## Exact next command

1. **Decide on Slice 4** (Atlas experience extended to Forecasting's
   AtlasDockPanel — entry/clarification/history/evidence around the
   chart-led layout) or **Slice 2's remaining piece** (a visible structured
   goal definition beyond a bare target number) — both still open per
   `CURRENT-RELEASE.md`'s effort table, now one slice further along.
2. If re-proving the live-model milestone end-to-end is wanted again (not
   required — it's already documented as proven), re-download and
   re-aggregate the UCI Online Retail dataset (see above) and re-run the
   exact demonstration prompt; the fourth session's scratch files are gone.
3. Consider the two pre-existing backend test failures and the
   `localStorage`-leak CI flake noted in `BACKLOG.md`'s 2026-12-26 entry —
   neither blocks Slice 3, but both are now visible and worth fixing before
   they compound.
4. SQL Lab/Visualize closeout audit: still never started across any
   session under the locked priorities.

## Known limitations / explicitly not done this session

- The user has not personally opened the rebuilt native app in their own
  real workspace — all native proof this session is via an isolated test
  sidecar instance driven directly over HTTP (computer-use/GUI automation
  remains unavailable in this session type).
- Scenario NL support (`workspace-proposals.py` extended to
  `kind="scenario"`) was deliberately deferred — see `BACKLOG.md`.
- The horizon-unit-translation limitation from the fourth session (model
  interpreting "three months" as horizon=3 on daily data) — unchanged,
  not revisited.
- Full Slice 2 (structured goal definition) and Slice 4 (Atlas experience
  for Forecasting) remain unbuilt.
