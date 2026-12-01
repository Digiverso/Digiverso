"""Reglas de reseñas y calificaciones (HU-18)."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import datetime

from app.domain.exceptions import InvalidRatingError, InvalidReviewTextError

CALIFICACION_MINIMA = 1
CALIFICACION_MAXIMA = 5
TEXTO_MINIMO = 10
TEXTO_MAXIMO = 1000

_BLOQUES = re.compile(r"<\s*(script|style)\b[^>]*>.*?<\s*/\s*\1\s*>", re.I | re.S)
_ETIQUETAS = re.compile(r"<[^>]*>")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_ESPACIOS = re.compile(r"\s+")


@dataclass(frozen=True)
class Review:
    id: str
    product_id: str
    user_id: str
    calificacion: int
    texto: str
    fecha: datetime
    visible: bool = True


@dataclass(frozen=True)
class Rating:
    promedio: float
    total: int
    distribucion: dict[int, int]


def sanitizar_texto(texto: str) -> str:
    limpio = html.unescape(texto or "")
    for _ in range(2):
        limpio = _BLOQUES.sub(" ", limpio)
        limpio = _ETIQUETAS.sub("", limpio)
        limpio = html.unescape(limpio)
    limpio = _CONTROL.sub("", limpio)
    return _ESPACIOS.sub(" ", limpio).strip()


def validar_calificacion(
    calificacion: object, *, minimo: int = 1, maximo: int = 5
) -> int:
    if isinstance(calificacion, bool) or not isinstance(calificacion, int):
        raise InvalidRatingError(
            "La calificación debe ser un entero entre 1 y 5 (COMU-01).",
            details={"regla": "COMU-01", "minimo": minimo, "maximo": maximo},
        )
    if not minimo <= calificacion <= maximo:
        raise InvalidRatingError(
            "La calificación debe estar entre 1 y 5 (COMU-01).",
            details={
                "regla": "COMU-01",
                "minimo": minimo,
                "maximo": maximo,
                "recibido": calificacion,
            },
        )
    return calificacion


def validar_texto(texto: object, *, minimo: int = 10, maximo: int = 1000) -> str:
    if not isinstance(texto, str):
        raise InvalidReviewTextError(
            "El texto de la reseña es obligatorio.",
            details={"regla": "COMU-02", "minimo": minimo, "maximo": maximo},
        )
    limpio = sanitizar_texto(texto)
    if not minimo <= len(limpio) <= maximo:
        raise InvalidReviewTextError(
            f"El texto debe tener entre {minimo} y {maximo} caracteres (COMU-02).",
            details={
                "regla": "COMU-02",
                "minimo": minimo,
                "maximo": maximo,
                "longitud": len(limpio),
            },
        )
    return limpio


def rating_desde_conteo(
    conteo: dict[int, int], *, minimo: int = 1, maximo: int = 5
) -> Rating:
    distribucion = {
        valor: int(conteo.get(valor, 0)) for valor in range(minimo, maximo + 1)
    }
    total = sum(distribucion.values())
    if total == 0:
        return Rating(0.0, 0, distribucion)
    suma = sum(valor * cantidad for valor, cantidad in distribucion.items())
    return Rating(round(suma / total, 2), total, distribucion)
