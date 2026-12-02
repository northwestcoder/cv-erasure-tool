"""Commvault Data Access Manager (formerly Satori) REST API client."""

from __future__ import annotations

from typing import Any
import httpx

from .config_models import CommvaultApiConfig


class CommvaultDamClient:
    """Client for Commvault Data Access Manager (Satori) discovery & inventory APIs."""

    def __init__(self, config: CommvaultApiConfig, timeout: float = 20.0) -> None:
        self.config = config
        scheme = "https" if config.use_https else "http"
        host = config.api_host.removeprefix("https://").removeprefix("http://").rstrip("/")
        self.base_url = f"{scheme}://{host}"
        self.timeout = timeout

    async def authenticate(self) -> str:
        """Obtain a bearer token from /api/authentication/token."""
        url = f"{self.base_url}/api/authentication/token"
        payload = {
            "serviceAccountId": self.config.service_account_id,
            "serviceAccountKey": self.config.service_account_key,
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            token = data.get("token")
            if not token:
                raise RuntimeError("Commvault DAM authentication response did not include 'token'")
            return token

    async def get_all_datastores(self, token: str) -> list[dict[str, Any]]:
        """Fetch all registered datastores from /api/v1/datastore."""
        url = f"{self.base_url}/api/v1/datastore"
        params = {"accountId": self.config.account_id, "pageSize": 500}
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(url, params=params, headers=headers)
            resp.raise_for_status()
            return resp.json().get("records", [])

    async def get_locations_by_datastore(self, token: str, datastore_id: str) -> list[dict[str, Any]]:
        """Fetch classified data inventory locations for a datastore."""
        url = f"{self.base_url}/api/locations/{self.config.account_id}/query"
        params = {"pageSize": 10000, "dataStoreId": datastore_id}
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(url, params=params, headers=headers)
            resp.raise_for_status()
            return resp.json().get("records", [])
