from __future__ import annotations

import asyncio
import json

import httpx
from fastapi.testclient import TestClient
from prism_api.main import create_app
from prism_api.workspace_proposals import _choose_installed_model, propose
from prism_api_contracts import WorkspaceProposalRequest
from pytest import MonkeyPatch


def _source(client: TestClient) -> str:
    response = client.post("/api/v1/overview/datasets", files={"file": ("proposal.csv", b"segment,revenue\nNorth,10\nSouth,20\n", "text/csv")})
    assert response.status_code == 201
    return response.json()["dataset_id"]


def _model_response(candidate: object) -> httpx.Response:
    return httpx.Response(200, json={"response": json.dumps(candidate)}, request=httpx.Request("POST", "http://127.0.0.1:11434/api/generate"))


def _mock_ollama(monkeypatch: MonkeyPatch, respond) -> None:  # type: ignore[no-untyped-def]
    """propose() calls httpx.AsyncClient().post(...), not the module-level
    httpx.post, so it can race the request against client disconnection -
    patch the instance method actually used. `respond` is a plain sync
    callable (url, json=...) -> httpx.Response; wrapped here so test bodies
    stay simple."""
    async def fake_post(_self: httpx.AsyncClient, url: str, json: dict[str, object], **_kwargs: object) -> httpx.Response:
        return respond(url, json=json)
    monkeypatch.setenv("PRISM_OLLAMA_MODEL", "test-local-model")
    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)


def _forecast_source(client: TestClient) -> str:
    rows = "\n".join(f"2026-01-{day:02d},{100 + day}" for day in range(1, 21))
    response = client.post("/api/v1/overview/datasets", files={"file": ("sales.csv", f"date,revenue\n{rows}\n".encode(), "text/csv")})
    assert response.status_code == 201
    return response.json()["dataset_id"]


def test_forecast_proposal_runs_the_real_deterministic_forecast_from_model_chosen_columns(monkeypatch: MonkeyPatch) -> None:
    # The model only ever proposes configuration; this asserts the response
    # carries a *real* execute_forecast() result (metrics, baseline
    # comparison, provenance) for exactly those columns, not anything the
    # model itself claimed or computed.
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    client = TestClient(create_app())
    dataset_id = _forecast_source(client)
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({
        "explanation": "date is the only timestamp column and revenue is the only numeric metric.",
        "forecast_request": {"datetime_col": "date", "numeric_col": "revenue", "horizon": 3},
    }))
    result = client.post("/api/v1/workspace-proposals", json={"kind": "forecast", "dataset_id": dataset_id, "intent": "Forecast revenue for the next 3 days"})
    assert result.status_code == 200
    body = result.json()
    assert body["provider"] == "ollama"
    assert body["forecast_request"] == {"datetime_col": "date", "numeric_col": "revenue", "horizon": 3, "target_value": None}
    assert body["forecast_result"]["horizon"] == 3
    assert len(body["forecast_result"]["forecast"]) == 3
    assert body["forecast_result"]["provenance"]["dataset_revision"] == 0
    # Cross-check against the manual endpoint: same dataset, same config must
    # give the identical deterministic result (model involvement changes
    # nothing about how the forecast itself is computed).
    manual = client.post(f"/api/v1/forecasting/datasets/{dataset_id}/forecast", json={"datetime_col": "date", "numeric_col": "revenue", "horizon": 3})
    assert manual.json()["forecast"] == body["forecast_result"]["forecast"]
    assert manual.json()["metrics"] == body["forecast_result"]["metrics"]


def test_forecast_proposal_corrects_a_self_contradictory_target_requested_flag(monkeypatch: MonkeyPatch) -> None:
    # Observed live against a real local model (qwen2.5:3b): it returned both
    # an explicit target_value AND target_requested_without_a_value=true in
    # the same response - internally contradictory, since a real number
    # makes "asked without one" false by definition. The response must not
    # propagate that contradiction to the analyst.
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    client = TestClient(create_app())
    dataset_id = _forecast_source(client)
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({
        "explanation": "Target is 120000.",
        "forecast_request": {"datetime_col": "date", "numeric_col": "revenue", "horizon": 3, "target_value": 120000.0},
        "target_requested_without_a_value": True,  # contradicts its own target_value above
    }))
    result = client.post("/api/v1/workspace-proposals", json={"kind": "forecast", "dataset_id": dataset_id, "intent": "Forecast revenue, target is 120000"})
    body = result.json()
    assert body["forecast_request"]["target_value"] == 120000.0
    assert body["forecast_result"]["target_gap"] is not None
    assert body["target_requested_without_a_value"] is False


