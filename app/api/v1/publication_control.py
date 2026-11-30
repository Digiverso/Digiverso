from __future__ import annotations

from fastapi import APIRouter, Depends, status

from app.api.deps import get_actor, get_publication_control_service
from app.api.schemas import (
    PublicationApprovalData,
    PublicationRejectRequest,
    PublicationRejectionData,
    ReviewChecklistRequest,
    ReviewQueueData,
)
from app.core.responses import ApiResponse, ok
from app.domain.actor import Actor
from app.domain.publication_control import ReviewChecklist
from app.services.publication_control import PublicationControlService

router = APIRouter(
    prefix="/api/v1/catalog/publication-control",
    tags=["Catálogo · Control de publicaciones"],
)

_ERROR_RESPONSES = {
    400: {"description": "Checklist incompleto o rechazo sin motivo/observación (CAT-14)."},
    403: {"description": "Rol no administrador o revisión de producto propio."},
    404: {"description": "El producto no existe."},
    409: {"description": "El producto no está en revisión."},
    422: {"description": "Datos de la decisión inválidos."},
}


@router.get(
    "/queue",
    response_model=ApiResponse[ReviewQueueData],
    summary="Consultar cola de revisión (FUN-32 / PRC-32)",
    description=(
        "Solo administradores. Devuelve los productos ``en_revision`` ordenados "
        "por fecha de envío, con autor, medios y políticas aplicables."
    ),
    responses=_ERROR_RESPONSES,
)
def get_review_queue(
    service: PublicationControlService = Depends(get_publication_control_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[ReviewQueueData]:
    items, total = service.queue(actor)
    return ok(
        "Cola de revisión consultada correctamente.",
        ReviewQueueData(items=items, total=total),
    )


@router.patch(
    "/{product_id}/approve",
    response_model=ApiResponse[PublicationApprovalData],
    summary="Aprobar publicación (FUN-33 / PRC-33)",
    description=(
        "Exige checklist completo (autoría, edad, derechos, contenido y funciones), "
        "publica el producto, actualiza el índice y emite ``product.reviewed``."
    ),
    responses=_ERROR_RESPONSES,
    status_code=status.HTTP_200_OK,
)
def approve_publication(
    product_id: str,
    payload: ReviewChecklistRequest,
    service: PublicationControlService = Depends(get_publication_control_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[PublicationApprovalData]:
    checklist = ReviewChecklist.from_mapping(payload.model_dump())
    product, notificado = service.approve(product_id, actor=actor, checklist=checklist)
    return ok(
        "Publicación aprobada correctamente.",
        PublicationApprovalData(
            producto_id=product.id,
            estado=product.estado,
            fecha_publicacion=product.estado_desde,
            notificado=notificado,
        ),
    )


@router.patch(
    "/{product_id}/reject",
    response_model=ApiResponse[PublicationRejectionData],
    summary="Rechazar publicación (FUN-34 / PRC-34)",
    description=(
        "Exige motivo CAT-14 y observación. Mantiene el producto rechazado para "
        "corrección y reenvío, notifica al productor y emite ``product.reviewed``."
    ),
    responses=_ERROR_RESPONSES,
    status_code=status.HTTP_200_OK,
)
def reject_publication(
    product_id: str,
    payload: PublicationRejectRequest,
    service: PublicationControlService = Depends(get_publication_control_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[PublicationRejectionData]:
    product, motivo, observacion, notificado = service.reject(
        product_id,
        actor=actor,
        motivo=payload.motivo,
        observacion=payload.observacion,
    )
    return ok(
        "Publicación rechazada correctamente.",
        PublicationRejectionData(
            producto_id=product.id,
            estado=product.estado,
            motivo=motivo,
            observacion=observacion,
            notificado=notificado,
        ),
    )
