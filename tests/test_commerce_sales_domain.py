"""Pruebas puras de comisiones, neto y elegibilidad de liquidaciones (HU-16)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.domain.commerce import (
    DEFAULT_COMMISSION_PERCENTAGE,
    DEFAULT_PRODUCER_PERCENTAGE,
    EVENTO_ORDER_PAID,
    calculate_sale_amounts,
    money_int,
    payout_eligible,
)


def test_calculo_15_85_con_aritmetica_decimal():
    importes = calculate_sale_amounts(100000)

    assert importes.monto == 100000
    assert importes.comision == 15000
    assert importes.neto == 85000
    assert importes.moneda == "COP"
    assert importes.comision + importes.neto == importes.monto
    assert DEFAULT_COMMISSION_PERCENTAGE == Decimal("15")
    assert DEFAULT_PRODUCER_PERCENTAGE == Decimal("85")

    redondeo = calculate_sale_amounts(
        10001,
        commission_percentage=Decimal("15"),
        producer_percentage=Decimal("85"),
    )
    assert redondeo.comision == 1500
    assert redondeo.neto == 8501
    assert redondeo.comision + redondeo.neto == redondeo.monto


def test_money_int_redondea_half_up():
    assert money_int(Decimal("1500.4")) == 1500
    assert money_int(Decimal("1500.5")) == 1501
    assert money_int("8500.49") == 8500


def test_payout_eligible_respeta_com_10():
    fecha_venta = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)

    assert not payout_eligible(
        fecha_venta, now=fecha_venta + timedelta(days=14), payout_days=15
    )
    assert payout_eligible(
        fecha_venta, now=fecha_venta + timedelta(days=15), payout_days=15
    )


def test_evento_order_paid_es_el_contrato_de_la_venta():
    assert EVENTO_ORDER_PAID == "order.paid"