def test_forecast_proposal_extracts_an_explicit_numeric_target_and_computes_a_real_gap(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    client = TestClient(create_app())
    dataset_id = _forecast_source(client)
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({
        "explanation": "date and revenue, with the stated $400 target.",
        "forecast_request": {"datetime_col": "date", "numeric_col": "revenue", "horizon": 3, "target_value": 400.0},
        "target_requested_without_a_value": False,
    }))
    result = client.post("/api/v1/workspace-proposals", json={"kind": "forecast", "dataset_id": dataset_id, "intent": "Forecast revenue for 3 days, are we on track to hit $400?"})
    assert result.status_code == 200
    body = result.json()
    assert body["forecast_request"]["target_value"] == 400.0
    assert body["forecast_result"]["target_gap"] is not None
    assert body["forecast_result"]["target_gap"]["target_value"] == 400.0
    # The gap must be real arithmetic against the real forecast, not anything the model stated.
    expected_cumulative = sum(point["value"] for point in body["forecast_result"]["forecast"])
    assert abs(body["forecast_result"]["target_gap"]["cumulative_forecast"] - expected_cumulative) < 1e-6
    assert body["target_requested_without_a_value"] is False


def test_forecast_proposal_flags_a_target_mentioned_without_a_number(monkeypatch: MonkeyPatch) -> None:
    # "Are we on track" with no stated figure: forecasting still proceeds
    # (target analysis is optional), but the analyst is told a number is
    # needed, rather than target analysis silently never happening.
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    client = TestClient(create_app())
    dataset_id = _forecast_source(client)
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({
        "explanation": "date and revenue look right, but no target figure was given.",
        "forecast_request": {"datetime_col": "date", "numeric_col": "revenue", "horizon": 3, "target_value": None},
        "target_requested_without_a_value": True,
    }))
    result = client.post("/api/v1/workspace-proposals", json={"kind": "forecast", "dataset_id": dataset_id, "intent": "Forecast revenue, are we on track to hit our target?"})
    assert result.status_code == 200
    body = result.json()
    assert body["forecast_request"]["target_value"] is None
    assert body["forecast_result"]["target_gap"] is None
    assert body["target_requested_without_a_value"] is True


def test_forecast_proposal_declines_with_explanation_only_when_configuration_is_ambiguous(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    client = TestClient(create_app())
    dataset_id = _forecast_source(client)
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({
        "explanation": "It's not clear which metric 'performance' refers to in this dataset.",
        "forecast_request": None,
    }))
    result = client.post("/api/v1/workspace-proposals", json={"kind": "forecast", "dataset_id": dataset_id, "intent": "Forecast performance"})
    assert result.status_code == 200
    body = result.json()
    assert body["provider"] == "ollama"
    assert body["forecast_request"] is None
    assert body["forecast_result"] is None
    assert "performance" in body["explanation"]


def test_forecast_proposal_rejects_a_column_the_model_invented(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    client = TestClient(create_app())
    dataset_id = _forecast_source(client)
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({
        "explanation": "Using the sales column.",
        "forecast_request": {"datetime_col": "date", "numeric_col": "sales", "horizon": 3},  # "sales" doesn't exist; the real column is "revenue"
    }))
    result = client.post("/api/v1/workspace-proposals", json={"kind": "forecast", "dataset_id": dataset_id, "intent": "Forecast sales"})
    assert result.status_code == 200
    body = result.json()
    assert body["provider"] == "unavailable"
    assert body["forecast_request"] is None


