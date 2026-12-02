"""Standalone mock server emulating Commvault Data Access Manager API and multiple data sources."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

app = FastAPI(title="Mock Commvault DAM & Multi-Datastore Server", version="1.0.0")


def _init_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # 1. CRM Postgres: public_customers
    cur.execute(
        """
        CREATE TABLE crm_public_customers (
            customer_id INTEGER PRIMARY KEY,
            first_name TEXT,
            last_name TEXT,
            full_name TEXT,
            email TEXT,
            ssn TEXT,
            birthdate TEXT,
            address TEXT
        )
        """
    )
    cur.executemany(
        "INSERT INTO crm_public_customers VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (101, "Jane", "Doe", "Jane Doe", "janedoe@somedomain.com", "123-45-6789", "1990-04-15", "742 Evergreen Terrace, Springfield"),
            (102, "John", "Smith", "John Smith", "john.smith@example.com", "987-65-4321", "1985-11-22", "100 Main St, Seattle, WA"),
            (103, "Alice", "Nguyen", "Alice Nguyen", "alice.nguyen@corp.io", "555-12-3456", "1993-07-08", "500 Market St, San Francisco, CA"),
        ],
    )

    # 2. Analytics Snowflake: core_dim_users
    cur.execute(
        """
        CREATE TABLE analytics_core_dim_users (
            user_uuid TEXT PRIMARY KEY,
            email_addr TEXT,
            given_name TEXT,
            family_name TEXT,
            dob TEXT,
            home_address TEXT
        )
        """
    )
    cur.executemany(
        "INSERT INTO analytics_core_dim_users VALUES (?, ?, ?, ?, ?, ?)",
        [
            ("u-9001", "janedoe@somedomain.com", "Jane", "Doe", "1990-04-15", "742 Evergreen Terrace, Springfield"),
            ("u-9002", "bob.jones@example.com", "Bob", "Jones", "1979-02-01", "221B Baker St, London"),
        ],
    )

    # 3. Billing MySQL: invoices_pii
    cur.execute(
        """
        CREATE TABLE billing_invoices_pii (
            invoice_id TEXT PRIMARY KEY,
            customer_email TEXT,
            tax_ssn TEXT,
            billing_address TEXT,
            amount_usd REAL
        )
        """
    )
    cur.executemany(
        "INSERT INTO billing_invoices_pii VALUES (?, ?, ?, ?, ?)",
        [
            ("INV-2026-001", "janedoe@somedomain.com", "123-45-6789", "742 Evergreen Terrace, Springfield", 149.99),
            ("INV-2026-002", "john.smith@example.com", "987-65-4321", "100 Main St, Seattle, WA", 299.00),
        ],
    )

    # 4. HR Redshift: hr_employees
    cur.execute(
        """
        CREATE TABLE hr_employees (
            emp_id TEXT PRIMARY KEY,
            full_name TEXT,
            work_email TEXT,
            ssn TEXT,
            birth_date TEXT
        )
        """
    )
    cur.executemany(
        "INSERT INTO hr_employees VALUES (?, ?, ?, ?, ?)",
        [
            ("EMP-42", "Jane Doe", "janedoe@somedomain.com", "123-45-6789", "1990-04-15"),
            ("EMP-77", "Alice Nguyen", "alice.nguyen@corp.io", "555-12-3456", "1993-07-08"),
        ],
    )

    conn.commit()
    return conn


DB = _init_db()

DATASTORES = [
    {
        "id": "ds-pg-01",
        "name": "prod-crm-postgres",
        "satoriHostname": "mock-crm-pg.internal",
        "type": "MOCK_POSTGRESQL",
    },
    {
        "id": "ds-sf-02",
        "name": "analytics-snowflake",
        "satoriHostname": "mock-snowflake.internal",
        "type": "MOCK_SNOWFLAKE",
    },
    {
        "id": "ds-my-03",
        "name": "billing-mysql",
        "satoriHostname": "mock-billing-mysql.internal",
        "type": "MOCK_MYSQL",
    },
    {
        "id": "ds-rs-04",
        "name": "hr-redshift",
        "satoriHostname": "mock-hr-redshift.internal",
        "type": "MOCK_REDSHIFT",
    },
]

LOCATIONS_BY_DS: dict[str, list[dict[str, Any]]] = {
    "ds-pg-01": [
        {"location": {"db": "crm", "schema": "public", "table": "customers", "column": "email"}, "tags": [{"name": "EMAIL"}]},
        {"location": {"db": "crm", "schema": "public", "table": "customers", "column": "ssn"}, "tags": [{"name": "PII.SSN"}]},
        {"location": {"db": "crm", "schema": "public", "table": "customers", "column": "birthdate"}, "tags": [{"name": "PII.DOB"}]},
        {"location": {"db": "crm", "schema": "public", "table": "customers", "column": "address"}, "tags": [{"name": "PII.ADDRESS"}]},
        {"location": {"db": "crm", "schema": "public", "table": "customers", "column": "full_name"}, "tags": [{"name": "PII.NAME"}]},
        {"location": {"db": "crm", "schema": "public", "table": "customers", "column": "first_name"}, "tags": [{"name": "PII.FIRST_NAME"}]},
        {"location": {"db": "crm", "schema": "public", "table": "customers", "column": "last_name"}, "tags": [{"name": "PII.LAST_NAME"}]},
    ],
    "ds-sf-02": [
        {"location": {"db": "ANALYTICS", "schema": "CORE", "table": "dim_users", "column": "email_addr"}, "tags": [{"name": "SATORI.EMAIL"}]},
        {"location": {"db": "ANALYTICS", "schema": "CORE", "table": "dim_users", "column": "dob"}, "tags": [{"name": "BIRTHDATE"}]},
        {"location": {"db": "ANALYTICS", "schema": "CORE", "table": "dim_users", "column": "home_address"}, "tags": [{"name": "ADDRESS"}]},
        {"location": {"db": "ANALYTICS", "schema": "CORE", "table": "dim_users", "column": "given_name"}, "tags": [{"name": "FIRST_NAME"}]},
        {"location": {"db": "ANALYTICS", "schema": "CORE", "table": "dim_users", "column": "family_name"}, "tags": [{"name": "LAST_NAME"}]},
    ],
    "ds-my-03": [
        {"location": {"db": "billing", "schema": "", "table": "invoices_pii", "column": "customer_email"}, "tags": [{"name": "PII.EMAIL"}]},
        {"location": {"db": "billing", "schema": "", "table": "invoices_pii", "column": "tax_ssn"}, "tags": [{"name": "SSN"}]},
        {"location": {"db": "billing", "schema": "", "table": "invoices_pii", "column": "billing_address"}, "tags": [{"name": "PHYSICAL_ADDRESS"}]},
    ],
    "ds-rs-04": [
        {"location": {"db": "hr_warehouse", "schema": "hr", "table": "employees", "column": "work_email"}, "tags": [{"name": "EMAIL"}]},
        {"location": {"db": "hr_warehouse", "schema": "hr", "table": "employees", "column": "ssn"}, "tags": [{"name": "US_SSN"}]},
        {"location": {"db": "hr_warehouse", "schema": "hr", "table": "employees", "column": "birth_date"}, "tags": [{"name": "DATE_OF_BIRTH"}]},
        {"location": {"db": "hr_warehouse", "schema": "hr", "table": "employees", "column": "full_name"}, "tags": [{"name": "FULL_NAME"}]},
    ],
}

TABLE_MAP: dict[tuple[str, str], str] = {
    ("ds-pg-01", "public.customers"): "crm_public_customers",
    ("ds-sf-02", "CORE.dim_users"): "analytics_core_dim_users",
    ("ds-my-03", "invoices_pii"): "billing_invoices_pii",
    ("ds-rs-04", "hr.employees"): "hr_employees",
}


class AuthBody(BaseModel):
    serviceAccountId: str
    serviceAccountKey: str


class MockQueryBody(BaseModel):
    datastore_id: str
    db_type: str
    host: str
    database: str
    query_location: str
    column: str
    value: str


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "mock-commvault-dam"}


@app.post("/api/authentication/token")
async def auth_token(body: AuthBody) -> dict[str, str]:
    if not body.serviceAccountId or not body.serviceAccountKey:
        raise HTTPException(status_code=401, detail="Missing service account credentials")
    return {"token": f"mock-cv-token-{body.serviceAccountId}"}


@app.get("/api/v1/datastore")
async def list_datastores(accountId: str = Query(...), pageSize: int = Query(500)) -> dict[str, Any]:
    return {"count": len(DATASTORES), "records": DATASTORES[:pageSize]}


@app.get("/api/locations/{account_id}/query")
async def query_locations(
    account_id: str,
    dataStoreId: str = Query(...),
    pageSize: int = Query(10000),
) -> dict[str, Any]:
    records = LOCATIONS_BY_DS.get(dataStoreId, [])
    return {"count": len(records), "records": records[:pageSize]}


@app.post("/mock-db/query")
async def mock_db_query(req: MockQueryBody) -> dict[str, Any]:
    sqlite_table = TABLE_MAP.get((req.datastore_id, req.query_location))
    if not sqlite_table:
        raise HTTPException(status_code=404, detail=f"Unknown mock table {req.datastore_id}/{req.query_location}")

    cur = DB.cursor()
    cur.execute(f"PRAGMA table_info({sqlite_table})")
    valid_cols = {row[1] for row in cur.fetchall()}
    if req.column not in valid_cols:
        raise HTTPException(status_code=400, detail=f"Unknown column {req.column}")

    cur.execute(
        f"SELECT * FROM {sqlite_table} WHERE LOWER({req.column}) = LOWER(?)",
        (req.value,),
    )
    rows = [dict(r) for r in cur.fetchall()]
    return {"rows": rows}
