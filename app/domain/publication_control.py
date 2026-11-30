from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from app.domain.exceptions import CatalogError, ForbiddenError

CHECKLIST_CAMPOS = ("autoria", "edad", "derechos", "contenido", "funciones")
POLITICAS_APLICABLES = ("CAT-01", "CAT-03", "CAT-09", "CAT-11", "CAT-12", "CAT-13", "AUT-10")


class ReviewChecklistIncompleteError(CatalogError):
    status_code = 400
    code = "CAT-14"


class RejectionReasonRequiredError(CatalogError):
    status_code = 400
    code = "CAT-14"


class SelfReviewForbiddenError(ForbiddenError):
    code = "SEPARACION_DE_FUNCIONES"


@dataclass(frozen=True)
class ReviewChecklist:
    autoria: bool = False
    edad: bool = False
    derechos: bool = False
    contenido: bool = False
    funciones: bool = False

    @classmethod
    def from_mapping(cls, valores: Mapping[str, Any]) -> ReviewChecklist:
        faltantes = [campo for campo in CHECKLIST_CAMPOS if not valores.get(campo)]
        if faltantes:
            raise ReviewChecklistIncompleteError(
                "El checklist de revisión debe estar completo (CAT-14).",
                details={"codigo": "CAT-14", "camposFaltantes": faltantes},
            )
        return cls(**{campo: True for campo in CHECKLIST_CAMPOS})

    def as_dict(self) -> dict[str, bool]:
        return {campo: getattr(self, campo) for campo in CHECKLIST_CAMPOS}


def validar_rechazo(motivo: str | None, observacion: str | None) -> tuple[str, str]:
    motivo_limpio = str(motivo or "").strip()
    observacion_limpia = str(observacion or "").strip()
    faltantes: list[str] = []
    if not motivo_limpio:
        faltantes.append("motivo")
    if not observacion_limpia:
        faltantes.append("observacion")
    if faltantes:
        raise RejectionReasonRequiredError(
            "El rechazo exige motivo CAT-14 y observación.",
            details={"codigo": "CAT-14", "camposFaltantes": faltantes},
        )
    return motivo_limpio, observacion_limpia