def test_forecast_proposal_surfaces_execute_forecast_s_own_rejection(monkeypatch: MonkeyPatch) -> None:
    # A real column pair, but a horizon/history combination execute_forecast
    # itself refuses (here: too little history for any holdout at all) -
    # model-output validation, the same as the clean/chart equivalents.
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    client = TestClient(create_app())
    response = client.post("/api/v1/overview/datasets", files={"file": ("tiny.csv", b"date,revenue\n2026-01-01,1\n2026-01-02,2\n2026-01-03,3\n", "text/csv")})
    dataset_id = response.json()["dataset_id"]
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({
        "explanation": "date and revenue look right.",
        "forecast_request": {"datetime_col": "date", "numeric_col": "revenue", "horizon": 2},
    }))
    result = client.post("/api/v1/workspace-proposals", json={"kind": "forecast", "dataset_id": dataset_id, "intent": "Forecast revenue"})
    assert result.status_code == 200
    body = result.json()
    assert body["provider"] == "unavailable"
    assert body["forecast_request"] is None


def test_local_model_selection_uses_installed_models_only() -> None:
    assert _choose_installed_model(["qwen3:8b", "qwen2.5:3b"]) == "qwen2.5:3b"
    assert _choose_installed_model(["custom:latest"]) == "custom:latest"
    assert _choose_installed_model([]) is None


def test_model_autodiscovery_uses_real_tag_names_without_configured_model(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    monkeypatch.delenv("PRISM_OLLAMA_MODEL", raising=False)
    selected: list[str] = []

    async def fake_get(_self: httpx.AsyncClient, url: str, **_kwargs: object) -> httpx.Response:
        assert url.endswith("/api/tags")
        return httpx.Response(200, json={"models": [{"name": "qwen2.5:3b"}]}, request=httpx.Request("GET", url))

    async def fake_post(_self: httpx.AsyncClient, url: str, json: dict[str, object], **_kwargs: object) -> httpx.Response:
        selected.append(str(json["model"]))
        return _model_response({"explanation": "Keep the source and review the change.", "clean_operation": {"operation": "drop_duplicates"}})

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)
    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    client = TestClient(create_app())
    result = client.post("/api/v1/workspace-proposals", json={"kind": "clean", "dataset_id": _source(client), "intent": "Inspect duplicates"})
    assert result.status_code == 200
    assert result.json()["provider"] == "ollama"
    assert selected == ["qwen2.5:3b"]
    assert result.json()["model"] == "qwen2.5:3b"  # a model chosen by autodiscovery must still be visible, not just used


