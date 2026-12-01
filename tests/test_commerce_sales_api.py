"""Pruebas de aceptación de HU-16 sobre ventas, liquidaciones y notificación."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import pytest
from fastapi.testclient import TestClient

from app.domain.actor import Actor
from app.domain.commerce import EVENTO_ORDER_PAID
from app.domain.exceptions import InvalidPurchaseStateError
from app.domain.publication_review import CHECKLIST_ITEMS
from app.repository.events import InMemoryEventBus
from tests.conftest import PRODUCTS_URL

SALES_URL = "/api/v1/commerce/producer/sales"
PAYOUTS_URL = "/api/v1/commerce/producer/payouts"
CONTROL_URL = "/api/v1/catalog/publication-control"

PRODUCER = {"X-Actor-Id": "usr_010", "X-Actor-Roles": "productor"}
CONSUMER = {"X-Actor-Id": "usr_001", "X-Actor-Roles": "consumidor"}


class CapturingNotifier:
    """Registra las notificaciones y permite comprobar el orden tras el commit."""

    def __init__(self, on_notify: Callable[[], None] | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self.on_notify = on_notify

    def notificar_evento(
        self,
        *,
        cuenta_id: str,
        tipo: str,
        contexto: dict[str, Any] | None = None,
        clave_idempotencia: str | None = None,
        nombre: str = "",
        correo: str = "",
    ) -> None:
        if self.on_notify is not None:
            self.on_notify()
        self.calls.append(
            {
                "cuenta_id": cuenta_id,
                "tipo": tipo,
                "contexto": dict(contexto or {}),
                "clave_idempotencia": clave_idempotencia,
                "nombre": nombre,
                "correo": correo,
            }
        )
        return None


@pytest.fixture()
def sales_service(client: TestClient):
    """Sustituye el bus para que ``order.paid`` atienda al servicio under test."""

    service = client.app.state.commerce_service
    service.settings = client.app.state.commerce_parameters_service.settings_view
    bus = InMemoryEventBus()
    bus.subscribe(EVENTO_ORDER_PAID, service.handle_order_paid)
    client.app.state.event_bus = bus
    return service


def _body(response) -> dict[str, Any]:
    return response.json()


def _producto_publicado(
    client: TestClient, create_product: Callable[..., Any]
) -> str:
    product_id = _body(create_product(headers=PRODUCER))["data"]["id"]
    assert client.post(
        f"{PRODUCTS_URL}/{product_id}/submit-review", headers=PRODUCER
    ).status_code == 200
    aprobacion = client.patch(
        f"{CONTROL_URL}/{product_id}/approve",
        json={"checklist": {item: True for item in CHECKLIST_ITEMS}},
        headers={"X-Actor-Id": "usr_admin", "X-Actor-Roles": "administrador"},
    )
    assert aprobacion.status_code == 200
    return product_id


def _publicar_order_paid(
    client: TestClient,
    *,
    orden_id: str,
    product_id: str,
    monto: int,
    fecha: datetime,
    estado: str = "pagada",
) -> None:
    client.app.state.event_bus.publish(
        EVENTO_ORDER_PAID,
        {
            "ordenId": orden_id,
            "productId": product_id,
            "monto": monto,
            "estado": estado,
            "fecha": fecha.isoformat(),
            "moneda": "COP",
        },
    )


# Caso 1: cálculo 15/85 y notificación posterior al commit -------------------
def test_venta_calcula_comision_y_notifica_tras_commit(
    client: TestClient,
    create_product: Callable[..., Any],
    clock: dict[str, datetime],
    sales_service,
):
    product_id = _producto_publicado(client, create_product)
    estados_en_notificacion: list[bool] = []

    def comprobar_commit() -> None:
        estados_en_notificacion.append(
            sales_service.repository.get_sale_by_order("ord_hu16_001") is not None
        )

    notifier = CapturingNotifier(on_notify=comprobar_commit)
    sales_service.notifier = notifier
    _publicar_order_paid(
        client,
        orden_id="ord_hu16_001",
        product_id=product_id,
        monto=100000,
        fecha=clock["now"],
    )

    venta = sales_service.repository.get_sale_by_order("ord_hu16_001")
    assert venta is not None
    assert venta["comision"] == 15000
    assert venta["neto"] == 85000
    assert venta["moneda"] == "COP"
    assert venta["productorId"] == "usr_010"
    assert estados_en_notificacion == [True]

    assert len(notifier.calls) == 1
    aviso = notifier.calls[0]
    assert aviso["cuenta_id"] == "usr_010"
    assert aviso["tipo"] == "venta_registrada"
    assert aviso["contexto"]["producto"] == "Pack de ilustraciones"
    assert aviso["contexto"]["monto_neto"] == 85000
    assert aviso["contexto"]["fecha"] == venta["fecha"]
    assert aviso["clave_idempotencia"] == f"sale:ord_hu16_001:usr_010"

    eventos = sales_service.audit_repository.list_for_entity(
        venta["ventaId"], entidad="venta"
    )
    assert len(eventos) == 1
    assert eventos[0]["accion"] == "venta_registrada"
    assert eventos[0]["cambios"]["neto"] == 85000


def test_evento_repetido_no_duplica_venta_ni_notificacion(
    client: TestClient,
    create_product: Callable[..., Any],
    clock: dict[str, datetime],
    sales_service,
):
    product_id = _producto_publicado(client, create_product)
    notifier = CapturingNotifier()
    sales_service.notifier = notifier
    payload = dict(
        orden_id="ord_hu16_002",
        product_id=product_id,
        monto=200000,
        fecha=clock["now"],
    )

    _publicar_order_paid(client, **payload)
    primera = sales_service.repository.get_sale_by_order("ord_hu16_002")
    _publicar_order_paid(client, **payload)
    segunda = sales_service.repository.get_sale_by_order("ord_hu16_002")

    assert primera is not None and segunda is not None
    assert primera["ventaId"] == segunda["ventaId"]
    assert len(notifier.calls) == 1
    assert len(sales_service.audit_repository.list_for_entity(
        primera["ventaId"], entidad="venta"
    )) == 1


# Caso 2: venta sin pago -----------------------------------------------------
def test_orden_no_pagada_no_registra_venta(
    client: TestClient,
    create_product: Callable[..., Any],
    clock: dict[str, datetime],
    sales_service,
):
    product_id = _producto_publicado(client, create_product)
    notifier = CapturingNotifier()
    sales_service.notifier = notifier

    with pytest.raises(InvalidPurchaseStateError) as exc:
        _publicar_order_paid(
            client,
            orden_id="ord_hu16_pendiente",
            product_id=product_id,
            monto=100000,
            fecha=clock["now"],
            estado="pendiente",
        )

    assert exc.value.status_code == 409
    assert exc.value.code == "ORDER_NOT_PAID"
    assert sales_service.repository.get_sale_by_order("ord_hu16_pendiente") is None
    assert notifier.calls == []


# Caso 3: consulta de ventas y exportación -----------------------------------
def test_consulta_de_ventas_del_productor_y_exportacion_csv(
    client: TestClient,
    create_product: Callable[..., Any],
    clock: dict[str, datetime],
    sales_service,
):
    product_id = _producto_publicado(client, create_product)
    _publicar_order_paid(
        client,
        orden_id="ord_hu16_003",
        product_id=product_id,
        monto=100000,
        fecha=clock["now"],
    )

    respuesta = client.get(f"{SALES_URL}?pagina=1&tamanioPagina=10", headers=PRODUCER)
    assert respuesta.status_code == 200
    datos = _body(respuesta)
    assert datos["success"] is True
    assert datos["data"]["total"] == 1
    assert datos["data"]["totalNeto"] == 85000
    assert datos["data"]["pagina"] == 1
    item = datos["data"]["items"][0]
    assert item["ordenId"] == "ord_hu16_003"
    assert (item["monto"], item["comision"], item["neto"]) == (100000, 15000, 85000)

    ajena = client.get(SALES_URL, headers=CONSUMER)
    assert ajena.status_code == 403
    assert _body(ajena)["data"]["codigo"] == "SALES_FORBIDDEN"
    sin_actor = client.get(SALES_URL)
    assert sin_actor.status_code == 401

    csv = sales_service.exportar_ventas_csv(Actor(id="usr_010", roles=("productor",)))
    assert csv.startswith("ventaId,ordenId,productId,producto,monto,comision,neto,moneda,fecha\n")
    assert "ord_hu16_003" in csv
    assert "100000,15000,85000,COP" in csv


# Caso 4: liquidación mínima --------------------------------------------------
def test_liquidacion_respeta_com_10_y_com_11(
    client: TestClient,
    create_product: Callable[..., Any],
    clock: dict[str, datetime],
    sales_service,
):
    product_id = _producto_publicado(client, create_product)
    fecha_elegible = clock["now"] - timedelta(days=16)

    _publicar_order_paid(
        client,
        orden_id="ord_hu16_small",
        product_id=product_id,
        monto=10000,
        fecha=fecha_elegible,
    )
    primero = sales_service.generar_liquidaciones(now=clock["now"])
    assert primero["generadas"] == []
    assert any(
        omission["productorId"] == "usr_010"
        and omission["motivo"] == "MINIMO_NO_ALCANZADO"
        and omission["totalElegible"] == 8500
        and omission["minimo"] == 50000
        for omission in primero["omitidas"]
    )
    assert _body(client.get(PAYOUTS_URL, headers=PRODUCER))["data"]["total"] == 0

    _publicar_order_paid(
        client,
        orden_id="ord_hu16_big",
        product_id=product_id,
        monto=100000,
        fecha=fecha_elegible,
    )
    segundo = sales_service.generar_liquidaciones(now=clock["now"])
    assert len(segundo["generadas"]) == 1
    payout = segundo["generadas"][0]
    assert payout["total"] == 93500
    assert payout["moneda"] == "COP"
    assert payout["estado"] == "pendiente"

    consulta = client.get(PAYOUTS_URL, headers=PRODUCER)
    assert consulta.status_code == 200
    assert _body(consulta)["data"]["items"][0]["payoutId"] == payout["payoutId"]
