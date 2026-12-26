from __future__ import annotations

import io

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from prism_api.forecasting import _naive_baseline
from prism_api.main import create_app

from modules import forecasting as legacy_forecasting


def _daily_csv(start: str, values: list[float], col: str = "revenue") -> bytes:
    dates = pd.date_range(start, periods=len(values), freq="D")
    frame = pd.DataFrame({"date": dates.strftime("%Y-%m-%d"), col: values})
    buffer = io.StringIO()
    frame.to_csv(buffer, index=False)
    return buffer.getvalue().encode()


# 10 points, non-seasonal (below 2*7=14), simple linear trend — fast, stable ETS fit.
FORECAST_VALUES = [10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0]
FORECAST_CSV = _daily_csv("2026-01-01", FORECAST_VALUES)

# 28 points (4 weeks), a clean linear trend plus a repeating weekly offset — enough for STL
# (needs >= 2*7=14).
_WEEKDAY_OFFSET = [0.0, 8.0, -4.0, 3.0, -6.0, 9.0, -10.0]
DECOMPOSE_VALUES = [100.0 + 2.0 * i + _WEEKDAY_OFFSET[i % 7] for i in range(28)]
DECOMPOSE_CSV = _daily_csv("2026-01-01", DECOMPOSE_VALUES)

# 40 points: a stable level for 20 days, then a clear permanent level shift.
CHANGEPOINT_VALUES = [50.0 + (i % 3) for i in range(20)] + [80.0 + (i % 3) for i in range(20)]
CHANGEPOINT_CSV = _daily_csv("2026-01-01", CHANGEPOINT_VALUES)

# A perfectly flat series — no meaningful break anywhere.
STABLE_VALUES = [42.0] * 30
STABLE_CSV = _daily_csv("2026-01-01", STABLE_VALUES)


def _dataset(client: TestClient, csv: bytes, name: str = "series.csv") -> str:
    response = client.post("/api/v1/overview/datasets", files={"file": (name, csv, "text/csv")})
    assert response.status_code == 201
    return response.json()["dataset_id"]


def _legacy_series(csv: bytes, col: str = "revenue") -> tuple[pd.Series, str]:
    frame = pd.read_csv(io.BytesIO(csv))
    series, freq, error = legacy_forecasting.prepare_series(frame, "date", col)
    assert error is None, error
    return series, freq


# --- time-series validation --------------------------------------------------------


def test_forecast_rejects_a_column_not_in_the_active_dataset() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "does_not_exist", "horizon": 3})
    assert response.status_code == 422


def test_forecast_rejects_a_series_with_too_few_distinct_timestamps() -> None:
    csv = _daily_csv("2026-01-01", [1.0, 2.0, 3.0])  # below MIN_HISTORY_POINTS (8)
    client = TestClient(create_app())
    dataset_id = _dataset(client, csv)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3})
    assert response.status_code == 422
    assert "at least" in response.json()["detail"]


def test_forecast_rejects_an_unparseable_datetime_column() -> None:
    csv = b"date,revenue\n" + b"".join(f"not-a-date-{i},{i}\n".encode() for i in range(10))
    client = TestClient(create_app())
    dataset_id = _dataset(client, csv)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3})
    assert response.status_code == 422
    assert "parse" in response.json()["detail"]


# --- forecast: point + interval + caveat + holdout metrics, parity-tested -----------


def test_forecast_returns_a_point_forecast_with_an_interval_for_every_point() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3})
    assert response.status_code == 200
    body = response.json()

    assert len(body["forecast"]) == 3
    assert len(body["intervals"]) == 3
    for point, interval in zip(body["forecast"], body["intervals"], strict=True):
        assert point["timestamp"] == interval["timestamp"]
        assert interval["lower"] <= interval["upper"]
    assert body["frequency"] == "D"
    assert "caveat" in body and body["caveat"]


def test_forecast_matches_legacy_model_choice_and_point_values_on_the_same_fixture() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3})
    native = response.json()

    series, freq = _legacy_series(FORECAST_CSV)
    legacy = legacy_forecasting.run_forecast(series, 3, freq)
    assert "error" not in legacy

    assert native["model_used"] == legacy["model_used"]
    native_values = [point["value"] for point in native["forecast"]]
    legacy_values = legacy["forecast"]["forecast"].to_numpy().tolist()
    assert native_values == pytest.approx(legacy_values, abs=1e-6)


