"""Casos de uso de licencias, descargas e historial de compras (HU-15)."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Callable

from app.core.config import Settings
from app.domain.actor import Actor
from app.domain.exceptions import (
    CommerceConflictError,
    CommerceForbiddenError,
    CommerceNotFoundError,
    DownloadExpiredError,
)
from app.repository.commerce import SQLiteCommerceRepository
from app.repository.commerce_storage import CommerceStorage, build_commerce_storage
from app.domain.notifications import NotificationType
from app.services.products import ProductService
from app.services.notifications import NotificationPublisher
from app.services.commerce_parameters import CommerceParametersService


class CommerceService:
    def __init__(
        self,
        *,
        repository: SQLiteCommerceRepository,
        product_service: ProductService,
        settings: Settings,
        parameter_service: CommerceParametersService,
        notification_publisher: NotificationPublisher,
        storage: CommerceStorage | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.repository = repository
        self.product_service = product_service
        self.settings = settings
        self.parameter_service = parameter_service
        self.notification_publisher = notification_publisher
        self.storage = storage or build_commerce_storage(settings)
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        effective_settings = self.parameter_service.effective_settings()
        if (
            effective_settings.commerce_commission_rate
            + effective_settings.commerce_producer_rate
            != Decimal("1")
        ):
            raise ValueError("COM-01 y COM-02 deben sumar 100 %.")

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
        """Registra una orden; las pagadas emiten licencia en la misma transacción."""

        product = self.product_service.get(product_id)
        path = str(archivo_path) if archivo_path is not None else None
        filename = nombre_archivo or (
            Path(path).name if path else f"{product.id}.zip"
        )
        filename = (
            Path(filename)
            .name.replace('"', "_")
            .replace("\r", "_")
            .replace("\n", "_")
        )
        if not buyer_id or not filename:
            raise ValueError("buyer_id y nombre_archivo son obligatorios")
        commission, net = self._calculate_sale(product.precio, product.moneda)
        purchase = self.repository.create_purchase(
            purchase_id=purchase_id,
            buyer_id=buyer_id,
            product_id=product.id,
            producer_id=product.autor_id,
            product_name=product.nombre,
            estado_pago=estado_pago,
            precio=product.precio,
            moneda=product.moneda,
            commission=commission,
            net=net,
            nombre_archivo=filename,
            archivo_path=path,
            fecha=self.clock(),
        )
        if purchase is None:
            raise RuntimeError("La compra creada no pudo leerse.")
        if estado_pago == "pagada":
            sale = self.repository.get_sale_by_order(purchase["id"])
            if sale is not None:
                self._notify_sale(sale)
        return purchase

    def confirm_payment(self, purchase_id: str) -> dict[str, Any]:
        purchase_before = self.repository.get_purchase(purchase_id)
        if purchase_before is None:
            raise CommerceConflictError(
                "La compra no existe o no puede confirmarse.",
                details={"compraId": purchase_id},
            )
        commission, net = self._calculate_sale(
            purchase_before["precio"], purchase_before["moneda"]
        )
        purchase, sale, _ = self.repository.confirm_payment(
            purchase_id,
            fecha=self.clock(),
            commission=commission,
            net=net,
            currency=self.parameter_service.effective_settings().commerce_currency,
        )
        if purchase is None:
            raise CommerceConflictError(
                "La compra no existe o no puede confirmarse.",
                details={"compraId": purchase_id},
            )
        if sale is None:
            sale = self.record_sale(purchase_id)
        self._notify_sale(sale)
        return purchase

    def record_sale(self, purchase_id: str) -> dict[str, Any]:
        purchase = self.repository.get_purchase(purchase_id)
        if purchase is None or purchase["estado"] != "pagada":
            raise CommerceConflictError(
                "Solo una orden pagada puede registrarse como venta.",
                details={
                    "ordenId": purchase_id,
                    "estado": purchase["estado"] if purchase else "inexistente",
                },
            )
        commission, net = self._calculate_sale(
            purchase["precio"], purchase["moneda"]
        )
        sale, _, _ = self.repository.record_sale_if_paid(
            purchase_id,
            commission=commission,
            net=net,
            currency=self.parameter_service.effective_settings().commerce_currency,
            fecha=self.clock(),
        )
        if sale is None:
            raise CommerceConflictError(
                "La venta no pudo registrarse.", details={"ordenId": purchase_id}
            )
        self._notify_sale(sale)
        return sale

    def list_sales(
        self,
        *,
        actor: Actor,
        pagina: int,
        tamanio_pagina: int,
        orden: str,
    ) -> dict[str, Any]:
        if orden not in {"fecha_asc", "fecha_desc"}:
            raise CommerceConflictError(
                "El orden debe ser fecha_asc o fecha_desc.",
                details={"orden": orden},
            )
        result = self.repository.list_sales(
            actor.id,
            offset=(pagina - 1) * tamanio_pagina,
            limit=tamanio_pagina,
            order=orden,
        )
        return {
            **result,
            "pagina": pagina,
            "tamanioPagina": tamanio_pagina,
        }

    def list_payouts(
        self,
        *,
        actor: Actor,
        pagina: int,
        tamanio_pagina: int,
        orden: str,
    ) -> dict[str, Any]:
        if orden not in {"fecha_asc", "fecha_desc"}:
            raise CommerceConflictError(
                "El orden debe ser fecha_asc o fecha_desc.",
                details={"orden": orden},
            )
        items, total = self.repository.list_payouts(
            actor.id,
            offset=(pagina - 1) * tamanio_pagina,
            limit=tamanio_pagina,
            order=orden,
        )
        return {
            "items": items,
            "total": total,
            "pagina": pagina,
            "tamanioPagina": tamanio_pagina,
        }

    def sales_export(self, *, actor: Actor) -> list[dict[str, Any]]:
        return self.repository.all_sales(actor.id)

    def payouts_export(self, *, actor: Actor) -> list[dict[str, Any]]:
        return self.repository.all_payouts(actor.id)

    def generate_due_payouts(self, *, now: datetime | None = None) -> dict[str, Any]:
        current = now or self.clock()
        settings = self.parameter_service.effective_settings()
        return self.repository.generate_due_payouts(
            cutoff=current - timedelta(days=settings.commerce_payout_delay_days),
            now=current,
            minimum=settings.commerce_minimum_payout,
            currency=settings.commerce_currency,
        )

    def _calculate_sale(self, amount: int, currency: str) -> tuple[int, int]:
        settings = self.parameter_service.effective_settings()
        if currency != settings.commerce_currency:
            raise CommerceConflictError(
                "La moneda de la orden no coincide con COM-03.",
                details={
                    "monedaOrden": currency,
                    "monedaConfigurada": settings.commerce_currency,
                },
            )
        gross = Decimal(amount)
        commission = int(
            (gross * settings.commerce_commission_rate).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
        net = int(
            (gross * settings.commerce_producer_rate).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
        # COP has no fractional peso; reconcile one peso of rounding so
        # monto = comisión + neto remains true for every sale.
        if commission + net != amount:
            commission = amount - net
        return commission, net

    def _notify_sale(self, sale: dict[str, Any]) -> None:
        self.notification_publisher.notificar_evento(
            cuenta_id=sale["productorId"],
            tipo=NotificationType.NUEVA_VENTA,
            contexto={
                "nombre": sale["producto"],
                "detalle": (
                    f"{sale['producto']}. Neto a recibir: "
                    f"{sale['neto']} {sale['moneda']}."
                ),
            },
            clave_idempotencia=f"venta:{sale['ventaId']}",
        )

    def get_license(self, license_id: str, *, actor: Actor) -> dict[str, Any]:
        license_data = self.repository.get_license(license_id)
        if license_data is None:
            raise CommerceNotFoundError(
                "La licencia no existe.", details={"id": license_id}
            )
        if license_data["compradorId"] != actor.id:
            raise CommerceForbiddenError(
                "Solo el comprador puede consultar esta licencia.",
                details={"licenciaId": license_id},
            )
        return {
            key: value
            for key, value in license_data.items()
            if key != "compraId"
        }

    def has_verified_purchase(self, product_id: str, buyer_id: str) -> bool:
        """Internal eligibility check for community reviews (COMU-04)."""

        return self.repository.has_verified_purchase(product_id, buyer_id)

    def list_purchases(
        self,
        *,
        actor: Actor,
        pagina: int,
        tamanio_pagina: int,
        orden: str,
    ) -> dict[str, Any]:
        if orden not in {"fecha_asc", "fecha_desc"}:
            raise CommerceConflictError(
                "El orden debe ser fecha_asc o fecha_desc.",
                details={"orden": orden},
            )
        purchases, total = self.repository.list_purchases(
            actor.id,
            offset=(pagina - 1) * tamanio_pagina,
            limit=tamanio_pagina,
            order=orden,
        )
        items = [
            {
                key: value
                for key, value in purchase.items()
                if key != "archivoPath"
            }
            for purchase in purchases
        ]
        return {
            "items": items,
            "total": total,
            "pagina": pagina,
            "tamanioPagina": tamanio_pagina,
        }

    def prepare_download(
        self, purchase_id: str, *, actor: Actor, base_url: str
    ) -> dict[str, str]:
        purchase = self.repository.get_purchase(purchase_id)
        if purchase is None:
            raise CommerceForbiddenError(
                "No existe una compra autorizada para esta descarga."
            )
        self._ensure_download_access(purchase, actor)
        if not purchase["archivoPath"]:
            raise CommerceNotFoundError(
                "El archivo del producto no está disponible.",
                details={"productoId": purchase["productoId"]},
            )
        expires_at = self.clock() + timedelta(
            minutes=self.parameter_service.effective_settings().commerce_download_url_minutes
        )
        token = self._sign_download(purchase_id, expires_at)
        return {
            "url": (
                f"{base_url.rstrip('/')}/api/v1/commerce/downloads/{token}"
            ),
            "expiraEn": expires_at.astimezone(timezone.utc).isoformat(),
            "nombreArchivo": purchase["nombreArchivo"],
        }

    def consume_download(
        self, token: str, *, remote_ip: str | None
    ) -> tuple[Any, str]:
        purchase_id = self._verify_download(token)
        purchase = self.repository.get_purchase(purchase_id)
        if purchase is None:
            raise CommerceNotFoundError("La compra asociada ya no existe.")
        if purchase["estado"] != "pagada" or not purchase["licencia"]:
            raise CommerceForbiddenError(
                "La descarga requiere una compra pagada con licencia activa."
            )
        license_data = self.repository.get_license(purchase["licencia"]["id"])
        if license_data is None or license_data["estado"] != "activa":
            raise CommerceForbiddenError("La licencia no está activa.")
        file_key = purchase["archivoPath"]
        if not file_key or not self.storage.exists(file_key):
            raise CommerceNotFoundError("El archivo del producto no está disponible.")
        saved = self.repository.record_download(
            purchase_id=purchase["id"],
            license_id=license_data["id"],
            product_id=purchase["productoId"],
            buyer_id=purchase["compradorId"],
            ip=remote_ip or "desconocida",
            fecha=self.clock(),
            max_downloads=self.parameter_service.effective_settings().commerce_max_downloads,
        )
        if not saved:
            raise CommerceForbiddenError(
                "Se alcanzó el límite de descargas o la licencia fue revocada."
            )
        return self.storage.open(file_key), purchase["nombreArchivo"]

    def _ensure_download_access(
        self, purchase: dict[str, Any], actor: Actor
    ) -> None:
        if purchase["compradorId"] != actor.id:
            raise CommerceForbiddenError(
                "La compra pertenece a otro usuario.",
                details={"compraId": purchase["id"]},
            )
        if purchase["estado"] != "pagada" or not purchase["licencia"]:
            raise CommerceForbiddenError(
                "La descarga requiere una compra pagada con licencia activa."
            )
        license_data = self.repository.get_license(purchase["licencia"]["id"])
        if license_data is None or license_data["estado"] != "activa":
            raise CommerceForbiddenError("La licencia no está activa.")
        if (
            purchase["descargas"]
            >= self.parameter_service.effective_settings().commerce_max_downloads
        ):
            raise CommerceForbiddenError("Se alcanzó el límite de descargas.")

    def _sign_download(self, purchase_id: str, expires_at: datetime) -> str:
        payload = (
            f"{purchase_id}|{int(expires_at.timestamp())}|{secrets.token_urlsafe(12)}"
        ).encode("utf-8")
        signature = hmac.new(
            self.settings.secret_key.encode("utf-8"), payload, hashlib.sha256
        ).digest()
        return f"{self._encode(payload)}.{self._encode(signature)}"

    def _verify_download(self, token: str) -> str:
        try:
            encoded_payload, encoded_signature = token.split(".", maxsplit=1)
            payload = self._decode(encoded_payload)
            signature = self._decode(encoded_signature)
        except (ValueError, TypeError, binascii.Error):
            raise CommerceForbiddenError("La URL de descarga no es válida.") from None
        expected = hmac.new(
            self.settings.secret_key.encode("utf-8"), payload, hashlib.sha256
        ).digest()
        if not hmac.compare_digest(signature, expected):
            raise CommerceForbiddenError("La URL de descarga no es válida.")
        try:
            purchase_id, expires, _ = payload.decode("utf-8").split("|", maxsplit=2)
            expired = int(expires) <= int(self.clock().timestamp())
        except (UnicodeDecodeError, ValueError):
            raise CommerceForbiddenError("La URL de descarga no es válida.") from None
        if expired:
            raise DownloadExpiredError("La URL de descarga ha expirado.")
        return purchase_id

    @staticmethod
    def _encode(value: bytes) -> str:
        return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")

    @staticmethod
    def _decode(value: str) -> bytes:
        return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
