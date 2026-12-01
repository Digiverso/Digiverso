"""Pruebas de aceptación de HU-14 sobre la API HTTP y sus consumidores."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Callable

import pytest
from fastapi.testclient import TestClient

from app.domain.publication_review import CHECKLIST_ITEMS
from tests.conftest import CATEGORIES_URL, PRODUCTS_URL

ORDERS_URL = "/api/v1/commerce/orders"
WEBHOOK_URL = "/api/v1/commerce/payments/webhook"

PRODUCTOR = {"X-Actor-Id": "usr_010", "X-Actor-Roles": "productor"}
COMPRADOR = {"X-Actor-Id": "usr_comprador", "X-Actor-Roles": "consumidor"}
OTRO_COMPRADOR = {"X-Actor-Id": "usr_otro", "X-Actor-Roles": "consumidor"}
SIN_ACTOR = {"X-Actor-Id": "", "X-Actor-Roles": ""}
ADMIN = {"X-Actor-Id": "usr_admin", "X-Actor-Roles": "administrador"}


def _body(response) -> dict[str, Any]:
    return response.json()


def _publicar(client: TestClient, create_product: Callable[..., Any]) -> str:
    product_id = _body(create_product(headers=PRODUCTOR))["data"]["id"]
    assert client.post(
        f"{PRODUCTS_URL}/{product_id}/submit-review", headers=PRODUCTOR
    ).status_code == 200
    aprobacion = client.patch(
        f"/api/v1/catalog/publication-control/{product_id}/approve",
        json={"checklist": {item: True for item in CHECKLIST_ITEMS}},
        headers=ADMIN,
    )
    assert aprobacion.status_code == 200
    return product_id


def _crear_orden(client: TestClient, product_id: str) -> dict[str, Any]:
    respuesta = client.post(
        ORDERS_URL, json={"productId": product_id}, headers=COMPRADOR
    )
    assert respuesta.status_code == 201, respuesta.text
    return _body(respuesta)["data"]


def _checkout(
    client: TestClient, order_id: str, key: str = "key-001"
) -> dict[str, Any]:
    respuesta = client.post(
        f"{ORDERS_URL}/{order_id}/checkout",
        headers={**COMPRADOR, "Idempotency-Key": key},
    )
    assert respuesta.status_code == 200, respuesta.text
    return _body(respuesta)["data"]


def _webhook(
    client: TestClient,
    *,
    orden_id: str,
    referencia: str,
    monto: int,
    estado: str = "aprobado",
    evento_id: str = "evt_001",
    firma: str | None = None,
) -> Any:
    payload = {
        "ordenId": orden_id,
        "referencia": referencia,
        "monto": monto,
        "estado": estado,
        "eventoId": evento_id,
    }
    firma = firma or client.app.state.order_service.signature(
        orden_id, referencia, monto, estado
    )
    return client.post(WEBHOOK_URL, json=payload, headers={"X-Signature": firma})


def _producto_archivado(
    client: TestClient, create_product: Callable[..., Any]
) -> str:
    product_id = _body(create_product(headers=PRODUCTOR))["data"]["id"]
    assert client.patch(
        f"{PRODUCTS_URL}/{product_id}/archive", headers=PRODUCTOR
    ).status_code == 200
    return product_id


@pytest.fixture()
def producto_publicado(
    client: TestClient, create_product: Callable[..., Any]
) -> str:
    return _publicar(client, create_product)


def test_caso_1_compra_exitosa_emite_licencia_y_evento(
    client: TestClient, producto_publicado: str
) -> None:
    orden = _crear_orden(client, producto_publicado)
    checkout = _checkout(client, orden["id"])

    respuesta = _webhook(
        client,
        orden_id=orden["id"],
        referencia=checkout["referencia"],
        monto=orden["precio"],
    )

    assert respuesta.status_code == 200, respuesta.text
    cuerpo = _body(respuesta)
    assert cuerpo["message"] == "Pago confirmado correctamente."
    datos = cuerpo["data"]
    assert datos["ordenId"] == orden["id"]
    assert datos["estado"] == "pagada"
    assert datos["licenciaId"].startswith("lic_")
    assert datos["fechaPago"].endswith("Z")

    licencia = client.app.state.product_service.repository.active_license_for(
        producto_publicado, "usr_comprador"
    )
    assert licencia is not None
    assert licencia["id"] == datos["licenciaId"]
    eventos = client.app.state.event_bus.events("order.paid")
    assert len(eventos) == 1
    assert eventos[0]["payload"]["ordenId"] == orden["id"]


def test_caso_2_licencia_activa_rechaza_nueva_orden(
    client: TestClient, producto_publicado: str
) -> None:
    orden = _crear_orden(client, producto_publicado)
    checkout = _checkout(client, orden["id"])
    assert _webhook(
        client,
        orden_id=orden["id"],
        referencia=checkout["referencia"],
        monto=orden["precio"],
    ).status_code == 200

    duplicada = client.post(
        ORDERS_URL, json={"productId": producto_publicado}, headers=COMPRADOR
    )

    assert duplicada.status_code == 409
    datos = _body(duplicada)["data"]
    assert datos["codigo"] == "ORDER_DUPLICATE"
    assert datos["codigoEstable"] == "LICENSE_ALREADY_ACTIVE"


def test_caso_3_webhook_invalido_no_cambia_la_orden(
    client: TestClient, producto_publicado: str
) -> None:
    orden = _crear_orden(client, producto_publicado)
    checkout = _checkout(client, orden["id"])

    respuesta = _webhook(
        client,
        orden_id=orden["id"],
        referencia=checkout["referencia"],
        monto=orden["precio"],
        firma="firma-incorrecta",
    )

    assert respuesta.status_code == 400
    datos = _body(respuesta)["data"]
    assert datos["codigo"] == "WEBHOOK_INVALID"
    assert datos["motivo"] == "firma_invalida"
    estado = client.app.state.order_service.repository.get(orden["id"]).estado
    assert estado == "pendiente"


def test_caso_4_cancelar_orden_pendiente_libera_reserva(
    client: TestClient, producto_publicado: str
) -> None:
    orden = _crear_orden(client, producto_publicado)

    respuesta = client.post(f"{ORDERS_URL}/{orden['id']}/cancel", headers=COMPRADOR)

    assert respuesta.status_code == 200
    datos = _body(respuesta)["data"]
    assert datos["estado"] == "cancelada"
    assert datos["reservaLiberada"] is True
    estado = client.app.state.order_service.repository.get(orden["id"]).estado
    assert estado == "cancelada"
    checkout = client.post(
        f"{ORDERS_URL}/{orden['id']}/checkout",
        headers={**COMPRADOR, "Idempotency-Key": "post-cancel"},
    )
    assert checkout.status_code == 409


def test_caso_5_producto_no_disponible(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    product_id = _producto_archivado(client, create_product)

    respuesta = client.post(
        ORDERS_URL, json={"productId": product_id}, headers=COMPRADOR
    )

    assert respuesta.status_code in (404, 409)
    assert _body(respuesta)["success"] is False


def test_comision_decimal_neto_y_vencimiento(
    client: TestClient, producto_publicado: str
) -> None:
    orden = _crear_orden(client, producto_publicado)
    assert orden["precio"] == 45000
    assert orden["comision"] == 6750
    assert orden["netoProductor"] == 38250
    inicio = datetime.fromisoformat(orden["fechaCreacion"].replace("Z", "+00:00"))
    fin = datetime.fromisoformat(orden["fechaExpiracion"].replace("Z", "+00:00"))
    assert fin - inicio == timedelta(minutes=30)


def test_checkout_idempotente_misma_clave(
    client: TestClient, producto_publicado: str
) -> None:
    orden = _crear_orden(client, producto_publicado)
    primero = _checkout(client, orden["id"], "clave-estable")
    segundo = _checkout(client, orden["id"], "clave-estable")

    assert segundo["referencia"] == primero["referencia"]
    assert segundo["url"] == primero["url"]
    assert segundo["idempotente"] is True


def test_checkout_sin_clave_y_clave_reutilizada(
    client: TestClient, producto_publicado: str
) -> None:
    orden = _crear_orden(client, producto_publicado)
    sin_clave = client.post(f"{ORDERS_URL}/{orden['id']}/checkout", headers=COMPRADOR)
    assert sin_clave.status_code == 400
    assert _body(sin_clave)["data"]["codigo"] == "IDEMPOTENCY_KEY_REQUIRED"

    _checkout(client, orden["id"], "clave-ocupada")
    assert client.post(f"{ORDERS_URL}/{orden['id']}/cancel", headers=COMPRADOR).status_code == 200
    otra = _crear_orden(client, producto_publicado)
    conflicto = client.post(
        f"{ORDERS_URL}/{otra['id']}/checkout",
        headers={**COMPRADOR, "Idempotency-Key": "clave-ocupada"},
    )
    assert conflicto.status_code == 409
    assert _body(conflicto)["data"]["codigo"] == "IDEMPOTENCY_CONFLICT"


def test_webhook_valida_monto_y_referencia(
    client: TestClient, producto_publicado: str
) -> None:
    orden = _crear_orden(client, producto_publicado)
    checkout = _checkout(client, orden["id"])

    monto = _webhook(
        client,
        orden_id=orden["id"],
        referencia=checkout["referencia"],
        monto=1,
    )
    referencia = _webhook(
        client,
        orden_id=orden["id"],
        referencia="pay_otra",
        monto=orden["precio"],
    )

    assert monto.status_code == 400
    assert _body(monto)["data"]["motivo"] == "monto_no_coincide"
    assert referencia.status_code == 400
    assert _body(referencia)["data"]["motivo"] == "referencia_no_coincide"


def test_webhook_repetido_no_emite_segunda_licencia(
    client: TestClient, producto_publicado: str
) -> None:
    orden = _crear_orden(client, producto_publicado)
    checkout = _checkout(client, orden["id"])
    argumentos = {
        "orden_id": orden["id"],
        "referencia": checkout["referencia"],
        "monto": orden["precio"],
        "evento_id": "evt-unico",
    }
    primero = _webhook(client, **argumentos)
    segundo = _webhook(client, **argumentos)

    assert primero.status_code == 200
    assert segundo.status_code == 200
    assert _body(segundo)["data"]["idempotente"] is True
    assert _body(segundo)["data"]["licenciaId"] == _body(primero)["data"]["licenciaId"]
    licencias = client.app.state.product_service.repository.list_licenses(
        producto_publicado
    )
    assert len(licencias) == 1


def test_orden_pendiente_duplicada_y_comprador_del_cuerpo(
    client: TestClient, producto_publicado: str
) -> None:
    primera = _crear_orden(client, producto_publicado)
    segunda = client.post(
        ORDERS_URL, json={"productId": producto_publicado}, headers=COMPRADOR
    )
    ajena = client.post(
        ORDERS_URL,
        json={"productId": producto_publicado, "compradorId": "usr_falso"},
        headers=COMPRADOR,
    )
    sin_actor = client.post(
        ORDERS_URL, json={"productId": producto_publicado}, headers=SIN_ACTOR
    )

    assert segunda.status_code == 409
    assert _body(segunda)["data"]["codigo"] == "ORDER_PENDING"
    assert ajena.status_code == 400
    assert _body(ajena)["data"]["codigo"] == "COMPRADOR_ID_FORBIDDEN"
    assert sin_actor.status_code == 401
    assert _body(sin_actor)["data"]["codigo"] == "CONSUMER_REQUIRED"
    assert primera["estado"] == "pendiente"


def test_orden_ajena_y_cancelar_pagada(
    client: TestClient, producto_publicado: str
) -> None:
    orden = _crear_orden(client, producto_publicado)
    checkout = _checkout(client, orden["id"])
    assert _webhook(
        client,
        orden_id=orden["id"],
        referencia=checkout["referencia"],
        monto=orden["precio"],
    ).status_code == 200

    cancelar = client.post(f"{ORDERS_URL}/{orden['id']}/cancel", headers=COMPRADOR)
    ajena = client.post(
        f"{ORDERS_URL}/{orden['id']}/cancel", headers=OTRO_COMPRADOR
    )

    assert cancelar.status_code == 409
    assert _body(cancelar)["data"]["codigo"] == "ORDER_NOT_CANCELLABLE"
    assert ajena.status_code == 404


def test_producto_inexistente(client: TestClient) -> None:
    respuesta = client.post(
        ORDERS_URL, json={"productId": "prod_999"}, headers=COMPRADOR
    )
    assert respuesta.status_code == 404
    assert _body(respuesta)["data"]["codigo"] == "PRODUCT_NOT_FOUND"


def test_categoria_y_producto_no_influyen_en_el_calculo(
    client: TestClient, create_product: Callable[..., Any]
) -> None:
    categoria = client.post(
        CATEGORIES_URL, json={"nombre": "Categoría HU-14"}
    ).json()["data"]["id"]
    producto_id = _body(
        create_product(headers=PRODUCTOR, categoria_id=categoria, precio=4000)
    )["data"]["id"]
    assert client.patch(
        f"{PRODUCTS_URL}/{producto_id}/archive", headers=PRODUCTOR
    ).status_code == 200
    assert client.patch(
        f"{PRODUCTS_URL}/{producto_id}/reactivate", headers=PRODUCTOR
    ).status_code == 200

    orden = _crear_orden(client, producto_id)

    assert orden["precio"] == 4000
    assert orden["comision"] == 600
    assert orden["netoProductor"] == 3400
