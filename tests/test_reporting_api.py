from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Callable
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.repository.notifications import notification_repository
from tests.conftest import PASSWORD, extraer_token, payload_registro

REPORTS_URL = "/api/v1/catalog/reports"
CONTROL_URL = "/api/v1/catalog/publication-control"
REPORTS_CONTROL_URL = f"{CONTROL_URL}/reports"
SANCTIONS_URL = f"{CONTROL_URL}/sanctions"
PRODUCTS_URL = "/api/v1/catalog/products"
NOTIFICATIONS_URL = "/api/v1/users/me/notifications"

ADMIN = {"X-Actor-Id": "usr_admin", "X-Actor-Roles": "administrador"}
CONSUMIDOR = {"X-Actor-Id": "usr_900", "X-Actor-Roles": "consumidor"}
PRODUCTOR = {"X-Actor-Id": "usr_010", "X-Actor-Roles": "productor"}
EVIDENCIA = {
    "descripcion": "Captura del contenido infractor.",
    "url": "https://evidencia.test/reporte.png",
}


@pytest.fixture(autouse=True)
def reset_notifications():
    notification_repository.reset()
    yield
    notification_repository.reset()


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


def crear_reporte(
    client: TestClient,
    contenido_id: str,
    *,
    headers: dict[str, str] | None = None,
    motivo: str = "derechos_autor",
    evidencia: Any | None = EVIDENCIA,
):
    return client.post(
        REPORTS_URL,
        json={
            "contenidoId": contenido_id,
            "tipoContenido": "producto",
            "motivo": motivo,
            "evidencia": evidencia,
        },
        headers=headers or CONSUMIDOR,
    )


def producto_publicado(
    client: TestClient,
    create_product: Callable[..., Any],
    *,
    headers: dict[str, str],
    nombre: str,
) -> str:
    respuesta = create_product(
        headers=headers,
        nombre=nombre,
        descripcion="Producto de prueba para el flujo de reportes y sanciones.",
    )
    producto_id = respuesta.json()["data"]["id"]
    assert client.post(
        f"{PRODUCTS_URL}/{producto_id}/submit-review", headers=headers
    ).status_code == 200
    checklist = {
        "autoria": True,
        "edad": True,
        "derechos": True,
        "contenido": True,
        "funciones": True,
    }
    assert client.patch(
        f"{CONTROL_URL}/{producto_id}/approve", json=checklist, headers=ADMIN
    ).status_code == 200
    return producto_id


