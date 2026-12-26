from __future__ import annotations

import hashlib

from fastapi.testclient import TestClient
from prism_api import overview
from prism_api.main import create_app
from prism_api_contracts.models import AtlasOverviewResponse, OverviewProfileResponse


def upload(client: TestClient) -> str:
    response = client.post(
        "/api/v1/overview/datasets",
        files={"file": ("sales.csv", b"id,revenue,segment\n1,10,a\n2,12,b\n2,12,b\n4,400,a\n", "text/csv")},
    )
    assert response.status_code == 201
    return response.json()["dataset_id"]


def test_overview_profile_and_paginated_rows_are_typed_and_provenanced() -> None:
    client = TestClient(create_app())
    dataset_id = upload(client)

    profile_response = client.get(f"/api/v1/overview/datasets/{dataset_id}/profile")
    rows_response = client.get(f"/api/v1/overview/datasets/{dataset_id}/rows?offset=0&limit=2")

    profile = OverviewProfileResponse.model_validate(profile_response.json())
    assert profile_response.status_code == 200
    assert profile.quality.duplicate_rows == 1
    assert profile.provenance.source_fingerprint == profile.dataset.source_fingerprint
    assert profile.provenance.parameters["outlier_method"] == "iqr_tukey_1.5"
    assert rows_response.status_code == 200
    assert len(rows_response.json()["rows"]) == 2
    assert "revenue" in rows_response.json()["rows"][0]


def test_atlas_overview_actions_are_grounded_and_explicit_about_uncertainty() -> None:
    client = TestClient(create_app())
    dataset_id = upload(client)

    response = client.post(f"/api/v1/overview/datasets/{dataset_id}/atlas", json={"action": "diagnose_quality"})
    payload = AtlasOverviewResponse.model_validate(response.json())

    assert response.status_code == 200
    assert "duplicate" in payload.summary.lower()
    assert "not a causal conclusion" in payload.uncertainty
    assert payload.evidence


def test_unknown_dataset_has_a_recoverable_not_found_failure() -> None:
    client = TestClient(create_app())
    response = client.get("/api/v1/overview/datasets/ds_missing/profile")
    assert response.status_code == 404


def test_local_web_origin_can_reach_the_overview_api_without_opening_cors_globally() -> None:
    client = TestClient(create_app())
    response = client.options(
        "/api/v1/overview/datasets",
        headers={
            "Origin": "http://127.0.0.1:3000",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:3000"


def test_upload_accepts_a_file_within_a_small_configured_byte_limit(monkeypatch) -> None:
    # A small, explicit threshold rather than a real multi-MB/GB allocation:
    # this exercises the same accept/reject branch in upload_dataset() that a
    # real 1 GiB ceiling does, without the test itself needing to hold a
    # large buffer.
    monkeypatch.setattr(overview, "MAX_UPLOAD_BYTES", 200)
    client = TestClient(create_app())
    content = b"id,value\n" + b"\n".join(f"{i},{i}".encode() for i in range(5)) + b"\n"
    assert len(content) <= 200
    response = client.post("/api/v1/overview/datasets", files={"file": ("small.csv", content, "text/csv")})
    assert response.status_code == 201


def test_upload_rejects_a_file_over_a_small_configured_byte_limit(monkeypatch) -> None:
    monkeypatch.setattr(overview, "MAX_UPLOAD_BYTES", 50)
    client = TestClient(create_app())
    content = b"id,value\n" + b"\n".join(f"{i},{i}".encode() for i in range(20)) + b"\n"
    assert len(content) > 50
    response = client.post("/api/v1/overview/datasets", files={"file": ("big.csv", content, "text/csv")})
    assert response.status_code == 413
    assert "exceeds" in response.json()["detail"].lower()


def test_upload_rejects_more_rows_than_a_small_configured_row_limit(monkeypatch) -> None:
    monkeypatch.setattr(overview, "MAX_PROFILE_ROWS", 3)
    client = TestClient(create_app())
    content = b"id,value\n" + b"\n".join(f"{i},{i}".encode() for i in range(10)) + b"\n"
    response = client.post("/api/v1/overview/datasets", files={"file": ("rows.csv", content, "text/csv")})
    assert response.status_code == 413
    assert "rows" in response.json()["detail"].lower()


def test_upload_source_fingerprint_matches_an_independent_hash_of_the_exact_bytes() -> None:
    # The upload path now hashes the file in bounded chunks read from its own
    # backing stream instead of hashing one fully-materialized `bytes`
    # object; this pins that refactor to the exact same digest a
    # straightforward whole-buffer hash would produce.
    client = TestClient(create_app())
    content = b"id,value\n1,10\n2,20\n3,30\n"
    response = client.post("/api/v1/overview/datasets", files={"file": ("fingerprint.csv", content, "text/csv")})
    assert response.status_code == 201
    assert response.json()["source_fingerprint"] == hashlib.sha256(content).hexdigest()


def test_upload_handles_a_file_larger_than_the_multipart_spool_threshold() -> None:
    # Starlette spools any multipart part over 1 MB to a real temp file
    # (apps/api's dependency: starlette.formparsers.MultiPartParser).
    # upload_dataset() and _read_upload() now read and hash that file handle
    # directly rather than buffering a second in-memory copy; this is the
    # smallest real file that actually exercises the on-disk code path
    # instead of the in-memory one, without approaching the real 1 GiB
    # ceiling this dataset size is meant to prove.
    client = TestClient(create_app())
    rows = [f"{i},{i * 2}" for i in range(120_000)]
    content = ("id,value\n" + "\n".join(rows) + "\n").encode()
    assert len(content) > 1024 * 1024
    response = client.post("/api/v1/overview/datasets", files={"file": ("bigger.csv", content, "text/csv")})
    assert response.status_code == 201
    payload = response.json()
    assert payload["row_count"] == len(rows)
    assert payload["source_fingerprint"] == hashlib.sha256(content).hexdigest()
