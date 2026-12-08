# HANDOFF — resume with "Continue PRISM from HANDOFF.md"

Last updated: 2026-12-09, end of this session.

## Worktree, branch, SHA

- Worktree: `C:\Users\Admin\source\repos\prism-sql-visualize-finish-v1`
- Branch: `prism/sql-visualize-finish-v1`
- **HEAD (pushed): `2c6eada`** — verified via `git rev-parse HEAD` and
  `git rev-parse origin/prism/sql-visualize-finish-v1`, identical.
- `origin/main`: `a2a75f9` (unchanged since 2026-11-14 — this branch remains
  the active line of work, not main).
- Working tree: only `apps/desktop-shell/src-tauri/Cargo.toml` shows a diff,
  and it is a pure CRLF line-ending artifact with zero real content change —
  re-verified this session via `git diff` (empty after line-ending
  normalization). Leave it unstaged, as every prior round has.
- Untracked, pre-existing, not mine to touch:
  `.prism/seed-visualize-fixture-20261114.sql`,
  `.prism/viz-finish-20261114/`, `apps/desktop-shell/src-tauri/apps/`.

## Commits this session

1. `fedb0c7` *(prior session, already landed)* — stream large uploads
   instead of double-buffering.
2. `0a337d7` *(prior session, already landed)* — sample column-type/PII
   heuristics instead of full scans.
3. `e44f135` — cache the deserialized frame per
   (dataset_id, revision, source_fingerprint) in `DurableDatasetStore.get()`.
   This is the fix for the **third, largest** bottleneck, found only by
   testing the real native restart cycle this session (see below) — the
   first two fixes only addressed upload-time cost; every *repeat* profile/
   rows/Atlas request was still re-reading and re-deserializing the entire
   956 MB stored JSON blob from scratch, every time.
4. `2c6eada` — forecasting: every forecast result now reports a naive (or
   seasonal-naive) baseline's MAE/RMSE/MAPE on the same holdout, and
   `beats_naive: bool`. First concrete Phase 3 increment; a confirmed-absent
   capability before this (zero mentions of "naive"/"baseline" anywhere in
   forecasting code or tests, checked via grep before writing anything).

Also created this session: `docs/prism-one-month-delivery/{CURRENT-RELEASE,
BACKLOG,OPERATING-RULES}.md` (this directory).

## Exact test results (this session, this SHA)

- Backend full deterministic suite (`pytest tests/api tests/contracts
  tests/migration tests/overview tests/sql_lab`): **805 passed, 8 skipped**,
  0 failed. (Was 793/8 before this session's work; +12 from the cache tests
  (4), forecasting baseline tests (3 backend), and earlier overview
  boundary tests already counted in the 793 baseline.)
- `ruff check apps/api/src packages tools/check_boundaries.py
  tools/generate_typescript_contracts.py tools/check_secrets.py tests` —
  all checks passed.
- `mypy --follow-imports=skip --allow-subclassing-any
  --allow-untyped-decorators --no-warn-return-any apps/api/src packages` —
  no issues, 102 source files.
- `python tools/generate_typescript_contracts.py --check` — in sync.
- Frontend (`npx vitest run` in `apps/web`): **164 passed** (was 162), 19
  test files, 0 failed. `tsc --noEmit` and `eslint` clean on every touched
  file.
- **Not run this session** (no code-touching reason to, per the efficiency
  rules): the real MySQL / live-browser suites, the full `cargo test`
  (none exist in this codebase — confirmed in a prior round, no `#[test]`
  anywhere in `apps/desktop-shell/src-tauri/src`). Run these again only
  before an actual release candidate.
- CI: **not checked at this SHA this session** — no fresh push-triggered CI
  run was inspected. Next session should `gh pr checks` (or equivalent) at
  `2c6eada` before claiming release-candidate status.

## Native executable / build provenance

- `app.exe`: `apps/desktop-shell/src-tauri/target/release/app.exe`, built
  2026-12-03 from source `fedb0c7` (Rust/frontend untouched since — the
  Rust side has had zero source changes across `fedb0c7`→`0a337d7`→
  `e44f135`→`2c6eada`, all four are pure Python/TS-contract changes, so
  this exact `app.exe` binary remains current; **no Tauri rebuild is
  needed** for the current fixes to take effect, only the sidecar).
- Sidecar: **`apps/desktop-shell/src-tauri/binaries/
  prism-api-x86_64-pc-windows-msvc.exe`, rebuilt this session from `2c6eada`
  (includes the frame-cache fix and the naive-baseline forecasting
  feature)**, SHA-256 not yet recorded for this exact build (record it next
  session with `certutil -hashfile ... SHA256` immediately after the next
  `build_sidecar.py` run, before relying on it).