def test_reporte_valido_queda_abierto_y_no_revela_reportante(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    producto_id = create_product(headers=PRODUCTOR).json()["data"]["id"]

    respuesta = crear_reporte(client, producto_id)

    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert cuerpo["message"] == "Reporte registrado correctamente."
    data = cuerpo["data"]
    assert data["id"].startswith("rep_")
    assert data["contenidoId"] == producto_id
    assert data["tipoContenido"] == "producto"
    assert data["motivo"] == "derechos_autor"
    assert data["estado"] == "abierto"
    assert data["evidencia"] == EVIDENCIA
    assert data["fecha"]
    assert "reportanteId" not in data
    assert "reportante_id" not in data


def test_motivo_invalido_devuelve_400(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    producto_id = create_product(headers=PRODUCTOR).json()["data"]["id"]

    respuesta = crear_reporte(client, producto_id, motivo="motivo_desconocido")

    assert respuesta.status_code == 400
    assert respuesta.json()["data"]["codigo"] == "CAT-14"
    assert "derechos_autor" in respuesta.json()["data"]["motivosPermitidos"]


def test_evidencia_obligatoria_devuelve_400(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    producto_id = create_product(headers=PRODUCTOR).json()["data"]["id"]

    respuesta = crear_reporte(client, producto_id, evidencia=None)

    assert respuesta.status_code == 400
    assert respuesta.json()["data"]["codigo"] == "CAT-14"
    assert respuesta.json()["data"]["campo"] == "evidencia"


def test_reporte_duplicado_devuelve_409(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    producto_id = create_product(headers=PRODUCTOR).json()["data"]["id"]

    primero = crear_reporte(client, producto_id)
    segundo = crear_reporte(client, producto_id)

    assert primero.status_code == 201
    assert segundo.status_code == 409
    assert segundo.json()["data"]["codigo"] == "REPORTE_DUPLICADO"
    assert segundo.json()["data"]["reporteId"] == primero.json()["data"]["id"]


def test_consulta_de_reportes_requiere_administrador(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    producto_id = create_product(headers=PRODUCTOR).json()["data"]["id"]
    crear_reporte(client, producto_id)

    respuesta = client.get(REPORTS_CONTROL_URL, headers=CONSUMIDOR)

    assert respuesta.status_code == 403
    assert respuesta.json()["data"]["codigo"] == "CATALOG_FORBIDDEN"


def test_cola_administrativa_ordena_por_antiguedad_y_expone_evidencia(
    client: TestClient,
    create_product: Callable[..., Any],
    clock: dict[str, datetime],
) -> None:
    client.app.state.moderation_service.clock = lambda: clock["now"]
    inicio = datetime(2026, 4, 1, 9, 0, tzinfo=timezone.utc)
    primero_producto = create_product(headers=PRODUCTOR).json()["data"]["id"]
    segundo_producto = create_product(headers=PRODUCTOR).json()["data"]["id"]
    clock["now"] = inicio
    primero = crear_reporte(client, primero_producto).json()["data"]["id"]
    clock["now"] = inicio + timedelta(minutes=5)
    segundo = crear_reporte(client, segundo_producto).json()["data"]["id"]

    respuesta = client.get(REPORTS_CONTROL_URL, headers=ADMIN)

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert respuesta.json()["message"] == "Reportes consultados correctamente."
    assert cuerpo["data"]["total"] == 2
    assert [item["id"] for item in cuerpo["data"]["items"]] == [primero, segundo]
    for item in cuerpo["data"]["items"]:
        assert item["evidencia"] == EVIDENCIA
        assert "reportanteId" not in item


def test_desestimar_reporte_notifica_al_reportante(
    client: TestClient,
    create_product: Callable[..., Any],
    email_gateway,
) -> None:
    reportante_id = crear_cuenta_verificada(
        client, email_gateway, "reportante@example.com"
    )
    producto_id = create_product(headers=PRODUCTOR).json()["data"]["id"]
    reporte_id = crear_reporte(
        client,
        producto_id,
        headers={"X-Actor-Id": reportante_id, "X-Actor-Roles": "consumidor"},
    ).json()["data"]["id"]

    respuesta = client.patch(
        f"{REPORTS_CONTROL_URL}/{reporte_id}",
        json={"decision": "desestimada", "observacion": "Evidencia insuficiente."},
        headers=ADMIN,
    )

    assert respuesta.status_code == 200
    data = respuesta.json()["data"]
    assert data["reporteId"] == reporte_id
    assert data["estado"] == "desestimado"
    assert data["decision"] == "desestimada"
    assert data["sancion"] is None
    assert data["notificado"] is True
    bandeja = client.get(
        NOTIFICATIONS_URL, headers=headers_de(client, "reportante@example.com")
    ).json()["data"]["items"]
    gestionados = [item for item in bandeja if item["tipo"] == "reporte_gestionado"]
    assert gestionados
    assert "desestimado" in gestionados[0]["mensaje"]
    assert "Evidencia insuficiente." in gestionados[0]["mensaje"]


def test_sancion_temporal_archiva_contenido_y_notifica_a_las_partes(
    client: TestClient,
    create_product: Callable[..., Any],
    email_gateway,
) -> None:
    afectado_id = crear_cuenta_verificada(client, email_gateway, "autor@example.com")
    reportante_id = crear_cuenta_verificada(
        client, email_gateway, "reportante2@example.com"
    )
    nombre = f"Producto sancionado {uuid4().hex[:8]}"
    producto_id = producto_publicado(
        client,
        create_product,
        headers={"X-Actor-Id": afectado_id, "X-Actor-Roles": "productor"},
        nombre=nombre,
    )
    reporte_id = crear_reporte(
        client,
        producto_id,
        headers={"X-Actor-Id": reportante_id, "X-Actor-Roles": "consumidor"},
    ).json()["data"]["id"]

    respuesta = client.post(
        SANCTIONS_URL,
        json={
            "reporteId": reporte_id,
            "tipo": "suspension_temporal",
            "duracionDias": 7,
            "observacion": "Retiro temporal por derechos de autor.",
        },
        headers=ADMIN,
    )

    assert respuesta.status_code == 201
    sancion = respuesta.json()["data"]
    assert sancion["id"].startswith("san_")
    assert sancion["reporteId"] == reporte_id
    assert sancion["tipo"] == "suspension_temporal"
    assert sancion["duracionDias"] == 7
    assert sancion["usuarioAfectado"] == afectado_id
    assert sancion["contenidoId"] == producto_id
    assert sancion["apelable"] is True
    assert sancion["canalApelacion"]

    detalle = client.get(f"{PRODUCTS_URL}/{producto_id}", headers=ADMIN).json()["data"]
    assert detalle["estado"] == "archivado"
    assert client.get(PRODUCTS_URL, params={"q": nombre}).json()["data"]["total"] == 0

    afectado = client.get(
        NOTIFICATIONS_URL, headers=headers_de(client, "autor@example.com")
    ).json()["data"]["items"]
    reportante = client.get(
        NOTIFICATIONS_URL, headers=headers_de(client, "reportante2@example.com")
    ).json()["data"]["items"]
    sanciones = [item for item in afectado if item["tipo"] == "sancion_aplicada"]
    gestionados = [item for item in reportante if item["tipo"] == "reporte_gestionado"]
    assert sanciones and "Duración: 7 días" in sanciones[0]["mensaje"]
    assert gestionados and "sancionado" in gestionados[0]["mensaje"]

    auditoria = client.app.state.moderation_service.audit_repository
    acciones_reporte = [
        evento["accion"]
        for evento in auditoria.list_for_entity(reporte_id, entidad="reporte")
    ]
    acciones_sancion = [
        evento["accion"]
        for evento in auditoria.list_for_entity(sancion["id"], entidad="sancion")
    ]
    acciones_producto = [
        evento["accion"]
        for evento in auditoria.list_for_entity(producto_id, entidad="producto")
    ]
    assert "report.resolved" in acciones_reporte
    assert "sanction.applied" in acciones_sancion
    assert "product.sanctioned" in acciones_producto


def test_sancion_con_tipo_invalido_devuelve_400_cat_15(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    producto_id = producto_publicado(
        client, create_product, headers=PRODUCTOR, nombre="Producto CAT-15"
    )
    reporte_id = crear_reporte(client, producto_id).json()["data"]["id"]

    respuesta = client.post(
        SANCTIONS_URL,
        json={"reporteId": reporte_id, "tipo": "exposicion_publica"},
        headers=ADMIN,
    )

    assert respuesta.status_code == 400
    assert respuesta.json()["data"]["codigo"] == "CAT-15"
    assert client.get(f"{PRODUCTS_URL}/{producto_id}", headers=ADMIN).json()["data"]["estado"] == "publicado"


def test_suspension_temporal_sin_duracion_devuelve_400_cat_16(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    producto_id = create_product(headers=PRODUCTOR).json()["data"]["id"]
    reporte_id = crear_reporte(client, producto_id).json()["data"]["id"]

    respuesta = client.post(
        SANCTIONS_URL,
        json={"reporteId": reporte_id, "tipo": "suspension_temporal"},
        headers=ADMIN,
    )

    assert respuesta.status_code == 400
    assert respuesta.json()["data"]["codigo"] == "CAT-16"


def test_reporte_resuelto_no_se_puede_resolver_de_nuevo(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    producto_id = create_product(headers=PRODUCTOR).json()["data"]["id"]
    reporte_id = crear_reporte(client, producto_id).json()["data"]["id"]
    client.patch(
        f"{REPORTS_CONTROL_URL}/{reporte_id}",
        json={"decision": "desestimada", "observacion": "Sin mérito."},
        headers=ADMIN,
    )

    respuesta = client.patch(
        f"{REPORTS_CONTROL_URL}/{reporte_id}",
        json={"decision": "desestimada", "observacion": "Repetido."},
        headers=ADMIN,
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["data"]["codigo"] == "REPORTE_RESUELTO"
