"""FastAPI application for cv-erasure-tool."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .auth import get_configured_password, verify_access
from .config_models import ConnectionsConfig, SearchRequest
from .search_engine import stream_search_run
from .storage import StorageAdapter, create_storage_adapter

CONFIG_KEY = "config/connections.json"

app = FastAPI(
    title="Commvault Data Access Manager — PII Discovery & Erasure Tool",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_storage: StorageAdapter | None = None


def get_storage() -> StorageAdapter:
    global _storage
    if _storage is None:
        _storage = create_storage_adapter()
    return _storage


def load_or_init_config(storage: StorageAdapter) -> ConnectionsConfig:
    data = storage.read_json(CONFIG_KEY)
    if data is None:
        default_cfg = ConnectionsConfig()
        storage.write_json(CONFIG_KEY, default_cfg.model_dump())
        return default_cfg
    return ConnectionsConfig.model_validate(data)


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "storage_backend": os.getenv("STORAGE_BACKEND", "local"),
        "auth_required": bool(get_configured_password()),
    }


@app.get("/api/config", dependencies=[Depends(verify_access)])
async def get_config(storage: StorageAdapter = Depends(get_storage)) -> ConnectionsConfig:
    return load_or_init_config(storage)


@app.put("/api/config", dependencies=[Depends(verify_access)])
async def update_config(
    payload: ConnectionsConfig,
    storage: StorageAdapter = Depends(get_storage),
) -> dict[str, Any]:
    storage.write_json(CONFIG_KEY, payload.model_dump())
    return {"status": "saved", "key": CONFIG_KEY, "config": payload.model_dump()}


@app.post("/api/search/stream", dependencies=[Depends(verify_access)])
async def search_stream(
    req: SearchRequest,
    storage: StorageAdapter = Depends(get_storage),
) -> StreamingResponse:
    if not req.normalized_summary():
        raise HTTPException(status_code=400, detail="A non-empty search value is required.")
    config = load_or_init_config(storage)
    return StreamingResponse(
        stream_search_run(req, config, storage),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/runs", dependencies=[Depends(verify_access)])
async def list_runs(
    mode: str | None = Query(default=None, pattern="^(dry|live)$"),
    storage: StorageAdapter = Depends(get_storage),
) -> dict[str, Any]:
    prefix = f"runs/{mode}/" if mode else "runs/"
    keys = [k for k in storage.list_keys(prefix) if k.endswith(".json")]
    summaries: list[dict[str, Any]] = []
    for key in keys[:100]:
        data = storage.read_json(key)
        if not isinstance(data, dict):
            continue
        summaries.append(
            {
                "storage_key": key,
                "run_id": data.get("run_id"),
                "mode": data.get("mode"),
                "field": data.get("field"),
                "search_value": data.get("search_value"),
                "status": data.get("status"),
                "started_at": data.get("started_at"),
                "completed_at": data.get("completed_at"),
                "datastores_scanned": data.get("datastores_scanned", 0),
                "locations_matched": data.get("locations_matched", 0),
                "total_rows_found": data.get("total_rows_found", 0),
            }
        )
    return {"runs": summaries}


@app.get("/api/runs/detail", dependencies=[Depends(verify_access)])
async def get_run_detail(
    key: str = Query(..., description="Storage key under runs/"),
    storage: StorageAdapter = Depends(get_storage),
) -> Any:
    if not key.startswith("runs/") or not key.endswith(".json"):
        raise HTTPException(status_code=400, detail="Invalid run key.")
    data = storage.read_json(key)
    if data is None:
        raise HTTPException(status_code=404, detail="Run report not found.")
    return data


# Serve built React frontend in production / Docker
_FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _FRONTEND_DIST.is_dir():
    assets_dir = _FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str) -> FileResponse:
        candidate = (_FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(_FRONTEND_DIST.resolve())):
            return FileResponse(str(candidate))
        return FileResponse(str(_FRONTEND_DIST / "index.html"))
