"""Database connectors for live SELECT * discovery across supported datastores."""

from __future__ import annotations

import re
import time
from typing import Any
import httpx

from .config_models import DatabaseCredentials


_SAFE_IDENT_RE = re.compile(r"^[A-Za-z0-9_.\"`-]+$")


def validate_identifier(ident: str) -> str:
    """Validate SQL identifier segments to prevent injection via metadata."""
    if not ident or not _SAFE_IDENT_RE.match(ident):
        raise ValueError(f"Unsafe SQL identifier: {ident!r}")
    return ident


def build_display_sql(query_location: str, column_name: str, value: str) -> str:
    """Build a readable SQL statement for reporting."""
    escaped = value.replace("'", "''")
    return f"SELECT * FROM {query_location} WHERE {column_name} = '{escaped}';"


def build_remediation_sql(query_location: str, column_name: str, value: str) -> str:
    """Build the recommended DELETE remediation statement (not executed in live/dry discovery)."""
    escaped = value.replace("'", "''")
    return f"DELETE FROM {query_location} WHERE {column_name} = '{escaped}';"


def _rows_from_cursor(cursor: Any) -> list[dict[str, Any]]:
    columns = [desc[0] for desc in (cursor.description or [])]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def execute_live_query(
    db_type: str,
    host: str,
    dbname: str,
    query_location: str,
    column_name: str,
    search_value: str,
    creds: DatabaseCredentials,
    datastore_id: str = "",
) -> list[dict[str, Any]]:
    """Execute a read-only SELECT * query against the target datastore."""
    validate_identifier(query_location)
    validate_identifier(column_name)

    # Support mock datastores or mock-routed queries via the mock server HTTP endpoint
    if db_type.startswith("MOCK_") or (creds.mock_query_url and host.startswith("mock-")):
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                creds.mock_query_url,
                json={
                    "datastore_id": datastore_id,
                    "db_type": db_type,
                    "host": host,
                    "database": dbname,
                    "query_location": query_location,
                    "column": column_name,
                    "value": search_value,
                },
            )
            resp.raise_for_status()
            return resp.json().get("rows", [])

    if db_type == "POSTGRESQL":
        import psycopg2

        conn = psycopg2.connect(
            database=dbname,
            user=creds.satori_username,
            password=creds.satori_password,
            host=host,
            port=creds.port_postgres,
            sslmode="require",
        )
        try:
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM {query_location} WHERE {column_name} = %s", (search_value,))
                return _rows_from_cursor(cur)
        finally:
            conn.close()

    if db_type == "REDSHIFT":
        import psycopg2

        conn = psycopg2.connect(
            dbname=dbname,
            user=creds.satori_username,
            password=creds.satori_password,
            host=host,
            port=creds.port_redshift,
        )
        try:
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM {query_location} WHERE {column_name} = %s", (search_value,))
                return _rows_from_cursor(cur)
        finally:
            conn.close()

    if db_type == "COCKROACHDB":
        import psycopg2

        conn = psycopg2.connect(
            dbname=dbname,
            user=creds.cockroachdb_username,
            password=creds.cockroachdb_password,
            host=host,
            port=creds.port_cockroach,
            sslmode="require",
            options=f"--cluster={creds.cockroachdb_cluster}" if creds.cockroachdb_cluster else None,
        )
        try:
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM {query_location} WHERE {column_name} = %s", (search_value,))
                return _rows_from_cursor(cur)
        finally:
            conn.close()

    if db_type in ("MYSQL", "MARIA_DB"):
        import mysql.connector

        conn = mysql.connector.connect(
            host=host,
            port=creds.port_mysql,
            user=creds.satori_username,
            password=creds.satori_password,
            database=dbname,
        )
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute(f"SELECT * FROM {query_location} WHERE {column_name} = %s", (search_value,))
            return list(cur.fetchall())
        finally:
            conn.close()

    if db_type == "MSSQL":
        import pyodbc

        conn_str = (
            f"DRIVER={{ODBC Driver 17 for SQL Server}};"
            f"SERVER={host},{creds.port_mssql};DATABASE={dbname};"
            f"UID={creds.satori_username};PWD={creds.satori_password}"
        )
        conn = pyodbc.connect(conn_str)
        try:
            cur = conn.cursor()
            cur.execute(f"SELECT * FROM {query_location} WHERE {column_name} = ?", (search_value,))
            return _rows_from_cursor(cur)
        finally:
            conn.close()

    if db_type == "SNOWFLAKE":
        import snowflake.connector

        conn = snowflake.connector.connect(
            user=creds.snowflake_username,
            password=creds.snowflake_password,
            account=creds.snowflake_account,
            warehouse=creds.snowflake_warehouse,
            database=dbname,
        )
        try:
            cur = conn.cursor()
            cur.execute(f"SELECT * FROM {query_location} WHERE {column_name} = %s", (search_value,))
            return _rows_from_cursor(cur)
        finally:
            conn.close()

    if db_type == "ATHENA":
        import boto3

        client = boto3.client("athena", region_name=creds.athena_region)
        sql = build_display_sql(query_location, column_name, search_value)
        execution = client.start_query_execution(
            QueryString=sql,
            QueryExecutionContext={"Database": dbname},
            ResultConfiguration={"OutputLocation": creds.athena_results},
        )
        exec_id = execution["QueryExecutionId"]
        while True:
            status_resp = client.get_query_execution(QueryExecutionId=exec_id)
            state = status_resp["QueryExecution"]["Status"]["State"]
            if state == "SUCCEEDED":
                break
            if state in ("FAILED", "CANCELLED"):
                reason = status_resp["QueryExecution"]["Status"].get("StateChangeReason", state)
                raise RuntimeError(f"Athena query {state}: {reason}")
            time.sleep(1.0)

        results = client.get_query_results(QueryExecutionId=exec_id)
        raw_rows = results.get("ResultSet", {}).get("Rows", [])
        if len(raw_rows) <= 1:
            return []
        headers = [col.get("VarCharValue", f"col_{i}") for i, col in enumerate(raw_rows[0]["Data"])]
        parsed: list[dict[str, Any]] = []
        for raw_row in raw_rows[1:]:
            vals = [col.get("VarCharValue") for col in raw_row["Data"]]
            parsed.append(dict(zip(headers, vals)))
        return parsed

    raise ValueError(f"Unsupported datastore type: {db_type}")