def test_unavailable_model_retains_manual_path(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.delenv("PRISM_AI_PROVIDER", raising=False)
    client = TestClient(create_app())
    dataset_id = _source(client)
    result = client.post("/api/v1/workspace-proposals", json={"kind": "clean", "dataset_id": dataset_id, "intent": "Normalize North"})
    assert result.status_code == 200
    assert result.json()["provider"] == "unavailable"
    assert result.json()["clean_operation"] is None
    assert "manual" in result.json()["explanation"]


def test_model_mapping_cannot_invent_a_source_value(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    client = TestClient(create_app())
    dataset_id = _source(client)
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({
        "explanation": "Map a source spelling.",
        "clean_operation": {"operation": "category_mapping", "column": "segment", "category_mapping": {"Nroth": "North"}},
    }))
    result = client.post("/api/v1/workspace-proposals", json={"kind": "clean", "dataset_id": dataset_id, "intent": "Map Nroth"})
    assert result.status_code == 200
    assert result.json()["provider"] == "unavailable"
    assert result.json()["clean_operation"] is None


def test_model_cannot_choose_ambiguous_date_order(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    client = TestClient(create_app())
    dataset_id = _source(client)
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({
        "explanation": "Convert ambiguous dates.",
        "clean_operation": {"operation": "convert_type", "column": "segment", "target_type": "datetime", "date_format": "%m/%d/%Y"},
    }))
    result = client.post("/api/v1/workspace-proposals", json={"kind": "clean", "dataset_id": dataset_id, "intent": "Parse dates"})
    assert result.status_code == 200
    assert result.json()["provider"] == "unavailable"
    assert result.json()["clean_operation"] is None


def test_model_clean_proposal_is_typed_and_previewed_without_applying(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({
        "explanation": "Unify this label.",
        "clean_operation": {"operation": "category_mapping", "column": "segment", "category_mapping": {"North": "N"}},
    }))
    client = TestClient(create_app())
    dataset_id = _source(client)
    result = client.post("/api/v1/workspace-proposals", json={"kind": "clean", "dataset_id": dataset_id, "intent": "Normalize North"})
    assert result.status_code == 200
    body = result.json()
    assert body["provider"] == "ollama"
    assert body["model"] == "test-local-model"  # the analyst must be able to see which model actually answered
    assert body["clean_preview"]["affected_rows"] == 1
    assert body["clean_preview"]["source_revision"] == 0
    assert client.get(f"/api/v1/overview/datasets/{dataset_id}/profile").json()["dataset"]["revision"] == 0


def test_model_can_explain_without_inventing_a_clean_mutation(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({
        "explanation": "Review missing values first; no edit is ready yet.", "clean_operation": None,
    }))
    client = TestClient(create_app())
    dataset_id = _source(client)
    result = client.post("/api/v1/workspace-proposals", json={"kind": "clean", "dataset_id": dataset_id, "intent": "What should I review first?"})
    assert result.status_code == 200
    assert result.json()["provider"] == "ollama"
    assert result.json()["clean_operation"] is None
    assert result.json()["clean_preview"] is None
    assert client.get(f"/api/v1/overview/datasets/{dataset_id}/profile").json()["dataset"]["revision"] == 0


def test_model_explanation_contradicting_missing_source_values_is_not_served(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({
        "explanation": "There are no missing values to review.", "clean_operation": None,
    }))
    client = TestClient(create_app())
    upload = client.post("/api/v1/overview/datasets", files={
        "file": ("missing.csv", b"segment,revenue\nNorth,10\n,20\n", "text/csv"),
    })
    assert upload.status_code == 201
    result = client.post("/api/v1/workspace-proposals", json={
        "kind": "clean", "dataset_id": upload.json()["dataset_id"], "intent": "What should I review first?",
    })
    assert result.status_code == 200
    assert result.json()["provider"] == "unavailable"
    assert "contradicted the source profile" in result.json()["explanation"]
    assert result.json()["clean_operation"] is None


def test_model_sql_mutation_and_invalid_chart_fail_closed(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    client = TestClient(create_app())
    dataset_id = _source(client)
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({"explanation": "Write rows", "sql_draft": "DELETE FROM data"}))
    sql = client.post("/api/v1/workspace-proposals", json={"kind": "sql", "dataset_id": dataset_id, "intent": "Summarize revenue"}).json()
    assert sql["provider"] == "unavailable"
    assert sql["sql_draft"] is None
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({"explanation": "Chart unknown", "chart_spec": {
        "mark": "bar", "intent": "comparison", "dimension": "absent", "measure": "revenue", "aggregation": "sum",
    }}))
    chart = client.post("/api/v1/workspace-proposals", json={"kind": "chart", "dataset_id": dataset_id, "intent": "Revenue by segment"}).json()
    assert chart["provider"] == "unavailable"
    assert chart["chart_spec"] is None


def test_expected_revision_mismatch_is_rejected_outright(monkeypatch: MonkeyPatch) -> None:
    """A conversation bound to a revision that the dataset has since moved
    past must be refused, not silently answered against evidence that may
    no longer describe the current data - mirrors Clean's own stale-
    revision rejection at apply time, applied to the ask itself."""
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    client = TestClient(create_app())
    dataset_id = _source(client)
    result = client.post("/api/v1/workspace-proposals", json={
        "kind": "clean", "dataset_id": dataset_id, "intent": "Normalize North", "expected_revision": 5,
    })
    assert result.status_code == 409
    assert "revision" in result.json()["detail"].lower()


def test_expected_revision_matching_current_is_accepted(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({
        "explanation": "Unify this label.",
        "clean_operation": {"operation": "category_mapping", "column": "segment", "category_mapping": {"North": "N"}},
    }))
    client = TestClient(create_app())
    dataset_id = _source(client)
    result = client.post("/api/v1/workspace-proposals", json={
        "kind": "clean", "dataset_id": dataset_id, "intent": "Normalize North", "expected_revision": 0,
    })
    assert result.status_code == 200
    assert result.json()["provider"] == "ollama"


