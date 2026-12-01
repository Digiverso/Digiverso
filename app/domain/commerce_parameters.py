"""Definition and validation of commerce parameters (HU-17)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Literal

from app.domain.exceptions import InvalidCommerceParameterError

COMMERCE_MODULE: Final = "comercio"
COMMERCE_PARAMETERS_ENTITY: Final = "parametros_comercio"
COMMERCE_PARAMETERS_WRITE_SCOPE: Final = "admin.commerce.parameters.write"

COMMISSION = "COM-01"
PRODUCER_NET = "COM-02"
CURRENCY = "COM-03"
DOWNLOAD_TTL_MINUTES = "COM-08"
MAX_DOWNLOADS = "COM-09"
PAYOUT_DELAY_DAYS = "COM-10"
MINIMUM_PAYOUT = "COM-11"


@dataclass(frozen=True)
class CommerceParameterValidation:
    tipo: Literal["entero", "moneda"]
    minimo: int | None = None
    maximo: int | None = None
    valores_permitidos: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "tipo": self.tipo,
            "minimo": self.minimo,
            "maximo": self.maximo,
            "requerido": True,
        }
        if self.valores_permitidos:
            data["valoresPermitidos"] = list(self.valores_permitidos)
        return data


@dataclass(frozen=True)
class CommerceParameterDefinition:
    codigo: str
    nombre: str
    descripcion: str
    valor_default: int | str
    validacion: CommerceParameterValidation

    def validar_valor(self, valor: Any) -> None:
        validation = self.validacion
        if validation.tipo == "entero":
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise InvalidCommerceParameterError(
                    f"El parámetro {self.codigo} debe ser un número entero.",
                    details={
                        "errores": [
                            {
                                "codigo": self.codigo,
                                "valor": valor,
                                "motivo": "tipo_invalido",
                                "esperado": validation.tipo,
                            }
                        ]
                    },
                )
            if (
                (validation.minimo is not None and valor < validation.minimo)
                or (validation.maximo is not None and valor > validation.maximo)
            ):
                raise InvalidCommerceParameterError(
                    f"El parámetro {self.codigo} está fuera del rango permitido.",
                    details={
                        "errores": [
                            {
                                "codigo": self.codigo,
                                "valor": valor,
                                "motivo": "fuera_de_rango",
                                "minimo": validation.minimo,
                                "maximo": validation.maximo,
                            }
                        ]
                    },
                )
            return
        if (
            not isinstance(valor, str)
            or valor not in validation.valores_permitidos
        ):
            raise InvalidCommerceParameterError(
                f"El parámetro {self.codigo} debe ser una moneda permitida.",
                details={
                    "errores": [
                        {
                            "codigo": self.codigo,
                            "valor": valor,
                            "motivo": "valor_no_permitido",
                            "valoresPermitidos": list(validation.valores_permitidos),
                        }
                    ]
                },
            )

    def as_dict(self, valor: int | str) -> dict[str, Any]:
        return {
            "codigo": self.codigo,
            "nombre": self.nombre,
            "descripcion": self.descripcion,
            "modulo": COMMERCE_MODULE,
            "valor": valor,
            "tipo": self.validacion.tipo,
            "validacion": self.validacion.as_dict(),
        }


COMMERCE_PARAMETER_DEFINITIONS: tuple[CommerceParameterDefinition, ...] = (
    CommerceParameterDefinition(
        COMMISSION,
        "Comisión de la plataforma",
        "Porcentaje retenido por cada venta.",
        15,
        CommerceParameterValidation("entero", minimo=0, maximo=100),
    ),
    CommerceParameterDefinition(
        PRODUCER_NET,
        "Neto del productor",
        "Porcentaje del monto bruto pagado al productor.",
        85,
        CommerceParameterValidation("entero", minimo=0, maximo=100),
    ),
    CommerceParameterDefinition(
        CURRENCY,
        "Moneda comercial",
        "Moneda ISO soportada por el catálogo actual.",
        "COP",
        CommerceParameterValidation("moneda", valores_permitidos=("COP",)),
    ),
    CommerceParameterDefinition(
        DOWNLOAD_TTL_MINUTES,
        "Vigencia de URL de descarga",
        "Minutos antes de que expire una URL firmada.",
        300,
        CommerceParameterValidation("entero", minimo=1, maximo=1440),
    ),
    CommerceParameterDefinition(
        MAX_DOWNLOADS,
        "Límite de descargas",
        "Cantidad máxima de descargas autorizadas por compra.",
        10,
        CommerceParameterValidation("entero", minimo=1, maximo=100),
    ),
    CommerceParameterDefinition(
        PAYOUT_DELAY_DAYS,
        "Espera de liquidación",
        "Días que deben transcurrir antes de liquidar una venta.",
        7,
        CommerceParameterValidation("entero", minimo=1, maximo=90),
    ),
    CommerceParameterDefinition(
        MINIMUM_PAYOUT,
        "Mínimo de liquidación",
        "Saldo mínimo requerido para generar una liquidación en COP.",
        200000,
        CommerceParameterValidation("entero", minimo=1, maximo=100000000),
    ),
)

COMMERCE_DEFINITIONS_BY_CODE: Final = {
    definition.codigo: definition for definition in COMMERCE_PARAMETER_DEFINITIONS
}


@dataclass(frozen=True)
class CommerceParameterVersion:
    version: int
    vigente_desde: datetime
    valores: dict[str, int | str]
    anteriores: dict[str, int | str]
    actor_id: str
    actor_roles: tuple[str, ...]
    motivo: str = ""


@dataclass(frozen=True)
class CommerceParameterSnapshot:
    version: int
    vigente_desde: datetime
    valores: dict[str, int | str]

