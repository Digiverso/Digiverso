from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Mapping

from app.api.schemas import ReviewQueueItem
from app.domain.actor import Actor
from app.domain.audit import AuditEvent
from app.domain.exceptions import ForbiddenError, ProductNotFoundError
from app.domain.notifications import NotificationType
from app.domain.product import (
    ESTADO_EN_REVISION,
    ESTADO_PUBLICADO,
    ESTADO_RECHAZADO,
    Product,
    ensure_transition,
)
from app.domain.publication_control import (
    POLITICAS_APLICABLES,
    ReviewChecklist,
    SelfReviewForbiddenError,
    validar_rechazo,
)
from app.repository.audit import SQLiteAuditRepository
from app.repository.products import SQLiteProductRepository
from app.services.notifications import NotificationPublisher

ESTADOS_REVISABLES = frozenset({ESTADO_EN_REVISION})


class PublicationControlService:
    def __init__(
        self,
        repository: SQLiteProductRepository,
        audit_repository: SQLiteAuditRepository,
        *,
        notifier: NotificationPublisher | None = None,
        clock: Callable[[], datetime] | None = None,
        author_name_provider: Callable[[str], str | None] | None = None,
    ) -> None:
        self.repository = repository
        self.audit_repository = audit_repository
        self.notifier = notifier
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.author_name_provider = author_name_provider

    @staticmethod
    def _ensure_admin(actor: Actor) -> None:
        if not actor.is_admin:
            raise ForbiddenError(
                "Solo un administrador puede revisar publicaciones.",
                details={"actorId": actor.id, "roles": list(actor.roles)},
            )

    def _get(self, product_id: str) -> Product:
        product = self.repository.get(product_id)
        if product is None:
            raise ProductNotFoundError(
                "El producto no existe.", details={"id": product_id}
            )
        return product

    @staticmethod
    def _ensure_not_self(product: Product, actor: Actor) -> None:
        if product.autor_id == actor.id:
            raise SelfReviewForbiddenError(
                "Un administrador no puede revisar un producto propio.",
                details={
                    "productoId": product.id,
                    "autorId": product.autor_id,
                    "actorId": actor.id,
                },
            )

    def _autor(self, product: Product) -> str:
        if self.author_name_provider is not None:
            nombre = self.author_name_provider(product.autor_id)
            if nombre:
                return nombre
        return product.autor_nombre or product.autor_id

    def _evidencia(self, product: Product) -> dict[str, Any]:
        return {
            **product.content(),
            "estado": product.estado,
            "activo": product.activo,
        }

    def _notificar(
        self,
        product: Product,
        *,
        decision: str,
        motivo: str,
        observacion: str,
        ahora: datetime,
    ) -> bool:
        if self.notifier is None:
            return False
        detalle = (
            f"El producto {product.nombre} fue {decision}. Motivo: {motivo}. Observación: {observacion}."
        )
        try:
            notificacion = self.notifier.notificar_evento(
                cuenta_id=product.autor_id,
                tipo=(
                    NotificationType.PRODUCTO_PUBLICADO
                    if decision == "aprobado"
                    else NotificationType.PRODUCTO_RECHAZADO
                ),
                contexto={"nombre": self._autor(product), "detalle": detalle},
                clave_idempotencia=f"product.reviewed:{product.id}:{decision}",
                nombre=self._autor(product),
                correo="",
            )
        except Exception:
            return False
        return notificacion is not None

    def _registrar_evento(
        self,
        product: Product,
        *,
        actor: Actor,
        decision: str,
        ahora: datetime,
        cambios: Mapping[str, Any],
        notificado: bool,
    ) -> None:
        self.audit_repository.record(
            AuditEvent(
                entidad="producto",
                entidad_id=product.id,
                accion="product.reviewed",
                actor_id=actor.id,
                actor_roles=actor.roles,
                fecha=ahora,
                cambios={
                    "evento": "product.reviewed",
                    "decision": decision,
                    "estado": product.estado,
                    "autorId": product.autor_id,
                    "notificado": notificado,
                    "evidencia": self._evidencia(product),
                    **dict(cambios),
                },
            )
        )

    def queue(self, actor: Actor) -> tuple[list[ReviewQueueItem], int]:
        self._ensure_admin(actor)
        productos = [
            product
            for product in self.repository.list_by_estado(ESTADO_EN_REVISION)
            if product.activo is False
        ]
        productos.sort(key=lambda product: (product.estado_desde, product.id))
        items = [
            ReviewQueueItem.from_product(
                product,
                autor=self._autor(product),
                politicas=list(POLITICAS_APLICABLES),
            )
            for product in productos
        ]
        return items, len(items)

    def approve(
        self,
        product_id: str,
        *,
        actor: Actor,
        checklist: ReviewChecklist,
    ) -> tuple[Product, bool]:
        self._ensure_admin(actor)
        product = self._get(product_id)
        self._ensure_not_self(product, actor)
        ensure_transition(product.estado, ESTADOS_REVISABLES, "aprobar")
        ahora = self.clock()
        estado_anterior = product.estado
        product.estado = ESTADO_PUBLICADO
        product.activo = True
        product.estado_desde = ahora
        product.actualizado_en = ahora
        product.cambios_pendientes = False
        product.archivo_hash = None
        self.repository.update(product)
        notificado = self._notificar(
            product,
            decision="aprobado",
            motivo="cumplimiento verificado",
            observacion="checklist completo",
            ahora=ahora,
        )
        self._registrar_evento(
            product,
            actor=actor,
            decision="aprobado",
            ahora=ahora,
            cambios={
                "estadoAnterior": estado_anterior,
                "checklist": checklist.as_dict(),
                "fechaPublicacion": ahora,
            },
            notificado=notificado,
        )
        return product, notificado

    def reject(
        self,
        product_id: str,
        *,
        actor: Actor,
        motivo: str | None,
        observacion: str | None,
    ) -> tuple[Product, str, str, bool]:
        self._ensure_admin(actor)
        product = self._get(product_id)
        self._ensure_not_self(product, actor)
        ensure_transition(product.estado, ESTADOS_REVISABLES, "rechazar")
        motivo_limpio, observacion_limpia = validar_rechazo(motivo, observacion)
        ahora = self.clock()
        estado_anterior = product.estado
        product.estado = ESTADO_RECHAZADO
        product.activo = False
        product.estado_desde = ahora
        product.actualizado_en = ahora
        product.cambios_pendientes = False
        self.repository.update(product)
        notificado = self._notificar(
            product,
            decision="rechazado",
            motivo=motivo_limpio,
            observacion=observacion_limpia,
            ahora=ahora,
        )
        self._registrar_evento(
            product,
            actor=actor,
            decision="rechazado",
            ahora=ahora,
            cambios={
                "estadoAnterior": estado_anterior,
                "motivo": motivo_limpio,
                "observacion": observacion_limpia,
                "fechaRechazo": ahora,
            },
            notificado=notificado,
        )
        return product, motivo_limpio, observacion_limpia, notificado
