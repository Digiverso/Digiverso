"""Reglas de dominio para reportes y sanciones (HU-12, FUN-35/36/37)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping

from app.domain.exceptions import CatalogError

CAT_14 = "CAT-14"
CAT_15 = "CAT-15"
CAT_16 = "CAT-16"

ESTADO_ABIERTO = "abierto"
ESTADO_EN_REVISION = "en_revision"
ESTADO_DESESTIMADO = "desestimado"
ESTADO_SANCIONADO = "sancionado"

ESTADOS_REPORTE = (
    ESTADO_ABIERTO,
    ESTADO_EN_REVISION,
    ESTADO_DESESTIMADO,
    ESTADO_SANCIONADO,
)
ESTADOS_ABIERTOS = frozenset({ESTADO_ABIERTO, ESTADO_EN_REVISION})
ESTADOS_RESUELTOS = frozenset({ESTADO_DESESTIMADO, ESTADO_SANCIONADO})

TIPOS_CONTENIDO = ("producto", "resena", "usuario")
MOTIVOS_REPORTE = (
    "derechos_autor",
    "contenido_inapropiado",
    "informacion_falsa",
    "spam",
    "suplantacion",
    "riesgo_seguridad",
    "otro",
)
TIPOS_SANCION = (
    "advertencia",
    "suspension_temporal",
    "suspension_definitiva",
    "retiro_contenido",
)
SANCIONES_QUE_RETIRAN_CONTENIDO = frozenset(
    {"suspension_temporal", "suspension_definitiva", "retiro_contenido"}
)

_TIPOS_CONTENIDO_ALIAS = {
    "producto": "producto",
    "productos": "producto",
    "product": "producto",
    "products": "producto",
    "resena": "resena",
    "reseña": "resena",
    "resenas": "resena",
    "reseñas": "resena",
    "review": "resena",
    "reviews": "resena",
    "usuario": "usuario",
    "usuarios": "usuario",
    "user": "usuario",
    "users": "usuario",
}


class InvalidReportReasonError(CatalogError):
    status_code = 400
    code = CAT_14


class InvalidReportEvidenceError(CatalogError):
    status_code = 400
    code = CAT_14


class InvalidReportContentTypeError(CatalogError):
    status_code = 400
    code = CAT_14


class DuplicateReportError(CatalogError):
    status_code = 409
    code = "REPORTE_DUPLICADO"


class ReportNotFoundError(CatalogError):
    status_code = 404
    code = "REPORTE_NO_ENCONTRADO"


class InvalidResolutionError(CatalogError):
    status_code = 400
    code = "RESOLUCION_INVALIDA"


class ReportAlreadyResolvedError(CatalogError):
    status_code = 409
    code = "REPORTE_RESUELTO"


class InvalidSanctionTypeError(CatalogError):
    status_code = 400
    code = CAT_15


class InvalidSanctionDurationError(CatalogError):
    status_code = 400
    code = CAT_16


class MissingSanctionTargetError(CatalogError):
    status_code = 400
    code = "SANCION_SIN_USUARIO"


@dataclass
class Report:
    id: str
    contenido_id: str
    tipo_contenido: str
    motivo: str
    evidencia: Any
    estado: str
    reportante_id: str
    fecha: datetime
    actualizado_en: datetime
    decision: str | None = None
    observacion: str | None = None
    sancion_id: str | None = None
    reportante_notificado: bool = False


@dataclass
class Sanction:
    id: str
    reporte_id: str
    tipo: str
    duracion_dias: int | None
    usuario_afectado: str
    contenido_id: str
    evidencia: Any
    observacion: str
    fecha: datetime
    apelable: bool = True
    canal_apelacion: str = "soporte@digiverso.local"


def normalizar_tipo_contenido(valor: object) -> str:
    texto = str(valor or "producto").strip().lower()
    tipo = _TIPOS_CONTENIDO_ALIAS.get(texto)
    if tipo is None:
        raise InvalidReportContentTypeError(
            "El tipo de contenido reportado no es válido (CAT-14).",
            details={"codigo": CAT_14, "tipoContenido": texto, "permitidos": list(TIPOS_CONTENIDO)},
        )
    return tipo


def normalizar_motivo(valor: object) -> str:
    motivo = str(valor or "").strip().lower()
    if motivo not in MOTIVOS_REPORTE:
        raise InvalidReportReasonError(
            "El motivo del reporte no está permitido por CAT-14.",
            details={
                "codigo": CAT_14,
                "motivo": motivo,
                "motivosPermitidos": list(MOTIVOS_REPORTE),
            },
        )
    return motivo


def normalizar_evidencia(valor: object) -> Any:
    if isinstance(valor, str):
        evidencia: Any = valor.strip()
        valida = bool(evidencia)
    elif isinstance(valor, Mapping):
        evidencia = dict(valor)
        valida = bool(evidencia)
    elif isinstance(valor, (list, tuple)):
        evidencia = list(valor)
        valida = bool(evidencia)
    else:
        evidencia = valor
        valida = False
    if not valida:
        raise InvalidReportEvidenceError(
            "El reporte exige evidencia (CAT-14).",
            details={"codigo": CAT_14, "campo": "evidencia"},
        )
    return evidencia


def normalizar_decision(valor: object) -> str:
    decision = str(valor or "").strip().lower()
    if decision in {"desestimar", "desestimada", "desestima"}:
        return "desestimada"
    if decision in {"sancionar", "sancionada", "sancion"}:
        return "sancionada"
    raise InvalidResolutionError(
        "La decisión debe ser desestimar o sancionar.",
        details={"decision": decision, "permitidas": ["desestimada", "sancionada"]},
    )


def normalizar_tipo_sancion(valor: object) -> str:
    tipo = str(valor or "").strip().lower()
    if tipo not in TIPOS_SANCION:
        raise InvalidSanctionTypeError(
            "El tipo de sanción no está permitido por CAT-15.",
            details={
                "codigo": CAT_15,
                "tipo": tipo,
                "tiposPermitidos": list(TIPOS_SANCION),
            },
        )
    return tipo


def normalizar_duracion_sancion(
    tipo: str, valor: object, *, maximo_dias: int
) -> int | None:
    if tipo != "suspension_temporal":
        return None
    if isinstance(valor, bool):
        valor = None
    try:
        duracion = int(valor) if valor is not None else None
    except (TypeError, ValueError):
        duracion = None
    if duracion is None or duracion < 1 or duracion > maximo_dias:
        raise InvalidSanctionDurationError(
            f"La suspensión temporal exige una duración entre 1 y {maximo_dias} días (CAT-16).",
            details={
                "codigo": CAT_16,
                "duracionDias": valor,
                "maximoDias": maximo_dias,
            },
        )
    return duracion


def validar_estado_reporte(valor: object | None) -> str | None:
    if valor is None or str(valor).strip() == "":
        return None
    estado = str(valor).strip().lower()
    if estado not in ESTADOS_REPORTE:
        raise InvalidResolutionError(
            "El estado del reporte no es válido.",
            details={"estado": estado, "permitidos": list(ESTADOS_REPORTE)},
        )
    return estado
