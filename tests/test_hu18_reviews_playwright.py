"""Pruebas Playwright de reseñas y calificaciones (HU-18)."""

from __future__ import annotations

import html
import json
from dataclasses import is_dataclass, replace
from pathlib import Path
from typing import Any, Callable

from fastapi.testclient import TestClient

from app.services.commerce import CommerceService
from app.services.reviews import ReviewService

REVIEWS_URL = "/api/v2/community/products"
BUYER_HEADERS = {"X-Actor-Id": "usr_comprador", "X-Actor-Roles": "consumidor"}
SECOND_BUYER_HEADERS = {
    "X-Actor-Id": "usr_comprador_2",
    "X-Actor-Roles": "consumidor",
}
PRODUCER_HEADERS = {"X-Actor-Id": "usr_productor", "X-Actor-Roles": "productor"}


class SettingsView:
    """Vista de configuración usada para cubrir el conflicto de settings anidados."""

    def __init__(self, base: object) -> None:
        self._base = base

    def __getattr__(self, name: str) -> Any:
        return getattr(self._base, name)


def _base_settings(settings: object):
    seen: set[int] = set()
    while not is_dataclass(settings):
        if id(settings) in seen:
            raise TypeError("La vista de configuración contiene un ciclo.")
        seen.add(id(settings))
        base = getattr(settings, "_base", None)
        if base is None or base is settings:
            raise TypeError("No se encontró la configuración base.")
        settings = base
    return settings


def _capture(page, name: str, title: str, status: int, data: object) -> None:
    directory = (
        Path(__file__).resolve().parents[1]
        / "artifacts"
        / "evidence"
        / "hu18"
    )
    directory.mkdir(parents=True, exist_ok=True)
    safe_data = html.escape(json.dumps(data, ensure_ascii=False, indent=2))
    page.set_content(
        "<!doctype html><html lang='es'><meta charset='utf-8'>"
        "<title>HU-18 - evidencia Playwright</title>"
        "<style>body{font:16px Segoe UI,sans-serif;background:#f4f6fb;color:#17233c;"
        "margin:40px}main{max-width:950px;margin:auto;background:white;padding:28px;"
        "border-radius:12px;box-shadow:0 6px 24px #17233c22}h1{font-size:24px}"
        ".status{color:#087443;font-weight:700}pre{white-space:pre-wrap;"
        "background:#f4f6fb;padding:18px;border-radius:8px}</style>"
        f"<main><h1>{html.escape(title)}</h1><p class='status'>HTTP {status}</p>"
        f"<pre>{safe_data}</pre></main></html>"
    )
    page.screenshot(path=str(directory / name), full_page=True)


def _create_product(
    create_product: Callable[..., Any], *, nombre: str = "Pack de ilustraciones"
) -> str:
    response = create_product(headers=PRODUCER_HEADERS, nombre=nombre)
    assert response.status_code == 201
    return response.json()["data"]["id"]


def _buy_product(
    commerce_service: CommerceService, product_id: str, buyer_id: str
) -> None:
    purchase = commerce_service.create_purchase(
        product_id, buyer_id=buyer_id, estado_pago="pendiente"
    )
    commerce_service.confirm_payment(purchase["id"])


def test_publicar_resena_actualiza_promedio_y_publica_evento(
    client: TestClient,
    create_product: Callable[..., Any],
    commerce_service: CommerceService,
    playwright_api,
    page,
    event_bus,
):
    product_id = _create_product(create_product)
    _buy_product(commerce_service, product_id, "usr_comprador")

    response = playwright_api.post(
        f"{REVIEWS_URL}/{product_id}/reviews",
        headers=BUYER_HEADERS,
        data={
            "calificacion": 5,
            "texto": "<p>Excelente <b>calidad</b> y entrega inmediata.</p>",
        },
    )
    assert response.status == 201
    body = response.json()
    assert body["success"] is True
    assert body["message"] == "Reseña publicada correctamente."
    review = body["data"]
    assert review["id"].startswith("rev_")
    assert review["productId"] == product_id
    assert review["userId"] == "usr_comprador"
    assert review["calificacion"] == 5
    assert review["texto"] == "Excelente calidad y entrega inmediata."
    assert review["fecha"].endswith(("+00:00", "Z"))

    rating_response = playwright_api.get(f"{REVIEWS_URL}/{product_id}/rating")
    assert rating_response.status == 200
    rating = rating_response.json()["data"]
    assert rating == {
        "promedio": 5.0,
        "total": 1,
        "distribucion": {"1": 0, "2": 0, "3": 0, "4": 0, "5": 1},
    }
    updated_product = client.app.state.product_service.repository.get(product_id)
    assert updated_product.calificacion == 5.0
    events = event_bus.events("review.created")
    assert len(events) == 1
    assert events[0]["payload"]["id"] == review["id"]
    assert events[0]["payload"]["total"] == 1

    _capture(
        page,
        "HU18_resena_y_promedio.png",
        "HU-18 · Reseña verificada y promedio actualizado",
        response.status,
        {"resena": review, "calificacion": rating, "evento": events[0]},
    )


