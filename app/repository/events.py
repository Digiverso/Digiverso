"""Bus de eventos en memoria para eventos de dominio del proceso."""

from __future__ import annotations

from threading import Lock
from typing import Any, Mapping


class InMemoryEventBus:
    def __init__(self) -> None:
        self._events: list[dict[str, Any]] = []
        self._lock = Lock()

    def publish(self, topic: str, payload: Mapping[str, Any]) -> None:
        with self._lock:
            self._events.append({"topic": topic, "payload": dict(payload)})

    def events(self, topic: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            events = list(self._events)
        if topic is None:
            return events
        return [event for event in events if event["topic"] == topic]
