"""Pruebas Playwright de ventas, comisiones y liquidaciones (HU-16)."""

from __future__ import annotations

import csv
import html
import io
import json
import sqlite3
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.domain.exceptions import CommerceConflictError
from app.services.commerce import CommerceService
from tests.conftest import PASSWORD, extraer_token, payload_registro

COMMERCE_URL = "/api/v2/commerce"
PRODUCTS_URL = "/api/v1/catalog/products"


def _json(response) -> dict[str, Any]:
    return response.json()


def _crear_productor(
    client: TestClient,
    email_gateway,
    *,
    correo: str = "productor@example.com",
) -> tuple[str, dict[str, str]]:
    registration = client.post(
        "/api/v1/auth/register", json=payload_registro(correo=correo)
    )
    assert registration.status_code == 201
    producer_id = registration.json()["data"]["userId"]
    verified = client.post(
        "/api/v1/auth/email/verify",
        json={"token": extraer_token(email_gateway)},
    )
    assert verified.status_code == 200
    login = client.post(
        "/api/v1/auth/login",
        json={"correo": correo, "password": PASSWORD},
    )
    assert login.status_code == 200
    return producer_id, {
        "Authorization": f"Bearer {login.json()['data']['accessToken']}"
    }


def _crear_producto(client: TestClient, producer_id: str) -> str:
    category = client.post(
        "/api/v1/catalog/categories", json={"nombre": "Arte de venta"}
    )
    assert category.status_code == 201
    product = client.post(
        PRODUCTS_URL,
        headers={
            "X-Actor-Id": producer_id,
            "X-Actor-Roles": "productor",
        },
        json={
            "nombre": "Pack de ilustraciones",
            "descripcion": "Producto digital para probar ventas y liquidaciones.",
            "precio": 45000,
            "moneda": "COP",
            "categorias": [category.json()["data"]["id"]],
            "medios": [{"tipo": "imagen", "url": "https://cdn.test/venta.webp"}],
        },
    )
    assert product.status_code == 201
    return product.json()["data"]["id"]


def _crear_orden_pagada(
    commerce_service: CommerceService,
    product_id: str,
    *,
    buyer_id: str,
    pagada: bool = True,
) -> dict[str, Any]:
    purchase = commerce_service.create_purchase(
        product_id,
        buyer_id=buyer_id,
        estado_pago="pendiente",
    )
    return (
        commerce_service.confirm_payment(purchase["id"])
        if pagada
        else purchase
    )


def _capturar(page, name: str, title: str, status: int, data: object) -> None:
    directory = Path(__file__).resolve().parents[1] / "artifacts" / "evidence" / "hu16"
    directory.mkdir(parents=True, exist_ok=True)
    safe_data = html.escape(json.dumps(data, ensure_ascii=False, indent=2))
    page.set_content(
        "<!doctype html><html lang='es'><meta charset='utf-8'>"
        "<title>HU-16 - evidencia Playwright</title>"
        "<style>body{font:16px Segoe UI,sans-serif;background:#f4f6fb;color:#17233c;"
        "margin:40px}main{max-width:950px;margin:auto;background:white;padding:28px;"
        "border-radius:12px;box-shadow:0 6px 24px #17233c22}h1{font-size:24px}"
        ".status{color:#087443;font-weight:700}pre{white-space:pre-wrap;"
        "background:#f4f6fb;padding:18px;border-radius:8px}</style>"
        f"<main><h1>{html.escape(title)}</h1><p class='status'>HTTP {status}</p>"
        f"<pre>{safe_data}</pre></main></html>"
    )
    page.screenshot(path=str(directory / name), full_page=True)