def test_control_de_compra_duplicado_y_validaciones(
    client: TestClient,
    create_product: Callable[..., Any],
    commerce_service: CommerceService,
    playwright_api,
    page,
):
    product_id = _create_product(create_product)

    no_purchase = playwright_api.post(
        f"{REVIEWS_URL}/{product_id}/reviews",
        headers=BUYER_HEADERS,
        data={"calificacion": 5, "texto": "Excelente calidad del producto."},
    )
    assert no_purchase.status == 403
    assert no_purchase.json()["data"]["codigo"] == "REVIEW_PURCHASE_REQUIRED"

    _buy_product(commerce_service, product_id, "usr_comprador")
    invalid_rating = playwright_api.post(
        f"{REVIEWS_URL}/{product_id}/reviews",
        headers=BUYER_HEADERS,
        data={"calificacion": 6, "texto": "Excelente calidad del producto."},
    )
    assert invalid_rating.status == 400
    assert invalid_rating.json()["data"]["regla"] == "COMU-01"
    invalid_text = playwright_api.post(
        f"{REVIEWS_URL}/{product_id}/reviews",
        headers=BUYER_HEADERS,
        data={"calificacion": 5, "texto": "corto"},
    )
    assert invalid_text.status == 400
    assert invalid_text.json()["data"]["regla"] == "COMU-02"

    first = playwright_api.post(
        f"{REVIEWS_URL}/{product_id}/reviews",
        headers=BUYER_HEADERS,
        data={"calificacion": 4, "texto": "Entrega rápida y buen material."},
    )
    duplicate = playwright_api.post(
        f"{REVIEWS_URL}/{product_id}/reviews",
        headers=BUYER_HEADERS,
        data={"calificacion": 5, "texto": "Otra opinión del mismo comprador."},
    )
    assert first.status == 201
    assert duplicate.status == 409
    assert duplicate.json()["data"]["codigo"] == "REVIEW_DUPLICATE"

    _capture(
        page,
        "HU18_validaciones_y_permisos.png",
        "HU-18 · Compra, duplicados y validaciones",
        duplicate.status,
        {
            "sinCompra": no_purchase.json(),
            "calificacionInvalida": invalid_rating.json(),
            "textoInvalido": invalid_text.json(),
            "duplicada": duplicate.json(),
        },
    )


def test_consultar_resenas_visibles_paginadas_y_distribucion(
    client: TestClient,
    create_product: Callable[..., Any],
    commerce_service: CommerceService,
    playwright_api,
):
    product_id = _create_product(create_product)
    _buy_product(commerce_service, product_id, "usr_comprador")
    _buy_product(commerce_service, product_id, "usr_comprador_2")

    first = playwright_api.post(
        f"{REVIEWS_URL}/{product_id}/reviews",
        headers=BUYER_HEADERS,
        data={"calificacion": 5, "texto": "Excelente calidad y entrega."},
    )
    second = playwright_api.post(
        f"{REVIEWS_URL}/{product_id}/reviews",
        headers=SECOND_BUYER_HEADERS,
        data={"calificacion": 3, "texto": "Buena calidad, entrega mejorable."},
    )
    assert first.status == second.status == 201

    reviews = playwright_api.get(
        f"{REVIEWS_URL}/{product_id}/reviews?pagina=1&tamanioPagina=1"
    )
    assert reviews.status == 200
    page_data = reviews.json()["data"]
    assert page_data["total"] == 2
    assert page_data["pagina"] == 1
    assert page_data["tamanioPagina"] == 1
    assert len(page_data["items"]) == 1

    rating = playwright_api.get(f"{REVIEWS_URL}/{product_id}/rating")
    assert rating.status == 200
    assert rating.json()["data"] == {
        "promedio": 4.0,
        "total": 2,
        "distribucion": {"1": 0, "2": 0, "3": 1, "4": 0, "5": 1},
    }

    review_id = first.json()["data"]["id"]
    client.app.state.review_service.hide_review(product_id, review_id)
    visible = playwright_api.get(f"{REVIEWS_URL}/{product_id}/reviews")
    updated_rating = playwright_api.get(f"{REVIEWS_URL}/{product_id}/rating")
    assert visible.status == updated_rating.status == 200
    assert visible.json()["data"]["total"] == 1
    assert updated_rating.json()["data"]["promedio"] == 3.0


def test_parametros_opcionales_y_settings_agrupados(
    client: TestClient,
    create_product: Callable[..., Any],
    playwright_api,
    review_service: ReviewService,
):
    product_id = _create_product(create_product)
    nested_settings = SettingsView(SettingsView(review_service.settings))
    base_settings = _base_settings(nested_settings)
    review_service.settings = replace(
        base_settings,
        community_require_purchase=False,
        community_unique_review=False,
    )

    first = playwright_api.post(
        f"{REVIEWS_URL}/{product_id}/reviews",
        headers=BUYER_HEADERS,
        data={"calificacion": 4, "texto": "Una reseña válida sin compra."},
    )
    second = playwright_api.post(
        f"{REVIEWS_URL}/{product_id}/reviews",
        headers=BUYER_HEADERS,
        data={"calificacion": 3, "texto": "Otra reseña válida sin compra."},
    )
    assert first.status == second.status == 201
    assert playwright_api.get(
        f"{REVIEWS_URL}/{product_id}/rating"
    ).json()["data"]["total"] == 2
