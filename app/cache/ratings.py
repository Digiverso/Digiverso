<<<<<<< HEAD
"""Caché concurrente de calificaciones agregadas por producto."""

from __future__ import annotations

from threading import Lock
=======
"""Caché en memoria del promedio por producto (HU-18)."""

from __future__ import annotations

from threading import RLock
>>>>>>> origin/development

from app.domain.reviews import Rating


class InMemoryRatingCache:
<<<<<<< HEAD
    def __init__(self) -> None:
        self._ratings: dict[str, Rating] = {}
        self._lock = Lock()
=======
    """Guarda agregaciones ya calculadas y permite invalidarlas al publicar."""

    def __init__(self) -> None:
        self._ratings: dict[str, Rating] = {}
        self._lock = RLock()
>>>>>>> origin/development

    def get(self, product_id: str) -> Rating | None:
        with self._lock:
            return self._ratings.get(product_id)

    def set(self, product_id: str, rating: Rating) -> None:
        with self._lock:
            self._ratings[product_id] = rating

    def invalidate(self, product_id: str) -> None:
        with self._lock:
            self._ratings.pop(product_id, None)
<<<<<<< HEAD
=======

    def clear(self) -> None:
        with self._lock:
            self._ratings.clear()
>>>>>>> origin/development