def test_forecast_caveat_matches_legacy_wording_exactly() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3})
    native = response.json()

    series, freq = _legacy_series(FORECAST_CSV)
    legacy = legacy_forecasting.run_forecast(series, 3, freq)
    expected_caveat = legacy_forecasting.forecast_caveat(len(series), 3, legacy["model_used"])
    assert native["caveat"] == expected_caveat


def test_forecast_includes_holdout_metrics_when_enough_history_remains() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3})
    metrics = response.json()["metrics"]
    assert metrics["holdout_points"] > 0
    assert metrics["mae"] is not None
    assert metrics["rmse"] is not None


def test_forecast_metrics_report_a_naive_baseline_the_trending_model_should_beat() -> None:
    # FORECAST_VALUES is a clean, strong linear trend (10, 12, ..., 28) -- a model that
    # actually captures the trend should clearly beat "just repeat the last value",
    # which is what a naive baseline does here (non-seasonal: only 10 points, below the
    # 2*7=14 needed for weekly seasonality).
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3})
    metrics = response.json()["metrics"]
    assert metrics["naive_method"] == "naive (repeats the last observed value)"
    assert metrics["naive_mae"] is not None
    assert metrics["naive_rmse"] is not None
    assert metrics["beats_naive"] is True
    assert response.json()["warnings"] == []  # no "didn't beat naive" warning when it did


def test_naive_baseline_repeats_the_last_value_when_not_seasonal() -> None:
    train = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
    predicted, method = _naive_baseline(train, periods=3, freq="D")
    assert list(predicted) == [5.0, 5.0, 5.0]
    assert "naive" in method and "seasonal" not in method


def test_naive_baseline_repeats_the_prior_cycle_when_seasonal() -> None:
    # Weekly frequency ("D" with 7+ points) -> seasonal_periods=7; the naive forecast for
    # the next 3 days should be the same weekday's value from exactly one week ago, not a
    # flat repeat of the single last value.
    train = pd.Series([float(i) for i in range(14)])  # 0..13, two full weeks
    predicted, method = _naive_baseline(train, periods=3, freq="D")
    assert list(predicted) == [7.0, 8.0, 9.0]  # train[7:10], one cycle (7 days) before the forecast window
    assert "seasonal naive" in method


def test_forecast_discloses_merged_duplicate_timestamps_and_interpolated_missing_periods() -> None:
    # Two rows share 2026-01-03 (averaged into one point) and 2026-01-05 is
    # entirely absent (a gap on the regular daily grid, filled by
    # interpolation) -- both are semantics-altering steps prepare_series()
    # performs silently; this asserts they're disclosed, not just performed.
    dates = ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-03", "2026-01-04", "2026-01-06", "2026-01-07", "2026-01-08", "2026-01-09", "2026-01-10"]
    values = [10.0, 11.0, 20.0, 22.0, 13.0, 15.0, 16.0, 17.0, 18.0, 19.0]
    frame = pd.DataFrame({"date": dates, "revenue": values})
    buffer = io.StringIO()
    frame.to_csv(buffer, index=False)
    client = TestClient(create_app())
    dataset_id = _dataset(client, buffer.getvalue().encode())
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 2})
    body = response.json()
    assert any("averaged together" in warning for warning in body["warnings"])
    assert any("filled by interpolation" in warning for warning in body["warnings"])
    assert body["provenance"]["parameters"]["duplicate_timestamps_merged"] == 1
    assert body["provenance"]["parameters"]["missing_periods_interpolated"] == 1


def test_forecast_metrics_report_the_exact_holdout_evaluation_window() -> None:
    # "Display the evaluation window" means the actual dates, not just a count.
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3})
    metrics = response.json()["metrics"]
    holdout = metrics["holdout_points"]
    expected_dates = pd.date_range("2026-01-01", periods=len(FORECAST_VALUES), freq="D")[-holdout:]
    assert metrics["holdout_start"][:10] == expected_dates[0].strftime("%Y-%m-%d")
    assert metrics["holdout_end"][:10] == expected_dates[-1].strftime("%Y-%m-%d")


def test_holdout_split_never_fits_on_the_held_out_timestamps(monkeypatch) -> None:
    # Direct structural proof against leakage: run_forecast (the only place
    # a model is fit) must receive exactly the training prefix, ending
    # strictly before the first held-out timestamp -- never the full series,
    # and never anything from the test window.
    import prism_api.forecasting as forecasting_module

    captured: dict[str, object] = {}
    real_run_forecast = forecasting_module.run_forecast

    def spy(series, periods, freq):  # type: ignore[no-untyped-def]
        captured["train_index"] = series.index
        return real_run_forecast(series, periods, freq)

    monkeypatch.setattr(forecasting_module, "run_forecast", spy)
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3})
    metrics = response.json()["metrics"]

    train_index = captured["train_index"]
    assert len(train_index) == len(FORECAST_VALUES) - metrics["holdout_points"]
    assert train_index[-1] < pd.Timestamp(metrics["holdout_start"])


