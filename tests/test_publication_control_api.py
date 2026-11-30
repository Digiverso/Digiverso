from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Callable
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from tests.conftest import PASSWORD, extraer_token, payload_registro

CONTROL_URL = "/api/v1/catalog/publication-control"
QUEUE_URL = f"{CONTROL_URL}/queue"
PRODUCTS_URL = "/api/v1/catalog/products"
NOTIFICATIONS_URL = "/api/v1/users/me/notifications"

ADMIN = {"X-Actor-Id": "usr_admin", "X-Actor-Roles": "administrador"}
PRODUCTOR = {"X-Actor-Id": "usr_010", "X-Actor-Roles": "productor"}

CHECKLIST = {
    "autoria": True,
    "edad": True,
    "derechos": True,
    "contenido": True,
    "funciones": True,
}


def crear_en_revision(
    client: TestClient,
    create_product: Callable[..., Any],
    *,
    headers: dict[str, str] | None = None,
    nombre: str | None = None,
) -> str:
    actor = headers or PRODUCTOR
    respuesta = create_product(
        headers=actor,
        nombre=nombre or f"Producto revisión {uuid4().hex[:8]}",
        descripcion="Descripción completa del producto para revisión.",
    )
    assert respuesta.status_code == 201, respuesta.text
    producto_id = respuesta.json()["data"]["id"]
    envio = client.post(f"{PRODUCTS_URL}/{producto_id}/submit-review", headers=actor)
    assert envio.status_code == 200, envio.text
    return producto_id


def eventos_de(client: TestClient, producto_id: str) -> list[dict[str, Any]]:
    repositorio = client.app.state.publication_control_service.audit_repository
    return repositorio.list_for_entity(producto_id, entidad="producto")


def crear_cuenta_verificada(client: TestClient, email_gateway, correo: str) -> str:
    registro = client.post(
        "/api/v1/auth/register", json=payload_registro(correo=correo)
    )
    token = extraer_token(email_gateway)
    client.post("/api/v1/auth/email/verify", json={"token": token})
    return registro.json()["data"]["userId"]


def headers_de(client: TestClient, correo: str) -> dict[str, str]:
    respuesta = client.post(
        "/api/v1/auth/login", json={"correo": correo, "password": PASSWORD}
    )
    return {"Authorization": f"Bearer {respuesta.json()['data']['accessToken']}"}


def test_cola_solo_en_revision_ordenada_y_con_expediente(
    client: TestClient, create_product: Callable[..., Any], clock: dict[str, datetime]
) -> None:
    client.app.state.product_service.clock = lambda: clock["now"]
    inicio = datetime(2026, 2, 1, 8, 0, tzinfo=timezone.utc)
    clock["now"] = inicio
    primero = crear_en_revision(client, create_product, nombre="Producto revision uno")
    clock["now"] = inicio + timedelta(minutes=5)
    segundo = crear_en_revision(client, create_product, nombre="Producto revision dos")
    borrador = create_product(headers=PRODUCTOR, nombre="Producto borrador").json()["data"]["id"]

    respuesta = client.get(QUEUE_URL, headers=ADMIN)

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["message"] == "Cola de revisión consultada correctamente."
    assert cuerpo["data"]["total"] == 2
    ids = [item["productoId"] for item in cuerpo["data"]["items"]]
    assert ids == [primero, segundo]
    assert borrador not in ids
    for item in cuerpo["data"]["items"]:
        assert set(item) == {
            "producto",
            "productoId",
            "autorId",
            "autor",
            "fechaEnvio",
            "medios",
            "politicas",
        }
        assert item["producto"]["estado"] == "en_revision"
        assert item["autorId"] == "usr_010"
        assert item["medios"]
        assert "CAT-09" in item["politicas"]


def test_cola_requiere_rol_administrador(client: TestClient) -> None:
    respuesta = client.get(QUEUE_URL, headers=PRODUCTOR)

    assert respuesta.status_code == 403
    assert respuesta.json()["data"]["codigo"] == "CATALOG_FORBIDDEN"


