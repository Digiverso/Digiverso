"""Pruebas Playwright de aceptación de HU-15 sobre endpoints HTTP reales."""

from __future__ import annotations

import html
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.services.commerce import CommerceService

COMMERCE_URL = "/api/v2/commerce"
PRODUCTS_URL = "/api/v1/catalog/products"
PRODUCTOR = {"X-Actor-Id": "usr_productor", "X-Actor-Roles": "productor"}
COMPRADOR = {"X-Actor-Id": "usr_comprador", "X-Actor-Roles": "consumidor"}
OTRO_COMPRADOR = {"X-Actor-Id": "usr_ajeno", "X-Actor-Roles": "consumidor"}


def _json(response) -> dict[str, Any]:
    return response.json()


def _nuevo_producto(client: TestClient) -> str:
    category_response = client.post(
        "/api/v1/catalog/categories", json={"nombre": "Arte digital"}
    )
    assert category_response.status_code == 201
    category_id = category_response.json()["data"]["id"]
    response = client.post(
        PRODUCTS_URL,
        headers=PRODUCTOR,
        json={
            "nombre": "Pack de prueba",
            "descripcion": "Archivo digital para aceptación HU-15.",
            "precio": 45000,
            "categorias": [category_id],
            "medios": [{"tipo": "imagen", "url": "https://cdn.test/cover.webp"}],
        },
    )
    assert response.status_code == 201
    return response.json()["data"]["id"]


def _compra_pagada(
    commerce_service: CommerceService,
    product_id: str,
    *,
    buyer_id: str = "usr_comprador",
    archivo_path: Path,
) -> dict[str, Any]:
    pending = commerce_service.create_purchase(
        product_id,
        buyer_id=buyer_id,
        estado_pago="pendiente",
        archivo_path=archivo_path,
    )
    assert pending["licencia"] is None
    return commerce_service.confirm_payment(pending["id"])


def _capturar(page, name: str, title: str, status: int, data: object) -> None:
    directory = Path(__file__).resolve().parents[1] / "artifacts" / "evidence" / "hu15"
    directory.mkdir(parents=True, exist_ok=True)
    safe_data = html.escape(json.dumps(data, ensure_ascii=False, indent=2))
    page.set_content(
        "<!doctype html><html lang='es'><meta charset='utf-8'>"
        "<title>HU-15 - evidencia Playwright</title>"
        "<style>body{font:16px Segoe UI,sans-serif;background:#f4f6fb;color:#17233c;"
        "margin:40px}main{max-width:900px;margin:auto;background:white;padding:28px;"
        "border-radius:12px;box-shadow:0 6px 24px #17233c22}h1{font-size:24px}"
        ".status{color:#087443;font-weight:700}pre{white-space:pre-wrap;"
        "background:#f4f6fb;padding:18px;border-radius:8px}</style>"
        f"<main><h1>{html.escape(title)}</h1><p class='status'>HTTP {status}</p>"
        f"<pre>{safe_data}</pre></main></html>"
    )
    page.screenshot(path=str(directory / name), full_page=True)


def test_pago_confirmado_emite_y_permite_consultar_licencia(
    client: TestClient,
    playwright_api,
    page,
    commerce_service: CommerceService,
    tmp_path: Path,
):
    product_id = _nuevo_producto(client)
    file_path = tmp_path / "pack-digital.zip"
    file_path.write_bytes(b"contenido digital de prueba")
    purchase = _compra_pagada(
        commerce_service, product_id, archivo_path=file_path
    )

    response = playwright_api.get(
        f"{COMMERCE_URL}/licenses/{purchase['licencia']['id']}",
        headers=COMPRADOR,
    )

    assert response.status == 200
    body = _json(response)
    assert body["success"] is True
    assert body["message"] == "Licencia consultada correctamente."
    data = body["data"]
    assert {
        key: data[key]
        for key in ("id", "productoId", "compradorId", "estado", "condiciones")
    } == {
        "id": purchase["licencia"]["id"],
        "productoId": product_id,
        "compradorId": "usr_comprador",
        "estado": "activa",
        "condiciones": "Uso personal, sin edición ni reventa",
    }
    assert datetime.fromisoformat(data["fechaEmision"]).tzinfo is not None
    _capturar(
        page,
        "HU15_licencia.png",
        "HU-15 · Consulta de licencia activa",
        response.status,
        body["data"],
    )