def test_target_gap_compares_against_the_cumulative_forecast_not_the_final_period() -> None:
    # The defect this guards against: comparing a 3-period target against
    # forecast[-1] (the last period alone) instead of sum(forecast) - the
    # "cumulative three-month target vs. cumulative sales, not the final
    # month's forecast" requirement, verified with real numbers.
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3, "target_value": 100.0})
    body = response.json()
    forecast_values = [point["value"] for point in body["forecast"]]
    expected_cumulative = sum(forecast_values)
    assert expected_cumulative != forecast_values[-1]  # sanity: the bug this guards against would be visibly wrong
    gap = body["target_gap"]
    assert gap is not None
    assert abs(gap["cumulative_forecast"] - expected_cumulative) < 1e-6
    assert abs(gap["gap"] - (100.0 - expected_cumulative)) < 1e-6
    assert gap["target_value"] == 100.0
    assert gap["horizon_start"][:10] == body["forecast"][0]["timestamp"][:10]
    assert gap["horizon_end"][:10] == body["forecast"][-1]["timestamp"][:10]


def test_target_gap_reports_on_track_correctly_in_both_directions() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    low_target = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3, "target_value": 1.0}).json()
    assert low_target["target_gap"]["on_track"] is True  # trivially easy target
    high_target = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3, "target_value": 1_000_000.0}).json()
    assert high_target["target_gap"]["on_track"] is False  # trivially impossible target


def test_target_gap_is_absent_without_a_stated_target() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3})
    assert response.json()["target_gap"] is None


def test_trend_seasonality_reuses_decompose_series_and_is_absent_when_unsupported() -> None:
    # FORECAST_CSV (10 points, non-seasonal) has too little history for any
    # standard cycle - trend_seasonality must be absent (None), not a faked
    # or zeroed-out verdict.
    client = TestClient(create_app())
    short_dataset = _dataset(client, FORECAST_CSV)
    short_result = client.post(f"/api/v1/forecasting/datasets/{short_dataset}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3}).json()
    assert short_result["trend_seasonality"] is None

    # DECOMPOSE_CSV (28 days = 4 weekly cycles) supports weekly decomposition -
    # cross-check against the real decompose_series()/decomposition_verdict()
    # output for the exact same series, not just "is present".
    seasonal_dataset = _dataset(client, DECOMPOSE_CSV)
    forecast_body = client.post(f"/api/v1/forecasting/datasets/{seasonal_dataset}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3}).json()
    decompose_body = client.post(f"/api/v1/forecasting/datasets/{seasonal_dataset}/decompose", json={"datetime_col": "date", "numeric_col": "revenue"}).json()
    assert forecast_body["trend_seasonality"] is not None
    assert forecast_body["trend_seasonality"]["seasonal_period"] == decompose_body["seasonal_period"]
    assert forecast_body["trend_seasonality"]["trend_strength"] == decompose_body["trend_strength"]
    assert forecast_body["trend_seasonality"]["seasonal_strength"] == decompose_body["seasonal_strength"]
    assert forecast_body["trend_seasonality"]["verdict"] == decompose_body["verdict"]


def test_forecast_omits_metrics_gracefully_when_history_is_too_short_for_a_holdout() -> None:
    # Exactly MIN_HISTORY_POINTS: a holdout would leave fewer than the minimum to fit on.
    csv = _daily_csv("2026-01-01", [float(i) for i in range(8)])
    client = TestClient(create_app())
    dataset_id = _dataset(client, csv)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 2})
    assert response.status_code == 200
    metrics = response.json()["metrics"]
    assert metrics["holdout_points"] == 0
    assert metrics["mae"] is None
    assert metrics["note"]


# --- scenario: explicit assumption-driven what-ifs on top of the preserved baseline ---


