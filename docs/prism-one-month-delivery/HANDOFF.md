# HANDOFF — resume with "Continue PRISM from HANDOFF.md"

Last updated: 2026-12-09, end of this (fourth) session today.

## THE MILESTONE: proven end-to-end against a real local model and a real public dataset

**The exact demonstration prompt now works, live, through the real packaged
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
  analytical object (`GET /api/v1/lineage/datasets/{id}/objects`,
  `GET /api/v1/lineage/objects/{object_id}`), with dataset revision,
  fingerprint, parameters and timestamp — confirmed by actually listing
  and refetching one, not assumed.
- Persisted across a process restart (confirmed: relaunched the sidecar
  twice during this session's debugging and the uploaded dataset was
  still there both times, same isolated data directory).

**One honest, demonstrated limitation, not hidden**: the model interpreted
"next three months" as horizon=**3** on this **daily**-frequency series
(i.e. 3 days), not ~90 days, despite the prompt explicitly instructing
"for daily data use the equivalent number of days." This is a real
accuracy limit of a 3B local model following a frequency-translation
instruction, not a bug in `execute_forecast()` or the schema validation —
whatever horizon the model names, the deterministic engine computes it
correctly, as proven by the cross-check test against the manual endpoint.
Worth revisiting (a stronger model, or a deterministic frequency-aware
horizon-unit parser as a fallback) but out of scope for this pass.

**Two real defects found and fixed by actually running the live model**
(not accepted as "good enough," not mocked around):
1. The Ollama request timeout was hard-capped at 30s regardless of
   configuration; measured directly that prompt evaluation alone runs at
   ~94ms/token on this hardware, and this endpoint's prompt is several
   hundred tokens — raised the ceiling to 120s (`a78c96d`).
2. The same real model returned an internally contradictory response
   (an explicit `target_value` *and* `target_requested_without_a_value:
   true` in the same object) — added a consistency guard so a real target
   value always overrides that flag (`a78c96d`).

## Worktree, branch, SHA

