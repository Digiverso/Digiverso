"""Caché en memoria del feed y recomendaciones de comunidad (HU-19)."""

from __future__ import annotations

from copy import deepcopy
from threading import Lock
from typing import Any


class InMemoryCommunityFeedCache:
    def __init__(self) -> None:
        self._feeds: dict[
            str, tuple[tuple[object, ...], list[dict[str, Any]]]
        ] = {}
        self._recommendations: dict[
            str, tuple[tuple[object, ...], list[dict[str, Any]]]
        ] = {}
        self._lock = Lock()

    @staticmethod
    def _get(
        entries: dict[str, tuple[tuple[object, ...], list[dict[str, Any]]]],
        usuario_id: str,
        firma: tuple[object, ...],
    ) -> list[dict[str, Any]] | None:
        entrada = entries.get(usuario_id)
        if entrada is None or entrada[0] != firma:
            return None
        return deepcopy(entrada[1])

    @staticmethod
    def _set(
        entries: dict[str, tuple[tuple[object, ...], list[dict[str, Any]]]],
        usuario_id: str,
        firma: tuple[object, ...],
        items: list[dict[str, Any]],
    ) -> None:
        entries[usuario_id] = (firma, deepcopy(items))

    def get_feed(
        self, usuario_id: str, firma: tuple[object, ...]
    ) -> list[dict[str, Any]] | None:
        with self._lock:
            return self._get(self._feeds, usuario_id, firma)

    def set_feed(
        self, usuario_id: str, firma: tuple[object, ...], items: list[dict[str, Any]]
    ) -> None:
        with self._lock:
            self._set(self._feeds, usuario_id, firma, items)

    def get_recommendations(
        self, usuario_id: str, firma: tuple[object, ...]
    ) -> list[dict[str, Any]] | None:
        with self._lock:
            return self._get(self._recommendations, usuario_id, firma)

    def set_recommendations(
        self, usuario_id: str, firma: tuple[object, ...], items: list[dict[str, Any]]
    ) -> None:
        with self._lock:
            self._set(self._recommendations, usuario_id, firma, items)

    def invalidate(self, usuario_id: str | None = None) -> None:
        with self._lock:
            if usuario_id is None:
                self._feeds.clear()
                self._recommendations.clear()
            else:
                self._feeds.pop(usuario_id, None)
                self._recommendations.pop(usuario_id, None)