- **Known gap, exact next action**: `target/release/prism-api.exe` (the
  copy Tauri's `app.exe` actually spawns) is **still the version from
  `fedb0c7`-era** (pre-cache-fix) as of this handoff, because the user's
  PRISM window is open and has that file locked — a direct overwrite fails
  with "Device or resource busy", and this session does not force-close
  the user's running app (that classifier boundary was hit and respected
  twice this session). **Next action**: once the user closes PRISM, copy
  `binaries/prism-api-x86_64-pc-windows-msvc.exe` →
  `target/release/prism-api.exe` (NOT just rely on `binaries/` — that
  directory is only read when Tauri itself runs a build; the deployed
  `target/release` copy needs updating by hand when only the sidecar, not
  the Rust app, changed), then relaunch and verify the hash matches before
  calling it tested.
- The real durable history used by the packaged app lives at
  `%APPDATA%\com.prism.desktop\.prism\runtime\analytical-history.sqlite`
  (Tauri sets the sidecar's cwd to the OS app-data dir, **not** the repo —
  this cost real time to discover this session; don't re-derive it, it's
  recorded here and in `OPERATING-RULES.md` isn't yet but should be added
  if this trips up a future session again).

## Real evidence gathered this session (large-file Phase 1)

Against the user's actual file, `C:\Users\Admin\Downloads\Dataset.csv`
(492,258,374 bytes; independently CSV-parsed row count **3,002,458**,
confirmed via Python's `csv` module, not just a line count, in an earlier
round — not re-verified this session since the file didn't change):

| Stage | Before any fix | After `fedb0c7`+`0a337d7` | After `e44f135` (cache) |
|---|---|---|---|
| Upload (bytes→parsed→stored), fresh process | ~3.9 GB peak RSS | ~3.4 GB peak RSS | unchanged (cache doesn't touch upload) |
| `build_overview()` alone, clean venv | ~105s | ~15-23s | unchanged (cache doesn't touch analytics cost, only re-read cost) |
| **Repeat** profile fetch of an *already-stored* dataset (the real bug this session found) | not separately measured before | **~67s** (SQL read 2.45s + `pd.read_json` 24.19s + `build_overview` ~39s) — measured live against the packaged sidecar and the user's real stored dataset | **not yet re-measured against the packaged binary** — unit-level cache-hit tests pass (4 new tests), but the live end-to-end "second profile fetch is now near-instant" re-measurement is blocked on the same `target/release/prism-api.exe` swap described above |

**This session's one real mistake, caught by its own process**: first
attempt to verify the sidecar rebuild used `app.exe` + a *stale*
`target/release/prism-api.exe` left over from the `fedb0c7`-era Tauri
build, measured its hash, found it did NOT match the newly-rebuilt
`binaries/` copy, and only then discovered Tauri's `externalBin` copy is a
one-time build-time action, not a live symlink — exactly the "Do not
launch an old executable from another target directory" trap this round's
brief named by name. Documented as a recurring-mistake entry in
`OPERATING-RULES.md`.

## Exact next command

1. Ask the user to close the currently-open PRISM window (it's running
   `target/release/prism-api.exe` from before the cache fix).
2. `cp apps/desktop-shell/src-tauri/binaries/prism-api-x86_64-pc-windows-msvc.exe apps/desktop-shell/src-tauri/target/release/prism-api.exe`
3. Relaunch `apps/desktop-shell/src-tauri/target/release/app.exe`, confirm
   the hash via `certutil -hashfile` matches `binaries/`'s copy.
4. Re-fetch the already-stored real dataset's profile twice in a row
   (`GET /api/v1/overview/datasets/ds_8b2e5245b4e44463b08d16a7ed5d7d53/profile`
   — this exact dataset_id is already in the user's real workspace) and
   confirm the **second** call is near-instant (cache hit), not ~67s again.
   This is the actual close-out evidence Phase 1 still needs.
5. Then resume Phase 2A (SQL Lab/Visualize closeout audit — not yet started
   this sprint) or continue Phase 3 (forecasting): next unimplemented
   checklist items are "Accuracy by horizon" (currently one aggregate
   MAE/RMSE/MAPE for the whole holdout, not broken down by forecast step)
   and explicit disclosure of how many duplicate timestamps were averaged /
   missing periods were interpolated in `prepare_series()` (currently
   silent — a real transparency gap against this round's own checklist
   item "Explicit aggregation and missing-data treatment").

## Running processes / isolated test state at end of session

- One PRISM instance running (user's), `app.exe` + 2x `prism-api.exe`
  (onefile parent/child), port 8000, pre-cache-fix sidecar. Not touched.
- No other orphaned test sidecars from this session are believed to be
  running (checked at session start; none found). If `netstat -ano |
  findstr :8097` or `:8098` or `:8099` show a LISTENING entry next session,
  those would be leftover isolated test instances from *prior* sessions —
  safe to ignore or let time out, never force-killed.
- Local scratch test artifacts from this session, safe to ignore/delete:
  `C:\Users\Admin\AppData\Local\Temp\claude\prism-realfile-test\`,
  `C:\Users\Admin\AppData\Local\Temp\claude\real_profile.json`.
