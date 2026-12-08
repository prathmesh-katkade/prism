# PRISM one-month delivery — operating rules

Durable rules for this initiative. Preserved verbatim where the source prompt
stated a concrete rule; not a paraphrase of the whole prompt.

## Non-negotiable

1. Evidence before assertions.
2. Never fabricate results, provenance, timings, screenshots or model behavior.
3. Fail closed for unsafe or unknown execution states.
4. ADRs (`docs/architecture/adr/`) and historical journals are append-only.
5. Report contradictions and failures plainly.
6. Never weaken gates to manufacture a pass.
7. Preserve all unrelated working-tree changes.
8. Do not touch the dirty canonical prism checkout (outside this worktree).
9. No broad resets, destructive cleanup, force-pushes or credential extraction.
10. Tests use explicit isolated databases, never the production database.
11. Do not upload the user's datasets externally.
12. Preserve Atlas model bindings, promotion policy and released orchestration
    unless a separate explicit instruction authorizes changing them.
13. Do not describe deterministic suggestions as model-generated.
14. Do not install tools or MCP servers without a concrete need.
15. Do not bypass approval rejections or branch protections.
16. Push coherent checkpoints so work survives interruption.
17. Distinguish implemented, verified, pushed, merged, packaged and running.

## Session start checklist

1. Read this file, `CURRENT-RELEASE.md`, `HANDOFF.md`.
2. Verify actual git/process state (don't trust the last handoff blindly —
   confirm HEAD, remote, running processes).
3. Resume the highest-priority unfinished acceptance item in `CURRENT-RELEASE.md`.
4. Do not repeat broad discovery (full-repo reads, full-suite reruns) unless
   evidence requires it.

## Session end checklist

- Save `HANDOFF.md` with exact SHA, test results, running state.
- Commit and push coherent checkpoints where possible.
- Mark unfinished work as unverified, not done.
- Record the next concrete command.
- Never claim a new session starts automatically.

## Recurring mistakes observed so far, and the preventive check added

- **Assumed a prior round's tooling (ruff/mypy/pytest/pyinstaller) was still
  installed after an environment/sandbox reset, and nearly wrote results into
  a handoff doc without re-running them.**
  Preventive check: before writing any gate result into a handoff/release
  doc, run the command in the current session and paste real output — never
  carry a number forward from a previous session's doc.
- **Started a Cargo/PyInstaller build without checking free system RAM on a
  shared, multi-session machine; a background process was once killed by the
  harness's own low-memory protection.**
  Preventive check: `Get-CimInstance Win32_OperatingSystem` free-RAM check
  before any Cargo/PyInstaller/full-suite run; stage heavy builds
  sequentially, not concurrently with other heavy jobs.
- **Modeled a performance fix's impact from an isolated venv process and
  almost reported that number as the user's real experience**, before
  actually testing the frozen packaged binary — which was 3-5x slower on
  this specific contended machine.
  Preventive check: performance claims for the native app come from running
  the actual packaged binary, not the dev venv, and are reported alongside
  the free-RAM reading at the time of the test.
- **Computer-use (GUI click control) is not available in this Claude Code
  session** (it's a Claude-desktop-app feature). Don't re-attempt it; don't
  silently fall back to claiming an action happened. Say so and use the
  equivalent direct-API or file-level test instead.
- **A locked `binaries/*.exe` from one of this session's own disposable test
  sidecars blocked a rebuild.** Renaming the locked file aside (not killing
  the process) unblocked the copy — this is the safe move when a build
  target is locked by a *disposable, isolated* test process of this
  session's own making, as opposed to the user's real running app, which
  must never be killed without being asked first.
- **`npx tsc --noEmit` run from inside `apps/web` passed locally, but CI's
  `phase-1-web` failed the same commit** on the exact same file
  (`forecastResult.metrics.holdout_points` possibly undefined — every
  `ForecastMetrics` field with a Python default generates as optional TS).
  CI runs `tsc --noEmit -p tsconfig.json` from the **repo root**, which
  resolves a different/stricter tsconfig scope than running `tsc` from a
  package subdirectory. Preventive check: before trusting a local
  lint/typecheck/test result as equivalent to CI's, read the actual CI
  workflow step and run that **exact command from that exact directory**
  (root vs. package), not an equivalent-seeming local invocation. Also:
  check CI at the actual SHA after every push, not just the gates run
  locally — two full sessions went by this sprint with zero CI checks
  before this caught it.

## Process safety

- Never kill `app.exe` / `prism-api.exe` by name or PID if it could be the
  user's real running instance. Identify the exact process and its full path
  first; ask the user to close it themselves if it's blocking a rebuild or
  relaunch.
- A disposable sidecar this session itself launched on an isolated test port
  (not port 8000, not the user's data dir) may be renamed-around if it locks
  a build artifact, but is not force-killed.