def test_a_mutation_during_the_model_call_is_detected_not_silently_served(monkeypatch: MonkeyPatch) -> None:
    """The model call can take seconds; a real client could apply a change to
    the same dataset while it's in flight. The single pre-call revision check
    cannot catch this - it already passed before the model was even asked.
    Simulate the race directly: the mocked httpx.post itself mutates the
    dataset (a real apply, through the real endpoint) before returning the
    model's response, exactly where the real network wait would be."""
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    client = TestClient(create_app())
    dataset_id = _source(client)

    def mutate_then_respond(*_args: object, **_kwargs: object) -> httpx.Response:
        preview = client.post(f"/api/v1/clean/datasets/{dataset_id}/preview", json={"operation": "drop_duplicates"}).json()
        applied = client.post(f"/api/v1/clean/datasets/{dataset_id}/apply", json={"operation": "drop_duplicates", "review_token": preview["review_token"]})
        assert applied.status_code == 201
        return _model_response({
            "explanation": "Unify this label.",
            "clean_operation": {"operation": "category_mapping", "column": "segment", "category_mapping": {"North": "N"}},
        })

    _mock_ollama(monkeypatch, mutate_then_respond)
    result = client.post("/api/v1/workspace-proposals", json={"kind": "clean", "dataset_id": dataset_id, "intent": "Normalize North"})
    assert result.status_code == 409
    assert "revision" in result.json()["detail"].lower()
    assert client.get(f"/api/v1/overview/datasets/{dataset_id}/profile").json()["dataset"]["revision"] == 1  # the race's own mutation, untouched


class _DisconnectsOnceInFlight:
    """Starlette's real Request.is_disconnected() awaits the ASGI receive
    channel, which yields control to the event loop - giving a concurrently
    scheduled task (the Ollama call here) a chance to actually start running
    before this is even checked. Returning True with no yield at all would
    test cancelling a request that was never truly in flight; sleep(0) once
    first makes this a genuine mid-flight cancellation, the real scenario."""
    def __init__(self) -> None:
        self._yielded = False

    async def is_disconnected(self) -> bool:
        if not self._yielded:
            self._yielded = True
            await asyncio.sleep(0)
        return True


def test_a_client_disconnect_cancels_the_in_flight_model_call(monkeypatch: MonkeyPatch) -> None:
    """A real analyst can close the tab or navigate away while the model is
    still responding (the Ollama call alone can take up to
    PRISM_OLLAMA_TIMEOUT_SECONDS). propose() must notice and actually cancel
    its own connection to Ollama - not just stop waiting - and must not hang
    around for the model's full response once nobody is listening. Call the
    coroutine directly with a Request double that reports disconnected
    immediately: this is the one case TestClient's all-or-nothing request
    cycle cannot simulate (a client that *leaves mid-flight*)."""
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    # An explicit model skips the autodiscovery GET /api/tags call entirely -
    # this test is about cancelling the generate POST specifically, not
    # discovery, which has its own dedicated tests above.
    monkeypatch.setenv("PRISM_OLLAMA_MODEL", "test-local-model")
    client = TestClient(create_app())
    dataset_id = _source(client)

    cancelled = {"value": False}

    async def hang_until_cancelled(_self: httpx.AsyncClient, _url: str, json: dict[str, object], **_kwargs: object) -> httpx.Response:
        try:
            await asyncio.sleep(3600)  # would hang this test if cancellation didn't actually happen
        except asyncio.CancelledError:
            cancelled["value"] = True
            raise
        raise AssertionError("the mocked Ollama call completed instead of being cancelled")

    monkeypatch.setattr(httpx.AsyncClient, "post", hang_until_cancelled)

    request = WorkspaceProposalRequest(kind="clean", dataset_id=dataset_id, intent="Normalize North")
    result = asyncio.run(asyncio.wait_for(propose(request, _DisconnectsOnceInFlight()), timeout=5))  # type: ignore[arg-type]
    assert result.provider == "unavailable"
    assert "disconnect" in result.explanation.lower()
    assert cancelled["value"] is True, "cancelling generate_task must actually deliver CancelledError to the in-flight Ollama call, not just stop awaiting it"


