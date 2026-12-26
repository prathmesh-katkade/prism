"use client";

import React, { useCallback, useEffect, useState } from "react";
import type {
  AtlasForecastAction,
  AtlasForecastResponse,
  ChangepointResult,
  DecompositionResult,
  ForecastPoint,
  ForecastResult,
  OverviewProfileResponse,
  ScenarioResult,
} from "@prism/api-contracts";
import { apiUrl } from "../config/api";
import { newestAnalyticalObjectId } from "./analytical-history";
import type { InspectorObjectState } from "../state/shell-model";

type ForecastingUiState = "empty" | "loading" | "ready" | "error";
type Mode = "forecast" | "decompose" | "changepoints";
const MODES: readonly Mode[] = ["forecast", "decompose", "changepoints"];
const ATLAS_ACTIONS: readonly AtlasForecastAction[] = ["explain_method", "explain_trend", "explain_seasonality", "explain_changepoints", "explain_intervals"];

/** Phase 7B: series → validate → forecast/decompose/changepoints → chart + metrics + caveat → provenance/Atlas. */
export function ForecastingWorkspace({ datasetId, onSelectContext, onOpenWorkflow }: { datasetId: string | undefined; onSelectContext(state: InspectorObjectState): void; onOpenWorkflow(workflow: string): void }) {
  const [state, setState] = useState<ForecastingUiState>(datasetId ? "loading" : "empty");
  const [profile, setProfile] = useState<OverviewProfileResponse | null>(null);
  const [datetimeCol, setDatetimeCol] = useState<string>("");
  const [numericCol, setNumericCol] = useState<string>("");
  const [mode, setMode] = useState<Mode>("forecast");
  const [horizon, setHorizon] = useState(12);
  const [maxChangepoints, setMaxChangepoints] = useState(5);
  const [forecastResult, setForecastResult] = useState<ForecastResult | null>(null);
  const [decompositionResult, setDecompositionResult] = useState<DecompositionResult | null>(null);
  const [changepointResult, setChangepointResult] = useState<ChangepointResult | null>(null);
  const [atlas, setAtlas] = useState<AtlasForecastResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [prompt, setPrompt] = useState("");
  const [asking, setAsking] = useState(false);
  const [askNote, setAskNote] = useState<string | null>(null);
  const [targetValue, setTargetValue] = useState<string>("");
  const [targetRequested, setTargetRequested] = useState(false);
  const [scenarioPcts, setScenarioPcts] = useState<string>("+5, +10, -10");
  const [scenarioResult, setScenarioResult] = useState<ScenarioResult | null>(null);
  const [scenarioRunning, setScenarioRunning] = useState(false);
  const [scenarioError, setScenarioError] = useState<string | null>(null);

  const load = useCallback(async (id: string) => {
    setState("loading"); setError(null);
    try {
      const response = await fetch(apiUrl(`/api/v1/overview/datasets/${id}/profile`));
      if (!response.ok) throw new Error("Forecasting needs a profiled dataset from Overview.");
      const next = await response.json() as OverviewProfileResponse;
      setProfile(next);
      const dtCol = next.columns.find((c) => c.semantic_type === "datetime")?.name ?? "";
      const numCol = next.columns.find((c) => c.semantic_type === "numeric")?.name ?? "";
      setDatetimeCol(dtCol); setNumericCol(numCol);
      setState("ready");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Forecasting is unavailable."); setState("error"); }
  }, []);

  useEffect(() => { if (datasetId) void load(datasetId); else { setState("empty"); setProfile(null); } }, [datasetId, load]);

  // Accepts explicit overrides so a natural-language proposal can run
  // immediately with the values it just received, rather than depending on
  // React state that may not have re-rendered yet (the usual stale-closure
  // trap) - the manual controls below still work purely from state via the
  // effect/onBlur handlers, unaffected.
  const run = useCallback(async (overrides?: { datetimeCol?: string; numericCol?: string; horizon?: number; targetValue?: string; mode?: Mode }) => {
    const dtCol = overrides?.datetimeCol ?? datetimeCol;
    const numCol = overrides?.numericCol ?? numericCol;
    const h = overrides?.horizon ?? horizon;
    const tVal = overrides?.targetValue ?? targetValue;
    const activeMode = overrides?.mode ?? mode;
    if (!datasetId || !dtCol || !numCol) return;
    setRunning(true); setError(null); setAtlas(null);
    setForecastResult(null); setDecompositionResult(null); setChangepointResult(null);
    setScenarioResult(null); setScenarioError(null);
    try {
      if (activeMode === "forecast") {
        const parsedTarget = tVal.trim() === "" ? undefined : Number(tVal);
        const response = await fetch(apiUrl(`/api/v1/forecasting/datasets/${datasetId}/forecast`), { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ datetime_col: dtCol, numeric_col: numCol, horizon: h, ...(parsedTarget !== undefined && !Number.isNaN(parsedTarget) ? { target_value: parsedTarget } : {}) }) });
        if (!response.ok) throw new Error((await response.json() as { detail?: string }).detail ?? "This series could not be forecast.");
        const body = await response.json() as ForecastResult;
        setForecastResult(body);
        const analyticalObjectId = await newestAnalyticalObjectId(datasetId, "forecast");
        onSelectContext({ objectId: `forecast:${dtCol}:${numCol}`, label: `Forecast — ${numCol}`, type: "finding", state: "ready", actions: [{ id: "atlas-explain-method", label: "Ask Atlas to explain" }], metadata: [body.model_used, `${body.horizon} periods ahead`], ...(analyticalObjectId ? { analyticalObjectId } : {}) });
      } else if (activeMode === "decompose") {
        const response = await fetch(apiUrl(`/api/v1/forecasting/datasets/${datasetId}/decompose`), { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ datetime_col: dtCol, numeric_col: numCol }) });
        if (!response.ok) throw new Error((await response.json() as { detail?: string }).detail ?? "This series could not be decomposed.");
        setDecompositionResult(await response.json() as DecompositionResult);
      } else {
        const response = await fetch(apiUrl(`/api/v1/forecasting/datasets/${datasetId}/changepoints`), { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ datetime_col: dtCol, numeric_col: numCol, max_changepoints: maxChangepoints }) });
        if (!response.ok) throw new Error((await response.json() as { detail?: string }).detail ?? "Changepoint detection could not run.");
        setChangepointResult(await response.json() as ChangepointResult);
      }
    } catch (reason) { setError(reason instanceof Error ? reason.message : "This request failed."); }
    finally { setRunning(false); }
  }, [datasetId, datetimeCol, numericCol, mode, horizon, maxChangepoints, targetValue, onSelectContext]);

  useEffect(() => { if (datasetId && datetimeCol && numericCol) void run(); }, [datasetId, datetimeCol, numericCol, mode]);

  // Explicit, user-stated what-ifs on top of the already-computed forecast above - never
  // a second model fit, never a probability. Parses "+5, +10, -10" style input into plain
  // numbers; invalid/empty entries are dropped rather than guessed at.
  const runScenario = useCallback(async () => {
    if (!datasetId || !datetimeCol || !numericCol) return;
    const pcts = scenarioPcts.split(",").map((part) => Number(part.trim())).filter((n) => Number.isFinite(n));
    if (pcts.length === 0) { setScenarioError("Enter at least one percentage, e.g. +5, +10, -10."); return; }
    setScenarioRunning(true); setScenarioError(null); setScenarioResult(null);
    try {
      const parsedTarget = targetValue.trim() === "" ? undefined : Number(targetValue);
      const response = await fetch(apiUrl(`/api/v1/forecasting/datasets/${datasetId}/scenario`), {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ datetime_col: datetimeCol, numeric_col: numericCol, horizon, assumed_change_pcts: pcts, ...(parsedTarget !== undefined && !Number.isNaN(parsedTarget) ? { target_value: parsedTarget } : {}) }),
      });
      if (!response.ok) throw new Error((await response.json() as { detail?: string }).detail ?? "These scenarios could not be computed.");
      setScenarioResult(await response.json() as ScenarioResult);
    } catch (reason) { setScenarioError(reason instanceof Error ? reason.message : "This request failed."); }
    finally { setScenarioRunning(false); }
  }, [datasetId, datetimeCol, numericCol, horizon, targetValue, scenarioPcts]);

  // Natural-language entry point: the model only ever proposes *which*
  // columns and horizon to use - setting the same datetimeCol/numericCol/
  // horizon/mode state the manual controls below set, so the forecast
  // itself always runs through the one existing effect/run() path below,
  // identically whether reached by prompt or by hand. It never computes a
  // forecast value itself; that still only ever comes from run().
  async function askForecast(intent: string) {
    if (!datasetId || intent.trim().length < 3) return;
    setAsking(true); setAskNote(null); setTargetRequested(false); setError(null);
    try {
      const response = await fetch(apiUrl("/api/v1/workspace-proposals"), {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ kind: "forecast", dataset_id: datasetId, intent, expected_revision: profile?.dataset.revision }),
      });
      const body = await response.json() as { detail?: string; explanation?: string; provider?: string; forecast_request?: { datetime_col: string; numeric_col: string; horizon: number; target_value: number | null } | null; target_requested_without_a_value?: boolean };
      if (!response.ok) throw new Error(body.detail ?? "Could not interpret that request.");
      setAskNote(body.explanation ?? null);
      setTargetRequested(Boolean(body.target_requested_without_a_value));
      if (body.forecast_request) {
        const resolvedTarget = body.forecast_request.target_value !== null && body.forecast_request.target_value !== undefined ? String(body.forecast_request.target_value) : "";
        setMode("forecast");
        setDatetimeCol(body.forecast_request.datetime_col);
        setNumericCol(body.forecast_request.numeric_col);
        setHorizon(body.forecast_request.horizon);
        setTargetValue(resolvedTarget);
        void run({ datetimeCol: body.forecast_request.datetime_col, numericCol: body.forecast_request.numeric_col, horizon: body.forecast_request.horizon, targetValue: resolvedTarget, mode: "forecast" });
      }
    } catch (reason) { setError(reason instanceof Error ? reason.message : "This request failed."); }
    finally { setAsking(false); }
  }

  async function askAtlas(action: AtlasForecastAction) {
    if (!datasetId || !datetimeCol || !numericCol) return;
    try {
      const response = await fetch(apiUrl(`/api/v1/forecasting/datasets/${datasetId}/atlas`), { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ action, datetime_col: datetimeCol, numeric_col: numericCol }) });
      if (!response.ok) return;
      setAtlas(await response.json() as AtlasForecastResponse);
    } catch { /* Atlas commentary is optional; the result remains usable without it. */ }
  }

  if (state === "empty") return <section className="overview-state empty-state"><span className="eyebrow">FORECASTING · NATIVE WORKSPACE</span><h1>Load a dataset in Overview first.</h1><p>Forecasting projects the same server-held dataset Overview and SQL Lab already use.</p><button onClick={() => onOpenWorkflow("overview")}>Open Overview</button></section>;
  // error must be checked before the loading/null-data fallback: a failed
  // first load never populates `profile`, so `!profile` alone would keep
  // matching the loading branch forever and the error (with its retry
  // control) would never be reachable.
  if (state === "error") return <section className="overview-state error-state" role="alert"><h2>Forecasting could not load this dataset.</h2><p>{error}</p><button onClick={() => datasetId && void load(datasetId)}>Retry</button></section>;
  if (state === "loading" || !profile) return <section className="overview-state loading-state" aria-live="polite"><span className="loading-bar" /><h2>Preparing Forecasting</h2><p>Model selection is deterministic — Exponential Smoothing is tried first, SARIMAX is the fallback.</p></section>;

  const datetimeColumns = profile.columns.filter((c) => c.semantic_type === "datetime");
  const numericColumns = profile.columns.filter((c) => c.semantic_type === "numeric");

  return <article className="forecasting-workspace three-pane">
    <nav className="forecasting-fields" aria-label="Series selection" tabIndex={0}>
      <div className="section-title"><span className="eyebrow">SERIES</span><h2>{profile.dataset.source_name}</h2></div>
      <form className="atlas-dock-input" onSubmit={(event) => { event.preventDefault(); void askForecast(prompt); }}>
        <label>Ask PRISM<textarea value={prompt} onChange={(event) => setPrompt(event.target.value)} maxLength={500} placeholder="e.g. Forecast revenue for the next 3 months" disabled={asking} /></label>
        <button type="submit" className="btn-primary" disabled={!datasetId || asking || prompt.trim().length < 3}>{asking ? "Interpreting…" : "Ask PRISM"}</button>
      </form>
      {askNote ? <aside className="atlas-result" aria-live="polite"><small>{askNote}</small></aside> : null}
      <label>Datetime column<select value={datetimeCol} onChange={(event) => setDatetimeCol(event.target.value)}>{datetimeColumns.length ? datetimeColumns.map((c) => <option key={c.name} value={c.name}>{c.name}</option>) : <option value="">No datetime column detected</option>}</select></label>
      <label>Value column<select value={numericCol} onChange={(event) => setNumericCol(event.target.value)}>{numericColumns.map((c) => <option key={c.name} value={c.name}>{c.name}</option>)}</select></label>
      <label>Analysis<select value={mode} onChange={(event) => setMode(event.target.value as Mode)}>{MODES.map((m) => <option key={m} value={m}>{m}</option>)}</select></label>
      {mode === "forecast" ? <label>Horizon (periods)<input type="number" min={1} max={365} value={horizon} onChange={(event) => setHorizon(Number(event.target.value) || 1)} onBlur={() => void run()} /></label> : null}
      {mode === "forecast" ? <label>Target (optional, cumulative over the horizon)<input type="number" value={targetValue} placeholder="e.g. 400000" onChange={(event) => setTargetValue(event.target.value)} onBlur={() => void run()} /></label> : null}
      {targetRequested ? <p className="quiet-note">PRISM noticed you asked about a target but didn't give a number — enter one above to see the gap.</p> : null}
      {mode === "changepoints" ? <label>Max changepoints<input type="number" min={1} max={20} value={maxChangepoints} onChange={(event) => setMaxChangepoints(Number(event.target.value) || 1)} onBlur={() => void run()} /></label> : null}
      {!datetimeColumns.length ? <p className="quiet-note">No datetime column was detected in this dataset — Forecasting needs one to build a time series.</p> : null}
    </nav>
    <section className="forecasting-canvas" aria-label="Forecast canvas" tabIndex={0}>
      <header><span className="eyebrow">{mode.toUpperCase()}</span><h1>{numericCol} over {datetimeCol}</h1></header>
      {running ? <p className="quiet-note">Fitting…</p> : error ? <p className="quiet-note">{error}</p> : mode === "forecast" && forecastResult ? <>
        <ForecastChart result={forecastResult} />
        <p className="clean-preview-summary">{forecastResult.model_used}</p>
        <aside className="stat-evidence" aria-live="polite"><strong>Reliability caveat</strong><small>{forecastResult.caveat}</small></aside>
        {(forecastResult.warnings ?? []).length ? <ul className="clean-warnings">{(forecastResult.warnings ?? []).map((warning) => <li key={warning}>{warning}</li>)}</ul> : null}
        {forecastResult.trend_seasonality ? <aside className="stat-evidence" aria-live="polite"><strong>Trend &amp; seasonality</strong><small>{forecastResult.trend_seasonality.verdict}</small></aside> : null}
        {forecastResult.target_gap ? <aside className="stat-evidence" aria-live="polite">
          <strong>Target gap</strong>
          <small>
            <span className={`health-pill ${forecastResult.target_gap.on_track ? "good" : "risk"}`}>{forecastResult.target_gap.on_track ? "On track" : "Short of target"}</span>{" "}
            Cumulative forecast {forecastResult.target_gap.cumulative_forecast.toLocaleString()} vs. target {forecastResult.target_gap.target_value.toLocaleString()} ({forecastResult.target_gap.gap >= 0 ? "short by " : "ahead by "}{Math.abs(forecastResult.target_gap.gap).toLocaleString()}).
          </small>
          <small>{forecastResult.target_gap.note}</small>
        </aside> : null}
        <section className="stat-evidence scenario-panel" aria-label="Scenarios">
          <strong>Scenarios</strong>
          <small>Explicit, user-stated what-ifs applied to the forecast above — not a new model, not a prediction that any action causes the change.</small>
          <form onSubmit={(event) => { event.preventDefault(); void runScenario(); }}>
            <label>Assumed changes (%, comma-separated)<input type="text" value={scenarioPcts} onChange={(event) => setScenarioPcts(event.target.value)} placeholder="+5, +10, -10" /></label>
            <button type="submit" disabled={scenarioRunning}>{scenarioRunning ? "Comparing…" : "Compare scenarios"}</button>
          </form>
          {scenarioError ? <p className="quiet-note">{scenarioError}</p> : null}
          {scenarioResult ? <table className="scenario-table">
            <thead><tr><th>Scenario</th><th>Cumulative forecast</th>{scenarioResult.outcomes.some((o) => o.target_gap) ? <th>vs. target</th> : null}</tr></thead>
            <tbody>
              <tr><td>Baseline</td><td>{scenarioResult.baseline.forecast.reduce((sum, p) => sum + p.value, 0).toLocaleString(undefined, { maximumFractionDigits: 2 })}</td>{scenarioResult.outcomes.some((o) => o.target_gap) ? <td>{scenarioResult.baseline.target_gap ? <span className={`health-pill ${scenarioResult.baseline.target_gap.on_track ? "good" : "risk"}`}>{scenarioResult.baseline.target_gap.on_track ? "On track" : "Short"}</span> : "—"}</td> : null}</tr>
              {scenarioResult.outcomes.map((outcome) => {
                const cumulative = outcome.scenario_forecast.reduce((sum, p) => sum + p.value, 0);
                return <tr key={outcome.assumed_change_pct}>
                  <td>{outcome.assumed_change_pct >= 0 ? "+" : ""}{outcome.assumed_change_pct}%</td>
                  <td>{cumulative.toLocaleString(undefined, { maximumFractionDigits: 2 })}</td>
                  {scenarioResult.outcomes.some((o) => o.target_gap) ? <td>{outcome.target_gap ? <span className={`health-pill ${outcome.target_gap.on_track ? "good" : "risk"}`}>{outcome.target_gap.on_track ? "On track" : "Short"}</span> : "—"}</td> : null}
                </tr>;
              })}
            </tbody>
          </table> : null}
          {scenarioResult?.required_change_pct_to_hit_target !== null && scenarioResult?.required_change_pct_to_hit_target !== undefined ? <small>Reaching the stated target from the baseline would require a uniform {scenarioResult.required_change_pct_to_hit_target >= 0 ? "increase" : "decrease"} of {Math.abs(scenarioResult.required_change_pct_to_hit_target).toFixed(1)}% across the forecast — arithmetic only, not a recommendation.</small> : null}
        </section>
      </> : mode === "decompose" && decompositionResult ? <>
        <DecompositionChart result={decompositionResult} />
        <p className="clean-preview-summary">{decompositionResult.verdict}</p>
      </> : mode === "changepoints" && changepointResult ? <>
        <ChangepointChart result={changepointResult} />
        <p className="clean-preview-summary" style={{ whiteSpace: "pre-line" }}>{changepointResult.verdict}</p>
      </> : <p className="quiet-note">Choose a datetime column, a value column, and an analysis to begin.</p>}
    </section>
    <aside className="inspector forecasting-inspector" aria-label="Metrics, provenance, and Atlas">
      {mode === "forecast" && forecastResult ? <dl className="inspector-data">
        <div><dt>Frequency</dt><dd>{forecastResult.frequency}</dd></div>
        <div><dt>Horizon</dt><dd>{forecastResult.horizon} period(s) ahead</dd></div>
        {(forecastResult.metrics.holdout_points ?? 0) > 0 ? <div><dt>Evaluated on</dt><dd>{forecastResult.metrics.holdout_points} held-out point(s){forecastResult.metrics.holdout_start && forecastResult.metrics.holdout_end ? ` (${new Date(forecastResult.metrics.holdout_start).toLocaleDateString()} – ${new Date(forecastResult.metrics.holdout_end).toLocaleDateString()})` : ""}</dd></div> : null}
        <div><dt>MAE (holdout)</dt><dd>{forecastResult.metrics.mae !== null && forecastResult.metrics.mae !== undefined ? forecastResult.metrics.mae.toFixed(3) : "—"}</dd></div>
        <div><dt>RMSE (holdout)</dt><dd>{forecastResult.metrics.rmse !== null && forecastResult.metrics.rmse !== undefined ? forecastResult.metrics.rmse.toFixed(3) : "—"}</dd></div>
        {forecastResult.metrics.beats_naive !== null && forecastResult.metrics.beats_naive !== undefined ? <div><dt>vs. {forecastResult.metrics.naive_method || "naive baseline"}</dt><dd><span className={`health-pill ${forecastResult.metrics.beats_naive ? "good" : "risk"}`}>{forecastResult.metrics.beats_naive ? "Beats it" : "Does not beat it"}</span> <small>(naive RMSE {forecastResult.metrics.naive_rmse?.toFixed(3)})</small></dd></div> : null}
        <div><dt>Revision</dt><dd>{forecastResult.provenance.dataset_revision}</dd></div>
        <div><dt>Source</dt><dd><code>{forecastResult.provenance.source_fingerprint.slice(0, 12)}…</code></dd></div>
      </dl> : mode === "decompose" && decompositionResult ? <dl className="inspector-data">
        <div><dt>Seasonal period</dt><dd>{decompositionResult.seasonal_period}</dd></div>
        <div><dt>Trend strength</dt><dd>{decompositionResult.trend_strength.toFixed(3)}</dd></div>
        <div><dt>Seasonal strength</dt><dd>{decompositionResult.seasonal_strength.toFixed(3)}</dd></div>
        <div><dt>Revision</dt><dd>{decompositionResult.provenance.dataset_revision}</dd></div>
      </dl> : mode === "changepoints" && changepointResult ? <dl className="inspector-data">
        <div><dt>Breaks found</dt><dd>{changepointResult.changepoints.length}</dd></div>
        <div><dt>Segments</dt><dd>{changepointResult.n_segments}</dd></div>
        <div><dt>Revision</dt><dd>{changepointResult.provenance.dataset_revision}</dd></div>
      </dl> : <p className="quiet-note">Run an analysis to see its metrics and provenance here.</p>}
      <div className="inspector-actions"><span className="eyebrow">ATLAS · EVIDENCE-AWARE</span>{ATLAS_ACTIONS.map((action) => <button key={action} onClick={() => void askAtlas(action)}>{action.replaceAll("_", " ")}</button>)}</div>
      {atlas ? <aside className="atlas-result" aria-live="polite"><span className="eyebrow">ATLAS · {atlas.action.replaceAll("_", " ")}</span><strong style={{ whiteSpace: "pre-line" }}>{atlas.summary}</strong><small>{atlas.uncertainty}</small></aside> : null}
    </aside>
  </article>;
}

