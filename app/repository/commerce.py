"""Persistencia de compras, licencias y auditoría de descargas (HU-15)."""

from __future__ import annotations

import sqlite3
import json
from datetime import datetime, timezone
from typing import Any

from app.repository.database import Database

CONDICIONES_LICENCIA = "Uso personal, sin edición ni reventa"


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


class SQLiteCommerceRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    @staticmethod
    def _next_id(connection: sqlite3.Connection, table: str, prefix: str) -> str:
        row = connection.execute(
            f"SELECT COALESCE(MAX(CAST(substr(id, ?) AS INTEGER)), 0) + 1 AS next "
            f"FROM {table} WHERE id GLOB ?",
            (len(prefix) + 1, f"{prefix}[0-9]*"),
        ).fetchone()
        return f"{prefix}{int(row['next']):03d}"

    def _issue_license(
        self,
        connection: sqlite3.Connection,
        *,
        purchase_id: str,
        product_id: str,
        buyer_id: str,
        created_at: str,
    ) -> str:
        license_id = self._next_id(connection, "licencias", "lic_")
        connection.execute(
            """
            INSERT INTO licencias
                (id, producto_id, compra_id, actor_id, tipo, condiciones, vigente, creado_en)
            VALUES (?, ?, ?, ?, 'estandar', ?, 1, ?)
            """,
            (
                license_id,
                product_id,
                purchase_id,
                buyer_id,
                CONDICIONES_LICENCIA,
                created_at,
            ),
        )
        return license_id

    def create_purchase(
        self,
        *,
        purchase_id: str | None,
        buyer_id: str,
        product_id: str,
        producer_id: str,
        product_name: str,
        estado_pago: str,
        precio: int,
        moneda: str,
        commission: int,
        net: int,
        nombre_archivo: str,
        archivo_path: str | None,
        fecha: datetime,
    ) -> dict[str, Any]:
        if estado_pago not in {"pendiente", "pagada", "fallida"}:
            raise ValueError("estado_pago debe ser pendiente, pagada o fallida")
        created_at = _iso(fecha)
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            purchase_id = purchase_id or self._next_id(connection, "compras", "pur_")
            connection.execute(
                """
                INSERT INTO compras
                    (id, comprador_id, producto_id, productor_id, producto_nombre,
                     estado_pago, precio, moneda, nombre_archivo, archivo_path, fecha_compra)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    purchase_id,
                    buyer_id,
                    product_id,
                    producer_id,
                    product_name,
                    estado_pago,
                    precio,
                    moneda,
                    nombre_archivo,
                    archivo_path,
                    created_at,
                ),
            )
            if estado_pago == "pagada":
                self._issue_license(
                    connection,
                    purchase_id=purchase_id,
                    product_id=product_id,
                    buyer_id=buyer_id,
                    created_at=created_at,
                )
                self._insert_sale(
                    connection,
                    purchase_id=purchase_id,
                    commission=commission,
                    net=net,
                    currency=moneda,
                    fecha=created_at,
                )
        purchase = self.get_purchase(purchase_id)
        if purchase is None:
            raise RuntimeError("La compra insertada no pudo leerse.")
        return purchase

    def confirm_payment(
        self,
        purchase_id: str,
        *,
        fecha: datetime,
        commission: int,
        net: int,
        currency: str,
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None, bool]:
        created_at = _iso(fecha)
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            purchase = connection.execute(
                "SELECT * FROM compras WHERE id = ?", (purchase_id,)
            ).fetchone()
            if purchase is None:
                return None, None, False
            if purchase["estado_pago"] == "fallida":
                return None, None, False
            sale_created = False
            sale = None
            if purchase["estado_pago"] == "pendiente":
                connection.execute(
                    "UPDATE compras SET estado_pago = 'pagada' WHERE id = ?",
                    (purchase_id,),
                )
                self._issue_license(
                    connection,
                    purchase_id=purchase_id,
                    product_id=purchase["producto_id"],
                    buyer_id=purchase["comprador_id"],
                    created_at=created_at,
                )
                sale, sale_created = self._insert_sale(
                    connection,
                    purchase_id=purchase_id,
                    commission=commission,
                    net=net,
                    currency=currency,
                    fecha=created_at,
                )
            else:
                sale_row = connection.execute(
                    "SELECT * FROM ventas WHERE orden_id = ?", (purchase_id,)
                ).fetchone()
                sale = self._sale_data(sale_row) if sale_row else None
        return self.get_purchase(purchase_id), sale, sale_created

    @staticmethod
    def _sale_data(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "ventaId": row["id"],
            "ordenId": row["orden_id"],
            "productorId": row["productor_id"],
            "productoId": row["producto_id"],
            "producto": row["producto"],
            "monto": row["monto"],
            "comision": row["comision"],
            "neto": row["neto"],
            "moneda": row["moneda"],
            "fecha": row["fecha"],
            "liquidacionId": row["liquidacion_id"],
        }

    def _insert_sale(
        self,
        connection: sqlite3.Connection,
        *,
        purchase_id: str,
        commission: int,
        net: int,
        currency: str,
        fecha: str,
    ) -> tuple[dict[str, Any] | None, bool]:
        purchase = connection.execute(
            "SELECT * FROM compras WHERE id = ?", (purchase_id,)
        ).fetchone()
        if purchase is None or purchase["estado_pago"] != "pagada":
            return None, False
        existing = connection.execute(
            "SELECT * FROM ventas WHERE orden_id = ?", (purchase_id,)
        ).fetchone()
        if existing:
            return self._sale_data(existing), False
        sale_id = self._next_id(connection, "ventas", "sale_")
        connection.execute(
            """
            INSERT INTO ventas
                (id, orden_id, productor_id, producto_id, producto,
                 monto, comision, neto, moneda, fecha)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sale_id,
                purchase_id,
                purchase["productor_id"],
                purchase["producto_id"],
                purchase["producto_nombre"],
                purchase["precio"],
                commission,
                net,
                currency,
                fecha,
            ),
        )
        sale_row = connection.execute(
            "SELECT * FROM ventas WHERE id = ?", (sale_id,)
        ).fetchone()
        sale = self._sale_data(sale_row)
        connection.execute(
            """
            INSERT INTO auditoria_comercio
                (entidad, entidad_id, accion, actor_id, fecha, detalles)
            VALUES ('venta', ?, 'registrada', ?, ?, ?)
            """,
            (
                sale_id,
                "system:order.paid",
                fecha,
                json.dumps(
                    {
                        "ordenId": purchase_id,
                        "productorId": purchase["productor_id"],
                        "monto": purchase["precio"],
                        "comision": commission,
                        "neto": net,
                        "moneda": currency,
                    },
                    ensure_ascii=False,
                ),
            ),
        )
        return sale, True

    def get_sale_by_order(self, purchase_id: str) -> dict[str, Any] | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM ventas WHERE orden_id = ?", (purchase_id,)
            ).fetchone()
        return self._sale_data(row) if row else None

    def record_sale_if_paid(
        self,
        purchase_id: str,
        *,
        commission: int,
        net: int,
        currency: str,
        fecha: datetime,
    ) -> tuple[dict[str, Any] | None, bool, str | None]:
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            purchase = connection.execute(
                "SELECT estado_pago FROM compras WHERE id = ?", (purchase_id,)
            ).fetchone()
            if purchase is None:
                return None, False, None
            if purchase["estado_pago"] != "pagada":
                return None, False, purchase["estado_pago"]
            sale, created = self._insert_sale(
                connection,
                purchase_id=purchase_id,
                commission=commission,
                net=net,
                currency=currency,
                fecha=_iso(fecha),
            )
        return sale, created, "pagada"

    def list_sales(
        self,
        producer_id: str,
        *,
        offset: int,
        limit: int,
        order: str,
    ) -> dict[str, Any]:
        direction = "ASC" if order == "fecha_asc" else "DESC"
        with self.database.connection() as connection:
            aggregate = connection.execute(
                """
                SELECT COUNT(*) AS total, COALESCE(SUM(monto), 0) AS total_monto,
                       COALESCE(SUM(comision), 0) AS total_comision,
                       COALESCE(SUM(neto), 0) AS total_neto
                FROM ventas WHERE productor_id = ?
                """,
                (producer_id,),
            ).fetchone()
            rows = connection.execute(
                "SELECT * FROM ventas WHERE productor_id = ? "
                f"ORDER BY fecha {direction}, id {direction} LIMIT ? OFFSET ?",
                (producer_id, limit, offset),
            ).fetchall()
        return {
            "items": [self._sale_data(row) for row in rows],
            "total": int(aggregate["total"]),
            "totalMonto": int(aggregate["total_monto"]),
            "totalComision": int(aggregate["total_comision"]),
            "totalNeto": int(aggregate["total_neto"]),
        }

    def all_sales(self, producer_id: str) -> list[dict[str, Any]]:
        with self.database.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM ventas WHERE productor_id = ? ORDER BY fecha DESC, id DESC",
                (producer_id,),
            ).fetchall()
        return [self._sale_data(row) for row in rows]

    def list_payouts(
        self,
        producer_id: str,
        *,
        offset: int,
        limit: int,
        order: str,
    ) -> tuple[list[dict[str, Any]], int]:
        direction = "ASC" if order == "fecha_asc" else "DESC"
        with self.database.connection() as connection:
            total = connection.execute(
                "SELECT COUNT(*) AS total FROM liquidaciones WHERE productor_id = ?",
                (producer_id,),
            ).fetchone()["total"]
            rows = connection.execute(
                "SELECT * FROM liquidaciones WHERE productor_id = ? "
                f"ORDER BY creada_en {direction}, id {direction} LIMIT ? OFFSET ?",
                (producer_id, limit, offset),
            ).fetchall()
        return [
            {
                "payoutId": row["id"],
                "periodo": {
                    "desde": row["periodo_desde"],
                    "hasta": row["periodo_hasta"],
                },
                "total": row["total"],
                "moneda": row["moneda"],
                "estado": row["estado"],
                "creadaEn": row["creada_en"],
            }
            for row in rows
        ], int(total)

    def all_payouts(self, producer_id: str) -> list[dict[str, Any]]:
        with self.database.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM liquidaciones WHERE productor_id = ? "
                "ORDER BY creada_en DESC, id DESC",
                (producer_id,),
            ).fetchall()
        return [
            {
                "payoutId": row["id"],
                "periodo": {
                    "desde": row["periodo_desde"],
                    "hasta": row["periodo_hasta"],
                },
                "total": row["total"],
                "moneda": row["moneda"],
                "estado": row["estado"],
                "creadaEn": row["creada_en"],
            }
            for row in rows
        ]

    def generate_due_payouts(
        self,
        *,
        cutoff: datetime,
        now: datetime,
        minimum: int,
        currency: str,
    ) -> dict[str, Any]:
        cutoff_text = _iso(cutoff)
        now_text = _iso(now)
        generated: list[dict[str, Any]] = []
        below_minimum: dict[str, int] = {}
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            rows = connection.execute(
                """
                SELECT * FROM ventas
                WHERE liquidacion_id IS NULL AND fecha <= ? AND moneda = ?
                ORDER BY productor_id, fecha, id
                """,
                (cutoff_text, currency),
            ).fetchall()
            by_producer: dict[str, list[sqlite3.Row]] = {}
            for row in rows:
                by_producer.setdefault(row["productor_id"], []).append(row)
            for producer_id, sales in by_producer.items():
                total = sum(int(sale["neto"]) for sale in sales)
                if total < minimum:
                    below_minimum[producer_id] = total
                    continue
                payout_id = self._next_id(connection, "liquidaciones", "payout_")
                dates = [sale["fecha"] for sale in sales]
                connection.execute(
                    """
                    INSERT INTO liquidaciones
                        (id, productor_id, periodo_desde, periodo_hasta,
                         total, moneda, estado, creada_en)
                    VALUES (?, ?, ?, ?, ?, ?, 'pendiente', ?)
                    """,
                    (
                        payout_id,
                        producer_id,
                        min(dates),
                        max(dates),
                        total,
                        currency,
                        now_text,
                    ),
                )
                connection.executemany(
                    "UPDATE ventas SET liquidacion_id = ? WHERE id = ?",
                    [(payout_id, sale["id"]) for sale in sales],
                )
                connection.execute(
                    """
                    INSERT INTO auditoria_comercio
                        (entidad, entidad_id, accion, actor_id, fecha, detalles)
                    VALUES ('liquidacion', ?, 'generada', ?, ?, ?)
                    """,
                    (
                        payout_id,
                        "system:payout_job",
                        now_text,
                        json.dumps(
                            {
                                "productorId": producer_id,
                                "total": total,
                                "moneda": currency,
                                "ventas": [sale["id"] for sale in sales],
                            },
                            ensure_ascii=False,
                        ),
                    ),
                )
                generated.append(
                    {
                        "payoutId": payout_id,
                        "productorId": producer_id,
                        "periodo": {"desde": min(dates), "hasta": max(dates)},
                        "total": total,
                        "moneda": currency,
                        "estado": "pendiente",
                        "creadaEn": now_text,
                    }
                )
        return {
            "generadas": generated,
            "porDebajoDelMinimo": below_minimum,
            "minimo": minimum,
            "fechaCorte": cutoff_text,
        }

    @staticmethod
    def _purchase_data(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "compradorId": row["comprador_id"],
            "productoId": row["producto_id"],
            "estado": row["estado_pago"],
            "precio": row["precio"],
            "moneda": row["moneda"],
            "nombreArchivo": row["nombre_archivo"],
            "archivoPath": row["archivo_path"],
            "descargas": row["descargas"],
            "fechaCompra": row["fecha_compra"],
            "licencia": (
                {
                    "id": row["licencia_id"],
                    "estado": "activa" if row["vigente"] else "revocada",
                    "condiciones": row["condiciones"],
                    "fechaEmision": row["fecha_emision"],
                }
                if row["licencia_id"]
                else None
            ),
        }

    @staticmethod
    def _purchase_select() -> str:
        return """
            SELECT c.id, c.comprador_id, c.producto_id, c.estado_pago, c.precio,
                   c.moneda, c.nombre_archivo, c.archivo_path, c.descargas,
                   c.fecha_compra, l.id AS licencia_id, l.vigente,
                   l.condiciones, l.creado_en AS fecha_emision
            FROM compras c
            LEFT JOIN licencias l ON l.compra_id = c.id
        """

    def get_purchase(self, purchase_id: str) -> dict[str, Any] | None:
        with self.database.connection() as connection:
            row = connection.execute(
                self._purchase_select() + " WHERE c.id = ?", (purchase_id,)
            ).fetchone()
        return self._purchase_data(row) if row else None

    def get_license(self, license_id: str) -> dict[str, Any] | None:
        with self.database.connection() as connection:
            row = connection.execute(
                """
                SELECT l.id, l.producto_id, l.actor_id, l.vigente, l.condiciones,
                       l.creado_en, l.compra_id
                FROM licencias l WHERE l.id = ?
                """,
                (license_id,),
            ).fetchone()
        if row is None:
            return None
        return {
            "id": row["id"],
            "productoId": row["producto_id"],
            "compradorId": row["actor_id"],
            "estado": "activa" if row["vigente"] else "revocada",
            "condiciones": row["condiciones"],
            "fechaEmision": row["creado_en"],
            "compraId": row["compra_id"],
        }

    def has_verified_purchase(self, product_id: str, buyer_id: str) -> bool:
        """True only for a paid order or a current legacy license."""

        with self.database.connection() as connection:
            row = connection.execute(
                """
                SELECT 1
                FROM compras
                WHERE producto_id = ? AND comprador_id = ? AND estado_pago = 'pagada'
                UNION ALL
                SELECT 1
                FROM licencias l
                WHERE l.producto_id = ? AND l.actor_id = ? AND l.vigente = 1
                  AND (
                    l.compra_id IS NULL
                    OR EXISTS (
                        SELECT 1 FROM compras c
                        WHERE c.id = l.compra_id
                          AND c.comprador_id = ?
                          AND c.estado_pago = 'pagada'
                    )
                  )
                LIMIT 1
                """,
                (product_id, buyer_id, product_id, buyer_id, buyer_id),
            ).fetchone()
        return row is not None

    def list_purchases(
        self,
        buyer_id: str,
        *,
        offset: int,
        limit: int,
        order: str,
    ) -> tuple[list[dict[str, Any]], int]:
        direction = "ASC" if order == "fecha_asc" else "DESC"
        with self.database.connection() as connection:
            total = connection.execute(
                "SELECT COUNT(*) AS total FROM compras WHERE comprador_id = ?",
                (buyer_id,),
            ).fetchone()["total"]
            rows = connection.execute(
                self._purchase_select()
                + f" WHERE c.comprador_id = ? ORDER BY c.fecha_compra {direction}, c.id {direction} "
                + "LIMIT ? OFFSET ?",
                (buyer_id, limit, offset),
            ).fetchall()
        return [self._purchase_data(row) for row in rows], int(total)

    def record_download(
        self,
        *,
        purchase_id: str,
        license_id: str,
        product_id: str,
        buyer_id: str,
        ip: str,
        fecha: datetime,
        max_downloads: int,
    ) -> bool:
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            updated = connection.execute(
                """
                UPDATE compras SET descargas = descargas + 1
                WHERE id = ? AND comprador_id = ? AND estado_pago = 'pagada'
                    AND descargas < ?
                    AND EXISTS (
                        SELECT 1 FROM licencias
                        WHERE compra_id = compras.id AND id = ? AND vigente = 1
                    )
                """,
                (purchase_id, buyer_id, max_downloads, license_id),
            )
            if updated.rowcount != 1:
                return False
            connection.execute(
                """
                INSERT INTO auditoria_descargas
                    (compra_id, licencia_id, producto_id, actor_id, ip, fecha)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    purchase_id,
                    license_id,
                    product_id,
                    buyer_id,
                    ip,
                    _iso(fecha),
                ),
            )
        return True

    def list_download_audit(self, purchase_id: str) -> list[dict[str, Any]]:
        with self.database.connection() as connection:
            rows = connection.execute(
                """
                SELECT compra_id, licencia_id, producto_id, actor_id, ip, fecha
                FROM auditoria_descargas WHERE compra_id = ? ORDER BY id
                """,
                (purchase_id,),
            ).fetchall()
        return [
            {
                "compraId": row["compra_id"],
                "licenciaId": row["licencia_id"],
                "productoId": row["producto_id"],
                "actorId": row["actor_id"],
                "ip": row["ip"],
                "fecha": row["fecha"],
            }
            for row in rows
        ]
