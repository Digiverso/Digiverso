"""Esquemas HTTP de órdenes y pagos (HU-14)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.domain.commerce import ESTADO_PAGADA


class CreateOrderRequest(BaseModel):
    model_config = ConfigDict(
        extra="ignore",
        populate_by_name=True,
        json_schema_extra={"example": {"productId": "prod_001"}},
    )

    productId: str = Field(min_length=1, description="Identificador del producto")
    compradorId: str | None = Field(
        default=None, description="Se ignora; el comprador surge del actor autenticado"
    )
    userId: str | None = Field(default=None, description="Alias rechazado de compradorId")


class OrderData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    productId: str
    compradorId: str
    precio: int
    comision: int
    netoProductor: int
    moneda: str
    estado: str
    fechaCreacion: str
    fechaExpiracion: str
    referenciaPago: str | None = None
    fechaPago: str | None = None
    licenciaId: str | None = None
    fechaCancelacion: str | None = None


class CheckoutData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    ordenId: str
    referencia: str
    url: str
    estado: str
    expiraEn: str
    idempotente: bool = False


class WebhookRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "ordenId": "ord_001",
                "referencia": "pay_001",
                "monto": 45000,
                "estado": "aprobado",
                "eventoId": "evt_001",
            }
        },
    )

    ordenId: str = Field(min_length=1)
    referencia: str = Field(min_length=1)
    monto: int = Field(gt=0)
    estado: str = Field(min_length=1)
    eventoId: str = Field(min_length=1)


class ConfirmationData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    ordenId: str
    estado: str = ESTADO_PAGADA
    licenciaId: str
    fechaPago: str
    referencia: str
    monto: int
    idempotente: bool = False


class CancelData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    estado: str
    fechaCancelacion: str
    reservaLiberada: bool = True
