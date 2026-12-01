"""Pruebas Playwright de parametrización comercial (HU-17)."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.services.commerce import CommerceService

PARAMETERS_URL = "/api/v1/admin/commerce/parameters"
PRODUCER_HEADERS = {"X-Actor-Id": "usr_productor", "X-Actor-Roles": "productor"}
COMMERCE_SCOPE_HEADERS = {
    "X-Actor-Id": "usr_comercio",
    "X-Actor-Roles": "administrador,admin.commerce.parameters.write",
}


def _capture(page, name: str, title: str, status: int, data: object) -> None:
    directory = (
        Path(__file__).resolve().parents[1]
        / "artifacts"
        / "evidence"
        / "hu17"
    )
    directory.mkdir(parents=True, exist_ok=True)
    safe_data = html.escape(json.dumps(data, ensure_ascii=False, indent=2))
    page.set_content(
        "<!doctype html><html lang='es'><meta charset='utf-8'>"
        "<title>HU-17 - evidencia Playwright</title>"
        "<style>body{font:16px Segoe UI,sans-serif;background:#f4f6fb;color:#17233c;"
        "margin:40px}main{max-width:950px;margin:auto;background:white;padding:28px;"
        "border-radius:12px;box-shadow:0 6px 24px #17233c22}h1{font-size:24px}"
        ".status{color:#087443;font-weight:700}pre{white-space:pre-wrap;"
        "background:#f4f6fb;padding:18px;border-radius:8px}</style>"
        f"<main><h1>{html.escape(title)}</h1><p class='status'>HTTP {status}</p>"
        f"<pre>{safe_data}</pre></main></html>"
    )
    page.screenshot(path=str(directory / name), full_page=True)


def test_parametros_se_versionan_validan_y_se_aplican_sin_reinicio(
    client: TestClient,
    playwright_api,
    page,
    create_product,
    commerce_service: CommerceService,
    commerce_parameters_service,
):
    initial = playwright_api.get(PARAMETERS_URL)
    assert initial.status == 200
    initial_data = initial.json()["data"]
    assert initial_data["version"] == 1
    assert initial_data["parametros"] == {
        "COM-01": 15,
        "COM-02": 85,
        "COM-03": "COP",
        "COM-08": 300,
        "COM-09": 10,
        "COM-10": 7,
        "COM-11": 200000,
    }
    definitions = {item["codigo"]: item for item in initial_data["definiciones"]}
    assert definitions["COM-01"]["validacion"]["minimo"] == 0
    assert definitions["COM-08"]["validacion"]["maximo"] == 1440
    assert definitions["COM-03"]["validacion"]["valoresPermitidos"] == ["COP"]

    updated = playwright_api.put(
        PARAMETERS_URL,
        headers=COMMERCE_SCOPE_HEADERS,
        data={
            "parametros": {"COM-01": 20, "COM-02": 80, "COM-10": 15},
            "motivo": "Ajuste de política comercial",
        },
    )
    assert updated.status == 200
    updated_data = updated.json()["data"]
    assert updated_data["version"] == 2
    assert updated_data["parametros"]["COM-01"] == 20
    assert updated_data["parametros"]["COM-02"] == 80
    assert updated_data["actualizadoPor"] == "usr_comercio"
    assert updated_data["motivo"] == "Ajuste de política comercial"

    # La configuración publicada se usa por el servicio ya iniciado.
    product = create_product(
        headers=PRODUCER_HEADERS,
        nombre="Producto comisión dinámica",
        precio=45000,
    )
    assert product.status_code == 201
    purchase = commerce_service.create_purchase(
        product.json()["data"]["id"],
        buyer_id="usr_comprador",
        estado_pago="pendiente",
    )
    commerce_service.confirm_payment(purchase["id"])
    sales = playwright_api.get(
        "/api/v1/commerce/producer/sales",
        headers=PRODUCER_HEADERS,
    )
    assert sales.status == 200
    sale = sales.json()["data"]["items"][0]
    assert sale["comision"] == 9000
    assert sale["neto"] == 36000

    invalid_cases: list[dict[str, Any]] = [
        {"COM-01": 10, "COM-02": 80},
        {"COM-09": 0},
        {"COM-10": 91},
        {"COM-11": 100000001},
        {"COM-03": "USD"},
        {"AUT-01": 10},
    ]
    for parameters in invalid_cases:
        response = playwright_api.put(
            PARAMETERS_URL,
            headers=COMMERCE_SCOPE_HEADERS,
            data={"parametros": parameters},
        )
        assert response.status == 400
        assert response.json()["success"] is False
    unchanged = playwright_api.get(PARAMETERS_URL)
    assert unchanged.status == 200
    assert unchanged.json()["data"]["version"] == 2
    assert unchanged.json()["data"]["parametros"]["COM-01"] == 20

    forbidden_read = playwright_api.get(
        PARAMETERS_URL, headers=PRODUCER_HEADERS
    )
    forbidden_write = playwright_api.put(
        PARAMETERS_URL,
        headers=PRODUCER_HEADERS,
        data={"parametros": {"COM-10": 20}},
    )
    assert forbidden_read.status == forbidden_write.status == 403
    missing_scope_write = playwright_api.put(
        PARAMETERS_URL,
        headers={"X-Actor-Id": "usr_admin_sin_permiso", "X-Actor-Roles": "administrador"},
        data={"parametros": {"COM-10": 20}},
    )
    assert missing_scope_write.status == 403

    history = playwright_api.get(f"{PARAMETERS_URL}/history")
    assert history.status == 200
    history_data = history.json()["data"]
    assert history_data["versionActual"] == 2
    assert [item["version"] for item in history_data["versiones"]] == [2, 1]
    assert history_data["versiones"][0]["anteriores"] == {
        "COM-01": 15,
        "COM-02": 85,
        "COM-10": 7,
    }
    assert history_data["versiones"][0]["actual"] is True
    audit = commerce_parameters_service.audit_repository.list_for_entity(
        "commerce:version-2", entidad="parametros_comercio"
    )
    assert len(audit) == 1
    assert audit[0]["actorId"] == "usr_comercio"

    _capture(
        page,
        "HU17_parametros_versionados.png",
        "HU-17 · Parámetros comerciales vigentes",
        updated.status,
        updated_data,
    )
    _capture(
        page,
        "HU17_validacion_historial.png",
        "HU-17 · Validación y trazabilidad",
        history.status,
        {
            "erroresRechazados": [case for case in invalid_cases],
            "historial": history_data,
            "ventaConParametrosActualizados": sale,
        },
    )
