"""Almacenamiento de paquetes digitales local o compatible con S3 (HU-15)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol

from app.core.config import Settings


class CommerceStorage(Protocol):
    def exists(self, key: str) -> bool: ...

    def open(self, key: str) -> Any: ...


class LocalCommerceStorage:
    def exists(self, key: str) -> bool:
        return Path(key).is_file()

    def open(self, key: str) -> Path:
        return Path(key)


class S3CommerceStorage:
    def __init__(self, *, bucket: str, region: str, endpoint: str) -> None:
        self.bucket = bucket
        self.region = region
        self.endpoint = endpoint
        self._client: Any | None = None
        self._client_error: type[Exception] | None = None

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                import boto3
                from botocore.exceptions import ClientError
            except ImportError as exc:
                raise RuntimeError(
                    "COMMERCE_S3_BUCKET requiere boto3; instala el cliente S3 de AWS."
                ) from exc
            self._client = boto3.client(
                "s3",
                region_name=self.region,
                endpoint_url=self.endpoint or None,
            )
            self._client_error = ClientError
        return self._client

    def exists(self, key: str) -> bool:
        client = self._get_client()
        try:
            client.head_object(Bucket=self.bucket, Key=key)
        except self._client_error as exc:
            if exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode") == 404:
                return False
            raise
        return True

    def open(self, key: str) -> Any:
        response = self._get_client().get_object(Bucket=self.bucket, Key=key)
        return response["Body"]


def build_commerce_storage(settings: Settings) -> CommerceStorage:
    if settings.commerce_s3_bucket:
        return S3CommerceStorage(
            bucket=settings.commerce_s3_bucket,
            region=settings.commerce_s3_region,
            endpoint=settings.commerce_s3_endpoint,
        )
    return LocalCommerceStorage()
