"""Pydantic configuration, search, and run report models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, Field


PiiFieldType = Literal["email", "ssn", "birthdate", "address", "full_name"]
RunMode = Literal["dry", "live"]


class CommvaultApiConfig(BaseModel):
    """Connection settings for Commvault Data Access Manager (formerly Satori)."""

    api_host: str = Field(default="localhost:8001", description="DAM / Satori API host (with optional port)")
    use_https: bool = Field(default=False, description="Use HTTPS for API calls (disable for local mock server)")
    account_id: str = Field(default="cv-demo-account", description="Commvault DAM / Satori Account ID")
    service_account_id: str = Field(default="cv-service-account", description="Service Account ID")
    service_account_key: str = Field(default="cv-demo-secret-key", description="Service Account Key")


class TagMapping(BaseModel):
    """Maps a UI PII field to Commvault DAM / Satori classifier tag names."""

    email: list[str] = Field(default_factory=lambda: ["EMAIL", "SATORI.EMAIL", "PII.EMAIL"])
    ssn: list[str] = Field(default_factory=lambda: ["SSN", "US_SSN", "PII.SSN"])
    birthdate: list[str] = Field(default_factory=lambda: ["DOB", "BIRTHDATE", "DATE_OF_BIRTH", "PII.DOB"])
    address: list[str] = Field(default_factory=lambda: ["ADDRESS", "PHYSICAL_ADDRESS", "PII.ADDRESS"])
    first_name: list[str] = Field(default_factory=lambda: ["FIRST_NAME", "GIVEN_NAME", "PII.FIRST_NAME"])
    last_name: list[str] = Field(default_factory=lambda: ["LAST_NAME", "FAMILY_NAME", "SURNAME", "PII.LAST_NAME"])
    full_name: list[str] = Field(default_factory=lambda: ["FULL_NAME", "PERSON_NAME", "NAME", "PII.NAME"])


class DatabaseCredentials(BaseModel):
    """Shared and engine-specific database connection credentials stored in connections.json."""

    satori_username: str = ""
    satori_password: str = ""
    snowflake_username: str = ""
    snowflake_password: str = ""
    snowflake_account: str = ""
    snowflake_warehouse: str = ""
    cockroachdb_username: str = ""
    cockroachdb_password: str = ""
    cockroachdb_cluster: str = ""
    athena_results: str = "s3://YOUR_RESULTS_BUCKET"
    athena_region: str = "us-east-1"
    port_postgres: int = 5432
    port_redshift: int = 5439
    port_cockroach: int = 26257
    port_mysql: int = 3306
    port_mssql: int = 1433
    mock_query_url: str = Field(
        default="http://localhost:8001/mock-db/query",
        description="Optional HTTP endpoint used when datastore type is MOCK_* or mock mode is enabled",
    )


class ConnectionsConfig(BaseModel):
    """Top-level structure of config/connections.json."""

    commvault: CommvaultApiConfig = Field(default_factory=CommvaultApiConfig)
    tag_mappings: TagMapping = Field(default_factory=TagMapping)
    databases: DatabaseCredentials = Field(default_factory=DatabaseCredentials)


class SearchRequest(BaseModel):
    """Single-field PII search request."""

    field: PiiFieldType
    value: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    mode: RunMode = "dry"

    def normalized_summary(self) -> str:
        if self.field == "full_name":
            parts = [p.strip() for p in (self.first_name or "", self.last_name or "") if p.strip()]
            return " ".join(parts)
        return (self.value or "").strip()


class LocationMatch(BaseModel):
    """Result for a single discovered HOST.DB.SCHEMA.LOCATION."""

    datastore_name: str
    datastore_id: str
    db_type: str
    host: str
    database: str
    schema_name: str = ""
    table: str
    column: str
    full_location: str
    matched_tag: str
    sql_query: str
    remediation_sql: str
    row_count: int = 0
    rows: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None


class RunReport(BaseModel):
    """JSON report persisted to runs/dry/<date>/<run_id>.json or runs/live/<date>/<run_id>.json."""

    run_id: str
    mode: RunMode
    field: PiiFieldType
    search_value: str
    first_name: str | None = None
    last_name: str | None = None
    status: Literal["running", "completed", "failed"] = "completed"
    started_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str | None = None
    datastores_scanned: int = 0
    locations_matched: int = 0
    total_rows_found: int = 0
    matches: list[LocationMatch] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
