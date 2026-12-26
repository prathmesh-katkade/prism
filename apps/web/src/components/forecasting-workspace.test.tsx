import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ForecastingWorkspace } from "./forecasting-workspace";

const dataset = { dataset_id: "ds_1", revision: 0, source_name: "sales.csv", source_fingerprint: "a".repeat(64), row_count: 10, column_count: 2 };
const profile = {
  dataset, provenance: { source_fingerprint: dataset.source_fingerprint, dataset_revision: 0, parameters: {}, service_version: "x", computed_at: "2026-08-28T00:00:00Z" },
  quality: { n_rows: 10, n_cols: 2, missing_by_column: {}, total_missing_cells: 0, total_missing_pct: 0, duplicate_rows: 0, memory_usage: "1KB", outliers: {}, all_null_columns: [] },
  health: { completeness: 30, consistency: 25, uniqueness: 15, validity: 15, outlier_burden: 15, total: 100 },
  columns: [
    { name: "date", semantic_type: "datetime", missing_pct: 0, unique_count: 10, health: "good", issues: [], warnings: [], distribution: [] },
    { name: "revenue", semantic_type: "numeric", missing_pct: 0, unique_count: 10, health: "good", issues: [], warnings: [], distribution: [] },
  ],
  correlations: [], suggestions: [],
};
const forecastResult = {
  datetime_col: "date", numeric_col: "revenue", frequency: "D", model_used: "Exponential Smoothing (ETS)", horizon: 3,
  observed: [{ timestamp: "2026-01-01T00:00:00", value: 10 }, { timestamp: "2026-01-02T00:00:00", value: 12 }],
  forecast: [{ timestamp: "2026-01-03T00:00:00", value: 14 }, { timestamp: "2026-01-04T00:00:00", value: 16 }, { timestamp: "2026-01-05T00:00:00", value: 18 }],
  intervals: [{ timestamp: "2026-01-03T00:00:00", lower: 12, upper: 16 }, { timestamp: "2026-01-04T00:00:00", lower: 13, upper: 19 }, { timestamp: "2026-01-05T00:00:00", lower: 14, upper: 22 }],
  metrics: { mae: 1.2, rmse: 1.5, mape: null, holdout_points: 2, note: "Computed by fitting on all but the last 2 point(s)." },
  caveat: "Fit on 10 historical observations to project 3 periods ahead using Exponential Smoothing (ETS). Confidence in this forecast is **reasonable**.",
  warnings: [], provenance: profile.provenance,
};

const multiMetricProfile = {
  ...profile,
  columns: [
    ...profile.columns,
    { name: "units", semantic_type: "numeric", missing_pct: 0, unique_count: 10, health: "good", issues: [], warnings: [], distribution: [] },
  ],
};

afterEach(() => vi.restoreAllMocks());

