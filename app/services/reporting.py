"""Casos de uso de reportes, gestión y sanciones (HU-12)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from app.cache.showcase import ShowcaseCache
from app.core.config import Settings
from app.domain.actor import Actor
from app.domain.audit import AuditEvent
from app.domain.exceptions import ForbiddenError, ProductNotFoundError
from app.domain.notifications import NotificationType
from app.domain.product import ESTADO_ARCHIVADO, Product
from app.domain.reporting import (
    ESTADO_DESESTIMADO,
    ESTADO_EN_REVISION,
    ESTADO_SANCIONADO,
    ESTADOS_RESUELTOS,
    SANCIONES_QUE_RETIRAN_CONTENIDO,
    DuplicateReportError,
    InvalidResolutionError,
    MissingSanctionTargetError,
    Report,
    ReportAlreadyResolvedError,
    ReportNotFoundError,
    Sanction,
    normalizar_decision,
    normalizar_duracion_sancion,
    normalizar_evidencia,
    normalizar_motivo,
    normalizar_tipo_contenido,
    normalizar_tipo_sancion,
    validar_estado_reporte,
)
from app.repository.audit import SQLiteAuditRepository
from app.repository.auth_repository import AuthRepository
from app.repository.products import SQLiteProductRepository
from app.repository.reporting import SQLiteReportRepository
from app.services.notifications import NotificationPublisher


class ModerationService:
    def __init__(
        self,
        repository: SQLiteReportRepository,
        product_repository: SQLiteProductRepository,
        audit_repository: SQLiteAuditRepository,
        settings: Settings,
        *,
        notifier: NotificationPublisher | None = None,
        clock: Callable[[], datetime] | None = None,
        account_repository: AuthRepository | None = None,
        showcase_cache: ShowcaseCache | None = None,
    ) -> None:
        self.repository = repository
        self.product_repository = product_repository
        self.audit_repository = audit_repository
        self.settings = settings
        self.notifier = notifier
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.account_repository = account_repository
        self.showcase_cache = showcase_cache

    @staticmethod
    def _ensure_admin(actor: Actor) -> None:
        if not actor.is_admin:
            raise ForbiddenError(
                "Solo un administrador puede gestionar reportes y sanciones.",
                details={"actorId": actor.id, "roles": list(actor.roles)},
            )

    def _get_report(self, report_id: str) -> Report:
        report = self.repository.get_report(report_id)
        if report is None:
            raise ReportNotFoundError(
                "El reporte no existe.", details={"id": report_id}
            )
        return report

    def _record(
        self,
        *,
        entidad: str,
        entidad_id: str,
        accion: str,
        actor: Actor,
        fecha: datetime,
        cambios: dict[str, Any],
    ) -> None:
        self.audit_repository.record(
            AuditEvent(
                entidad=entidad,
                entidad_id=entidad_id,
                accion=accion,
                actor_id=actor.id,
                actor_roles=actor.roles,
                fecha=fecha,
                cambios=cambios,
            )
        )

    def _notify(
        self,
        cuenta_id: str,
        *,
        tipo: NotificationType,
        detalle: str,
        clave_idempotencia: str,
    ) -> bool:
        if self.notifier is None or not cuenta_id:
            return False
        try:
            notificacion = self.notifier.notificar_evento(
                cuenta_id=cuenta_id,
                tipo=tipo,
                contexto={"detalle": detalle},
                clave_idempotencia=clave_idempotencia,
                correo="",
            )
        except Exception:
            return False
        return notificacion is not None

    def create_report(
        self,
        *,
        actor: Actor,
        contenido_id: str,
        tipo_contenido: object = "producto",
        motivo: object,
        evidencia: object,
    ) -> Report:
        if not actor.id:
            raise ForbiddenError("Se requiere un usuario autenticado para reportar.")
        tipo = normalizar_tipo_contenido(tipo_contenido)
        motivo_limpio = normalizar_motivo(motivo)
        evidencia_limpia = normalizar_evidencia(evidencia)
        contenido = str(contenido_id or "").strip()
        if not contenido:
            raise InvalidResolutionError(
                "El reporte exige el contenido reportado.",
                details={"campo": "contenidoId"},
            )
        if tipo == "producto" and self.product_repository.get(contenido) is None:
            raise ProductNotFoundError(
                "El producto reportado no existe.", details={"id": contenido}
            )
        existente = self.repository.find_open(actor.id, contenido)
        if existente is not None:
            raise DuplicateReportError(
                "Ya tienes un reporte abierto sobre este contenido.",
                details={"reporteId": existente.id, "contenidoId": contenido},
            )

        ahora = self.clock()
        report = Report(
            id=self.repository.next_report_id(),
            contenido_id=contenido,
            tipo_contenido=tipo,
            motivo=motivo_limpio,
            evidencia=evidencia_limpia,
            estado="abierto",
            reportante_id=actor.id,
            fecha=ahora,
            actualizado_en=ahora,
        )
        self.repository.save_report(report)
        self._record(
            entidad="reporte",
            entidad_id=report.id,
            accion="report.created",
            actor=actor,
            fecha=ahora,
            cambios={
                "contenidoId": report.contenido_id,
                "tipoContenido": report.tipo_contenido,
                "motivo": report.motivo,
                "evidencia": report.evidencia,
                "estado": report.estado,
            },
        )
        return report

    def sanction_of(self, report: Report) -> Sanction | None:
        if not report.sancion_id:
            return None
        return self.repository.get_sanction(report.sancion_id)

    def list_reports(
        self,
        actor: Actor,
        *,
        estado: object | None = None,
        pagina: int = 1,
        tamanio: int = 20,
    ) -> tuple[list[Report], int, int]:
        self._ensure_admin(actor)
        estado_limpio = validar_estado_reporte(estado)
        pagina = max(int(pagina), 1)
        tamanio = min(max(int(tamanio), 1), 100)
        reports, total = self.repository.list_reports(
            estado=estado_limpio,
            limite=tamanio,
            offset=(pagina - 1) * tamanio,
        )
        return reports, total, pagina

    def resolve_report(
        self,
        report_id: str,
        *,
        actor: Actor,
        decision: object,
        observacion: object = None,
        sancion: dict[str, Any] | None = None,
    ) -> tuple[Report, Sanction | None, bool]:
        self._ensure_admin(actor)
        report = self._get_report(report_id)
        if report.estado in ESTADOS_RESUELTOS:
            raise ReportAlreadyResolvedError(
                "El reporte ya fue resuelto.",
                details={"reporteId": report.id, "estado": report.estado},
            )
        decision_limpia = normalizar_decision(decision)
        observacion_limpia = str(observacion or "").strip() or "Sin observación adicional."
        if decision_limpia == "desestimada":
            return self._dismiss(report, actor=actor, observacion=observacion_limpia)
        if sancion is not None:
            sanction, updated, notificado = self.apply_sanction(
                report.id,
                actor=actor,
                tipo=sancion.get("tipo"),
                duracion_dias=sancion.get("duracion_dias", sancion.get("duracionDias")),
                usuario_afectado=sancion.get(
                    "usuario_afectado", sancion.get("usuarioAfectado")
                ),
                observacion=sancion.get("observacion", observacion_limpia),
                evidencia=sancion.get("evidencia"),
            )
            return updated, sanction, notificado

        ahora = self.clock()
        report.decision = "sancionada"
        report.observacion = observacion_limpia
        report.estado = ESTADO_EN_REVISION
        report.actualizado_en = ahora
        self.repository.update_report(report)
        self._record(
            entidad="reporte",
            entidad_id=report.id,
            accion="report.sanction-decided",
            actor=actor,
            fecha=ahora,
            cambios={
                "contenidoId": report.contenido_id,
                "decision": report.decision,
                "observacion": report.observacion,
                "estado": report.estado,
            },
        )
        return report, None, False

    def _dismiss(
        self, report: Report, *, actor: Actor, observacion: str
    ) -> tuple[Report, None, bool]:
        ahora = self.clock()
        report.estado = ESTADO_DESESTIMADO
        report.decision = "desestimada"
        report.observacion = observacion
        report.actualizado_en = ahora
        self.repository.update_report(report)
        notificado = self._notify(
            report.reportante_id,
            tipo=NotificationType.REPORTE_GESTIONADO,
            detalle=(
                f"Tu reporte {report.id} fue desestimado. Observación: {observacion}."
            ),
            clave_idempotencia=f"report.resolved:{report.id}",
        )
        if notificado and not report.reportante_notificado:
            report.reportante_notificado = True
            self.repository.update_report(report)
        self._record(
            entidad="reporte",
            entidad_id=report.id,
            accion="report.resolved",
            actor=actor,
            fecha=ahora,
            cambios={
                "contenidoId": report.contenido_id,
                "decision": report.decision,
                "observacion": report.observacion,
                "estado": report.estado,
                "reportanteNotificado": notificado,
            },
        )
        return report, None, notificado

    def apply_sanction(
        self,
        report_id: str,
        *,
        actor: Actor,
        tipo: object,
        duracion_dias: object = None,
        usuario_afectado: object = None,
        observacion: object = None,
        evidencia: object = None,
    ) -> tuple[Sanction, Report, bool]:
        self._ensure_admin(actor)
        report = self._get_report(report_id)
        if report.estado == ESTADO_SANCIONADO:
            raise ReportAlreadyResolvedError(
                "El reporte ya tiene una sanción aplicada.",
                details={"reporteId": report.id, "estado": report.estado},
            )
        if report.estado == ESTADO_DESESTIMADO:
            raise ReportAlreadyResolvedError(
                "El reporte fue desestimado y no admite sanciones.",
                details={"reporteId": report.id, "estado": report.estado},
            )

        tipo_limpio = normalizar_tipo_sancion(tipo)
        duracion_limpia = normalizar_duracion_sancion(
            tipo_limpio,
            duracion_dias,
            maximo_dias=self.settings.sanction_max_suspension_days,
        )
        product: Product | None = None
        afectado = str(usuario_afectado or "").strip()
        if report.tipo_contenido == "producto":
            product = self.product_repository.get(report.contenido_id)
            if product is None:
                raise ProductNotFoundError(
                    "El producto reportado no existe.",
                    details={"id": report.contenido_id},
                )
            if not afectado:
                afectado = product.autor_id
        elif report.tipo_contenido == "usuario" and not afectado:
            afectado = report.contenido_id
        if not afectado:
            raise MissingSanctionTargetError(
                "La sanción exige indicar el usuario afectado.",
                details={"reporteId": report.id, "contenidoId": report.contenido_id},
            )

        evidencia_limpia = (
            normalizar_evidencia(evidencia) if evidencia is not None else report.evidencia
        )
        observacion_limpia = (
            str(observacion or "").strip()
            or "Sanción aplicada por la evidencia del reporte."
        )
        ahora = self.clock()
        sanction = Sanction(
            id=self.repository.next_sanction_id(),
            reporte_id=report.id,
            tipo=tipo_limpio,
            duracion_dias=duracion_limpia,
            usuario_afectado=afectado,
            contenido_id=report.contenido_id,
            evidencia=evidencia_limpia,
            observacion=observacion_limpia,
            fecha=ahora,
        )
        self.repository.save_sanction(sanction)
        if product is not None and tipo_limpio in SANCIONES_QUE_RETIRAN_CONTENIDO:
            self._archive_product(product, report=report, sanction=sanction, actor=actor)
        if report.tipo_contenido == "usuario":
            self._apply_account_sanction(sanction)

        report.estado = ESTADO_SANCIONADO
        report.decision = "sancionada"
        report.observacion = observacion_limpia
        report.sancion_id = sanction.id
        report.actualizado_en = ahora
        self.repository.update_report(report)

        duracion_texto = (
            f" Duración: {sanction.duracion_dias} días."
            if sanction.duracion_dias
            else ""
        )
        detalle_sancion = (
            f"Se aplicó la sanción {tipo_limpio} por el reporte {report.id}. "
            f"Motivo: {report.motivo}.{duracion_texto} "
            f"Observación: {observacion_limpia}."
        )
        afectado_notificado = self._notify(
            afectado,
            tipo=NotificationType.SANCION_APLICADA,
            detalle=detalle_sancion,
            clave_idempotencia=f"sanction.applied:{sanction.id}",
        )
        reportante_notificado = self._notify(
            report.reportante_id,
            tipo=NotificationType.REPORTE_GESTIONADO,
            detalle=(
                f"Tu reporte {report.id} fue sancionado. Motivo: {report.motivo}. "
                f"Observación: {observacion_limpia}."
            ),
            clave_idempotencia=f"report.resolved:{report.id}",
        )
        if reportante_notificado and not report.reportante_notificado:
            report.reportante_notificado = True
            self.repository.update_report(report)

        self._record(
            entidad="sancion",
            entidad_id=sanction.id,
            accion="sanction.applied",
            actor=actor,
            fecha=ahora,
            cambios={
                "reporteId": report.id,
                "contenidoId": sanction.contenido_id,
                "tipo": sanction.tipo,
                "duracionDias": sanction.duracion_dias,
                "usuarioAfectado": sanction.usuario_afectado,
                "evidencia": sanction.evidencia,
                "apelable": sanction.apelable,
            },
        )
        self._record(
            entidad="reporte",
            entidad_id=report.id,
            accion="report.resolved",
            actor=actor,
            fecha=ahora,
            cambios={
                "contenidoId": report.contenido_id,
                "decision": report.decision,
                "sancionId": sanction.id,
                "observacion": report.observacion,
                "estado": report.estado,
                "afectadoNotificado": afectado_notificado,
                "reportanteNotificado": reportante_notificado,
            },
        )
        return sanction, report, afectado_notificado or reportante_notificado

    def _archive_product(
        self,
        product: Product,
        *,
        report: Report,
        sanction: Sanction,
        actor: Actor,
    ) -> None:
        ahora = self.clock()
        estado_anterior = product.estado
        product.estado = ESTADO_ARCHIVADO
        product.activo = False
        product.estado_desde = ahora
        product.actualizado_en = ahora
        product.archivado_en = ahora
        product.archivo_hash = product.content_hash()
        product.cambios_pendientes = False
        self.product_repository.update(product)
        if self.showcase_cache is not None:
            self.showcase_cache.invalidate()
        self._record(
            entidad="producto",
            entidad_id=product.id,
            accion="product.sanctioned",
            actor=actor,
            fecha=ahora,
            cambios={
                "estadoAnterior": estado_anterior,
                "estado": product.estado,
                "reporteId": report.id,
                "sancionId": sanction.id,
                "tipoSancion": sanction.tipo,
            },
        )

    def _apply_account_sanction(self, sanction: Sanction) -> None:
        if self.account_repository is None or sanction.contenido_id is None:
            return
        if sanction.tipo not in {"suspension_temporal", "suspension_definitiva"}:
            return
        account = self.account_repository.obtener_cuenta_por_id(sanction.usuario_afectado)
        if account is None:
            return
        dias = sanction.duracion_dias or 36500
        account.intentos_fallidos = 0
        account.bloqueado_hasta = self.clock() + timedelta(days=dias)
