"""Persistencia SQLite de órdenes, pagos y licencias emitidas (HU-14)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.domain.orders import Order
from app.repository.database import Database


def _iso(valor: datetime) -> str:
    return valor.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _fecha(raw: str | None) -> datetime | None:
    if raw is None:
        return None
    valor = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if valor.tzinfo is None:
        return valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc)


class SQLiteOrderRepository:
    def __init__(self, database: Database) -> None:
        self.database = database
        with self.database.connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS commerce_orders (
                    id                TEXT PRIMARY KEY,
                    producto_id       TEXT NOT NULL,
                    comprador_id      TEXT NOT NULL,
                    precio            INTEGER NOT NULL,
                    comision          INTEGER NOT NULL,
                    neto_productor    INTEGER NOT NULL,
                    moneda            TEXT NOT NULL,
                    estado            TEXT NOT NULL,
                    fecha_creacion    TEXT NOT NULL,
                    expira_en         TEXT NOT NULL,
                    referencia_pago   TEXT,
                    idempotency_key   TEXT UNIQUE,
                    fecha_pago        TEXT,
                    licencia_id       TEXT,
                    fecha_cancelacion TEXT,
                    monto_pagado      INTEGER
                );

                CREATE INDEX IF NOT EXISTS idx_commerce_orders_comprador
                    ON commerce_orders(comprador_id, producto_id, estado);

                CREATE INDEX IF NOT EXISTS idx_commerce_orders_referencia
                    ON commerce_orders(referencia_pago);

                CREATE TABLE IF NOT EXISTS commerce_payment_events (
                    evento_id   TEXT PRIMARY KEY,
                    orden_id    TEXT NOT NULL,
                    referencia  TEXT NOT NULL,
                    monto       INTEGER NOT NULL,
                    licencia_id TEXT NOT NULL,
                    fecha_pago  TEXT NOT NULL,
                    creado_en   TEXT NOT NULL
                );
                """
            )

    @staticmethod
    def _to_order(row: Any) -> Order:
        return Order(
            id=row["id"],
            product_id=row["producto_id"],
            buyer_id=row["comprador_id"],
            precio=int(row["precio"]),
            comision=int(row["comision"]),
            neto_productor=int(row["neto_productor"]),
            moneda=row["moneda"],
            estado=row["estado"],
            fecha_creacion=_fecha(row["fecha_creacion"]),
            expira_en=_fecha(row["expira_en"]),
            referencia_pago=row["referencia_pago"],
            idempotency_key=row["idempotency_key"],
            fecha_pago=_fecha(row["fecha_pago"]),
            licencia_id=row["licencia_id"],
            fecha_cancelacion=_fecha(row["fecha_cancelacion"]),
            monto_pagado=(
                int(row["monto_pagado"]) if row["monto_pagado"] is not None else None
            ),
        )

    def _next_id(self, connection: Any) -> str:
        row = connection.execute(
            "SELECT COALESCE(MAX(CAST(substr(id, 5) AS INTEGER)), 0) + 1 AS n "
            "FROM commerce_orders WHERE id GLOB 'ord_[0-9]*'"
        ).fetchone()
        return f"ord_{int(row['n']):03d}"

    def save(self, order: Order) -> Order:
        with self.database.connection() as connection:
            identifier = order.id or self._next_id(connection)
            connection.execute(
                """
                INSERT INTO commerce_orders (
                    id, producto_id, comprador_id, precio, comision, neto_productor,
                    moneda, estado, fecha_creacion, expira_en
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    identifier,
                    order.product_id,
                    order.buyer_id,
                    order.precio,
                    order.comision,
                    order.neto_productor,
                    order.moneda,
                    order.estado,
                    _iso(order.fecha_creacion),
                    _iso(order.expira_en),
                ),
            )
        return self.get(identifier)

    def get(self, order_id: str) -> Order | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM commerce_orders WHERE id = ?", (order_id,)
            ).fetchone()
        return self._to_order(row) if row is not None else None

    def pending_for(
        self, product_id: str, buyer_id: str, ahora: datetime
    ) -> Order | None:
        with self.database.connection() as connection:
            row = connection.execute(
                """
                SELECT * FROM commerce_orders
                WHERE producto_id = ? AND comprador_id = ? AND estado = 'pendiente'
                  AND expira_en > ?
                ORDER BY fecha_creacion DESC LIMIT 1
                """,
                (product_id, buyer_id, _iso(ahora)),
            ).fetchone()
        return self._to_order(row) if row is not None else None

    def by_idempotency_key(self, key: str) -> Order | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM commerce_orders WHERE idempotency_key = ?", (key,)
            ).fetchone()
        return self._to_order(row) if row is not None else None

    def by_reference(self, reference: str) -> Order | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM commerce_orders WHERE referencia_pago = ?", (reference,)
            ).fetchone()
        return self._to_order(row) if row is not None else None

    def set_checkout(self, order_id: str, reference: str, key: str) -> Order:
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE commerce_orders SET referencia_pago = ?, idempotency_key = ? "
                "WHERE id = ?",
                (reference, key, order_id),
            )
        return self.get(order_id)

    def confirmation_for_event(self, evento_id: str) -> dict[str, Any] | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM commerce_payment_events WHERE evento_id = ?",
                (evento_id,),
            ).fetchone()
        if row is None:
            return None
        return {
            "ordenId": row["orden_id"],
            "estado": "pagada",
            "licenciaId": row["licencia_id"],
            "fechaPago": row["fecha_pago"],
            "referencia": row["referencia"],
            "monto": int(row["monto"]),
            "idempotente": True,
        }

    def complete_payment(
        self,
        order: Order,
        *,
        evento_id: str,
        fecha_pago: datetime,
        licencia_id: str | None = None,
    ) -> Order:
        with self.database.connection() as connection:
            if licencia_id is None:
                licencia_id = self._next_license_id(connection)
            connection.execute(
                """
                INSERT INTO licencias (id, producto_id, actor_id, tipo, vigente, creado_en)
                VALUES (?, ?, ?, 'estandar', 1, ?)
                """,
                (licencia_id, order.product_id, order.buyer_id, _iso(fecha_pago)),
            )
            connection.execute(
                """
                UPDATE commerce_orders
                SET estado = 'pagada', fecha_pago = ?, licencia_id = ?, monto_pagado = ?
                WHERE id = ?
                """,
                (_iso(fecha_pago), licencia_id, order.precio, order.id),
            )
            connection.execute(
                """
                INSERT INTO commerce_payment_events (
                    evento_id, orden_id, referencia, monto, licencia_id, fecha_pago, creado_en
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    evento_id,
                    order.id,
                    order.referencia_pago,
                    order.precio,
                    licencia_id,
                    _iso(fecha_pago),
                    _iso(fecha_pago),
                ),
            )
        return self.get(order.id)

    @staticmethod
    def _next_license_id(connection: Any) -> str:
        row = connection.execute(
            "SELECT COALESCE(MAX(CAST(substr(id, 5) AS INTEGER)), 0) + 1 AS n "
            "FROM licencias WHERE id GLOB 'lic_[0-9]*'"
        ).fetchone()
        return f"lic_{int(row['n']):03d}"

    def cancel(self, order_id: str, fecha: datetime) -> Order:
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE commerce_orders SET estado = 'cancelada', fecha_cancelacion = ? "
                "WHERE id = ?",
                (_iso(fecha), order_id),
            )
        return self.get(order_id)
