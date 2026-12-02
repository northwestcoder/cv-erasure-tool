"""Unified cloud & local JSON storage adapter (GCS, AWS S3, Azure Blob, Local FS)."""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class StorageAdapter(ABC):
    """Abstract key-value JSON/object store backed by a cloud bucket or local directory."""

    @abstractmethod
    def read_text(self, key: str) -> str | None:
        """Return object contents as UTF-8 text, or None if not found."""

    @abstractmethod
    def write_text(self, key: str, content: str, content_type: str = "application/json") -> None:
        """Write UTF-8 text to the given object key."""

    @abstractmethod
    def list_keys(self, prefix: str) -> list[str]:
        """List object keys matching the given prefix, sorted newest/lexicographically."""

    def read_json(self, key: str) -> Any | None:
        raw = self.read_text(key)
        if raw is None:
            return None
        return json.loads(raw)

    def write_json(self, key: str, payload: Any) -> None:
        self.write_text(key, json.dumps(payload, indent=2, default=str), content_type="application/json")


class LocalStorageAdapter(StorageAdapter):
    """Filesystem-backed storage for local development and testing."""

    def __init__(self, root_dir: str | Path) -> None:
        self.root = Path(root_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        clean = key.lstrip("/")
        target = (self.root / clean).resolve()
        if not str(target).startswith(str(self.root)):
            raise ValueError(f"Invalid storage key path: {key}")
        return target

    def read_text(self, key: str) -> str | None:
        path = self._resolve(key)
        if not path.is_file():
            return None
        return path.read_text(encoding="utf-8")

    def write_text(self, key: str, content: str, content_type: str = "application/json") -> None:
        path = self._resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def list_keys(self, prefix: str) -> list[str]:
        clean_prefix = prefix.lstrip("/")
        results: list[str] = []
        for path in self.root.rglob("*"):
            if path.is_file():
                rel = path.relative_to(self.root).as_posix()
                if rel.startswith(clean_prefix):
                    results.append(rel)
        return sorted(results, reverse=True)


class GCSStorageAdapter(StorageAdapter):
    """Google Cloud Storage bucket adapter."""

    def __init__(self, bucket_name: str) -> None:
        from google.cloud import storage

        self.client = storage.Client()
        self.bucket = self.client.bucket(bucket_name)

    def read_text(self, key: str) -> str | None:
        blob = self.bucket.blob(key.lstrip("/"))
        if not blob.exists():
            return None
        return blob.download_as_text(encoding="utf-8")

    def write_text(self, key: str, content: str, content_type: str = "application/json") -> None:
        blob = self.bucket.blob(key.lstrip("/"))
        blob.upload_from_string(content, content_type=content_type)

    def list_keys(self, prefix: str) -> list[str]:
        blobs = self.client.list_blobs(self.bucket, prefix=prefix.lstrip("/"))
        return sorted([b.name for b in blobs], reverse=True)


class S3StorageAdapter(StorageAdapter):
    """AWS S3 bucket adapter."""

    def __init__(self, bucket_name: str, region: str | None = None) -> None:
        import boto3

        self.bucket_name = bucket_name
        self.client = boto3.client("s3", region_name=region)

    def read_text(self, key: str) -> str | None:
        from botocore.exceptions import ClientError

        try:
            resp = self.client.get_object(Bucket=self.bucket_name, Key=key.lstrip("/"))
            return resp["Body"].read().decode("utf-8")
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
                return None
            raise

    def write_text(self, key: str, content: str, content_type: str = "application/json") -> None:
        self.client.put_object(
            Bucket=self.bucket_name,
            Key=key.lstrip("/"),
            Body=content.encode("utf-8"),
            ContentType=content_type,
        )

    def list_keys(self, prefix: str) -> list[str]:
        paginator = self.client.get_paginator("list_objects_v2")
        keys: list[str] = []
        for page in paginator.paginate(Bucket=self.bucket_name, Prefix=prefix.lstrip("/")):
            for obj in page.get("Contents", []):
                keys.append(obj["Key"])
        return sorted(keys, reverse=True)


class AzureBlobStorageAdapter(StorageAdapter):
    """Azure Blob Storage container adapter."""

    def __init__(self, container_name: str, connection_string: str | None = None, account_url: str | None = None) -> None:
        from azure.storage.blob import BlobServiceClient

        if connection_string:
            service = BlobServiceClient.from_connection_string(connection_string)
        elif account_url:
            from azure.identity import DefaultAzureCredential

            service = BlobServiceClient(account_url=account_url, credential=DefaultAzureCredential())
        else:
            raise ValueError("Azure storage requires AZURE_STORAGE_CONNECTION_STRING or AZURE_STORAGE_ACCOUNT_URL")
        self.container = service.get_container_client(container_name)

    def read_text(self, key: str) -> str | None:
        from azure.core.exceptions import ResourceNotFoundError

        blob = self.container.get_blob_client(key.lstrip("/"))
        try:
            return blob.download_blob().readall().decode("utf-8")
        except ResourceNotFoundError:
            return None

    def write_text(self, key: str, content: str, content_type: str = "application/json") -> None:
        from azure.storage.blob import ContentSettings

        blob = self.container.get_blob_client(key.lstrip("/"))
        blob.upload_blob(
            content.encode("utf-8"),
            overwrite=True,
            content_settings=ContentSettings(content_type=content_type),
        )

    def list_keys(self, prefix: str) -> list[str]:
        blobs = self.container.list_blobs(name_starts_with=prefix.lstrip("/"))
        return sorted([b.name for b in blobs], reverse=True)


def create_storage_adapter() -> StorageAdapter:
    """Instantiate the configured storage backend from environment variables."""
    backend = os.getenv("STORAGE_BACKEND", "local").lower()
    if backend == "gcs":
        bucket = os.environ["STORAGE_BUCKET"]
        return GCSStorageAdapter(bucket)
    if backend == "s3":
        bucket = os.environ["STORAGE_BUCKET"]
        return S3StorageAdapter(bucket, region=os.getenv("AWS_REGION"))
    if backend == "azure":
        container = os.environ["STORAGE_BUCKET"]
        return AzureBlobStorageAdapter(
            container_name=container,
            connection_string=os.getenv("AZURE_STORAGE_CONNECTION_STRING"),
            account_url=os.getenv("AZURE_STORAGE_ACCOUNT_URL"),
        )
    local_dir = os.getenv("LOCAL_STORAGE_DIR", "./data")
    return LocalStorageAdapter(local_dir)