const CHART_WIDTH = 640, CHART_HEIGHT = 260, CHART_PADDING = 32;

function _scale(points: readonly ForecastPoint[], extra: readonly number[] = []) {
  const values = [...points.map((p) => p.value), ...extra];
  const min = Math.min(...values), max = Math.max(...values);
  const span = max - min || 1;
  return { min, max, span };
}

function _x(index: number, total: number): number {
  return CHART_PADDING + (total <= 1 ? 0 : (index / (total - 1)) * (CHART_WIDTH - 2 * CHART_PADDING));
}

function _y(value: number, min: number, span: number): number {
  return CHART_HEIGHT - CHART_PADDING - ((value - min) / span) * (CHART_HEIGHT - 2 * CHART_PADDING);
}

function ForecastChart({ result }: { result: ForecastResult }) {
  const allValues = [...result.observed.map((p) => p.value), ...result.forecast.map((p) => p.value), ...result.intervals.flatMap((i) => [i.lower, i.upper])];
  const min = Math.min(...allValues), max = Math.max(...allValues), span = max - min || 1;
  const total = result.observed.length + result.forecast.length;
  const observedPoints = result.observed.map((p, i) => `${_x(i, total)},${_y(p.value, min, span)}`).join(" ");
  const forecastStart = result.observed.length - 1;
  const forecastPoints = result.forecast.map((p, i) => `${_x(forecastStart + 1 + i, total)},${_y(p.value, min, span)}`).join(" ");
  const bandTop = result.intervals.map((iv, i) => `${_x(forecastStart + 1 + i, total)},${_y(iv.upper, min, span)}`);
  const bandBottom = result.intervals.map((iv, i) => `${_x(forecastStart + 1 + i, total)},${_y(iv.lower, min, span)}`).reverse();
  return <svg role="img" aria-label={`Forecast chart: ${result.observed.length} observed points and ${result.forecast.length} forecast points`} viewBox={`0 0 ${CHART_WIDTH} ${CHART_HEIGHT}`} className="viz-svg forecast-svg">
    <polygon points={[...bandTop, ...bandBottom].join(" ")} className="forecast-band" />
    <polyline points={observedPoints} className="forecast-observed" fill="none" />
    <polyline points={forecastPoints} className="forecast-forecast" fill="none" />
  </svg>;
}

