"""Phase 7B native Forecasting: time-series preparation, forecasting, STL decomposition,
and changepoint detection, ported from ``modules/forecasting.py`` onto the shared
``DatasetStore``.

Model/method selection stays deterministic and rule-based, exactly like Stats Lab's test
selection — ETS is tried first, SARIMAX is the fallback, seasonality is inferred from the
series' frequency, never from an LLM. The server returns structured point/interval data
only, never a server-rendered chart figure — the frontend renders it using the same
chart-data convention Visualize already established. Every result carries provenance bound
to the dataset's current revision, and every forecast response makes its uncertainty
explicit (an interval alongside every point, a caveat scaled to how far out the forecast
reaches) rather than presenting a point estimate as certainty.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, status
from prism_api_contracts import (
    AtlasEvidence,
    AtlasForecastAction,
    AtlasForecastRequest,
    AtlasForecastResponse,
    ChangepointFinding,
    ChangepointRequest,
    ChangepointResult,
    DecomposeRequest,
    DecompositionResult,
    ForecastInterval,
    ForecastMetrics,
    ForecastPoint,
    ForecastRequest,
    ForecastResult,
    ForecastTargetGap,
    ForecastTrendSeasonality,
    OverviewProvenance,
    ScenarioOutcome,
    ScenarioRequest,
    ScenarioResult,
)
from prism_overview_analytics import ANALYTICS_SERVICE_VERSION

# Imported at module load, not lazily inside a request handler — statsmodels' own import
# is a heavy one-time cost (same lesson as Phase 7A's scipy fix: paying it at startup
# instead of on some user's first Forecasting request is the difference between a real
# latency regression and normal process warmup).
from statsmodels.tsa.exponential_smoothing.ets import ETSModel
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.statespace.sarimax import SARIMAX

from .analytical_objects import register_forecast
from .overview import StoredDataset
from .overview import store as overview_store

router = APIRouter(prefix="/api/v1/forecasting", tags=["forecasting"])

# Mirrors modules/forecasting.py's constants exactly.
MIN_HISTORY_POINTS = 8
MIN_CYCLES_FOR_STL = 2
_SEASONAL_PERIODS_BY_FREQ = {"D": 7, "B": 5, "W": 52, "ME": 12, "MS": 12, "QE": 4, "QS": 4, "YE": 1, "YS": 1, "h": 24}
DEFAULT_MIN_SEGMENT_SIZE = 5
CHANGEPOINT_PENALTY_SCALE = 2.0

# The response caps how much raw history it echoes back (rule 46: don't send huge raw
# datasets to the frontend) — the model still fits on the full series regardless.
MAX_OBSERVED_POINTS = 2000

# A single train/test holdout (not k-fold CV — bounded, free-tier-friendly compute per
# rule 37) for MAE/RMSE/MAPE, reusing run_forecast's own fit path rather than a second
# model-fitting code path.
MAX_HOLDOUT_POINTS = 12
MIN_HOLDOUT_FRACTION = 0.2


def _canonicalize_frequency(freq: str) -> str:
    """Direct port of modules/forecasting.py::_canonicalize_frequency."""
    raw = (freq or "D").strip()
    base, separator, suffix = raw.partition("-")
    canonical_base = {"M": "ME", "Q": "QE", "A": "YE", "Y": "YE", "H": "h"}.get(base, base)
    candidate = canonical_base + (separator + suffix if separator else "")
    try:
        return str(pd.tseries.frequencies.to_offset(candidate).freqstr)
    except ValueError:
        return raw


def _infer_seasonal_periods(freq: str) -> int:
    base = _canonicalize_frequency(freq).split("-")[0]
    return _SEASONAL_PERIODS_BY_FREQ.get(base, 0)


def prepare_series(frame: pd.DataFrame, datetime_col: str, numeric_col: str) -> tuple[Optional[pd.Series], Optional[str], Optional[str], int, int]:
    """Build a clean, regularly-spaced time series ready for forecasting.

    Direct port of modules/forecasting.py::prepare_series, plus two counts the
    legacy port never surfaced: how many input rows collapsed into fewer
    distinct timestamps via averaging, and how many regular-grid periods had
    no observation at all and were filled by interpolation. Both changes are
    real, semantics-altering steps (an average is not the same as an
    observation; an interpolated value was never measured) -- "never
    silently change data semantics" requires disclosing them, not just
    performing them correctly.

    Returns (series, freq, error, duplicate_timestamps_merged, missing_periods_interpolated).
    """
    clean = frame[[datetime_col, numeric_col]].dropna()
    if clean.empty:
        return None, None, "No non-null paired values in the selected columns.", 0, 0

    if not pd.api.types.is_datetime64_any_dtype(clean[datetime_col]):
        clean = clean.copy()
        clean[datetime_col] = pd.to_datetime(clean[datetime_col], errors="coerce", format="mixed")
        clean = clean.dropna(subset=[datetime_col])
        if clean.empty:
            return None, None, f"Could not parse any values in {datetime_col!r} as dates.", 0, 0

    series = clean.groupby(datetime_col)[numeric_col].mean().sort_index()
    duplicate_timestamps_merged = len(clean) - len(series)
    if len(series) < MIN_HISTORY_POINTS:
        return None, None, f"Only {len(series)} distinct timestamps found — need at least {MIN_HISTORY_POINTS} to forecast.", duplicate_timestamps_merged, 0

    freq = pd.infer_freq(series.index)
    if freq is None:
        median_gap = series.index.to_series().diff().dropna().median()
        if median_gap <= pd.Timedelta(days=1):
            freq = "D"
        elif median_gap <= pd.Timedelta(days=8):
            freq = "W"
        elif median_gap <= pd.Timedelta(days=32):
            freq = "MS"
        else:
            freq = "QS"

    freq = _canonicalize_frequency(freq)

    resampled = series.asfreq(freq)
    missing_periods_interpolated = int(resampled.isna().sum())
    series = resampled.interpolate(limit_direction="both")
    return series, freq, None, duplicate_timestamps_merged, missing_periods_interpolated


def _require_series(stored: StoredDataset, datetime_col: str, numeric_col: str) -> tuple[pd.Series, str, int, int]:
    for column in (datetime_col, numeric_col):
        if column not in stored.frame.columns:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Column {column!r} is not in the active dataset.")
    series, freq, error, duplicates_merged, periods_interpolated = prepare_series(stored.frame, datetime_col, numeric_col)
    if series is None or freq is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=error or "This series could not be prepared for forecasting.")
    return series, freq, duplicates_merged, periods_interpolated


def _data_treatment_warnings(duplicates_merged: int, periods_interpolated: int) -> list[str]:
    warnings: list[str] = []
    if duplicates_merged > 0:
        warnings.append(f"{duplicates_merged} row(s) shared a timestamp with another row and were averaged together into a single point per timestamp.")
    if periods_interpolated > 0:
        warnings.append(f"{periods_interpolated} period(s) on the regular time grid had no observation and were filled by interpolation, not measured.")
    return warnings


def run_forecast(series: pd.Series, periods: int, freq: str) -> dict[str, Any]:
    """Fit ETS (falling back to SARIMAX) and project `periods` steps ahead with a 95%
    confidence band. Direct port of modules/forecasting.py::run_forecast.
    """
    seasonal_periods = _infer_seasonal_periods(freq)
    use_seasonal = seasonal_periods >= 2 and len(series) >= 2 * seasonal_periods

    model_used = None
    forecast_df = None
    warning = None

    try:
        model = ETSModel(series, trend="add", seasonal="add", seasonal_periods=seasonal_periods, freq=freq) if use_seasonal else ETSModel(series, trend="add", freq=freq)
        fit = model.fit(disp=False)
        pred = fit.get_prediction(start=len(series), end=len(series) + periods - 1)
        summary = pred.summary_frame(alpha=0.05)
        model_used = "Exponential Smoothing (ETS)" + (" with seasonality" if use_seasonal else "")
        forecast_df = pd.DataFrame({"forecast": summary["mean"], "lower": summary["pi_lower"], "upper": summary["pi_upper"]})
    except Exception as error:
        warning = f"Exponential smoothing failed ({error}); fell back to a SARIMAX model."

    if forecast_df is None:
        try:
            seasonal_order = (1, 1, 1, seasonal_periods) if use_seasonal else (0, 0, 0, 0)
            model = SARIMAX(series, order=(1, 1, 1), seasonal_order=seasonal_order, enforce_stationarity=False, enforce_invertibility=False)
            fit = model.fit(disp=False)
            pred = fit.get_forecast(steps=periods)
            ci = pred.conf_int(alpha=0.05)
            model_used = "SARIMAX(1,1,1)" + (f"x(1,1,1,{seasonal_periods})" if use_seasonal else "")
            forecast_df = pd.DataFrame({"forecast": pred.predicted_mean, "lower": ci.iloc[:, 0], "upper": ci.iloc[:, 1]})
        except Exception as error:
            return {"error": f"Forecasting failed with both Exponential Smoothing and SARIMAX: {error}"}

    forecast_df.index.name = series.index.name or "date"
    return {"model_used": model_used, "forecast": forecast_df, "history": series, "warning": warning}


def forecast_caveat(n_history: int, periods: int, model_used: str) -> str:
    """Plain-English reliability caveat, scaled to how far out the forecast reaches.
    Direct port of modules/forecasting.py::forecast_caveat.
    """
    ratio = periods / n_history if n_history else 1.0
    confidence = "low" if ratio > 0.5 else "moderate" if ratio > 0.2 else "reasonable"
    risk_note = "Forecasting this far relative to the amount of history available carries real risk of error — treat it as directional, not precise. " if confidence != "reasonable" else ""
    return (
        f"Fit on {n_history} historical observations to project {periods} periods ahead using {model_used}. "
        f"Confidence in this forecast is **{confidence}**. {risk_note}"
        "Forecasts assume future patterns resemble the past and cannot anticipate one-off events (promotions, "
        "holidays, external shocks) — widening bands further out reflect growing uncertainty, not a return to old values."
    )


def _mean_abs_pct_error(predicted: "np.ndarray[Any, Any]", actual: "np.ndarray[Any, Any]") -> Optional[float]:
    if not np.all(actual != 0):
        return None
    return float(np.mean(np.abs((predicted - actual) / actual))) * 100


def _naive_baseline(train: pd.Series, periods: int, freq: str) -> tuple["np.ndarray[Any, Any]", str]:
    """The trivial forecast a model must beat to justify its own complexity: repeat the
    last observed value (naive), or — once there's a full seasonal cycle of history — the
    value from exactly one cycle ago for each step (seasonal naive), the standard baseline
    pair for this kind of comparison. Never itself presented as *the* forecast.
    """
    # Matches run_forecast()'s own use_seasonal gate exactly (>= 2 full cycles, not just
    # one) -- otherwise this baseline could claim seasonality the real model itself
    # wasn't willing to assume, making the comparison between them unfair.
    seasonal_periods = _infer_seasonal_periods(freq)
    if seasonal_periods >= 2 and len(train) >= 2 * seasonal_periods:
        last_cycle = train.to_numpy()[-seasonal_periods:]
        reps = int(np.ceil(periods / seasonal_periods))
        return np.tile(last_cycle, reps)[:periods], f"seasonal naive (repeats the value from {seasonal_periods} period(s) ago)"
    return np.full(periods, train.iloc[-1]), "naive (repeats the last observed value)"


def _holdout_metrics(series: pd.Series, freq: str) -> ForecastMetrics:
    """A single train/test holdout — never presented as the forecast itself, only as a
    diagnostic of how this method performed on this series' own recent history. Reuses
    run_forecast() rather than a second model-fitting path.
    """
    n = len(series)
    holdout = min(MAX_HOLDOUT_POINTS, max(1, int(n * MIN_HOLDOUT_FRACTION)))
    if n - holdout < MIN_HISTORY_POINTS:
        return ForecastMetrics(holdout_points=0, note="Not enough history for a train/test holdout on top of the minimum needed to fit a model — metrics are unavailable for this series.")

    train, test = series.iloc[:-holdout], series.iloc[-holdout:]
    result = run_forecast(train, holdout, freq)
    if "error" in result:
        return ForecastMetrics(holdout_points=0, note="The holdout fit failed with the same error as the full-history fit would; metrics are unavailable.")

    predicted = result["forecast"]["forecast"].to_numpy()
    actual = test.to_numpy()
    errors = predicted - actual
    mae = float(np.mean(np.abs(errors)))
    rmse = float(np.sqrt(np.mean(errors**2)))
    mape = _mean_abs_pct_error(predicted, actual)
    note = "Computed by fitting on all but the last {} point(s) and forecasting them, then comparing to what actually happened.".format(holdout)
    if mape is None:
        note += " MAPE is not shown because the holdout window includes a zero actual value (division by zero)."

    naive_predicted, naive_method = _naive_baseline(train, holdout, freq)
    naive_errors = naive_predicted - actual
    naive_mae = float(np.mean(np.abs(naive_errors)))
    naive_rmse = float(np.sqrt(np.mean(naive_errors**2)))
    naive_mape = _mean_abs_pct_error(naive_predicted, actual)

    return ForecastMetrics(
        mae=mae, rmse=rmse, mape=mape, holdout_points=holdout, note=note,
        naive_method=naive_method, naive_mae=naive_mae, naive_rmse=naive_rmse, naive_mape=naive_mape,
        beats_naive=rmse < naive_rmse,
        holdout_start=test.index[0].to_pydatetime(), holdout_end=test.index[-1].to_pydatetime(),
    )


def _provenance(stored: StoredDataset, method: str, parameters: dict[str, Any]) -> OverviewProvenance:
    return OverviewProvenance(
        source_fingerprint=stored.source_fingerprint, dataset_revision=stored.dataset.revision,
        parameters={"method": method, **parameters}, service_version=ANALYTICS_SERVICE_VERSION,
        computed_at=datetime.now(timezone.utc),
    )


def _points(series: pd.Series) -> list[ForecastPoint]:
    return [ForecastPoint(timestamp=index, value=float(value)) for index, value in series.items() if pd.notna(value)]


@router.post("/datasets/{dataset_id}/forecast", response_model=ForecastResult)
def forecast(dataset_id: str, request: ForecastRequest) -> ForecastResult:
    return execute_forecast(overview_store.get(dataset_id), request)


def execute_forecast(stored: StoredDataset, request: ForecastRequest) -> ForecastResult:
    """The route handler's actual work, extracted so Phase 8F's reproduction service can
    call it against an explicit (possibly historical) ``StoredDataset`` - the route itself
    always resolves the current one; a rerun may deliberately target an older revision."""
    series, freq, duplicates_merged, periods_interpolated = _require_series(stored, request.datetime_col, request.numeric_col)

    result = run_forecast(series, request.horizon, freq)
    if "error" in result:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=result["error"])

    forecast_df = result["forecast"]
    warnings = _data_treatment_warnings(duplicates_merged, periods_interpolated)
    if result["warning"]:
        warnings.append(result["warning"])
    metrics = _holdout_metrics(series, freq)
    if metrics.note and metrics.holdout_points == 0:
        warnings.append(metrics.note)
    elif metrics.beats_naive is False:
        warnings.append(
            f"On its own holdout, {result['model_used']} did not beat a {metrics.naive_method} baseline "
            f"(RMSE {metrics.rmse:.3g} vs. {metrics.naive_rmse:.3g}) — treat this forecast with extra "
            "skepticism; the simplest possible guess performed at least as well on recent history."
        )

    observed = _points(series.iloc[-MAX_OBSERVED_POINTS:])
    forecast_points = [ForecastPoint(timestamp=index, value=float(row["forecast"])) for index, row in forecast_df.iterrows()]
    intervals = [ForecastInterval(timestamp=index, lower=float(row["lower"]), upper=float(row["upper"])) for index, row in forecast_df.iterrows()]

    # Reuses decompose_series()/decomposition_verdict() exactly - Decompose mode's own
    # functions, not a second implementation - so "explain the trend and seasonality"
    # answers with the identical computation a manual Decompose run would give for this
    # series. Absent, not faked, when the series has no standard cycle or not enough
    # history for one (can_decompose's own two-full-cycle requirement).
    trend_seasonality = None
    can_decompose_ok, _ = can_decompose(series, freq)
    if can_decompose_ok:
        decomposition = decompose_series(series, freq)
        if "error" not in decomposition:
            trend_seasonality = ForecastTrendSeasonality(
                seasonal_period=decomposition["seasonal_period"], trend_strength=decomposition["trend_strength"],
                seasonal_strength=decomposition["seasonal_strength"], verdict=decomposition_verdict(decomposition),
            )

    target_gap = _target_gap(request.target_value, forecast_points)

    forecast_result = ForecastResult(
        datetime_col=request.datetime_col, numeric_col=request.numeric_col, frequency=freq,
        model_used=result["model_used"], horizon=request.horizon, observed=observed,
        forecast=forecast_points, intervals=intervals, metrics=metrics,
        caveat=forecast_caveat(len(series), request.horizon, result["model_used"]), warnings=warnings,
        provenance=_provenance(stored, "forecast", {"datetime_col": request.datetime_col, "numeric_col": request.numeric_col, "horizon": request.horizon, "frequency": freq, "model_used": result["model_used"], "duplicate_timestamps_merged": duplicates_merged, "missing_periods_interpolated": periods_interpolated, "target_value": request.target_value}),
        trend_seasonality=trend_seasonality, target_gap=target_gap,
    )
    register_forecast(stored, request, forecast_result)
    return forecast_result


def _target_gap(target_value: Optional[float], forecast_points: list[ForecastPoint]) -> Optional[ForecastTargetGap]:
    """Pure arithmetic, computed once here and nowhere else: the SUM of every
    point in the forecast (the full horizon), never a single period's value
    - "a cumulative three-month target must be compared with cumulative
    sales, not the final month's forecast." No model, no probability, no
    causal claim - just target_value - cumulative_forecast.
    """
    if target_value is None or not forecast_points:
        return None
    cumulative_forecast = sum(point.value for point in forecast_points)
    gap = target_value - cumulative_forecast
    horizon_start, horizon_end = forecast_points[0].timestamp, forecast_points[-1].timestamp
    return ForecastTargetGap(
        target_value=target_value, cumulative_forecast=cumulative_forecast, gap=gap,
        on_track=cumulative_forecast >= target_value, horizon_start=horizon_start, horizon_end=horizon_end,
        note=(
            f"Compares the stated target against the SUM of all {len(forecast_points)} forecast "
            f"periods from {horizon_start.date()} to {horizon_end.date()} (cumulative), not any "
            "single period's value. This is arithmetic against the point forecast, not a "
            "probability of reaching the target."
        ),
    )


@router.post("/datasets/{dataset_id}/scenario", response_model=ScenarioResult)
def scenario(dataset_id: str, request: ScenarioRequest) -> ScenarioResult:
    return execute_scenario(overview_store.get(dataset_id), request)


def execute_scenario(stored: StoredDataset, request: ScenarioRequest) -> ScenarioResult:
    """Explicit, user-stated what-if adjustments applied to the ordinary forecast -
    "preserve the original forecast and do not claim causal effects." The baseline is
    computed exactly once via execute_forecast() (so it is registered/reusable like any
    other forecast); every outcome is pure arithmetic on top of it (a uniform percentage
    scale factor), never a separately fitted or re-estimated model, never a probability.
    """
    baseline_request = ForecastRequest(
        datetime_col=request.datetime_col, numeric_col=request.numeric_col,
        horizon=request.horizon, target_value=request.target_value,
    )
    baseline = execute_forecast(stored, baseline_request)

    outcomes = []
    for pct in request.assumed_change_pcts:
        factor = 1 + pct / 100
        scenario_points = [ForecastPoint(timestamp=point.timestamp, value=point.value * factor) for point in baseline.forecast]
        outcomes.append(ScenarioOutcome(
            assumed_change_pct=pct, scenario_forecast=scenario_points,
            target_gap=_target_gap(request.target_value, scenario_points),
        ))

    required_change_pct_to_hit_target = None
    if request.target_value is not None:
        baseline_cumulative = sum(point.value for point in baseline.forecast)
        if baseline_cumulative != 0:
            required_change_pct_to_hit_target = (request.target_value - baseline_cumulative) / baseline_cumulative * 100

    return ScenarioResult(
        baseline=baseline, outcomes=outcomes,
        required_change_pct_to_hit_target=required_change_pct_to_hit_target,
        assumptions_note=(
            "Each scenario applies a single uniform, user-stated percentage adjustment to "
            "the baseline forecast's points. This is a what-if arithmetic exercise, not a "
            "prediction that any specific action would cause this change, and not a "
            "probability of achieving it."
        ),
    )


def can_decompose(series: pd.Series, freq: str) -> tuple[bool, Optional[str]]:
    seasonal_periods = _infer_seasonal_periods(freq)
    if seasonal_periods < 2:
        return False, f"No standard seasonal cycle is defined for frequency {freq!r} — decomposition needs a periodic pattern (daily/weekly/monthly/quarterly)."
    if len(series) < MIN_CYCLES_FOR_STL * seasonal_periods:
        needed = MIN_CYCLES_FOR_STL * seasonal_periods
        return False, f"Need at least {needed} observations ({MIN_CYCLES_FOR_STL} full seasonal cycles at period {seasonal_periods}) — only {len(series)} available."
    return True, None


def decompose_series(series: pd.Series, freq: str, robust: bool = True) -> dict[str, Any]:
    """STL decomposition. Direct port of modules/forecasting.py::decompose_series."""
    ok, reason = can_decompose(series, freq)
    if not ok:
        return {"error": reason}

    seasonal_periods = _infer_seasonal_periods(freq)
    try:
        stl_result = STL(series, period=seasonal_periods, robust=robust).fit()
    except Exception as error:
        return {"error": f"STL decomposition failed: {error}"}

    trend, seasonal, resid = stl_result.trend, stl_result.seasonal, stl_result.resid
    resid_var = float(np.var(resid))
    detrended_var = float(np.var(seasonal + resid))
    deseasonalized_var = float(np.var(trend + resid))
    trend_strength = max(0.0, min(1.0, 1 - resid_var / detrended_var)) if detrended_var > 0 else 0.0
    seasonal_strength = max(0.0, min(1.0, 1 - resid_var / deseasonalized_var)) if deseasonalized_var > 0 else 0.0
    return {"trend": trend, "seasonal": seasonal, "resid": resid, "observed": series, "seasonal_period": seasonal_periods, "trend_strength": trend_strength, "seasonal_strength": seasonal_strength}


def decomposition_verdict(decomposition: dict[str, Any]) -> str:
    trend_s, seasonal_s = decomposition["trend_strength"], decomposition["seasonal_strength"]

    def _label(score: float) -> str:
        return "strong" if score >= 0.7 else "moderate" if score >= 0.4 else "weak"

    return (
        f"Trend strength: {trend_s:.2f} ({_label(trend_s)}) — how much of the series' movement is a persistent "
        f"long-term direction. Seasonal strength: {seasonal_s:.2f} ({_label(seasonal_s)}) — how much repeats on a "
        f"{decomposition['seasonal_period']}-period cycle. Together with the residual, these three components "
        "fully reconstruct the original series (observed = trend + seasonal + residual)."
    )


@router.post("/datasets/{dataset_id}/decompose", response_model=DecompositionResult)
def decompose(dataset_id: str, request: DecomposeRequest) -> DecompositionResult:
    stored = overview_store.get(dataset_id)
    series, freq, duplicates_merged, periods_interpolated = _require_series(stored, request.datetime_col, request.numeric_col)

    decomposition = decompose_series(series, freq)
    if "error" in decomposition:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=decomposition["error"])

    return DecompositionResult(
        datetime_col=request.datetime_col, numeric_col=request.numeric_col, seasonal_period=decomposition["seasonal_period"],
        trend_strength=decomposition["trend_strength"], seasonal_strength=decomposition["seasonal_strength"],
        observed=_points(decomposition["observed"].iloc[-MAX_OBSERVED_POINTS:]), trend=_points(decomposition["trend"].iloc[-MAX_OBSERVED_POINTS:]),
        seasonal=_points(decomposition["seasonal"].iloc[-MAX_OBSERVED_POINTS:]), resid=_points(decomposition["resid"].iloc[-MAX_OBSERVED_POINTS:]),
        verdict=decomposition_verdict(decomposition),
        provenance=_provenance(stored, "decompose", {"datetime_col": request.datetime_col, "numeric_col": request.numeric_col, "frequency": freq, "duplicate_timestamps_merged": duplicates_merged, "missing_periods_interpolated": periods_interpolated}),
    )


def _segment_ss(values: "np.ndarray[Any, Any]") -> float:
    if len(values) == 0:
        return 0.0
    return float(np.sum((values - values.mean()) ** 2))


def _best_split(values: "np.ndarray[Any, Any]", min_segment_size: int) -> Optional[tuple[int, float]]:
    """Vectorized best single split point via prefix sums. Direct port of
    modules/forecasting.py::_best_split."""
    m = len(values)
    if m < 2 * min_segment_size:
        return None
    cs = np.concatenate(([0.0], np.cumsum(values)))
    css = np.concatenate(([0.0], np.cumsum(values**2)))
    ks = np.arange(min_segment_size, m - min_segment_size + 1)
    left_n, right_n = ks, m - ks
    left_sum, right_sum = cs[ks], cs[m] - cs[ks]
    left_ss = css[ks] - (left_sum**2) / left_n
    right_ss = (css[m] - css[ks]) - (right_sum**2) / right_n
    split_cost = left_ss + right_ss
    best_pos = int(np.argmin(split_cost))
    base_cost = css[m] - (cs[m] ** 2) / m
    improvement = float(base_cost - split_cost[best_pos])
    return int(ks[best_pos]), improvement


def detect_changepoints(series: pd.Series, max_changepoints: int = 5, min_segment_size: Optional[int] = None, penalty_scale: float = CHANGEPOINT_PENALTY_SCALE) -> dict[str, Any]:
    """Penalized binary segmentation. Direct port of modules/forecasting.py::detect_changepoints."""
    values = series.to_numpy().astype(float)
    n = len(values)
    if min_segment_size is None:
        min_segment_size = max(DEFAULT_MIN_SEGMENT_SIZE, n // 20)
    if n < 2 * min_segment_size:
        return {"error": f"Need at least {2 * min_segment_size} observations for changepoint detection (min segment size {min_segment_size}) — only {n} available."}

    global_var = float(np.var(values))
    if global_var == 0:
        return {"changepoints": [], "n_segments": 1, "penalty": 0.0}

    penalty = penalty_scale * global_var * np.log(n)
    segments = [(0, n)]
    split_positions: list[int] = []
    while len(split_positions) < max_changepoints:
        best = None
        for i, (start, end) in enumerate(segments):
            result = _best_split(values[start:end], min_segment_size)
            if result is None:
                continue
            local_k, improvement = result
            if improvement <= penalty:
                continue
            if best is None or improvement > best[0]:
                best = (improvement, start + local_k, i)
        if best is None:
            break
        _, split_pos, seg_idx = best
        start, end = segments.pop(seg_idx)
        segments.insert(seg_idx, (split_pos, end))
        segments.insert(seg_idx, (start, split_pos))
        split_positions.append(split_pos)

    split_positions.sort()
    boundaries = [0, *split_positions, n]
    changepoints = []
    for i, pos in enumerate(split_positions):
        before_start, before_end = boundaries[i], pos
        after_start, after_end = pos, boundaries[i + 2]
        before_mean = float(values[before_start:before_end].mean())
        after_mean = float(values[after_start:after_end].mean())
        delta = after_mean - before_mean
        pct_change = (delta / abs(before_mean)) if before_mean != 0 else None
        changepoints.append({"position": pos, "date": series.index[pos], "before_mean": before_mean, "after_mean": after_mean, "delta": delta, "pct_change": pct_change, "before_n": before_end - before_start, "after_n": after_end - after_start})

    return {"changepoints": changepoints, "n_segments": len(split_positions) + 1, "penalty": float(penalty)}


def changepoint_verdict(result: dict[str, Any]) -> str:
    changepoints = result.get("changepoints", [])
    if not changepoints:
        return "No statistically meaningful structural breaks detected — the series' level looks stable throughout (any wiggles are within what a BIC-penalized detector treats as noise)."
    lines = [f"{len(changepoints)} structural break{'s' if len(changepoints) != 1 else ''} detected:"]
    for cp in changepoints:
        direction = "up" if cp["delta"] > 0 else "down"
        pct_text = f" ({cp['pct_change']:+.1%})" if cp["pct_change"] is not None else ""
        lines.append(f"- {pd.Timestamp(cp['date']).date()} — level shifted {direction} from {cp['before_mean']:.3g} to {cp['after_mean']:.3g}{pct_text}, based on {cp['before_n']} points before vs. {cp['after_n']} after.")
    lines.append("Each break is where the series' mean permanently moved, not a single-point anomaly — treat it as 'something changed here' worth investigating, not noise.")
    return "\n".join(lines)


@router.post("/datasets/{dataset_id}/changepoints", response_model=ChangepointResult)
def changepoints(dataset_id: str, request: ChangepointRequest) -> ChangepointResult:
    stored = overview_store.get(dataset_id)
    series, freq, duplicates_merged, periods_interpolated = _require_series(stored, request.datetime_col, request.numeric_col)

    result = detect_changepoints(series, max_changepoints=request.max_changepoints)
    if "error" in result:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=result["error"])

    findings = [ChangepointFinding(position=cp["position"], timestamp=cp["date"], before_mean=cp["before_mean"], after_mean=cp["after_mean"], delta=cp["delta"], pct_change=cp["pct_change"], before_n=cp["before_n"], after_n=cp["after_n"]) for cp in result["changepoints"]]

    return ChangepointResult(
        datetime_col=request.datetime_col, numeric_col=request.numeric_col, observed=_points(series.iloc[-MAX_OBSERVED_POINTS:]),
        changepoints=findings, n_segments=result["n_segments"], verdict=changepoint_verdict(result),
        provenance=_provenance(stored, "changepoints", {"datetime_col": request.datetime_col, "numeric_col": request.numeric_col, "frequency": freq, "max_changepoints": request.max_changepoints, "duplicate_timestamps_merged": duplicates_merged, "missing_periods_interpolated": periods_interpolated}),
    )


@router.post("/datasets/{dataset_id}/atlas", response_model=AtlasForecastResponse)
def atlas_action(dataset_id: str, request: AtlasForecastRequest) -> AtlasForecastResponse:
    """Atlas explains the deterministic forecast/decomposition/changepoint result; it never
    computes or alters a value, and never presents a forecast as certainty."""
    stored = overview_store.get(dataset_id)
    series, freq, _duplicates_merged, _periods_interpolated = _require_series(stored, request.datetime_col, request.numeric_col)
    uncertainty = "This explanation describes a deterministic time-series computation; it does not establish causation, and Atlas cannot alter the underlying model or its output."

    if request.action is AtlasForecastAction.EXPLAIN_METHOD:
        seasonal_periods = _infer_seasonal_periods(freq)
        use_seasonal = seasonal_periods >= 2 and len(series) >= 2 * seasonal_periods
        summary = f"Exponential Smoothing (ETS) is tried first{' with a ' + str(seasonal_periods) + '-period seasonal component' if use_seasonal else ' without seasonality (not enough history for a full seasonal cycle)'}; SARIMAX is the fallback if ETS fails to fit."
        return AtlasForecastResponse(action=request.action, summary=summary, uncertainty=uncertainty, evidence=[AtlasEvidence(label="Frequency", value=freq), AtlasEvidence(label="History length", value=str(len(series)))])

    if request.action is AtlasForecastAction.EXPLAIN_INTERVALS:
        return AtlasForecastResponse(action=request.action, summary="The shaded band is a 95% confidence interval around the point forecast — it widens further into the future because uncertainty compounds with each additional step. A point forecast without this band is not the full picture; treat the band's width, not just its center, as the forecast.", uncertainty=uncertainty, evidence=[])

    if request.action is AtlasForecastAction.EXPLAIN_TREND:
        decomposition = decompose_series(series, freq)
        if "error" in decomposition:
            return AtlasForecastResponse(action=request.action, summary=f"Trend cannot be isolated for this series: {decomposition['error']}", uncertainty=uncertainty, evidence=[])
        return AtlasForecastResponse(action=request.action, summary=decomposition_verdict(decomposition), uncertainty=uncertainty, evidence=[AtlasEvidence(label="Trend strength", value=f"{decomposition['trend_strength']:.3f}")])

    if request.action is AtlasForecastAction.EXPLAIN_SEASONALITY:
        decomposition = decompose_series(series, freq)
        if "error" in decomposition:
            return AtlasForecastResponse(action=request.action, summary=f"Seasonality cannot be isolated for this series: {decomposition['error']}", uncertainty=uncertainty, evidence=[])
        return AtlasForecastResponse(action=request.action, summary=decomposition_verdict(decomposition), uncertainty=uncertainty, evidence=[AtlasEvidence(label="Seasonal strength", value=f"{decomposition['seasonal_strength']:.3f}"), AtlasEvidence(label="Seasonal period", value=str(decomposition["seasonal_period"]))])

    # EXPLAIN_CHANGEPOINTS
    result = detect_changepoints(series)
    if "error" in result:
        return AtlasForecastResponse(action=request.action, summary=f"Changepoint detection could not run: {result['error']}", uncertainty=uncertainty, evidence=[])
    return AtlasForecastResponse(action=request.action, summary=changepoint_verdict(result), uncertainty=uncertainty, evidence=[AtlasEvidence(label="Breaks found", value=str(len(result["changepoints"])))])