def test_an_ambiguous_date_conversion_returns_a_real_bounded_clarification(monkeypatch: MonkeyPatch) -> None:
    """The one complete clarification flow this release implements: a
    convert_type to datetime with no date_format, against data the
    deterministic ambiguous-date detector (clean.py, reused not
    reimplemented) actually flags. Explicit question, explicit permitted
    choices, each a typed date_format - never a free-text follow-up, and
    nothing applied by this response alone."""
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    client = TestClient(create_app())
    # The non-date sentinel keeps the source column text-typed at ingestion;
    # otherwise pandas may infer datetime before Clean can review the
    # ambiguous 03/04 value. The day=15 value also tests the chosen format's
    # treatment of a value whose order is not itself ambiguous.
    upload = client.post("/api/v1/overview/datasets", files={"file": (
        "orders.csv", b"segment,ordered_at\nNorth,03/04/2026\nSouth,15/06/2026\nWest,not-a-date\n", "text/csv",
    )})
    assert upload.status_code == 201
    dataset_id = upload.json()["dataset_id"]
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({
        "explanation": "Convert ordered_at to a real date column.",
        "clean_operation": {"operation": "convert_type", "column": "ordered_at", "target_type": "datetime"},
    }))

    result = client.post("/api/v1/workspace-proposals", json={"kind": "clean", "dataset_id": dataset_id, "intent": "Make ordered_at a date"})
    assert result.status_code == 200
    body = result.json()
    clarification = body["clarification"]
    assert clarification is not None
    assert clarification["column"] == "ordered_at"
    assert "03/04/2026" in clarification["question"]
    assert len(clarification["choices"]) == 2
    labels = [choice["label"] for choice in clarification["choices"]]
    assert any("Day first" in label for label in labels)
    assert any("Month first" in label for label in labels)
    date_formats = {choice["parameters"]["date_format"] for choice in clarification["choices"]}
    assert date_formats == {"%d/%m/%Y", "%m/%d/%Y"}

    # Answering resumes the appropriate preview: applying a choice's own
    # parameters to the same operation and re-previewing must actually
    # resolve the ambiguity, not just echo a label back.
    day_first = next(choice for choice in clarification["choices"] if "Day first" in choice["label"])
    resumed = client.post(f"/api/v1/clean/datasets/{dataset_id}/preview", json={
        "operation": "convert_type", "column": "ordered_at", "target_type": "datetime", **day_first["parameters"],
    })
    assert resumed.status_code == 200
    assert resumed.json()["unresolved_values"] == []  # the explicit format resolved every value; no more ambiguity
    # Nothing was mutated by any of this - still revision 0.
    assert client.get(f"/api/v1/overview/datasets/{dataset_id}/profile").json()["dataset"]["revision"] == 0