def test_scenario_preserves_the_original_baseline_forecast_unchanged() -> None:
    # "preserve the original forecast" - the baseline inside a scenario response must be
    # byte-identical to calling /forecast directly with the same configuration, not a
    # separately re-fitted model.
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    direct = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3}).json()
    scenario_body = client.post(
        f"/api/v1/forecasting/datasets/{dataset_id}/scenario",
        json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3, "assumed_change_pcts": [5.0]},
    ).json()
    assert scenario_body["baseline"]["forecast"] == direct["forecast"]
    assert scenario_body["baseline"]["model_used"] == direct["model_used"]
    assert scenario_body["baseline"]["metrics"] == direct["metrics"]


def test_scenario_outcomes_scale_the_baseline_forecast_by_the_stated_percentage() -> None:
    # Pure arithmetic: each outcome's points are the baseline's points times
    # (1 + pct/100) - never a re-estimated model per scenario.
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    body = client.post(
        f"/api/v1/forecasting/datasets/{dataset_id}/scenario",
        json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3, "assumed_change_pcts": [10.0, -20.0]},
    ).json()
    baseline_values = [point["value"] for point in body["baseline"]["forecast"]]
    assert len(body["outcomes"]) == 2

    up = next(outcome for outcome in body["outcomes"] if outcome["assumed_change_pct"] == 10.0)
    up_values = [point["value"] for point in up["scenario_forecast"]]
    assert up_values == pytest.approx([value * 1.10 for value in baseline_values])

    down = next(outcome for outcome in body["outcomes"] if outcome["assumed_change_pct"] == -20.0)
    down_values = [point["value"] for point in down["scenario_forecast"]]
    assert down_values == pytest.approx([value * 0.80 for value in baseline_values])


def test_scenario_required_change_pct_to_hit_target_is_correct_arithmetic() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    target = 100.0
    body = client.post(
        f"/api/v1/forecasting/datasets/{dataset_id}/scenario",
        json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3, "target_value": target, "assumed_change_pcts": [0.0]},
    ).json()
    baseline_cumulative = sum(point["value"] for point in body["baseline"]["forecast"])
    expected_required_pct = (target - baseline_cumulative) / baseline_cumulative * 100
    assert body["required_change_pct_to_hit_target"] == pytest.approx(expected_required_pct)

    # Applying that exact required percentage to the baseline must land exactly on target.
    adjusted_cumulative = baseline_cumulative * (1 + body["required_change_pct_to_hit_target"] / 100)
    assert adjusted_cumulative == pytest.approx(target)


def test_scenario_required_change_pct_to_hit_target_is_absent_without_a_target() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    body = client.post(
        f"/api/v1/forecasting/datasets/{dataset_id}/scenario",
        json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3, "assumed_change_pcts": [5.0]},
    ).json()
    assert body["required_change_pct_to_hit_target"] is None
    assert body["outcomes"][0]["target_gap"] is None


def test_scenario_target_gap_per_outcome_uses_the_scaled_forecast_not_the_baseline() -> None:
    # The defect this guards against: computing each outcome's target_gap from the
    # unscaled baseline instead of that outcome's own scenario_forecast.
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    target = 100.0
    body = client.post(
        f"/api/v1/forecasting/datasets/{dataset_id}/scenario",
        json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3, "target_value": target, "assumed_change_pcts": [50.0]},
    ).json()
    outcome = body["outcomes"][0]
    scenario_cumulative = sum(point["value"] for point in outcome["scenario_forecast"])
    baseline_cumulative = sum(point["value"] for point in body["baseline"]["forecast"])
    assert scenario_cumulative != baseline_cumulative  # sanity: the +50% scaling must actually move it
    assert outcome["target_gap"]["cumulative_forecast"] == pytest.approx(scenario_cumulative)
    assert outcome["target_gap"]["gap"] == pytest.approx(target - scenario_cumulative)


def test_scenario_assumptions_note_states_a_what_if_not_a_causal_or_probability_claim() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    body = client.post(
        f"/api/v1/forecasting/datasets/{dataset_id}/scenario",
        json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3, "assumed_change_pcts": [5.0]},
    ).json()
    note = body["assumptions_note"].lower()
    assert "what-if" in note
    assert "not a prediction" in note or "not a probability" in note
    assert "cause" in note or "causal" in note


# --- decomposition: parity-tested trend/seasonal strength ---------------------------


def test_decompose_rejects_a_series_with_no_seasonal_cycle() -> None:
    # Below 2 full seasonal cycles at period 7 (needs >= 14).
    csv = _daily_csv("2026-01-01", [float(i) for i in range(10)])
    client = TestClient(create_app())
    dataset_id = _dataset(client, csv)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/decompose", json={"datetime_col": "date", "numeric_col": "revenue"})
    assert response.status_code == 422


