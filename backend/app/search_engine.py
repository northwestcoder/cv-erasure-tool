"""Search orchestrator for Dry Runs (simulated) and Live Runs (SELECT * discovery)."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import Any, AsyncGenerator

from .commvault_client import CommvaultDamClient
from .config_models import ConnectionsConfig, LocationMatch, RunReport, SearchRequest
from .db_connectors import build_display_sql, build_remediation_sql, execute_live_query
from .storage import StorageAdapter


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


def _run_storage_key(mode: str, run_id: str, started_at: str) -> str:
    date_part = started_at[:10]
    folder = "dry" if mode == "dry" else "live"
    return f"runs/{folder}/{date_part}/{run_id}.json"


def _matching_tags_for_field(config: ConnectionsConfig, field: str) -> set[str]:
    mapping = config.tag_mappings
    raw = getattr(mapping, field, [])
    return {t.upper() for t in raw}


def _build_location_parts(db_type: str, host: str, loc: dict[str, Any]) -> tuple[str, str, str, str, str, str]:
    location_obj = loc.get("location") or {}
    dbname = location_obj.get("db") or ""
    table = location_obj.get("table") or ""
    column = location_obj.get("column") or ""
    if db_type in ("MARIA_DB", "ATHENA", "MYSQL", "MOCK_MYSQL"):
        schema_name = ""
        query_location = table
        full_location = f"{host}::{dbname}.{table}.{column}"
    else:
        schema_name = location_obj.get("schema") or "public"
        query_location = f"{schema_name}.{table}" if schema_name else table
        full_location = f"{host}::{dbname}.{schema_name}.{table}.{column}"
    return dbname, schema_name, table, column, query_location, full_location


def _simulated_dry_matches(req: SearchRequest) -> tuple[int, list[LocationMatch]]:
    """Generate deterministic simulated matches when running in Dry Run mode."""
    val = req.normalized_summary()
    col_map = {
        "email": ("email", "EMAIL"),
        "ssn": ("ssn_last4", "PII.SSN"),
        "birthdate": ("birth_date", "PII.DOB"),
        "address": ("street_address", "PII.ADDRESS"),
        "full_name": ("full_name", "PII.NAME"),
    }
    col, tag = col_map[req.field]
    samples = [
        ("prod-crm-postgres", "ds-pg-01", "POSTGRESQL", "crm-db.internal", "crm", "public", "customers"),
        ("analytics-snowflake", "ds-sf-02", "SNOWFLAKE", "xy12345.us-east-1", "ANALYTICS", "CORE", "dim_users"),
        ("billing-mysql", "ds-my-03", "MYSQL", "billing-db.internal", "billing", "", "invoices_pii"),
    ]
    matches: list[LocationMatch] = []
    for ds_name, ds_id, db_type, host, db, schema, table in samples:
        qloc = f"{schema}.{table}" if schema else table
        full_loc = f"{host}::{db}.{qloc}.{col}"
        matches.append(
            LocationMatch(
                datastore_name=ds_name,
                datastore_id=ds_id,
                db_type=db_type,
                host=host,
                database=db,
                schema_name=schema,
                table=table,
                column=col,
                full_location=full_loc,
                matched_tag=tag,
                sql_query=build_display_sql(qloc, col, val),
                remediation_sql=build_remediation_sql(qloc, col, val),
                row_count=1,
                rows=[{"id": f"sim-{ds_id}-101", col: val, "status": "DRY_RUN_SIMULATED"}],
            )
        )
    return len(samples), matches


async def stream_search_run(
    req: SearchRequest,
    config: ConnectionsConfig,
    storage: StorageAdapter,
) -> AsyncGenerator[str, None]:
    """Execute a Dry or Live PII discovery run, yielding SSE events and saving JSON report."""
    run_id = f"run-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:6]}"
    search_summary = req.normalized_summary()

    report = RunReport(
        run_id=run_id,
        mode=req.mode,
        field=req.field,
        search_value=search_summary,
        first_name=req.first_name,
        last_name=req.last_name,
        status="running",
    )

    yield _sse(
        "status",
        {
            "run_id": run_id,
            "mode": req.mode,
            "message": (
                "Starting Dry Run (simulated discovery, no live database queries)..."
                if req.mode == "dry"
                else "Authenticating with Commvault Data Access Manager API..."
            ),
        },
    )

    try:
        if req.mode == "dry":
            await asyncio.sleep(0.2)
            ds_count, sim_matches = _simulated_dry_matches(req)
            report.datastores_scanned = ds_count
            for m in sim_matches:
                await asyncio.sleep(0.15)
                yield _sse("datastore", {"datastore_name": m.datastore_name, "db_type": m.db_type})
                report.matches.append(m)
                report.locations_matched += 1
                report.total_rows_found += m.row_count
                yield _sse("match", m.model_dump())
        else:
            client = CommvaultDamClient(config.commvault)
            token = await client.authenticate()
            datastores = await client.get_all_datastores(token)
            report.datastores_scanned = len(datastores)
            yield _sse(
                "status",
                {"run_id": run_id, "message": f"Discovered {len(datastores)} datastores. Scanning locations..."},
            )

            target_tags = _matching_tags_for_field(config, req.field)
            if req.field == "full_name":
                # Also match FIRST_NAME / LAST_NAME tagged columns if FULL_NAME tag isn't present
                first_tags = _matching_tags_for_field(config, "first_name")
                last_tags = _matching_tags_for_field(config, "last_name")
            else:
                first_tags = set()
                last_tags = set()

            for ds in datastores:
                ds_name = ds.get("name", "unknown")
                ds_id = ds.get("id", "")
                host = ds.get("satoriHostname") or ds.get("hostname") or "localhost"
                db_type = ds.get("type", "POSTGRESQL")

                yield _sse("datastore", {"datastore_name": ds_name, "datastore_id": ds_id, "db_type": db_type})
                locations = await client.get_locations_by_datastore(token, ds_id)

                for loc in locations:
                    tags = loc.get("tags") or []
                    tag_names = {str(t.get("name", "")).upper() for t in tags}

                    matched_tag: str | None = None
                    query_val = search_summary

                    overlap = tag_names & target_tags
                    if overlap:
                        matched_tag = sorted(overlap)[0]
                    elif req.field == "full_name":
                        if tag_names & first_tags and req.first_name:
                            matched_tag = sorted(tag_names & first_tags)[0]
                            query_val = req.first_name.strip()
                        elif tag_names & last_tags and req.last_name:
                            matched_tag = sorted(tag_names & last_tags)[0]
                            query_val = req.last_name.strip()

                    if not matched_tag:
                        continue

                    dbname, schema_name, table, column, qloc, full_loc = _build_location_parts(db_type, host, loc)
                    sql_query = build_display_sql(qloc, column, query_val)
                    remediation_sql = build_remediation_sql(qloc, column, query_val)

                    rows: list[dict[str, Any]] = []
                    err_msg: str | None = None
                    try:
                        rows = await asyncio.to_thread(
                            execute_live_query,
                            db_type,
                            host,
                            dbname,
                            qloc,
                            column,
                            query_val,
                            config.databases,
                            ds_id,
                        )
                    except Exception as exc:  # noqa: BLE001
                        err_msg = str(exc)
                        report.errors.append(f"{full_loc}: {err_msg}")

                    match = LocationMatch(
                        datastore_name=ds_name,
                        datastore_id=ds_id,
                        db_type=db_type,
                        host=host,
                        database=dbname,
                        schema_name=schema_name,
                        table=table,
                        column=column,
                        full_location=full_loc,
                        matched_tag=matched_tag,
                        sql_query=sql_query,
                        remediation_sql=remediation_sql,
                        row_count=len(rows),
                        rows=rows,
                        error=err_msg,
                    )
                    report.matches.append(match)
                    report.locations_matched += 1
                    report.total_rows_found += len(rows)
                    yield _sse("match", match.model_dump())

        report.status = "completed"
        report.completed_at = datetime.now(timezone.utc).isoformat()
    except Exception as exc:  # noqa: BLE001
        report.status = "failed"
        report.completed_at = datetime.now(timezone.utc).isoformat()
        report.errors.append(str(exc))
        yield _sse("error", {"run_id": run_id, "error": str(exc)})

    storage_key = _run_storage_key(req.mode, run_id, report.started_at)
    storage.write_json(storage_key, report.model_dump())

    yield _sse(
        "complete",
        {
            "run_id": run_id,
            "storage_key": storage_key,
            "report": report.model_dump(),
        },
    )