def test_descarga_firmada_respeta_limite_y_audita_cada_acceso(
    client: TestClient,
    playwright_api,
    page,
    commerce_service: CommerceService,
    category_settings: Settings,
    tmp_path: Path,
):
    product_id = _nuevo_producto(client)
    file_path = tmp_path / "pack-descargable.zip"
    content = b"contenido del producto digital"
    file_path.write_bytes(content)
    purchase = _compra_pagada(
        commerce_service, product_id, archivo_path=file_path
    )

    link_response = playwright_api.get(
        f"{COMMERCE_URL}/purchases/{purchase['id']}/download",
        headers=COMPRADOR,
    )
    assert link_response.status == 200
    download = _json(link_response)["data"]
    assert download["nombreArchivo"] == file_path.name
    assert download["url"].startswith("http://127.0.0.1:")
    expires_at = datetime.fromisoformat(download["expiraEn"])
    assert int((expires_at - commerce_service.clock()).total_seconds()) == (
        category_settings.commerce_download_url_minutes * 60
    )

    first_download = playwright_api.get(download["url"])
    assert first_download.status == 200
    assert first_download.body() == content
    assert file_path.name in first_download.headers["content-disposition"]
    token = download["url"].rsplit("/", maxsplit=1)[1]
    payload, signature = token.split(".", maxsplit=1)
    altered_signature = ("A" if signature[0] != "A" else "B") + signature[1:]
    tampered_url = download["url"].rsplit("/", maxsplit=1)[0] + (
        f"/{payload}.{altered_signature}"
    )
    assert playwright_api.get(tampered_url).status == 403
    for _ in range(category_settings.commerce_max_downloads - 1):
        assert playwright_api.get(download["url"]).status == 200
    over_limit = playwright_api.get(download["url"])
    assert over_limit.status == 403

    audit = commerce_service.repository.list_download_audit(purchase["id"])
    assert len(audit) == category_settings.commerce_max_downloads
    assert {event["actorId"] for event in audit} == {"usr_comprador"}
    assert {event["productoId"] for event in audit} == {product_id}
    assert all(event["ip"] for event in audit)
    _capturar(
        page,
        "HU15_descarga_y_limite.png",
        "HU-15 · Descarga firmada, límite y auditoría",
        first_download.status,
        {
            "nombreArchivo": download["nombreArchivo"],
            "expiraEn": download["expiraEn"],
            "descargasPermitidas": len(audit),
            "respuestaAlExcederLimite": over_limit.status,
            "eventosAuditados": len(audit),
        },
    )


def test_descarga_y_licencia_rechazan_comprador_ajeno_o_sin_pago(
    client: TestClient,
    playwright_api,
    commerce_service: CommerceService,
    tmp_path: Path,
):
    product_id = _nuevo_producto(client)
    file_path = tmp_path / "privado.zip"
    file_path.write_bytes(b"solo comprador")
    purchase = _compra_pagada(
        commerce_service,
        product_id,
        buyer_id="usr_comprador_real",
        archivo_path=file_path,
    )

    forbidden_download = playwright_api.get(
        f"{COMMERCE_URL}/purchases/{purchase['id']}/download",
        headers=OTRO_COMPRADOR,
    )
    forbidden_license = playwright_api.get(
        f"{COMMERCE_URL}/licenses/{purchase['licencia']['id']}",
        headers=OTRO_COMPRADOR,
    )
    missing_purchase = playwright_api.get(
        f"{COMMERCE_URL}/purchases/pur_inexistente/download",
        headers=COMPRADOR,
    )
    assert forbidden_download.status == 403
    assert forbidden_license.status == 403
    assert missing_purchase.status == 403

    pending = commerce_service.create_purchase(
        product_id,
        buyer_id="usr_comprador",
        estado_pago="pendiente",
        archivo_path=file_path,
    )
    unpaid_download = playwright_api.get(
        f"{COMMERCE_URL}/purchases/{pending['id']}/download",
        headers=COMPRADOR,
    )
    assert unpaid_download.status == 403
    assert pending["licencia"] is None