def test_decompose_matches_legacy_trend_and_seasonal_strength_on_the_same_fixture() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, DECOMPOSE_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/decompose", json={"datetime_col": "date", "numeric_col": "revenue"})
    assert response.status_code == 200
    native = response.json()

    series, freq = _legacy_series(DECOMPOSE_CSV)
    from modules.forecasting import decompose_series as legacy_decompose

    legacy = legacy_decompose(series, freq)
    assert "error" not in legacy

    assert native["trend_strength"] == pytest.approx(legacy["trend_strength"], abs=1e-6)
    assert native["seasonal_strength"] == pytest.approx(legacy["seasonal_strength"], abs=1e-6)
    assert native["seasonal_period"] == legacy["seasonal_period"]
    # A clean planted trend + weekly pattern should show up as a clearly non-trivial signal.
    assert native["trend_strength"] > 0.5


def test_decompose_reconstructs_the_observed_series_from_its_components() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, DECOMPOSE_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/decompose", json={"datetime_col": "date", "numeric_col": "revenue"})
    body = response.json()
    for observed, trend, seasonal, resid in zip(body["observed"], body["trend"], body["seasonal"], body["resid"], strict=True):
        assert observed["value"] == pytest.approx(trend["value"] + seasonal["value"] + resid["value"], abs=1e-6)


# --- changepoints: parity-tested, matches a planted level shift ---------------------


def test_changepoints_detects_a_planted_level_shift_matching_legacy_position() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, CHANGEPOINT_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/changepoints", json={"datetime_col": "date", "numeric_col": "revenue", "max_changepoints": 5})
    assert response.status_code == 200
    native = response.json()

    series, _ = _legacy_series(CHANGEPOINT_CSV)
    legacy = legacy_forecasting.detect_changepoints(series, max_changepoints=5)

    assert len(native["changepoints"]) == len(legacy["changepoints"])
    for native_cp, legacy_cp in zip(native["changepoints"], legacy["changepoints"], strict=True):
        assert native_cp["position"] == legacy_cp["position"]
        assert native_cp["delta"] == pytest.approx(legacy_cp["delta"], abs=1e-6)
    # The planted shift is at index 20 (day 20 of 40); the detector should land close to it.
    assert native["changepoints"][0]["position"] == pytest.approx(20, abs=2)


def test_changepoints_reports_none_for_a_perfectly_stable_series() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, STABLE_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/changepoints", json={"datetime_col": "date", "numeric_col": "revenue"})
    assert response.status_code == 200
    body = response.json()
    assert body["changepoints"] == []
    assert "No statistically meaningful" in body["verdict"]


# --- provenance ----------------------------------------------------------------


def test_forecast_result_binds_provenance_to_the_current_revision() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    dataset = client.get(f"/api/v1/overview/datasets/{dataset_id}/profile").json()["dataset"]

    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 2})
    provenance = response.json()["provenance"]

    assert provenance["source_fingerprint"] == dataset["source_fingerprint"]
    assert provenance["dataset_revision"] == dataset["revision"]


# --- Atlas: explains the deterministic result, never invents a value ----------------


def test_atlas_explain_method_reports_frequency_and_history_length() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/atlas", json={"action": "explain_method", "datetime_col": "date", "numeric_col": "revenue"})
    assert response.status_code == 200
    body = response.json()
    assert any(item["label"] == "Frequency" and item["value"] == "D" for item in body["evidence"])
    assert any(item["label"] == "History length" and item["value"] == "10" for item in body["evidence"])


def test_atlas_explain_intervals_never_presents_the_forecast_as_certain() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, FORECAST_CSV)
    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/atlas", json={"action": "explain_intervals", "datetime_col": "date", "numeric_col": "revenue"})
    body = response.json()
    assert "95%" in body["summary"]
    assert "not the full picture" in body["summary"] or "band" in body["summary"]


def test_atlas_explain_changepoints_matches_the_deterministic_detector() -> None:
    client = TestClient(create_app())
    dataset_id = _dataset(client, CHANGEPOINT_CSV)
    detected = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/changepoints", json={"datetime_col": "date", "numeric_col": "revenue"}).json()

    response = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/atlas", json={"action": "explain_changepoints", "datetime_col": "date", "numeric_col": "revenue"})
    body = response.json()
    evidence_value = next(item["value"] for item in body["evidence"] if item["label"] == "Breaks found")
    assert int(evidence_value) == len(detected["changepoints"])