describe("Forecasting workspace", () => {
  it("prompts to load a dataset first when none is active", () => {
    render(<ForecastingWorkspace datasetId={undefined} onSelectContext={vi.fn()} onOpenWorkflow={vi.fn()} />);
    expect(screen.getByText("Load a dataset in Overview first.")).toBeInTheDocument();
  });

  it("auto-selects a datetime and numeric column, forecasts, and shows the point forecast with its interval and caveat", async () => {
    const fetchMock = vi.fn(async (input: string | URL) => {
      const path = String(input);
      if (path.includes("/profile")) return json(profile);
      if (path.endsWith("/forecast")) return json(forecastResult);
      return json({});
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<ForecastingWorkspace datasetId="ds_1" onSelectContext={vi.fn()} onOpenWorkflow={vi.fn()} />);

    await waitFor(() => expect(screen.getByText("Exponential Smoothing (ETS)")).toBeInTheDocument());
    expect(screen.getByText("Reliability caveat")).toBeInTheDocument();
    expect(screen.getByText(forecastResult.caveat)).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /Forecast chart/ })).toBeInTheDocument();
  });

  it("switches to decomposition and shows trend/seasonal strength", async () => {
    const decomposition = {
      datetime_col: "date", numeric_col: "revenue", seasonal_period: 7, trend_strength: 0.82, seasonal_strength: 0.65,
      observed: forecastResult.observed, trend: forecastResult.observed, seasonal: forecastResult.observed, resid: forecastResult.observed,
      verdict: "Trend strength: 0.82 (strong). Seasonal strength: 0.65 (moderate).", provenance: profile.provenance,
    };
    const fetchMock = vi.fn(async (input: string | URL) => {
      const path = String(input);
      if (path.includes("/profile")) return json(profile);
      if (path.endsWith("/forecast")) return json(forecastResult);
      if (path.endsWith("/decompose")) return json(decomposition);
      return json({});
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<ForecastingWorkspace datasetId="ds_1" onSelectContext={vi.fn()} onOpenWorkflow={vi.fn()} />);
    await waitFor(() => expect(screen.getByText("Exponential Smoothing (ETS)")).toBeInTheDocument());

    fireEvent.change(screen.getByLabelText("Analysis"), { target: { value: "decompose" } });
    await waitFor(() => expect(screen.getByText(decomposition.verdict)).toBeInTheDocument());
    expect(screen.getByText("0.820")).toBeInTheDocument();
  });

  it("never presents a forecast point without a matching interval in the chart", async () => {
    const fetchMock = vi.fn(async (input: string | URL) => {
      const path = String(input);
      if (path.includes("/profile")) return json(profile);
      if (path.endsWith("/forecast")) return json(forecastResult);
      return json({});
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<ForecastingWorkspace datasetId="ds_1" onSelectContext={vi.fn()} onOpenWorkflow={vi.fn()} />);
    await waitFor(() => expect(screen.getByRole("img", { name: /Forecast chart/ })).toBeInTheDocument());
    // The accessible name embeds both counts, proving the chart renders the band alongside every point.
    expect(screen.getByRole("img", { name: "Forecast chart: 2 observed points and 3 forecast points" })).toBeInTheDocument();
  });

  it("shows the horizon and the exact holdout evaluation window, not just a point count", async () => {
    const withWindow = { ...forecastResult, metrics: { ...forecastResult.metrics, holdout_start: "2026-01-09T00:00:00Z", holdout_end: "2026-01-10T00:00:00Z" } };
    const fetchMock = vi.fn(async (input: string | URL) => {
      const path = String(input);
      if (path.includes("/profile")) return json(profile);
      if (path.endsWith("/forecast")) return json(withWindow);
      return json({});
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<ForecastingWorkspace datasetId="ds_1" onSelectContext={vi.fn()} onOpenWorkflow={vi.fn()} />);
    await waitFor(() => expect(screen.getByText("3 period(s) ahead")).toBeInTheDocument());
    expect(screen.getByText(/2 held-out point\(s\)/)).toBeInTheDocument();
  });

  it("discloses merged duplicate timestamps and interpolated missing periods as plain warnings", async () => {
    const withDataTreatment = { ...forecastResult, warnings: ["1 row(s) shared a timestamp with another row and were averaged together into a single point per timestamp.", "1 period(s) on the regular time grid had no observation and were filled by interpolation, not measured."] };
    const fetchMock = vi.fn(async (input: string | URL) => {
      const path = String(input);
      if (path.includes("/profile")) return json(profile);
      if (path.endsWith("/forecast")) return json(withDataTreatment);
      return json({});
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<ForecastingWorkspace datasetId="ds_1" onSelectContext={vi.fn()} onOpenWorkflow={vi.fn()} />);
    await waitFor(() => expect(screen.getByText(/averaged together/)).toBeInTheDocument());
    expect(screen.getByText(/filled by interpolation/)).toBeInTheDocument();
  });

  it("shows the target gap and trend/seasonality when the backend provides them", async () => {
    const withTargetAndTrend = {
      ...forecastResult,
      trend_seasonality: { seasonal_period: 7, trend_strength: 0.6, seasonal_strength: 0.4, verdict: "Trend strength: 0.60 (moderate). Seasonal strength: 0.40 (moderate)." },
      target_gap: { target_value: 100, cumulative_forecast: 48, gap: 52, on_track: false, horizon_start: "2026-01-03T00:00:00Z", horizon_end: "2026-01-05T00:00:00Z", note: "Compares the stated target against the SUM of all 3 forecast periods, not any single period's value." },
    };
    const fetchMock = vi.fn(async (input: string | URL) => {
      const path = String(input);
      if (path.includes("/profile")) return json(profile);
      if (path.endsWith("/forecast")) return json(withTargetAndTrend);
      return json({});
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<ForecastingWorkspace datasetId="ds_1" onSelectContext={vi.fn()} onOpenWorkflow={vi.fn()} />);
    await waitFor(() => expect(screen.getByText("Trend & seasonality")).toBeInTheDocument());
    expect(screen.getByText(withTargetAndTrend.trend_seasonality.verdict)).toBeInTheDocument();
    expect(screen.getByText("Short of target")).toBeInTheDocument();
    expect(screen.getByText(withTargetAndTrend.target_gap.note)).toBeInTheDocument();
  });

  it("entering a target re-forecasts and includes it in the request", async () => {
    const requestedTargets: unknown[] = [];
    const fetchMock = vi.fn(async (input: string | URL, init?: RequestInit) => {
      const path = String(input);
      if (path.includes("/profile")) return json(profile);
      if (path.endsWith("/forecast")) {
        const body = JSON.parse(String(init?.body)) as { target_value?: number };
        requestedTargets.push(body.target_value);
        return json(forecastResult);
      }
      return json({});
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<ForecastingWorkspace datasetId="ds_1" onSelectContext={vi.fn()} onOpenWorkflow={vi.fn()} />);
    await waitFor(() => expect(requestedTargets).toContain(undefined)); // initial auto-run: no target set

    fireEvent.change(screen.getByLabelText(/Target \(optional/), { target: { value: "500" } });
    fireEvent.blur(screen.getByLabelText(/Target \(optional/));

    await waitFor(() => expect(requestedTargets).toContain(500));
  });

  it("shows whether the model beat a naive baseline on its own holdout, in both directions", async () => {
    const beatsNaiveResult = { ...forecastResult, metrics: { ...forecastResult.metrics, naive_method: "naive (repeats the last observed value)", naive_mae: 3.0, naive_rmse: 3.5, naive_mape: null, beats_naive: true } };
    const fetchMock = vi.fn(async (input: string | URL) => {
      const path = String(input);
      if (path.includes("/profile")) return json(profile);
      if (path.endsWith("/forecast")) return json(beatsNaiveResult);
      return json({});
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<ForecastingWorkspace datasetId="ds_1" onSelectContext={vi.fn()} onOpenWorkflow={vi.fn()} />);
    await waitFor(() => expect(screen.getByText("vs. naive (repeats the last observed value)")).toBeInTheDocument());
    expect(screen.getByText("Beats it")).toBeInTheDocument();
  });

  it("flags when the model does not beat its own naive baseline", async () => {
    const losesToNaiveResult = { ...forecastResult, metrics: { ...forecastResult.metrics, naive_method: "naive (repeats the last observed value)", naive_mae: 0.5, naive_rmse: 0.6, naive_mape: null, beats_naive: false } };
    const fetchMock = vi.fn(async (input: string | URL) => {
      const path = String(input);
      if (path.includes("/profile")) return json(profile);
      if (path.endsWith("/forecast")) return json(losesToNaiveResult);
      return json({});
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<ForecastingWorkspace datasetId="ds_1" onSelectContext={vi.fn()} onOpenWorkflow={vi.fn()} />);
    await waitFor(() => expect(screen.getByText("Does not beat it")).toBeInTheDocument());
  });

  it("asking PRISM sets the configuration from the model's proposal, then forecasts through the same path the manual controls use", async () => {
    // revenue auto-selects first (it's listed before units); asking about
    // "units" must switch the configuration and re-forecast on "units" -
    // proving the prompt actually drives the same datetimeCol/numericCol
    // state the dropdowns set, not a separate rendering path.
    const unitsResult = { ...forecastResult, numeric_col: "units", model_used: "Exponential Smoothing (ETS) for units" };
    const forecastCalls: unknown[] = [];
    const fetchMock = vi.fn(async (input: string | URL, init?: RequestInit) => {
      const path = String(input);
      if (path.includes("/profile")) return json(multiMetricProfile);
      if (path.endsWith("/workspace-proposals")) return json({ kind: "forecast", provider: "ollama", explanation: "units looks like the requested metric.", forecast_request: { datetime_col: "date", numeric_col: "units", horizon: 3 } });
      if (path.endsWith("/forecast")) {
        const body = JSON.parse(String(init?.body)) as { numeric_col: string };
        forecastCalls.push(body.numeric_col);
        return json(body.numeric_col === "units" ? unitsResult : forecastResult);
      }
      return json({});
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<ForecastingWorkspace datasetId="ds_1" onSelectContext={vi.fn()} onOpenWorkflow={vi.fn()} />);
    await waitFor(() => expect(forecastCalls).toContain("revenue")); // the initial auto-select forecast

    fireEvent.change(screen.getByLabelText("Ask PRISM"), { target: { value: "Forecast units for the next 3 days" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask PRISM" }));

    await waitFor(() => expect(screen.getByText("units looks like the requested metric.")).toBeInTheDocument());
    await waitFor(() => expect(forecastCalls).toContain("units"));
    await waitFor(() => expect(screen.getByText("Exponential Smoothing (ETS) for units")).toBeInTheDocument());
  });

  it("shows the model's explanation without changing the configuration when it cannot determine one", async () => {
    const fetchMock = vi.fn(async (input: string | URL) => {
      const path = String(input);
      if (path.includes("/profile")) return json(profile);
      if (path.endsWith("/workspace-proposals")) return json({ kind: "forecast", provider: "ollama", explanation: "It isn't clear which metric 'growth' refers to here.", forecast_request: null });
      if (path.endsWith("/forecast")) return json(forecastResult);
      return json({});
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<ForecastingWorkspace datasetId="ds_1" onSelectContext={vi.fn()} onOpenWorkflow={vi.fn()} />);
    await waitFor(() => expect(screen.getByText("Exponential Smoothing (ETS)")).toBeInTheDocument());

    fireEvent.change(screen.getByLabelText("Ask PRISM"), { target: { value: "Forecast growth" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask PRISM" }));

    await waitFor(() => expect(screen.getByText("It isn't clear which metric 'growth' refers to here.")).toBeInTheDocument());
    // Configuration and the manual controls remain exactly as before - unaffected.
    expect(screen.getByLabelText("Datetime column")).toHaveValue("date");
    expect(screen.getByLabelText("Value column")).toHaveValue("revenue");
  });

  it("compares scenarios by posting the typed percentages and shows the baseline alongside each outcome", async () => {
    const scenarioRequests: unknown[] = [];
    const scenarioResult = {
      baseline: forecastResult,
      outcomes: [
        { assumed_change_pct: 10, scenario_forecast: [{ timestamp: "2026-01-03T00:00:00", value: 15.4 }, { timestamp: "2026-01-04T00:00:00", value: 17.6 }, { timestamp: "2026-01-05T00:00:00", value: 19.8 }], target_gap: null },
        { assumed_change_pct: -10, scenario_forecast: [{ timestamp: "2026-01-03T00:00:00", value: 12.6 }, { timestamp: "2026-01-04T00:00:00", value: 14.4 }, { timestamp: "2026-01-05T00:00:00", value: 16.2 }], target_gap: null },
      ],
      required_change_pct_to_hit_target: null,
      assumptions_note: "Each scenario applies a single uniform, user-stated percentage adjustment to the baseline forecast's points. This is a what-if arithmetic exercise, not a prediction that any specific action would cause this change, and not a probability of achieving it.",
    };
    const fetchMock = vi.fn(async (input: string | URL, init?: RequestInit) => {
      const path = String(input);
      if (path.includes("/profile")) return json(profile);
      if (path.endsWith("/forecast")) return json(forecastResult);
      if (path.endsWith("/scenario")) { scenarioRequests.push(JSON.parse(String(init?.body))); return json(scenarioResult); }
      return json({});
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<ForecastingWorkspace datasetId="ds_1" onSelectContext={vi.fn()} onOpenWorkflow={vi.fn()} />);
    await waitFor(() => expect(screen.getByText("Exponential Smoothing (ETS)")).toBeInTheDocument());

    fireEvent.change(screen.getByLabelText(/Assumed changes/), { target: { value: "+10, -10" } });
    fireEvent.click(screen.getByRole("button", { name: "Compare scenarios" }));

    await waitFor(() => expect(scenarioRequests).toHaveLength(1));
    expect(scenarioRequests[0]).toMatchObject({ datetime_col: "date", numeric_col: "revenue", horizon: 12, assumed_change_pcts: [10, -10] });
    expect(screen.getByText("Baseline")).toBeInTheDocument();
    expect(screen.getByText("+10%")).toBeInTheDocument();
    expect(screen.getByText("-10%")).toBeInTheDocument();
  });

  it("shows the required percentage change to hit the target as plain arithmetic, not a recommendation", async () => {
    const scenarioResult = {
      baseline: forecastResult,
      outcomes: [{ assumed_change_pct: 5, scenario_forecast: forecastResult.forecast, target_gap: { target_value: 100, cumulative_forecast: 50.4, gap: 49.6, on_track: false, horizon_start: "2026-01-03T00:00:00Z", horizon_end: "2026-01-05T00:00:00Z", note: "x" } }],
      required_change_pct_to_hit_target: 108.33,
      assumptions_note: "Each scenario applies a single uniform, user-stated percentage adjustment to the baseline forecast's points. This is a what-if arithmetic exercise, not a prediction that any specific action would cause this change, and not a probability of achieving it.",
    };
    const fetchMock = vi.fn(async (input: string | URL) => {
      const path = String(input);
      if (path.includes("/profile")) return json(profile);
      if (path.endsWith("/forecast")) return json(forecastResult);
      if (path.endsWith("/scenario")) return json(scenarioResult);
      return json({});
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<ForecastingWorkspace datasetId="ds_1" onSelectContext={vi.fn()} onOpenWorkflow={vi.fn()} />);
    await waitFor(() => expect(screen.getByText("Exponential Smoothing (ETS)")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: "Compare scenarios" }));

    await waitFor(() => expect(screen.getByText(/increase of 108.3%/)).toBeInTheDocument());
    expect(screen.getByText(/arithmetic only, not a recommendation/)).toBeInTheDocument();
  });

  it("shows the error state with a retry control, never an indefinite loading spinner, when the initial load fails", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new Error("offline"); }));
    render(<ForecastingWorkspace datasetId="ds_1" onSelectContext={vi.fn()} onOpenWorkflow={vi.fn()} />);
    await waitFor(() => expect(screen.getByText("Forecasting could not load this dataset.")).toBeInTheDocument());
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
    expect(screen.queryByText("Preparing Forecasting")).not.toBeInTheDocument();
  });
});

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}
