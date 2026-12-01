"""Casos de uso de reseñas, elegibilidad y calificaciones (HU-18)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from typing import Any, Callable, Mapping, Protocol

from app.cache.ratings import InMemoryRatingCache
from app.core.config import Settings
from app.domain.exceptions import (
    DuplicateReviewError,
    InvalidCatalogQueryError,
    ProductNotFoundError,
    PurchaseRequiredError,
)
from app.domain.product import Product
from app.domain.reviews import (
    Rating,
    Review,
    rating_desde_conteo,
    validar_calificacion,
    validar_texto,
)
from app.repository.products import SQLiteProductRepository
from app.repository.reviews import SQLiteReviewRepository

EVENTO_REVIEW_CREATED = "review.created"


class PurchaseGateway(Protocol):
    def has_verified_purchase(self, product_id: str, buyer_id: str) -> bool: ...


class EventBus(Protocol):
    def publish(self, topic: str, payload: Mapping[str, Any]) -> None: ...


class ShowcaseCache(Protocol):
    def invalidate(self, categoria_id: str | None = None) -> None: ...


class ReviewService:
    def __init__(
        self,
        *,
        repository: SQLiteReviewRepository,
        product_repository: SQLiteProductRepository,
        purchase_gateway: PurchaseGateway,
        cache: InMemoryRatingCache,
        event_bus: EventBus,
        settings: Settings,
        clock: Callable[[], datetime] | None = None,
        showcase_cache: ShowcaseCache | None = None,
    ) -> None:
        self.repository = repository
        self.product_repository = product_repository
        self.purchase_gateway = purchase_gateway
        self.cache = cache
        self.event_bus = event_bus
        self.settings = settings
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.showcase_cache = showcase_cache

    def _product(self, product_id: str) -> Product:
        product = self.product_repository.get(product_id)
        if product is None:
            raise ProductNotFoundError(
                "El producto no existe.", details={"id": product_id}
            )
        return product

    def publish(
        self,
        product_id: str,
        *,
        user_id: str,
        calificacion: object,
        texto: object,
    ) -> Review:
        self._product(product_id)
        if (
            self.settings.community_require_purchase
            and not self.purchase_gateway.has_verified_purchase(product_id, user_id)
        ):
            raise PurchaseRequiredError(
                "Debes comprar o tener una licencia vigente para reseñar el producto.",
                details={
                    "regla": "COMU-04",
                    "productoId": product_id,
                    "usuarioId": user_id,
                },
            )

        if (
            self.settings.community_unique_review
            and self.repository.exists_for(product_id, user_id)
        ):
            raise DuplicateReviewError(
                "Ya publicaste una reseña para este producto (COMU-03).",
                details={
                    "regla": "COMU-03",
                    "productoId": product_id,
                    "usuarioId": user_id,
                },
            )

        rating = validar_calificacion(
            calificacion,
            minimo=self.settings.community_rating_min,
            maximo=self.settings.community_rating_max,
        )
        clean_text = validar_texto(
            texto,
            minimo=self.settings.community_text_min_length,
            maximo=self.settings.community_text_max_length,
        )
        now = self.clock()
        review = self.repository.create(
            Review(
                id="",
                product_id=product_id,
                user_id=user_id,
                calificacion=rating,
                texto=clean_text,
                fecha=now,
            ),
            unique_per_user=self.settings.community_unique_review,
        )
        aggregate = self._refresh(product_id, now)
        self.event_bus.publish(
            EVENTO_REVIEW_CREATED,
            {
                "id": review.id,
                "productId": product_id,
                "userId": user_id,
                "calificacion": rating,
                "texto": clean_text,
                "fecha": now.astimezone(timezone.utc).isoformat(),
                "promedio": aggregate.promedio,
                "total": aggregate.total,
            },
        )
        return review

    def list_reviews(
        self,
        product_id: str,
        *,
        pagina: int = 1,
        tamanio_pagina: int | None = None,
    ) -> tuple[list[Review], int, int]:
        self._product(product_id)
        size = (
            self.settings.community_default_page_size
            if tamanio_pagina is None
            else tamanio_pagina
        )
        if (
            pagina < 1
            or size < 1
            or size > self.settings.community_max_page_size
        ):
            raise InvalidCatalogQueryError(
                "La paginación de reseñas está fuera de rango.",
                details={
                    "pagina": pagina,
                    "tamanioPagina": size,
                    "maximo": self.settings.community_max_page_size,
                },
            )
        reviews, total = self.repository.list_visible(
            product_id, page=pagina, page_size=size
        )
        return reviews, total, size

    def rating(self, product_id: str) -> Rating:
        self._product(product_id)
        cached = self.cache.get(product_id)
        if cached is not None:
            return cached
        rating = rating_desde_conteo(
            self.repository.aggregate(product_id),
            minimo=self.settings.community_rating_min,
            maximo=self.settings.community_rating_max,
        )
        self.cache.set(product_id, rating)
        return rating

    def hide_review(self, product_id: str, review_id: str) -> None:
        """Retiro lógico disponible para integrarse con moderación."""

        self._product(product_id)
        self.repository.hide(product_id, review_id)
        self._refresh(product_id, self.clock())

    def _refresh(self, product_id: str, updated_at: datetime) -> Rating:
        self.cache.invalidate(product_id)
        rating = self.rating(product_id)
        product = self._product(product_id)
        if product.calificacion != rating.promedio:
            self.product_repository.update(
                replace(product, calificacion=rating.promedio, actualizado_en=updated_at)
            )
        if self.showcase_cache is not None:
            self.showcase_cache.invalidate()
        return rating