function DecompositionChart({ result }: { result: DecompositionResult }) {
  const rows: readonly [string, readonly ForecastPoint[]][] = [["Observed", result.observed], ["Trend", result.trend], ["Seasonal", result.seasonal], ["Residual", result.resid]];
  return <div className="decomposition-grid">{rows.map(([label, points]) => {
    const { min, span } = _scale(points);
    const path = points.map((p, i) => `${_x(i, points.length)},${_y(p.value, min, span)}`).join(" ");
    return <div key={label} className="decomposition-row"><span className="eyebrow">{label.toUpperCase()}</span><svg role="img" aria-label={`${label} component`} viewBox={`0 0 ${CHART_WIDTH} 80`} className="viz-svg forecast-svg" style={{ height: 80 }}><polyline points={path} className="forecast-observed" fill="none" /></svg></div>;
  })}</div>;
}

function ChangepointChart({ result }: { result: ChangepointResult }) {
  const { min, span } = _scale(result.observed);
  const path = result.observed.map((p, i) => `${_x(i, result.observed.length)},${_y(p.value, min, span)}`).join(" ");
  const timestamps = result.observed.map((p) => p.timestamp);
  return <svg role="img" aria-label={`Series with ${result.changepoints.length} detected changepoint${result.changepoints.length === 1 ? "" : "s"}`} viewBox={`0 0 ${CHART_WIDTH} ${CHART_HEIGHT}`} className="viz-svg forecast-svg">
    <polyline points={path} className="forecast-observed" fill="none" />
    {result.changepoints.map((cp) => {
      const index = timestamps.indexOf(cp.timestamp);
      if (index === -1) return null;
      const x = _x(index, result.observed.length);
      return <line key={cp.position} x1={x} x2={x} y1={CHART_PADDING} y2={CHART_HEIGHT - CHART_PADDING} className="changepoint-marker" />;
    })}
  </svg>;
}