def test_url_expirada_devuelve_410(
    client: TestClient,
    playwright_api,
    page,
    commerce_service: CommerceService,
    category_settings: Settings,
    clock: dict[str, Any],
    tmp_path: Path,
):
    product_id = _nuevo_producto(client)
    file_path = tmp_path / "expirable.zip"
    file_path.write_bytes(b"archivo temporal")
    purchase = _compra_pagada(
        commerce_service, product_id, archivo_path=file_path
    )
    response = playwright_api.get(
        f"{COMMERCE_URL}/purchases/{purchase['id']}/download",
        headers=COMPRADOR,
    )
    url = _json(response)["data"]["url"]

    clock["now"] += timedelta(
        minutes=category_settings.commerce_download_url_minutes, seconds=1
    )
    expired = playwright_api.get(url)
    assert expired.status == 410
    assert _json(expired)["success"] is False
    _capturar(
        page,
        "HU15_url_expirada.png",
        "HU-15 · URL firmada expirada",
        expired.status,
        _json(expired),
    )


def test_historial_pagina_y_licencias_siguen_disponibles_tras_archivar(
    client: TestClient,
    playwright_api,
    page,
    commerce_service: CommerceService,
    clock: dict[str, Any],
    tmp_path: Path,
):
    product_id = _nuevo_producto(client)

    purchases = []
    for index in range(3):
        file_path = tmp_path / f"producto-{index}.zip"
        file_path.write_bytes(f"contenido {index}".encode())
        purchases.append(
            commerce_service.create_purchase(
                product_id,
                buyer_id="usr_comprador",
                estado_pago="pagada",
                archivo_path=file_path,
            )
        )
        clock["now"] += timedelta(minutes=1)

    assert client.patch(
        f"{PRODUCTS_URL}/{product_id}/archive", headers=PRODUCTOR
    ).status_code == 200

    newest = playwright_api.get(
        f"{COMMERCE_URL}/purchases?pagina=1&tamanioPagina=1&orden=fecha_desc",
        headers=COMPRADOR,
    )
    next_page = playwright_api.get(
        f"{COMMERCE_URL}/purchases?pagina=2&tamanioPagina=1&orden=fecha_desc",
        headers=COMPRADOR,
    )
    assert newest.status == next_page.status == 200
    latest_data = _json(newest)["data"]
    older_data = _json(next_page)["data"]
    assert latest_data["total"] == 3
    assert latest_data["pagina"] == 1
    assert latest_data["tamanioPagina"] == 1
    assert latest_data["items"][0]["id"] == purchases[2]["id"]
    assert older_data["items"][0]["id"] == purchases[1]["id"]
    assert latest_data["items"][0]["licencia"]["estado"] == "activa"

    archive_download = playwright_api.get(
        f"{COMMERCE_URL}/purchases/{purchases[0]['id']}/download",
        headers=COMPRADOR,
    )
    assert archive_download.status == 200
    downloaded = playwright_api.get(_json(archive_download)["data"]["url"])
    assert downloaded.status == 200
    assert downloaded.body() == b"contenido 0"

    reverse = playwright_api.get(
        f"{COMMERCE_URL}/purchases?pagina=1&tamanioPagina=3&orden=fecha_asc",
        headers=COMPRADOR,
    )
    assert [
        item["id"] for item in _json(reverse)["data"]["items"]
    ] == [purchase["id"] for purchase in purchases]
    _capturar(
        page,
        "HU15_historial_paginado.png",
        "HU-15 · Historial paginado y licencia conservada",
        newest.status,
        latest_data,
    )

