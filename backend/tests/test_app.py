"""End-to-end tests for cv-erasure-tool backend, storage, and mock server."""

from __future__ import annotations

import json
from pathlib import Path
from fastapi.testclient import TestClient

from backend.app import main as app_main
from backend.app.storage import LocalStorageAdapter
from mock_server import server as mock_srv


def test_health_and_config_roundtrip(tmp_path: Path, monkeypatch) -> None:
    storage = LocalStorageAdapter(tmp_path)
    monkeypatch.setattr(app_main, "_storage", storage)
    client = TestClient(app_main.app)

    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    cfg_res = client.get("/api/config")
    assert cfg_res.status_code == 200
    cfg = cfg_res.json()
    assert cfg["commvault"]["account_id"] == "cv-demo-account"

    cfg["commvault"]["account_id"] = "updated-account"
    put_res = client.put("/api/config", json=cfg)
    assert put_res.status_code == 200
    assert (tmp_path / "config" / "connections.json").is_file()


def test_dry_run_persists_json_and_lists_history(tmp_path: Path, monkeypatch) -> None:
    storage = LocalStorageAdapter(tmp_path)
    monkeypatch.setattr(app_main, "_storage", storage)
    client = TestClient(app_main.app)

    with client.stream(
        "POST",
        "/api/search/stream",
        json={"field": "email", "value": "janedoe@somedomain.com", "mode": "dry"},
    ) as resp:
        assert resp.status_code == 200
        body = "".join(resp.iter_text())
        assert "event: complete" in body

    runs_res = client.get("/api/runs?mode=dry")
    assert runs_res.status_code == 200
    runs = runs_res.json()["runs"]
    assert len(runs) == 1
    assert runs[0]["mode"] == "dry"
    assert runs[0]["storage_key"].startswith("runs/dry/")

    detail_res = client.get("/api/runs/detail", params={"key": runs[0]["storage_key"]})
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["total_rows_found"] == 3


def test_mock_server_endpoints() -> None:
    mock_client = TestClient(mock_srv.app)

    auth_res = mock_client.post(
        "/api/authentication/token",
        json={"serviceAccountId": "svc", "serviceAccountKey": "key"},
    )
    assert auth_res.status_code == 200
    assert "token" in auth_res.json()

    ds_res = mock_client.get("/api/v1/datastore", params={"accountId": "cv-demo-account"})
    assert ds_res.status_code == 200
    assert ds_res.json()["count"] == 4

    q_res = mock_client.post(
        "/mock-db/query",
        json={
            "datastore_id": "ds-pg-01",
            "db_type": "MOCK_POSTGRESQL",
            "host": "mock-crm-pg.internal",
            "database": "crm",
            "query_location": "public.customers",
            "column": "email",
            "value": "janedoe@somedomain.com",
        },
    )
    assert q_res.status_code == 200
    rows = q_res.json()["rows"]
    assert len(rows) == 1
    assert rows[0]["ssn"] == "123-45-6789"
