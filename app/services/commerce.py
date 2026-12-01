"""Casos de uso de comercio (HU-15/HU-16) y adaptador de compras para HU-18."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Protocol

from app.core.config import Settings
from app.domain.actor import Actor
from app.domain.audit import AuditEvent
from app.domain.auth import Account
from app.domain.commerce import (
    ESTADO_PAGADA,
    EVENTO_ORDER_PAID,
    LICENSE_CONDITIONS,
    Pagination,
    SignedPayload,
    build_signed_token,
    calculate_sale_amounts,
    normalize_filename,
    object_key_for,
    payout_eligible,
    validate_pagination,
    verify_signed_token,
)
from app.domain.exceptions import (
    InvalidPurchaseStateError,
    LicenseForbiddenError,
    LicenseNotFoundError,
    LicenseRequiredError,
    PurchaseNotFoundError,
    ProductNotFoundError,
)
from app.services.notifications import NotificationPublisher
from app.repository.audit import SQLiteAuditRepository
from app.repository.commerce import SQLiteCommerceRepository
from app.repository.products import SQLiteProductRepository

Principal = Actor | Account

DOWNLOADS_PATH = "/api/v1/commerce/downloads"


@dataclass(frozen=True)
class DownloadResult:
    url: str
    expira_en: datetime
    nombre_archivo: str


class CommerceService:
    """HU-15 licencias/descargas/historial y HU-16 ventas/liquidaciones."""

    def __init__(
        self,
        repository: SQLiteCommerceRepository,
        product_repository: SQLiteProductRepository,
        audit_repository: SQLiteAuditRepository,
        settings: Settings,
        clock: Callable[[], datetime] | None = None,
        notifier: NotificationPublisher | None = None,
    ) -> None:
        self.repository = repository
        self.product_repository = product_repository
        self.audit_repository = audit_repository
        self.settings = settings
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.notifier = notifier

    @staticmethod
    def _actor_id(actor: Principal) -> str:
        return actor.id

    @staticmethod
    def _roles(actor: Principal) -> tuple[str, ...]:
        if isinstance(actor, Account):
            return (actor.rol.value,)
        return actor.roles

    @staticmethod
    def _ensure_owner(buyer_id: str, actor: Principal) -> None:
        if buyer_id != actor.id:
            raise LicenseForbiddenError(
                "La licencia o compra pertenece a otro consumidor.",
                details={
                    "codigo": "LICENSE_FORBIDDEN",
                    "compradorId": buyer_id,
                    "actorId": actor.id,
                },
            )

    def create_purchase(
        self,
        product_id: str,
        *,
        buyer_id: str,
        estado_pago: str = "pendiente",
        purchase_id: str | None = None,
        nombre_archivo: str | None = None,
        archivo_path: str | Path | None = None,
    ) -> dict[str, Any]:
        """Create an order for payment workflows that predate HU-14."""

        product = self.product_repository.get(product_id)
        if product is None:
            raise ProductNotFoundError(
                "El producto no existe.", details={"id": product_id}
            )
        if estado_pago not in {"pendiente", ESTADO_PAGADA}:
            raise InvalidPurchaseStateError(
                "El estado inicial de la compra no es válido.",
                details={"estado": estado_pago},
            )
        media = next(
            (item for item in product.medios if getattr(item, "url", "")), None
        )
        media_url = getattr(media, "url", "") if media else ""
        path = Path(archivo_path).expanduser().resolve() if archivo_path else None
        file_name = nombre_archivo or (
            path.name if path else normalize_filename(product.nombre, media_url)
        )
        now = self.clock()
        purchase = self.repository.register_purchase(
            product_id,
            buyer_id,
            estado=estado_pago,
            fecha_creacion=now,
            fecha_pago=now if estado_pago == ESTADO_PAGADA else None,
            precio=product.precio,
            moneda=product.moneda,
            archivo_clave=str(path) if path else object_key_for(product_id, media_url),
            nombre_archivo=file_name,
            purchase_id=purchase_id,
        )
        license_data = None
        if estado_pago == ESTADO_PAGADA:
            license_data = self.emit_license(purchase["id"])
            self.record_sale(purchase["id"])
        return {**purchase, "licencia": license_data}

    def confirm_payment(self, purchase_id: str) -> dict[str, Any]:
        purchase = self.repository.get_purchase(purchase_id)
        if purchase is None:
            raise PurchaseNotFoundError(
                "La compra no existe.", details={"id": purchase_id}
            )
        if purchase["estado"] != ESTADO_PAGADA:
            purchase = self.repository.confirm_payment(
                purchase_id, fecha_pago=self.clock()
            )
            if purchase is None:
                raise InvalidPurchaseStateError(
                    "No se puede confirmar el pago de esta compra.",
                    details={"ordenId": purchase_id},
                )
        license_data = self.emit_license(purchase_id)
        self.record_sale(purchase_id)
        purchase = self.repository.get_purchase(purchase_id)
        assert purchase is not None
        return {**purchase, "licencia": license_data}

    def record_sale(self, purchase_id: str) -> dict[str, Any]:
        purchase = self.repository.get_purchase(purchase_id)
        if purchase is None:
            raise PurchaseNotFoundError(
                "La compra no existe.", details={"id": purchase_id}
            )
        if purchase["estado"] != ESTADO_PAGADA:
            raise InvalidPurchaseStateError(
                "Solo una orden pagada puede registrar una venta.",
                details={"codigo": "ORDER_NOT_PAID", "ordenId": purchase_id},
            )
        return self.register_sale_from_order_paid(
            {
                "ordenId": purchase_id,
                "productoId": purchase["productoId"],
                "monto": purchase["precio"],
                "moneda": purchase["moneda"],
                "fecha": purchase["fechaPago"],
                "estado": purchase["estado"],
            },
            notification_type="nueva_venta",
        )

    def has_verified_purchase(self, product_id: str, buyer_id: str) -> bool:
        return self.repository.active_license_for(product_id, buyer_id) is not None

    def tiene_compra(self, product_id: str, user_id: str) -> bool:
        """Contrato ``PurchaseGateway`` que consumen las reseñas (HU-18)."""

        return self.has_verified_purchase(product_id, user_id)

    # -------------------------------------------------------------- FUN-44
    def register_paid_purchase(
        self,
        product_id: str,
        buyer_id: str,
        *,
        fecha: datetime | None = None,
        precio: int | None = None,
    ) -> dict[str, Any]:
        """Registra una compra pagada (llamada por la confirmación de pago).

        HU-14 no está integrada en esta rama; este método es el punto de entrada
        que ese módulo invocará tras confirmar el webhook, sin duplicar el cobro.
        """

        product = self.product_repository.get(product_id)
        if product is None:
            raise ProductNotFoundError(
                "El producto no existe.", details={"id": product_id}
            )
        ahora = fecha or self.clock()
        medio = next((item for item in product.medios if getattr(item, "url", "")), None)
        media_url = getattr(medio, "url", "") if medio else ""
        return self.repository.register_purchase(
            product_id,
            buyer_id,
            estado=ESTADO_PAGADA,
            fecha_creacion=ahora,
            fecha_pago=ahora,
            precio=product.precio if precio is None else precio,
            moneda=product.moneda,
            archivo_clave=object_key_for(product_id, media_url),
            nombre_archivo=normalize_filename(product.nombre, media_url),
        )

    def emit_license(self, purchase_id: str) -> dict[str, Any]:
        """Emite una licencia solo si la orden está pagada; es idempotente."""

        compra = self.repository.get_purchase(purchase_id)
        if compra is None:
            raise PurchaseNotFoundError(
                "La compra no existe.", details={"id": purchase_id}
            )
        if compra["estado"] != ESTADO_PAGADA:
            raise InvalidPurchaseStateError(
                "Solo una orden pagada puede generar licencia.",
                details={"codigo": "ORDER_NOT_PAID", "ordenId": purchase_id},
            )
        if compra["licenciaId"]:
            licencia = self.repository.get_license(compra["licenciaId"])
            if licencia is not None:
                return self._license_response(licencia)

        licencia = self.repository.issue_license(
            purchase_id, fecha_emision=self.clock()
        )
        if licencia is None:
            raise PurchaseNotFoundError(
                "La compra no existe.", details={"id": purchase_id}
            )
        self.audit_repository.record(
            AuditEvent(
                entidad="licencia",
                entidad_id=licencia["id"],
                accion="licencia_emitida",
                actor_id=compra["compradorId"],
                actor_roles=(),
                fecha=self.clock(),
                cambios={
                    "ordenId": purchase_id,
                    "productoId": compra["productoId"],
                    "condiciones": LICENSE_CONDITIONS,
                },
            )
        )
        return self._license_response(licencia)

    # -------------------------------------------------------------- FUN-45
    @staticmethod
    def _license_response(licencia: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": licencia["id"],
            "productoId": licencia["productoId"],
            "compradorId": licencia["compradorId"],
            "estado": "activa" if licencia["vigente"] else "inactiva",
            "condiciones": licencia["condiciones"],
            "fechaEmision": licencia["fechaEmision"],
        }

    def get_license(self, license_id: str, actor: Principal) -> dict[str, Any]:
        licencia = self.repository.get_license(license_id)
        if licencia is None:
            raise LicenseNotFoundError(
                "La licencia no existe.", details={"id": license_id}
            )
        self._ensure_owner(licencia["compradorId"], actor)
        return self._license_response(licencia)

    # -------------------------------------------------------------- FUN-46
    def _signing_secret(self) -> str:
        return self.settings.commerce_download_signing_secret or self.settings.secret_key

    def download(
        self,
        purchase_id: str,
        actor: Principal,
        *,
        ip: str,
        base_url: str = "",
        download_path: str = DOWNLOADS_PATH,
        ttl_minutes: int | None = None,
        reserve_on_issue: bool = True,
    ) -> DownloadResult:
        compra = self.repository.get_purchase(purchase_id)
        if compra is None:
            raise PurchaseNotFoundError(
                "La compra no existe.", details={"id": purchase_id}
            )
        self._ensure_owner(compra["compradorId"], actor)

        licencia = self.repository.get_license(compra["licenciaId"])
        if licencia is None or not licencia["vigente"]:
            raise LicenseRequiredError(
                "La descarga requiere una licencia activa.",
                details={"codigo": "LICENSE_REQUIRED", "ordenId": purchase_id},
            )
        self._ensure_owner(licencia["compradorId"], actor)

        ahora = self.clock()
        expira_en = ahora + timedelta(
            minutes=(
                self.settings.commerce_download_ttl_minutes
                if ttl_minutes is None
                else ttl_minutes
            )
        )
        token = build_signed_token(
            object_key=compra["archivoClave"],
            license_id=licencia["id"],
            purchase_id=purchase_id,
            expires_at=expira_en,
            secret=self._signing_secret(),
        )
        if reserve_on_issue:
            self._record_download(
                compra,
                licencia,
                actor_id=actor.id,
                actor_roles=self._roles(actor),
                ip=ip,
                fecha=ahora,
                expira_en=expira_en,
            )
        url = f"{base_url.rstrip('/')}{download_path}/{token}" if base_url else (
            f"{download_path}/{token}"
        )
        return DownloadResult(
            url=url,
            expira_en=expira_en,
            nombre_archivo=compra["nombreArchivo"],
        )

    def resolve_download(
        self,
        token: str,
        *,
        now: datetime | None = None,
        ip: str | None = None,
        count_download: bool = False,
    ) -> SignedPayload:
        """Validate a signed link and optionally record an actual file access."""

        payload = verify_signed_token(
            token, secret=self._signing_secret(), now=now or self.clock()
        )
        if count_download:
            if ip is None:
                raise ValueError("Se requiere la IP para auditar la descarga.")
            compra = self.repository.get_purchase(payload.compra_id)
            licencia = self.repository.get_license(payload.licencia_id)
            if (
                compra is None
                or compra["estado"] != ESTADO_PAGADA
                or licencia is None
                or not licencia["vigente"]
                or compra["licenciaId"] != licencia["id"]
                or compra["compradorId"] != licencia["compradorId"]
            ):
                raise LicenseRequiredError(
                    "La descarga requiere una licencia activa.",
                    details={"codigo": "LICENSE_REQUIRED"},
                )
            self._record_download(
                compra,
                licencia,
                actor_id=licencia["compradorId"],
                actor_roles=("consumidor",),
                ip=ip,
                fecha=now or self.clock(),
                expira_en=payload.expira_en,
            )
        return payload

    def _record_download(
        self,
        purchase: dict[str, Any],
        license_data: dict[str, Any],
        *,
        actor_id: str,
        actor_roles: tuple[str, ...],
        ip: str,
        fecha: datetime,
        expira_en: datetime,
    ) -> None:
        total = self.repository.reserve_download(
            purchase_id=purchase["id"],
            license_id=license_data["id"],
            product_id=purchase["productoId"],
            actor_id=actor_id,
            ip=ip,
            fecha=fecha,
            limite=self.settings.commerce_max_downloads,
        )
        self.audit_repository.record(
            AuditEvent(
                entidad="descarga",
                entidad_id=purchase["id"],
                accion="descarga_autorizada",
                actor_id=actor_id,
                actor_roles=actor_roles,
                fecha=fecha,
                cambios={
                    "licenciaId": license_data["id"],
                    "productoId": purchase["productoId"],
                    "ip": ip,
                    "expiraEn": expira_en.isoformat(),
                    "descargaNumero": total,
                },
            )
        )

    def storage_url(self, object_key: str) -> str:
        base = self.settings.commerce_storage_base_url.rstrip("/")
        return f"{base}/{object_key.lstrip('/')}"

    # -------------------------------------------------------------- FUN-47
    def history(
        self,
        actor: Principal,
        *,
        pagina: Any = None,
        tamanio_pagina: Any = None,
        order: str = "fecha_desc",
    ) -> dict[str, Any]:
        paginacion: Pagination = validate_pagination(
            pagina,
            tamanio_pagina,
            default_size=self.settings.commerce_default_page_size,
            max_size=self.settings.commerce_max_page_size,
        )
        datos = self.repository.history(
            self._actor_id(actor),
            offset=paginacion.offset,
            limit=paginacion.tamanio_pagina,
            order=order,
        )
        total = int(datos["total"])
        items = [
            {
                **compra,
                "licencia": (
                    {
                        "id": compra["licenciaId"],
                        "estado": compra["estadoLicencia"],
                    }
                    if compra["licenciaId"]
                    else None
                ),
            }
            for compra in datos["compras"]
        ]
        return {
            **datos,
            "items": items,
            "pagina": paginacion.pagina,
            "tamanioPagina": paginacion.tamanio_pagina,
            "totalPaginas": (
                (total + paginacion.tamanio_pagina - 1) // paginacion.tamanio_pagina
            ),
        }

    # -------------------------------------------------------------- HU-16
    def register_sale_from_order_paid(
        self,
        payload: dict[str, Any],
        *,
        notification_type: str = "venta_registrada",
    ) -> dict[str, Any]:
        orden_id = str(payload.get("ordenId") or payload.get("orderId") or "").strip()
        estado = str(payload.get("estado") or ESTADO_PAGADA).strip().lower()
        if not orden_id:
            raise InvalidPurchaseStateError("La orden pagada es inválida.", details={"codigo": "ORDER_NOT_PAID"})
        if estado != ESTADO_PAGADA:
            raise InvalidPurchaseStateError(
                "Solo una orden pagada puede registrar una venta.",
                details={"codigo": "ORDER_NOT_PAID", "ordenId": orden_id, "estado": estado},
            )

        product_id = str(payload.get("productId") or payload.get("productoId") or "").strip()
        monto = int(payload.get("monto") or payload.get("precio") or 0)
        fecha_raw = payload.get("fecha") or payload.get("paidAt")
        fecha = self.clock() if not fecha_raw else datetime.fromisoformat(str(fecha_raw).replace("Z", "+00:00"))
        moneda = str(payload.get("moneda") or self.settings.commerce_currency).upper()

        product = self.product_repository.get(product_id)
        if product is None:
            raise ProductNotFoundError("El producto no existe.", details={"id": product_id})

        amounts = calculate_sale_amounts(
            monto,
            commission_percentage=self.settings.commerce_commission_percentage,
            producer_percentage=self.settings.commerce_producer_percentage,
            moneda=moneda,
        )
        sale, created = self.repository.create_sale(
            {
                "ordenId": orden_id,
                "productId": product_id,
                "productorId": product.autor_id,
                "producto": product.nombre,
                "monto": amounts.monto,
                "comision": amounts.comision,
                "neto": amounts.neto,
                "moneda": amounts.moneda,
                "fecha": fecha.astimezone(timezone.utc).isoformat(),
            }
        )

        if created:
            self.audit_repository.record(
                AuditEvent(
                    entidad="venta",
                    entidad_id=sale["ventaId"],
                    accion="venta_registrada",
                    actor_id=product.autor_id,
                    actor_roles=("productor",),
                    fecha=self.clock(),
                    cambios={
                        "ordenId": sale["ordenId"],
                        "productId": sale["productId"],
                        "monto": sale["monto"],
                        "comision": sale["comision"],
                        "neto": sale["neto"],
                        "moneda": sale["moneda"],
                    },
                )
            )
            if self.notifier is not None:
                self.notifier.notificar_evento(
                    cuenta_id=product.autor_id,
                    tipo=notification_type,
                    contexto={
                        "producto": sale["producto"],
                        "monto_neto": sale["neto"],
                        "fecha": sale["fecha"],
                        "detalle": f"Monto neto: {sale['neto']} {sale['moneda']}. Fecha: {sale['fecha']}.",
                    },
                    clave_idempotencia=f"sale:{sale['ordenId']}:{sale['productorId']}",
                    nombre=product.autor_nombre or "",
                )
        return sale

    def handle_order_paid(self, payload: dict[str, Any] | None = None, **kwargs: Any) -> dict[str, Any]:
        data = dict(payload or {})
        data.update(kwargs)
        return self.register_sale_from_order_paid(data)

    def list_sales(self, actor: Principal, *, pagina: Any = None, tamanio_pagina: Any = None) -> dict[str, Any]:
        paginacion = validate_pagination(
            pagina,
            tamanio_pagina,
            default_size=self.settings.commerce_default_page_size,
            max_size=self.settings.commerce_max_page_size,
        )
        datos = self.repository.list_sales(
            self._actor_id(actor), offset=paginacion.offset, limit=paginacion.tamanio_pagina
        )
        for item in datos["items"]:
            item["productoId"] = item["productId"]
        total = int(datos["total"])
        return {
            **datos,
            "pagina": paginacion.pagina,
            "tamanioPagina": paginacion.tamanio_pagina,
            "totalPaginas": (total + paginacion.tamanio_pagina - 1) // paginacion.tamanio_pagina,
        }

    def list_payouts(self, actor: Principal, *, pagina: Any = None, tamanio_pagina: Any = None) -> dict[str, Any]:
        paginacion = validate_pagination(
            pagina,
            tamanio_pagina,
            default_size=self.settings.commerce_default_page_size,
            max_size=self.settings.commerce_max_page_size,
        )
        datos = self.repository.list_payouts(
            self._actor_id(actor), offset=paginacion.offset, limit=paginacion.tamanio_pagina
        )
        for item in datos["items"]:
            periodo = str(item["periodo"])
            try:
                inicio = datetime.strptime(periodo, "%Y-%m").date()
            except ValueError:
                continue
            siguiente_mes = (
                inicio.replace(year=inicio.year + 1, month=1)
                if inicio.month == 12
                else inicio.replace(month=inicio.month + 1)
            )
            item["periodo"] = {
                "desde": inicio.isoformat(),
                "hasta": (siguiente_mes - timedelta(days=1)).isoformat(),
            }
        total = int(datos["total"])
        return {
            **datos,
            "pagina": paginacion.pagina,
            "tamanioPagina": paginacion.tamanio_pagina,
            "totalPaginas": (total + paginacion.tamanio_pagina - 1) // paginacion.tamanio_pagina,
        }

    def generar_liquidaciones(
        self,
        *,
        now: datetime | None = None,
        dias_espera: int | None = None,
        minimo: int | None = None,
    ) -> dict[str, Any]:
        momento = now or self.clock()
        dias_para_liquidar = int(
            self.settings.commerce_payout_days
            if dias_espera is None
            else dias_espera
        )
        monto_minimo = int(
            self.settings.commerce_payout_minimum if minimo is None else minimo
        )
        cutoff = (
            momento.astimezone(timezone.utc) - timedelta(days=dias_para_liquidar)
        ).isoformat()
        generadas: list[dict[str, Any]] = []
        omitidas: list[dict[str, Any]] = []
        for producer_id in self.repository.list_producers_with_pending_sales():
            elegibles = self.repository.eligible_sales_for_payout(producer_id=producer_id, cutoff_iso=cutoff)
            total = sum(int(s["neto"]) for s in elegibles)
            if not elegibles:
                continue
            if total < monto_minimo:
                omitidas.append(
                    {
                        "productorId": producer_id,
                        "motivo": "MINIMO_NO_ALCANZADO",
                        "totalElegible": total,
                        "minimo": monto_minimo,
                    }
                )
                continue
            payout = self.repository.create_payout(
                producer_id=producer_id,
                periodo=momento.astimezone(timezone.utc).strftime("%Y-%m"),
                total=total,
                moneda=elegibles[0]["moneda"],
                fecha_generacion=momento.astimezone(timezone.utc).isoformat(),
                sale_ids=[s["ventaId"] for s in elegibles],
            )
            self.audit_repository.record(
                AuditEvent(
                    entidad="liquidacion",
                    entidad_id=payout["payoutId"],
                    accion="liquidacion_generada",
                    actor_id=producer_id,
                    actor_roles=("productor",),
                    fecha=momento,
                    cambios={"total": payout["total"], "periodo": payout["periodo"], "ventas": len(elegibles)},
                )
            )
            generadas.append(payout)
        return {
            "generadas": generadas,
            "omitidas": omitidas,
            "porDebajoDelMinimo": {
                item["productorId"]: item["totalElegible"] for item in omitidas
            },
        }

    def generate_due_payouts(self, *, now: datetime | None = None) -> dict[str, Any]:
        """Generate payouts using the original HU-16 Settings fields."""

        return self.generar_liquidaciones(
            now=now,
            dias_espera=int(self.settings.commerce_payout_days),
            minimo=int(self.settings.commerce_payout_minimum),
        )

    def exportar_ventas_csv(
        self, actor: Principal, *, product_id_header: str = "productId"
    ) -> str:
        datos = self.repository.list_sales(
            self._actor_id(actor), offset=0, limit=10000
        )
        output = io.StringIO(newline="")
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(
            ["ventaId", "ordenId", product_id_header, "producto", "monto", "comision", "neto", "moneda", "fecha"]
        )
        for item in datos["items"]:
            writer.writerow(
                [
                    item["ventaId"],
                    item["ordenId"],
                    item["productId"],
                    item["producto"],
                    item["monto"],
                    item["comision"],
                    item["neto"],
                    item["moneda"],
                    item["fecha"],
                ]
            )
        return output.getvalue()

    def exportar_liquidaciones_csv(self, actor: Principal) -> str:
        datos = self.repository.list_payouts(
            self._actor_id(actor), offset=0, limit=10000
        )
        output = io.StringIO(newline="")
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(
            ["payoutId", "productorId", "periodo", "total", "moneda", "estado", "fechaGeneracion"]
        )
        for item in datos["items"]:
            writer.writerow(
                [
                    item["payoutId"],
                    item["productorId"],
                    item["periodo"],
                    item["total"],
                    item["moneda"],
                    item["estado"],
                    item["fechaGeneracion"],
                ]
            )
        return output.getvalue()


# ------------------------------------------------------------------ HU-18
class PurchaseGateway(Protocol):
    """Comprobación de compra/licencia del consumidor sobre un producto (COMU-04)."""

    def tiene_compra(self, product_id: str, user_id: str) -> bool: ...


class LicensePurchaseGateway:
    """Implementación local basada en ``licencias.vigente = 1``.

    HU-18 valida la compra contra Comercio por API interna. Este adaptador
    resuelve la titularidad desde las licencias vigentes que registra Catálogo;
    para conectar el microservicio real basta otra implementación del mismo
    método ``tiene_compra``.
    """

    def __init__(self, product_repository: SQLiteProductRepository) -> None:
        self.product_repository = product_repository

    def tiene_compra(self, product_id: str, user_id: str) -> bool:
        return self.product_repository.active_license_for(product_id, user_id) is not None