def test_aprobar_con_checklist_publica_e_indexa(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    nombre = f"Aprobada {uuid4().hex[:8]}"
    producto_id = crear_en_revision(client, create_product, nombre=nombre)

    respuesta = client.patch(
        f"{CONTROL_URL}/{producto_id}/approve", json=CHECKLIST, headers=ADMIN
    )

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["message"] == "Publicación aprobada correctamente."
    assert cuerpo["data"]["productoId"] == producto_id
    assert cuerpo["data"]["estado"] == "publicado"
    assert cuerpo["data"]["fechaPublicacion"]
    assert cuerpo["data"]["notificado"] is True
    detalle = client.get(f"{PRODUCTS_URL}/{producto_id}").json()["data"]
    assert detalle["estado"] == "publicado"
    assert client.get(PRODUCTS_URL, params={"q": nombre}).json()["data"]["total"] == 1
    eventos = [evento for evento in eventos_de(client, producto_id) if evento["accion"] == "product.reviewed"]
    assert len(eventos) == 1
    assert eventos[0]["cambios"]["decision"] == "aprobado"
    assert eventos[0]["cambios"]["checklist"] == CHECKLIST
    assert eventos[0]["cambios"]["evidencia"]["nombre"] == nombre
    assert eventos[0]["cambios"]["notificado"] is True


def test_aprobar_con_checklist_incompleto_devuelve_400_sin_cambios(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    producto_id = crear_en_revision(client, create_product)
    checklist = {**CHECKLIST, "derechos": False}

    respuesta = client.patch(
        f"{CONTROL_URL}/{producto_id}/approve", json=checklist, headers=ADMIN
    )

    assert respuesta.status_code == 400
    assert respuesta.json()["data"]["codigo"] == "CAT-14"
    assert respuesta.json()["data"]["camposFaltantes"] == ["derechos"]
    assert client.get(f"{PRODUCTS_URL}/{producto_id}").json()["data"]["estado"] == "en_revision"
    assert not [
        evento
        for evento in eventos_de(client, producto_id)
        if evento["accion"] == "product.reviewed"
    ]


def test_rechazar_sin_motivo_devuelve_400_sin_cambios(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    producto_id = crear_en_revision(client, create_product)

    respuesta = client.patch(
        f"{CONTROL_URL}/{producto_id}/reject",
        json={"observacion": "Falta la licencia."},
        headers=ADMIN,
    )

    assert respuesta.status_code == 400
    assert respuesta.json()["data"]["codigo"] == "CAT-14"
    assert "motivo" in respuesta.json()["data"]["camposFaltantes"]
    assert client.get(f"{PRODUCTS_URL}/{producto_id}").json()["data"]["estado"] == "en_revision"


def test_rechazar_con_motivo_y_observacion_devuelve_200(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    producto_id = crear_en_revision(client, create_product)

    respuesta = client.patch(
        f"{CONTROL_URL}/{producto_id}/reject",
        json={"motivo": "Derechos de autor no acreditados", "observacion": "Adjuntar contrato."},
        headers=ADMIN,
    )

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["data"] == {
        "productoId": producto_id,
        "estado": "rechazado",
        "motivo": "Derechos de autor no acreditados",
        "observacion": "Adjuntar contrato.",
        "notificado": True,
    }
    assert client.get(f"{PRODUCTS_URL}/{producto_id}").json()["data"]["estado"] == "rechazado"
    eventos = eventos_de(client, producto_id)
    assert eventos[-1]["cambios"]["motivo"] == "Derechos de autor no acreditados"
    assert eventos[-1]["cambios"]["observacion"] == "Adjuntar contrato."


def test_rechazo_mantiene_producto_corregible_y_permite_reenvio(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    producto_id = crear_en_revision(client, create_product)
    client.patch(
        f"{CONTROL_URL}/{producto_id}/reject",
        json={"motivo": "CAT-14", "observacion": "Corregir descripción."},
        headers=ADMIN,
    )

    reenvio = client.post(f"{PRODUCTS_URL}/{producto_id}/submit-review", headers=PRODUCTOR)

    assert reenvio.status_code == 200
    assert reenvio.json()["data"]["estado"] == "en_revision"
    assert producto_id in [
        item["productoId"] for item in client.get(QUEUE_URL, headers=ADMIN).json()["data"]["items"]
    ]


def test_administrador_no_puede_revisar_producto_propio(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    producto_id = crear_en_revision(client, create_product, headers=ADMIN)

    respuesta = client.patch(
        f"{CONTROL_URL}/{producto_id}/approve", json=CHECKLIST, headers=ADMIN
    )

    assert respuesta.status_code == 403
    assert respuesta.json()["data"]["codigo"] == "SEPARACION_DE_FUNCIONES"
    assert client.get(f"{PRODUCTS_URL}/{producto_id}").json()["data"]["estado"] == "en_revision"


def test_producto_inexistente_devuelve_404(client: TestClient) -> None:
    respuesta = client.patch(
        f"{CONTROL_URL}/prod_inexistente/approve", json=CHECKLIST, headers=ADMIN
    )

    assert respuesta.status_code == 404
    assert respuesta.json()["data"]["codigo"] == "PRODUCT_NOT_FOUND"


def test_notificacion_al_productor_incluye_decision_y_motivo(
    client: TestClient, create_product: Callable[..., Any], email_gateway
) -> None:
    autor_id = crear_cuenta_verificada(client, email_gateway, "productor@example.com")
    headers_autor = {"X-Actor-Id": autor_id, "X-Actor-Roles": "productor"}
    producto_id = crear_en_revision(client, create_product, headers=headers_autor)

    decision = client.patch(
        f"{CONTROL_URL}/{producto_id}/reject",
        json={"motivo": "Contenido no apto", "observacion": "Revisar imágenes."},
        headers=ADMIN,
    )
    bandeja = client.get(NOTIFICATIONS_URL, headers=headers_de(client, "productor@example.com"))

    assert decision.status_code == 200
    assert decision.json()["data"]["notificado"] is True
    assert bandeja.status_code == 200
    rechazos = [
        item
        for item in bandeja.json()["data"]["items"]
        if item["tipo"] == "producto_rechazado"
    ]
    assert rechazos
    assert "rechazado" in rechazos[0]["mensaje"]
    assert "Contenido no apto" in rechazos[0]["mensaje"]
