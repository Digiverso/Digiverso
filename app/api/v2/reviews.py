"""Endpoints de reseñas y calificaciones (HU-18)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_actor, get_review_service
from app.api.schemas import RatingData, ReviewCreateRequest, ReviewItem, ReviewPage
from app.core.responses import ApiResponse, ok
from app.domain.actor import Actor
from app.services.reviews import ReviewService

router = APIRouter(
    prefix="/api/v2/community/products",
    tags=["Comunidad · Reseñas y calificaciones"],
)

_ERROR_RESPONSES = {
    400: {"description": "Calificación o texto inválidos según COMU-01/02."},
    403: {"description": "No se acreditó compra o licencia vigente (COMU-04)."},
    404: {"description": "El producto no existe."},
    409: {"description": "El usuario ya publicó una reseña (COMU-03)."},
    422: {"description": "Parámetros de paginación inválidos."},
}


@router.post(
    "/{product_id}/reviews",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[ReviewItem],
    summary="Publicar reseña (FUN-54 / PRC-54)",
    description=(
        "Verifica compra/licencia cuando COMU-04 está activo, aplica la unicidad "
        "COMU-03, valida COMU-01/02, sanitiza el texto, actualiza el promedio "
        "y publica el evento `review.created`."
    ),
    responses=_ERROR_RESPONSES,
)
def create_review(
    product_id: str,
    payload: ReviewCreateRequest,
    service: ReviewService = Depends(get_review_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[ReviewItem]:
    review = service.publish(
        product_id,
        user_id=actor.id,
        calificacion=payload.calificacion,
        texto=payload.texto,
    )
    return ok(
        "Reseña publicada correctamente.",
        ReviewItem.from_review(review),
    )


@router.get(
    "/{product_id}/reviews",
    response_model=ApiResponse[ReviewPage],
    summary="Consultar reseñas visibles (FUN-55 / PRC-55)",
    responses=_ERROR_RESPONSES,
)
def list_reviews(
    product_id: str,
    pagina: int = Query(default=1, ge=1),
    tamanio_pagina: int | None = Query(default=None, ge=1, alias="tamanioPagina"),
    service: ReviewService = Depends(get_review_service),
) -> ApiResponse[ReviewPage]:
    reviews, total, page_size = service.list_reviews(
        product_id, pagina=pagina, tamanio_pagina=tamanio_pagina
    )
    return ok(
        "Reseñas consultadas correctamente.",
        ReviewPage(
            items=[ReviewItem.from_review(review) for review in reviews],
            total=total,
            pagina=pagina,
            tamanio_pagina=page_size,
        ),
    )


@router.get(
    "/{product_id}/rating",
    response_model=ApiResponse[RatingData],
    summary="Consultar promedio y distribución (FUN-56 / FUN-57)",
    responses=_ERROR_RESPONSES,
)
def get_rating(
    product_id: str,
    service: ReviewService = Depends(get_review_service),
) -> ApiResponse[RatingData]:
    return ok(
        "Calificación consultada correctamente.",
        RatingData.from_rating(service.rating(product_id)),
    )