def test_pago_registra_venta_15_85_y_notifica_al_productor(
    client: TestClient,
    email_gateway,
    playwright_api,
    page,
    commerce_service: CommerceService,
    category_settings: Settings,
):
    producer_id, producer_auth = _crear_productor(client, email_gateway)
    product_id = _crear_producto(client, producer_id)
    producer_headers = {
        "X-Actor-Id": producer_id,
        "X-Actor-Roles": "productor",
    }
    pending = _crear_orden_pagada(
        commerce_service, product_id, buyer_id="usr_comprador", pagada=False
    )

    with pytest.raises(CommerceConflictError):
        commerce_service.record_sale(pending["id"])
    no_sales = playwright_api.get(
        f"{COMMERCE_URL}/producer/sales", headers=producer_headers
    )
    assert no_sales.status == 200
    assert _json(no_sales)["data"]["items"] == []

    paid = commerce_service.confirm_payment(pending["id"])
    sale_response = playwright_api.get(
        f"{COMMERCE_URL}/producer/sales", headers=producer_headers
    )
    assert sale_response.status == 200
    sales = _json(sale_response)["data"]
    assert sales["total"] == 1
    assert sales["totalMonto"] == 45000
    assert sales["totalComision"] == 6750
    assert sales["totalNeto"] == 38250
    sale = sales["items"][0]
    assert sale["ordenId"] == pending["id"]
    assert sale["productoId"] == product_id
    assert sale["monto"] == 45000
    assert sale["comision"] == 6750
    assert sale["neto"] == 38250
    assert sale["moneda"] == "COP"
    assert sale["fecha"]
    # A repeated paid event is idempotent and does not duplicate sale or inbox notice.
    commerce_service.confirm_payment(pending["id"])
    assert commerce_service.repository.list_sales(
        producer_id, offset=0, limit=20, order="fecha_desc"
    )["total"] == 1
    inbox = playwright_api.get(
        "/api/v1/users/me/notifications", headers=producer_auth
    )
    assert inbox.status == 200
    sale_notices = [
        item
        for item in _json(inbox)["data"]["items"]
        if item["tipo"] == "nueva_venta"
    ]
    assert len(sale_notices) == 1
    assert "38250 COP" in sale_notices[0]["mensaje"]
    assert "Pack de ilustraciones" in sale_notices[0]["mensaje"]

    with commerce_service.repository.database.connection() as connection:
        with pytest.raises(sqlite3.IntegrityError, match="inmutables"):
            connection.execute(
                "UPDATE ventas SET neto = 0 WHERE id = ?", (sale["ventaId"],)
            )

    forbidden = playwright_api.get(
        f"{COMMERCE_URL}/producer/sales",
        headers={"X-Actor-Id": "usr_visitante", "X-Actor-Roles": "consumidor"},
    )
    assert forbidden.status == 403
    _capturar(
        page,
        "HU16_ventas_notificacion.png",
        "HU-16 · Comisión 15/85 y aviso de nueva venta",
        sale_response.status,
        {
            "venta": sale,
            "totalNeto": sales["totalNeto"],
            "notificacion": sale_notices[0],
        },
    )


def test_liquidacion_respeta_espera_minimo_y_exporta_csv(
    client: TestClient,
    email_gateway,
    playwright_api,
    page,
    commerce_service: CommerceService,
    category_settings: Settings,
    clock: dict[str, Any],
):
    producer_id, _ = _crear_productor(
        client, email_gateway, correo="productor-payout@example.com"
    )
    product_id = _crear_producto(client, producer_id)
    producer_headers = {
        "X-Actor-Id": producer_id,
        "X-Actor-Roles": "productor",
    }

    _crear_orden_pagada(
        commerce_service, product_id, buyer_id="usr_comprador"
    )
    early_result = commerce_service.generate_due_payouts(
        now=clock["now"] + timedelta(days=category_settings.commerce_payout_delay_days - 1)
    )
    assert early_result["generadas"] == []

    below_minimum = commerce_service.generate_due_payouts(
        now=clock["now"] + timedelta(days=category_settings.commerce_payout_delay_days)
    )
    assert below_minimum["generadas"] == []
    assert below_minimum["porDebajoDelMinimo"] == {producer_id: 38250}
    empty_payouts = playwright_api.get(
        f"{COMMERCE_URL}/producer/payouts", headers=producer_headers
    )
    assert empty_payouts.status == 200
    assert _json(empty_payouts)["data"]["total"] == 0

    for _ in range(5):
        _crear_orden_pagada(
            commerce_service, product_id, buyer_id="usr_comprador"
        )
    generated = commerce_service.generate_due_payouts(
        now=clock["now"] + timedelta(days=category_settings.commerce_payout_delay_days)
    )
    assert len(generated["generadas"]) == 1
    payout = generated["generadas"][0]
    assert payout["total"] == 229500
    assert payout["estado"] == "pendiente"
    assert payout["productorId"] == producer_id

    payouts = playwright_api.get(
        f"{COMMERCE_URL}/producer/payouts?pagina=1&tamanioPagina=10",
        headers=producer_headers,
    )
    assert payouts.status == 200
    payout_data = _json(payouts)["data"]
    assert payout_data["total"] == 1
    assert payout_data["items"][0]["payoutId"] == payout["payoutId"]
    assert payout_data["items"][0]["periodo"]["desde"]
    assert payout_data["items"][0]["periodo"]["hasta"]

    sales_csv = playwright_api.get(
        f"{COMMERCE_URL}/producer/sales/export.csv", headers=producer_headers
    )
    payout_csv = playwright_api.get(
        f"{COMMERCE_URL}/producer/payouts/export.csv", headers=producer_headers
    )
    assert sales_csv.status == payout_csv.status == 200
    assert "text/csv" in sales_csv.headers["content-type"]
    sale_rows = list(csv.reader(io.StringIO(sales_csv.text())))
    payout_rows = list(csv.reader(io.StringIO(payout_csv.text())))
    assert len(sale_rows) == 7
    assert sale_rows[0][:3] == ["ventaId", "ordenId", "productoId"]
    assert len(payout_rows) == 2
    assert payout_rows[1][3] == "229500"

    _capturar(
        page,
        "HU16_liquidaciones_minimo_csv.png",
        "HU-16 · Mínimo, período de espera y liquidación",
        payouts.status,
        {
            "diasCOM10": category_settings.commerce_payout_delay_days,
            "minimoCOM11": category_settings.commerce_minimum_payout,
            "antesDelMinimo": below_minimum,
            "liquidacion": payout,
            "filasVentasCSV": len(sale_rows) - 1,
        },
    )

