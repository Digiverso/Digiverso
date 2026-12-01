"""Casos de uso de órdenes y pagos (HU-14)."""

from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.core.config import Settings
from app.domain.actor import Actor
from app.domain.audit import AuditEvent
from app.domain.exceptions import ProductNotFoundError
from app.domain.order_exceptions import (
    IdempotencyConflictError,
    IdempotencyKeyError,
    InvalidWebhookError,
    OrderConsumerRequiredError,
    OrderError,
    OrderExpiredError,
    OrderNotCancellableError,
    OrderNotPayableError,
    OrderNotFoundError,
    PendingOrderError,
    ProductUnavailableError,
    DuplicateOrderError,
)
from app.domain.orders import (
    ESTADO_CANCELADA,
    ESTADO_PAGADA,
    ESTADO_PENDIENTE,
    EVENTO_ORDEN_CANCELADA,
    EVENTO_ORDEN_PAGADA,
    Order,
)
from app.repository.audit import SQLiteAuditRepository
from app.repository.events import InMemoryEventBus
from app.repository.orders import SQLiteOrderRepository
from app.repository.products import SQLiteProductRepository


def _iso(valor: datetime) -> str:
    return valor.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class OrderService:
    def __init__(
        self,
        repository: SQLiteOrderRepository,
        product_repository: SQLiteProductRepository,
        audit_repository: SQLiteAuditRepository,
        event_bus: InMemoryEventBus,
        settings: Settings,
        clock: Any,
    ) -> None:
        self.repository = repository
        self.product_repository = product_repository
        self.audit_repository = audit_repository
        self.event_bus = event_bus
        self.settings = settings
        self.clock = clock

    def _now(self) -> datetime:
        ahora = self.clock()
        return ahora if ahora.tzinfo else ahora.replace(tzinfo=timezone.utc)

    def _audit(self, order: Order, accion: str, **cambios: Any) -> None:
        self.audit_repository.record(
            AuditEvent(
                entidad="orden",
                entidad_id=order.id,
                accion=accion,
                actor_id=order.buyer_id,
                actor_roles=(),
                fecha=self._now(),
                cambios={"order": order.to_data(), **cambios},
            )
        )

    @staticmethod
    def canonical_payload(
        orden_id: str, referencia: str, monto: int, estado: str
    ) -> str:
        return f"{orden_id}|{referencia}|{monto}|{estado}"

    def signature(self, orden_id: str, referencia: str, monto: int, estado: str) -> str:
        secreto = str(self.settings.commerce_webhook_secret).encode("utf-8")
        mensaje = self.canonical_payload(orden_id, referencia, monto, estado).encode(
            "utf-8"
        )
        return hmac.new(secreto, mensaje, hashlib.sha256).hexdigest()

    def create_order(
        self,
        actor: Actor,
        product_id: str,
        *,
        comprador_id: str | None = None,
        user_id: str | None = None,
    ) -> Order:
        if comprador_id is not None or user_id is not None:
            raise OrderError(
                "El comprador se toma del actor autenticado; no se acepta en el cuerpo.",
                details={"codigo": "COMPRADOR_ID_FORBIDDEN"},
            )
        consumidor = "consumidor" in actor.roles or actor.is_admin
        if not actor.id or not consumidor:
            raise OrderConsumerRequiredError(
                "Se requiere un consumidor autenticado para crear la orden.",
                details={"codigo": "CONSUMER_REQUIRED"},
            )

        product = self.product_repository.get(product_id)
        if product is None:
            raise ProductNotFoundError(
                "El producto solicitado no existe.",
                details={"codigo": "PRODUCT_NOT_FOUND", "productId": product_id},
            )
        if not product.publicado:
            raise ProductUnavailableError(
                "El producto no está disponible para la venta.",
                details={"codigo": "PRODUCT_NOT_AVAILABLE", "estado": product.estado},
            )

        licencia = self.product_repository.active_license_for(product_id, actor.id)
        if licencia is not None:
            raise DuplicateOrderError(
                "Ya existe una licencia activa del producto para este comprador.",
                details={
                    "codigo": "ORDER_DUPLICATE",
                    "codigoEstable": "LICENSE_ALREADY_ACTIVE",
                },
            )

        ahora = self._now()
        pendiente = self.repository.pending_for(product_id, actor.id, ahora)
        if pendiente is not None:
            raise PendingOrderError(
                "Existe una orden pendiente para este producto.",
                details={"codigo": "ORDER_PENDING", "ordenId": pendiente.id},
            )

        precio = int(product.precio)
        tasa = Decimal(str(self.settings.commerce_commission_percentage))
        comision = int(
            (Decimal(precio) * tasa / Decimal(100))
            .quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        )
        neto = precio - comision
        orden = Order(
            id="",
            product_id=product.id,
            buyer_id=actor.id,
            precio=precio,
            comision=comision,
            neto_productor=neto,
            moneda=self.settings.commerce_currency,
            estado=ESTADO_PENDIENTE,
            fecha_creacion=ahora,
            expira_en=ahora + timedelta(
                minutes=self.settings.commerce_order_ttl_minutes
            ),
        )
        creada = self.repository.save(orden)
        self._audit(creada, "orden_creada")
        return creada

    def _order_for(self, order_id: str, actor: Actor) -> Order:
        orden = self.repository.get(order_id)
        if orden is None or orden.buyer_id != actor.id:
            raise OrderNotFoundError(
                "La orden solicitada no existe.",
                details={"codigo": "ORDER_NOT_FOUND"},
            )
        return orden

    @staticmethod
    def _checkout_data(orden: Order, idempotente: bool = False) -> dict[str, Any]:
        return {
            "ordenId": orden.id,
            "referencia": orden.referencia_pago or "",
            "url": "",
            "estado": orden.estado,
            "expiraEn": _iso(orden.expira_en),
            "idempotente": idempotente,
        }

    def checkout(self, order_id: str, actor: Actor, key: str | None) -> dict[str, Any]:
        orden = self._order_for(order_id, actor)
        if not key or not key.strip():
            raise IdempotencyKeyError(
                "Se requiere la cabecera Idempotency-Key.",
                details={"codigo": "IDEMPOTENCY_KEY_REQUIRED"},
            )
        clave = key.strip()
        anterior = self.repository.by_idempotency_key(clave)
        if anterior is not None:
            if anterior.id != orden.id:
                raise IdempotencyConflictError(
                    "La clave de idempotencia ya fue usada por otra orden.",
                    details={"codigo": "IDEMPOTENCY_CONFLICT"},
                )
            datos = self._checkout_data(anterior, True)
        else:
            if orden.estado != ESTADO_PENDIENTE:
                raise OrderNotPayableError(
                    "La orden ya no admite checkout.",
                    details={"codigo": "ORDER_NOT_PAYABLE"},
                )
            if orden.vencida(self._now()):
                raise OrderExpiredError(
                    "La orden pendiente venció.",
                    details={"codigo": "ORDER_EXPIRED", "ordenId": orden.id},
                )
            referencia = f"pay_{orden.id.split('_')[-1]}"
            anterior = self.repository.set_checkout(orden.id, referencia, clave)
            datos = self._checkout_data(anterior)
        base = self.settings.commerce_gateway_url_base.rstrip("/")
        datos["url"] = f"{base}/{datos['referencia']}"
        return datos

    def confirm_payment(self, payload: Any, firma: str | None) -> dict[str, Any]:
        evento_id = payload.eventoId
        previa = self.repository.confirmation_for_event(evento_id)
        if previa is not None:
            return previa

        esperada = self.signature(
            payload.ordenId, payload.referencia, payload.monto, payload.estado
        )
        recibida = (firma or "").strip()
        if recibida.lower().startswith("sha256="):
            recibida = recibida.split("=", 1)[1]
        if not recibida or not hmac.compare_digest(recibida.lower(), esperada):
            raise InvalidWebhookError(
                "La firma del webhook no es válida.",
                details={"codigo": "WEBHOOK_INVALID", "motivo": "firma_invalida"},
            )

        orden = self.repository.get(payload.ordenId)
        if orden is None:
            raise OrderNotFoundError(
                "La orden del webhook no existe.",
                details={"codigo": "ORDER_NOT_FOUND"},
            )
        if orden.referencia_pago != payload.referencia:
            raise InvalidWebhookError(
                "La referencia del webhook no coincide con la orden.",
                details={"codigo": "WEBHOOK_INVALID", "motivo": "referencia_no_coincide"},
            )
        if payload.monto != orden.precio:
            raise InvalidWebhookError(
                "El monto del webhook no coincide con la orden.",
                details={"codigo": "WEBHOOK_INVALID", "motivo": "monto_no_coincide"},
            )
        if payload.estado != "aprobado":
            raise InvalidWebhookError(
                "El webhook no aprueba el pago.",
                details={"codigo": "WEBHOOK_INVALID", "motivo": "estado_no_aprobado"},
            )
        if orden.estado == ESTADO_PAGADA:
            return {
                "ordenId": orden.id,
                "estado": ESTADO_PAGADA,
                "licenciaId": orden.licencia_id or "",
                "fechaPago": _iso(orden.fecha_pago) if orden.fecha_pago else "",
                "referencia": orden.referencia_pago or "",
                "monto": orden.precio,
                "idempotente": True,
            }
        if orden.estado != ESTADO_PENDIENTE:
            raise OrderNotPayableError(
                "La orden no puede ser pagada en su estado actual.",
                details={"codigo": "ORDER_NOT_PAYABLE", "estado": orden.estado},
            )
        if orden.vencida(self._now()):
            raise OrderExpiredError(
                "La orden venció antes de recibir el pago.",
                details={"codigo": "ORDER_EXPIRED", "ordenId": orden.id},
            )

        fecha = self._now()
        pagada = self.repository.complete_payment(
            orden, evento_id=evento_id, fecha_pago=fecha
        )
        self._audit(pagada, "pago_confirmado", eventoId=evento_id)
        self.event_bus.publish(
            EVENTO_ORDEN_PAGADA,
            {
                "ordenId": pagada.id,
                "productId": pagada.product_id,
                "compradorId": pagada.buyer_id,
                "licenciaId": pagada.licencia_id,
                "monto": pagada.precio,
                "estado": ESTADO_PAGADA,
                "fecha": _iso(fecha),
                "fechaPago": _iso(fecha),
            },
        )
        return {
            "ordenId": pagada.id,
            "estado": ESTADO_PAGADA,
            "licenciaId": pagada.licencia_id or "",
            "fechaPago": _iso(fecha),
            "referencia": pagada.referencia_pago or "",
            "monto": pagada.precio,
            "idempotente": False,
        }

    def cancel(self, order_id: str, actor: Actor) -> dict[str, Any]:
        orden = self._order_for(order_id, actor)
        if orden.estado == ESTADO_PAGADA:
            raise OrderNotCancellableError(
                "Una orden pagada no puede cancelarse.",
                details={"codigo": "ORDER_NOT_CANCELLABLE", "estado": orden.estado},
            )
        if orden.estado == ESTADO_CANCELADA:
            return {
                "id": orden.id,
                "estado": ESTADO_CANCELADA,
                "fechaCancelacion": (
                    _iso(orden.fecha_cancelacion) if orden.fecha_cancelacion else ""
                ),
                "reservaLiberada": True,
            }
        fecha = self._now()
        cancelada = self.repository.cancel(orden.id, fecha)
        self._audit(cancelada, "orden_cancelada")
        self.event_bus.publish(
            EVENTO_ORDEN_CANCELADA,
            {"ordenId": cancelada.id, "fechaCancelacion": _iso(fecha)},
        )
        return {
            "id": cancelada.id,
            "estado": ESTADO_CANCELADA,
            "fechaCancelacion": _iso(fecha),
            "reservaLiberada": True,
        }
