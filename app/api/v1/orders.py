"""Rutas HTTP de órdenes y pagos (HU-14)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Request, status

from app.api.commerce_deps import get_commerce_actor
from app.api.order_schemas import (
    CancelData,
    CheckoutData,
    ConfirmationData,
    CreateOrderRequest,
    OrderData,
    WebhookRequest,
)
from app.core.responses import ApiResponse, ok
from app.domain.actor import Actor
from app.services.orders import OrderService

router = APIRouter(
    prefix="/api/v1/commerce",
    tags=["Comercio · Órdenes y pagos (HU-14)"],
)


def _service(request: Request) -> OrderService:
    return request.app.state.order_service


@router.post(
    "/orders",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[OrderData],
    summary="Crear orden (FUN-40)",
    description=(
        "Valida producto publicado, comprador autenticado y ausencia de licencia; "
        "calcula precio, comisión COM-01 y neto COM-02 con aritmética decimal."
    ),
    responses={
        401: {"description": "Se requiere un consumidor autenticado."},
        404: {"description": "El producto no existe."},
        409: {"description": "Producto no disponible, licencia activa u orden pendiente."},
    },
)
def create_order(
    payload: CreateOrderRequest,
    request: Request,
    actor: Actor = Depends(get_commerce_actor),
) -> ApiResponse[OrderData]:
    orden = _service(request).create_order(
        actor,
        payload.productId,
        comprador_id=payload.compradorId,
        user_id=payload.userId,
    )
    return ok("Orden creada correctamente.", OrderData(**orden.to_data()))


@router.post(
    "/orders/{order_id}/checkout",
    response_model=ApiResponse[CheckoutData],
    summary="Enviar a la pasarela (FUN-42)",
    description=(
        "Genera la referencia de pago de forma idempotente usando la cabecera "
        "Idempotency-Key. Repetir la misma clave devuelve la misma referencia."
    ),
    responses={
        400: {"description": "Falta la cabecera Idempotency-Key."},
        404: {"description": "La orden no existe o pertenece a otro comprador."},
        409: {"description": "Clave reutilizada, orden vencida o no pagable."},
    },
)
def checkout(
    order_id: str,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    actor: Actor = Depends(get_commerce_actor),
) -> ApiResponse[CheckoutData]:
    datos = _service(request).checkout(order_id, actor, idempotency_key)
    return ok("Checkout iniciado correctamente.", CheckoutData(**datos))


@router.post(
    "/payments/webhook",
    response_model=ApiResponse[ConfirmationData],
    summary="Confirmar pago (FUN-43)",
    description=(
        "Valida la firma HMAC-SHA256 de `ordenId|referencia|monto|estado`, el monto, "
        "la referencia y la idempotencia del evento antes de marcar la orden pagada "
        "y emitir la licencia."
    ),
    responses={
        400: {"description": "Firma, monto, referencia o estado inválidos."},
        404: {"description": "La orden del webhook no existe."},
        409: {"description": "La orden no admite el pago."},
    },
)
def payment_webhook(
    payload: WebhookRequest,
    request: Request,
    x_signature: str | None = Header(default=None, alias="X-Signature"),
) -> ApiResponse[ConfirmationData]:
    datos = _service(request).confirm_payment(payload, x_signature)
    return ok("Pago confirmado correctamente.", ConfirmationData(**datos))


@router.post(
    "/orders/{order_id}/cancel",
    response_model=ApiResponse[CancelData],
    summary="Cancelar orden (FUN-41)",
    description="Cancela órdenes no pagadas y libera la reserva del producto.",
    responses={
        404: {"description": "La orden no existe o pertenece a otro comprador."},
        409: {"description": "La orden ya fue pagada."},
    },
)
def cancel_order(
    order_id: str,
    request: Request,
    actor: Actor = Depends(get_commerce_actor),
) -> ApiResponse[CancelData]:
    datos = _service(request).cancel(order_id, actor)
    return ok("Orden cancelada correctamente.", CancelData(**datos))
