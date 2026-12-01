"""SQLite persistence for the v2 moderation contract."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from app.domain.reporting import (
    DuplicateReportError,
    Report,
    Sanction,
)
from app.repository.database import Database


def _serialize(value: Any) -> str:
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat()
    return json.dumps(value, ensure_ascii=False, default=str)


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _parse_json(value: str) -> Any:
    return json.loads(value)


class SQLiteReportRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    @staticmethod
    def _next_id(connection: sqlite3.Connection, prefix: str, table: str) -> str:
        row = connection.execute(
            f"SELECT COALESCE(MAX(CAST(substr(id, ? ) AS INTEGER)), 0) + 1 AS next "
            f"FROM {table} WHERE id GLOB ?",
            (len(prefix) + 1, f"{prefix}[0-9]*"),
        ).fetchone()
        return f"{prefix}{int(row['next']):03d}"

    @staticmethod
    def _report_from_row(row: sqlite3.Row) -> Report:
        fecha = _parse_datetime(row["fecha"])
        return Report(
            id=row["id"],
            contenido_id=row["contenido_id"],
            tipo_contenido=row["tipo_contenido"],
            motivo=row["motivo"],
            evidencia=_parse_json(row["evidencia"]),
            estado=row["estado"],
            reportante_id=row["reportante_id"],
            fecha=fecha,
            actualizado_en=_parse_datetime(row["actualizado_en"]),
            decision=row["decision"],
            observacion=row["observacion"],
            sancion_id=row["sancion_id"],
            reportante_notificado=bool(row["reportante_notificado"]),
        )

    @staticmethod
    def _sanction_from_row(row: sqlite3.Row) -> Sanction:
        return Sanction(
            id=row["id"],
            reporte_id=row["reporte_id"],
            tipo=row["tipo"],
            duracion_dias=row["duracion_dias"],
            usuario_afectado=row["usuario_afectado"],
            contenido_id=row["contenido_id"],
            evidencia=_parse_json(row["evidencia"]),
            observacion=row["observacion"],
            fecha=_parse_datetime(row["fecha"]),
            apelable=bool(row["apelable"]),
            canal_apelacion=row["canal_apelacion"],
        )

    def next_report_id(self) -> str:
        with self.database.connection() as connection:
            return self._next_id(connection, "rep_", "reportes_v2")

    def next_sanction_id(self) -> str:
        with self.database.connection() as connection:
            return self._next_id(connection, "san_", "sanciones_v2")

    def find_open(self, reportante_id: str, contenido_id: str) -> Report | None:
        with self.database.connection() as connection:
            row = connection.execute(
                """
                SELECT * FROM reportes_v2
                WHERE reportante_id = ? AND contenido_id = ?
                  AND estado IN ('abierto', 'en_revision')
                LIMIT 1
                """,
                (reportante_id, contenido_id),
            ).fetchone()
        return self._report_from_row(row) if row else None

    def save_report(self, report: Report) -> Report:
        try:
            with self.database.connection() as connection:
                connection.execute(
                    """
                    INSERT INTO reportes_v2
                        (id, contenido_id, tipo_contenido, motivo, evidencia,
                         estado, reportante_id, fecha, actualizado_en, decision,
                         observacion, sancion_id, reportante_notificado)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        report.id,
                        report.contenido_id,
                        report.tipo_contenido,
                        report.motivo,
                        _serialize(report.evidencia),
                        report.estado,
                        report.reportante_id,
                        _serialize(report.fecha),
                        _serialize(report.actualizado_en),
                        report.decision,
                        report.observacion,
                        report.sancion_id,
                        int(report.reportante_notificado),
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise DuplicateReportError(
                "Ya existe un reporte abierto del mismo usuario sobre este contenido.",
                details={"contenidoId": report.contenido_id},
            ) from exc
        return report

    def get_report(self, report_id: str) -> Report | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM reportes_v2 WHERE id = ?", (report_id,)
            ).fetchone()
        return self._report_from_row(row) if row else None

    def update_report(self, report: Report) -> Report:
        with self.database.connection() as connection:
            connection.execute(
                """
                UPDATE reportes_v2 SET estado = ?, actualizado_en = ?,
                    decision = ?, observacion = ?, sancion_id = ?,
                    reportante_notificado = ?
                WHERE id = ?
                """,
                (
                    report.estado,
                    _serialize(report.actualizado_en),
                    report.decision,
                    report.observacion,
                    report.sancion_id,
                    int(report.reportante_notificado),
                    report.id,
                ),
            )
        return report

    def list_reports(
        self, *, estado: str | None, limite: int, offset: int
    ) -> tuple[list[Report], int]:
        conditions: list[str] = []
        values: list[Any] = []
        if estado:
            conditions.append("estado = ?")
            values.append(estado)
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        with self.database.connection() as connection:
            total = connection.execute(
                f"SELECT COUNT(*) AS total FROM reportes_v2 {where}", values
            ).fetchone()["total"]
            rows = connection.execute(
                f"SELECT * FROM reportes_v2 {where} "
                "ORDER BY fecha ASC, id ASC LIMIT ? OFFSET ?",
                (*values, limite, offset),
            ).fetchall()
        return [self._report_from_row(row) for row in rows], int(total)

    def get_sanction(self, sanction_id: str) -> Sanction | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM sanciones_v2 WHERE id = ?", (sanction_id,)
            ).fetchone()
        return self._sanction_from_row(row) if row else None

    def save_sanction(self, sanction: Sanction) -> Sanction:
        with self.database.connection() as connection:
            connection.execute(
                """
                INSERT INTO sanciones_v2
                    (id, reporte_id, tipo, duracion_dias, usuario_afectado,
                     contenido_id, evidencia, observacion, fecha, apelable,
                     canal_apelacion)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sanction.id,
                    sanction.reporte_id,
                    sanction.tipo,
                    sanction.duracion_dias,
                    sanction.usuario_afectado,
                    sanction.contenido_id,
                    _serialize(sanction.evidencia),
                    sanction.observacion,
                    _serialize(sanction.fecha),
                    int(sanction.apelable),
                    sanction.canal_apelacion,
                ),
            )
        return sanction

    def update_sanction(self, sanction: Sanction) -> Sanction:
        return sanction

    def list_sanctions(
        self, *, reporte_id: str | None = None, usuario_afectado: str | None = None
    ) -> list[Sanction]:
        conditions: list[str] = []
        values: list[str] = []
        if reporte_id:
            conditions.append("reporte_id = ?")
            values.append(reporte_id)
        if usuario_afectado:
            conditions.append("usuario_afectado = ?")
            values.append(usuario_afectado)
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        with self.database.connection() as connection:
            rows = connection.execute(
                f"SELECT * FROM sanciones_v2 {where} ORDER BY fecha DESC, id DESC",
                values,
            ).fetchall()
        return [self._sanction_from_row(row) for row in rows]
