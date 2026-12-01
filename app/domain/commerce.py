"""Modelo de dominio de órdenes y pagos (HU-14)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

ESTADO_PENDIENTE = "pendiente"
ESTADO_PAGADA = "pagada"
ESTADO_CANCELADA = "cancelada"
ESTADO_VENCIDA = "vencida"

EVENTO_ORDEN_PAGADA = "order.paid"
EVENTO_ORDEN_CANCELADA = "order.cancelled"


@dataclass(frozen=True)
class Order:
    id: str
    product_id: str
    buyer_id: str
    precio: int
    comision: int
    neto_productor: int
    moneda: str
    estado: str
    fecha_creacion: datetime
    expira_en: datetime
    referencia_pago: str | None = None
    idempotency_key: str | None = None
    fecha_pago: datetime | None = None
    licencia_id: str | None = None
    fecha_cancelacion: datetime | None = None
    monto_pagado: int | None = None

    def vencida(self, ahora: datetime) -> bool:
        return self.estado == ESTADO_PENDIENTE and self.expira_en <= ahora

    def to_data(self) -> dict[str, Any]:
        datos: dict[str, Any] = {
            "id": self.id,
            "productId": self.product_id,
            "compradorId": self.buyer_id,
            "precio": self.precio,
            "comision": self.comision,
            "netoProductor": self.neto_productor,
            "moneda": self.moneda,
            "estado": self.estado,
            "fechaCreacion": _iso(self.fecha_creacion),
            "fechaExpiracion": _iso(self.expira_en),
            "referenciaPago": self.referencia_pago,
        }
        if self.fecha_pago is not None:
            datos["fechaPago"] = _iso(self.fecha_pago)
        if self.licencia_id is not None:
            datos["licenciaId"] = self.licencia_id
        if self.fecha_cancelacion is not None:
            datos["fechaCancelacion"] = _iso(self.fecha_cancelacion)
        return datos


def _iso(valor: datetime) -> str:
    return valor.isoformat().replace("+00:00", "Z")
