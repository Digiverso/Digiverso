"""Caché versionada de parámetros de Comercio."""

from __future__ import annotations

from threading import Lock
from typing import Protocol

from app.domain.commerce_parameters import CommerceParameterSnapshot


class CommerceParametersCache(Protocol):
    def get(self, version: int) -> CommerceParameterSnapshot | None: ...

    def set(self, snapshot: CommerceParameterSnapshot) -> None: ...

    def invalidate(self) -> None: ...


class InMemoryCommerceParametersCache:
    def __init__(self) -> None:
        self._snapshot: CommerceParameterSnapshot | None = None
        self._lock = Lock()

    def get(self, version: int) -> CommerceParameterSnapshot | None:
        with self._lock:
            if self._snapshot is None or self._snapshot.version != version:
                return None
            return self._snapshot

    def set(self, snapshot: CommerceParameterSnapshot) -> None:
        with self._lock:
            self._snapshot = snapshot

    def invalidate(self) -> None:
        with self._lock:
            self._snapshot = None