def test_a_declared_date_format_or_unambiguous_dates_return_no_clarification(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    client = TestClient(create_app())
    upload = client.post("/api/v1/overview/datasets", files={"file": (
        "orders.csv", b"segment,ordered_at\nNorth,2026-03-04\nSouth,2026-05-06\n", "text/csv",
    )})
    dataset_id = upload.json()["dataset_id"]
    _mock_ollama(monkeypatch, lambda *_a, **_k: _model_response({
        "explanation": "Convert ordered_at to a real date column.",
        "clean_operation": {"operation": "convert_type", "column": "ordered_at", "target_type": "datetime"},
    }))
    result = client.post("/api/v1/workspace-proposals", json={"kind": "clean", "dataset_id": dataset_id, "intent": "Make ordered_at a date"})
    assert result.status_code == 200
    assert result.json()["clarification"] is None  # ISO dates are not ambiguous - nothing to ask


def test_selected_operation_column_and_history_reach_the_model_prompt(monkeypatch: MonkeyPatch) -> None:
    """The analyst's current focus and this same conversation's own prior
    turns are real context for a follow-up - verify they actually reach the
    prompt sent to the model, not just that the request accepts them."""
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    captured: dict[str, object] = {}

    def capture(_url: str, json: dict[str, object], **_kwargs: object) -> httpx.Response:
        captured.update(json)
        return _model_response({"explanation": "Follow-up answer.", "clean_operation": {"operation": "drop_duplicates"}})

    _mock_ollama(monkeypatch, capture)
    client = TestClient(create_app())
    dataset_id = _source(client)
    result = client.post("/api/v1/workspace-proposals", json={
        "kind": "clean", "dataset_id": dataset_id, "intent": "What about the rest?",
        "selected_operation": "category_mapping", "selected_column": "segment",
        "selected_parameters": {"category_mapping": {"North": "N"}, "case_sensitive": False},
        "history": [{"intent": "Normalize North", "explanation": "Unify this label."}],
    })
    assert result.status_code == 200
    prompt = str(captured["prompt"])
    schema = captured["format"]
    assert isinstance(schema, dict)
    assert schema["required"] == ["explanation", "clean_operation"]
    operation_schemas = schema["properties"]["clean_operation"]["anyOf"][1:]
    assert any("category_mapping" in item["properties"] for item in operation_schemas)
    assert all("review_token" not in item["properties"] for item in operation_schemas)
    assert all("date_format" not in item["properties"] for item in operation_schemas)
    assert "category_mapping" in prompt
    assert "segment" in prompt
    assert "Normalize North" in prompt
    assert "Unify this label." in prompt
    # The operation name and column alone don't say what it would actually
    # do - the real parameters (the mapping itself here) must reach the
    # prompt too, or Atlas can only describe the shape of the change, not
    # the change itself.
    assert "North" in prompt and "N" in prompt


def test_model_timeout_retains_manual_path(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")

    def timeout(*_args: object, **_kwargs: object) -> httpx.Response:
        raise httpx.TimeoutException("offline")

    _mock_ollama(monkeypatch, timeout)
    client = TestClient(create_app())
    dataset_id = _source(client)
    result = client.post("/api/v1/workspace-proposals", json={"kind": "sql", "dataset_id": dataset_id, "intent": "Count rows"})
    assert result.status_code == 200
    body = result.json()
    assert body["provider"] == "unavailable"
    # A timeout is a distinct cause from a rejected response - "did not
    # respond" is an accurate next action (retry/allow more time), not
    # "the response could not be used safely" (which reads as if a response
    # existed and was inspected). The attempted model must still be named.
    assert "did not respond within" in body["explanation"]
    assert "PRISM_OLLAMA_TIMEOUT_SECONDS" in body["explanation"]
    assert body["model"] == "test-local-model"


def test_model_connection_failure_is_distinct_from_a_timeout_or_a_rejected_response(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")

    def unreachable(*_args: object, **_kwargs: object) -> httpx.Response:
        raise httpx.ConnectError("Connection refused")

    _mock_ollama(monkeypatch, unreachable)
    client = TestClient(create_app())
    dataset_id = _source(client)
    result = client.post("/api/v1/workspace-proposals", json={"kind": "sql", "dataset_id": dataset_id, "intent": "Count rows"})
    assert result.status_code == 200
    body = result.json()
    assert body["provider"] == "unavailable"
    # "Start Ollama" is the accurate next action when nothing ever answered
    # at all - distinct from a timeout (something was running, just slow)
    # and from a rejected response (something answered, but unsafely).
    assert "Start Ollama" in body["explanation"]
    assert "did not respond within" not in body["explanation"]
    assert "could not be used safely" not in body["explanation"]
    # No model was ever confirmed to exist or run - nothing specific to name.
    assert body["model"] is None


def test_model_rejected_response_is_distinct_from_a_timeout_and_names_the_model(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("PRISM_AI_PROVIDER", "ollama")
    _mock_ollama(monkeypatch, lambda *_a, **_k: httpx.Response(200, content=b"not json", request=httpx.Request("POST", "http://127.0.0.1:11434/api/generate")))
    client = TestClient(create_app())
    dataset_id = _source(client)
    result = client.post("/api/v1/workspace-proposals", json={"kind": "sql", "dataset_id": dataset_id, "intent": "Count rows"})
    assert result.status_code == 200
    body = result.json()
    assert body["provider"] == "unavailable"
    assert "could not be used safely" in body["explanation"]
    assert "did not respond within" not in body["explanation"]
    assert body["model"] == "test-local-model"