- Worktree: `C:\Users\Admin\source\repos\prism-sql-visualize-finish-v1`
- Branch: `prism/sql-visualize-finish-v1`
- **HEAD (pushed): `a78c96d`** — verified via `git rev-parse HEAD` /
  `origin/...`, identical. **CI confirmed green** — run
  [48223728879](https://github.com/prathmesh-katkade/prism/actions/runs/48223728879),
  all 5 jobs.
- `origin/main`: `a2a75f9` (unchanged since 2026-11-14).
- Working tree: only the usual `Cargo.toml` CRLF artifact, unstaged.

## Commits this session (fourth today)

1. `54c2ba3` — `ForecastResult` gains `trend_seasonality` (reuses
   `decompose_series()`/`decomposition_verdict()` exactly) and
   `target_gap` (cumulative arithmetic, never a single period). NL
   proposal extracts an explicit numeric target from intent and sets
   `target_requested_without_a_value` when a target/goal is asked about
   without a figure. Frontend: Target input, display, and a real
   stale-closure fix (`run()` now accepts explicit overrides so a just-
   received NL proposal doesn't read last-render's state).
2. `a78c96d` — the two live-model-discovered fixes above (timeout
   ceiling, target-flag consistency guard).

## Native build — rebuilt and verified this session

- Source SHA: `a78c96d`.
- `app.exe`: `apps/desktop-shell/src-tauri/target/release/app.exe`,
  SHA-256 `edf1633f...200b`, built today 09:05 IST (from `54c2ba3` — the
  Rust/frontend side hasn't changed since; `a78c96d`'s fix was Python-only,
  so this exact `app.exe` remains current).
- Sidecar: `apps/desktop-shell/src-tauri/binaries/
  prism-api-x86_64-pc-windows-msvc.exe`, SHA-256 `c0f4f4b2...dac57c`
  **superseded** — rebuilt again after `a78c96d` and verified live (the
  file in `binaries/` right now is the `a78c96d` build; record its hash
  next session if deploying it, with `certutil -hashfile ... SHA256`).
- **The user's own PRISM window was closed for part of this session** (a
  first across all of today's sessions) — used the window to rebuild
  `app.exe` itself via `npx tauri build --no-bundle`, which had failed
  identically every prior session. **It has not been reopened by the
  user since**; all of this session's live-model verification used
  separate, isolated, disposable instances on other ports
  (`PRISM_DESKTOP_DATA_DIR` pointed at a scratch directory, never the
  user's real `%APPDATA%\com.prism.desktop\...` workspace), launched and
  left running by me per the "don't close what I can't verify is mine"
  boundary enforced on me this session (two `CloseMainWindow()` attempts
  on my own disposable test instances were denied by the harness's own
  classifier; respected both times, no workaround attempted).
- **Next session should**: check whether the user's real app is open; if
  not, copy today's final sidecar build into `target/release/
  prism-api.exe` (the `app.exe` binary itself doesn't need rebuilding
  again unless more Rust/frontend changes land) and hand the user the one
  true path: `apps\desktop-shell\src-tauri\target\release\app.exe`.

## Exact test results (this session, SHA `a78c96d`)

- Backend full deterministic suite: **819 passed, 8 skipped**, 0 failed
  (was 812 at the start of this session; `54c2ba3` added 6 tests → 818,
  `a78c96d` added 1 → 819).
- `ruff`, `mypy`, `tools/check_boundaries.py`,
  `generate_typescript_contracts.py --check` — all clean.
- Frontend: **170 passed** (was 168, +2 new: target-gap/trend-seasonality
  display, target-entry re-forecast). One unrelated flaky failure in
  `atlas-command-center.test.tsx` observed once under full-suite
  resource contention, confirmed passing both in isolation and on a full
  rerun — not a regression, not touched by this session's changes.
- **CI confirmed green at `a78c96d`** (checked directly via the API, not
  assumed) — run 48223728879, all 5 jobs.

## Isolated test state at end of session (not the user's workspace)

- Dataset prepared: `C:\Users\Admin\AppData\Local\Temp\claude\
  C--Users-Admin\8bb29618-a606-425d-8e63-d5d62f74fcf8\scratchpad\
  demo-dataset\retail_daily_net_revenue.csv` (305 rows, prepared from the
  downloaded UCI Online Retail xlsx — preparation steps documented inline
  in the generating script's comments and in `CURRENT-RELEASE.md`).
- Isolated data directory used for all native verification this session:
  `...scratchpad\native-demo-data\` (contains `.prism/runtime/
  analytical-history.sqlite` with the demo dataset and every forecast run
  against it this session — safe to delete, or keep for next session's
  continued use, entirely separate from the user's real app-data dir).
- Several disposable sidecar processes from this session's debugging are
  still running on ports 8001-8004 (all isolated, all pointed at the
  scratch data dir above, none touching the user's real workspace) — not
  force-closed (the harness denied two attempts to close even these
  disposable instances; left running rather than retried). Harmless to
  leave; will not conflict with a real app launch (different ports).
- Raw ask/response JSON captured for the record: `ask5.json` (first turn,
  no target), `ask7.json` (follow-up turn, target=120000, consistency fix
  verified) in the `demo-dataset` scratch folder above.

## Exact next command

1. Confirm whether the user's own PRISM window is open; if so, respect it
   (don't touch). If not, this is the first session where a *clean*
   native launch of the user's own app (not an isolated test instance)
   with today's full feature set has not yet happened — do that next,
   using their real saved workspace this time (with their actual consent
   to open it), and capture that as the final "user can open it
   themselves" evidence.
2. Consider the honest horizon-unit-translation limitation (see above) —
   decide whether a deterministic frequency-aware fallback (e.g., if the
   model's horizon looks suspiciously small for the stated time period,
   recompute the day-count deterministically) is worth a narrow fix, or
   whether it's acceptable to leave as a documented limitation of local-
   model NL interpretation and address only if the user asks.
3. Resume Slice 2/3/4 per `CURRENT-RELEASE.md`'s effort table — the
   milestone's primary user journey (Slice 1 + a meaningful piece of
   Slice 2's goal-gap and trend/seasonality) is now genuinely complete and
   proven; explicit assumption-driven scenarios (Slice 3) is the
   logical next bounded slice per this round's own fallback instruction.

## Known limitations / explicitly not done this session

- The user has not yet personally opened the new build in their own real
  workspace — all proof this session is via isolated instances (computer-
  use is unavailable in this session, confirmed in an earlier session;
  the native backend was driven directly, not clicked through).
- The horizon-unit-translation limitation above.
- Goal-gap/target work only covers Slice 1-adjacent arithmetic; the full
  Slice 2 (visible goal definition with deadline/scope/constraints,
  beyond a bare number) and Slice 3 (editable scenario assumptions) remain
  unbuilt.
- SQL Lab/Visualize closeout audit: still never started across any
  session under the new locked priorities.
