"""Persistencia SQLite de reportes y sanciones (HU-12)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from app.domain.reporting import Report, Sanction, ESTADOS_ABIERTOS
from app.repository.database import Database


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        parsed = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _encode(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def _decode(value: str | None) -> Any:
    try:
        return json.loads(value or "null")
    except (TypeError, ValueError):
        return value


def _report(row: sqlite3.Row) -> Report:
    fecha = _datetime(row["fecha"]) or datetime.now(timezone.utc)
    actualizado = _datetime(row["actualizado_en"]) or fecha
    return Report(
        id=row["id"],
        contenido_id=row["contenido_id"],
        tipo_contenido=row["tipo_contenido"],
        motivo=row["motivo"],
        evidencia=_decode(row["evidencia"]),
        estado=row["estado"],
        reportante_id=row["reportante_id"],
        fecha=fecha,
        actualizado_en=actualizado,
        decision=row["decision"],
        observacion=row["observacion"],
        sancion_id=row["sancion_id"],
        reportante_notificado=bool(row["reportante_notificado"]),
    )


def _sanction(row: sqlite3.Row) -> Sanction:
    return Sanction(
        id=row["id"],
        reporte_id=row["reporte_id"],
        tipo=row["tipo"],
        duracion_dias=row["duracion_dias"],
        usuario_afectado=row["usuario_afectado"],
        contenido_id=row["contenido_id"],
        evidencia=_decode(row["evidencia"]),
        observacion=row["observacion"],
        fecha=_datetime(row["fecha"]) or datetime.now(timezone.utc),
        apelable=bool(row["apelable"]),
    )


class SQLiteReportRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def next_report_id(self) -> str:
        with self.database.connection() as connection:
            row = connection.execute(
                """
                SELECT COALESCE(MAX(CAST(substr(id, 5) AS INTEGER)), 0) + 1 AS next_number
                FROM reportes
                WHERE id GLOB 'rep_[0-9]*'
                """
            ).fetchone()
        return f"rep_{int(row['next_number']):03d}"

    def next_sanction_id(self) -> str:
        with self.database.connection() as connection:
            row = connection.execute(
                """
                SELECT COALESCE(MAX(CAST(substr(id, 5) AS INTEGER)), 0) + 1 AS next_number
                FROM sanciones
                WHERE id GLOB 'san_[0-9]*'
                """
            ).fetchone()
        return f"san_{int(row['next_number']):03d}"

    def save_report(self, report: Report) -> Report:
        with self.database.connection() as connection:
            connection.execute(
                """
                INSERT INTO reportes (
                    id, contenido_id, tipo_contenido, motivo, evidencia, estado,
                    reportante_id, fecha, actualizado_en, decision, observacion,
                    sancion_id, reportante_notificado
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report.id,
                    report.contenido_id,
                    report.tipo_contenido,
                    report.motivo,
                    _encode(report.evidencia),
                    report.estado,
                    report.reportante_id,
                    _iso(report.fecha),
                    _iso(report.actualizado_en),
                    report.decision,
                    report.observacion,
                    report.sancion_id,
                    int(report.reportante_notificado),
                ),
            )
        return report

    def update_report(self, report: Report) -> Report:
        with self.database.connection() as connection:
            connection.execute(
                """
                UPDATE reportes SET
                    contenido_id = ?, tipo_contenido = ?, motivo = ?, evidencia = ?,
                    estado = ?, reportante_id = ?, fecha = ?, actualizado_en = ?,
                    decision = ?, observacion = ?, sancion_id = ?,
                    reportante_notificado = ?
                WHERE id = ?
                """,
                (
                    report.contenido_id,
                    report.tipo_contenido,
                    report.motivo,
                    _encode(report.evidencia),
                    report.estado,
                    report.reportante_id,
                    _iso(report.fecha),
                    _iso(report.actualizado_en),
                    report.decision,
                    report.observacion,
                    report.sancion_id,
                    int(report.reportante_notificado),
                    report.id,
                ),
            )
        return report

    def get_report(self, report_id: str) -> Report | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM reportes WHERE id = ?", (report_id,)
            ).fetchone()
        return _report(row) if row else None

    def find_open(self, reportante_id: str, contenido_id: str) -> Report | None:
        placeholders = ", ".join("?" for _ in ESTADOS_ABIERTOS)
        with self.database.connection() as connection:
            row = connection.execute(
                f"""
                SELECT * FROM reportes
                WHERE reportante_id = ? AND contenido_id = ?
                  AND estado IN ({placeholders})
                ORDER BY fecha LIMIT 1
                """,
                (reportante_id, contenido_id, *sorted(ESTADOS_ABIERTOS)),
            ).fetchone()
        return _report(row) if row else None

    def list_reports(
        self, *, estado: str | None = None, limite: int = 20, offset: int = 0
    ) -> tuple[list[Report], int]:
        conditions: list[str] = []
        parameters: list[Any] = []
        if estado:
            conditions.append("estado = ?")
            parameters.append(estado)
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        with self.database.connection() as connection:
            total = connection.execute(
                f"SELECT COUNT(*) AS total FROM reportes {where}", parameters
            ).fetchone()["total"]
            rows = connection.execute(
                f"""
                SELECT * FROM reportes {where}
                ORDER BY fecha ASC, id ASC
                LIMIT ? OFFSET ?
                """,
                (*parameters, limite, offset),
            ).fetchall()
        return [_report(row) for row in rows], int(total)

    def save_sanction(self, sanction: Sanction) -> Sanction:
        with self.database.connection() as connection:
            connection.execute(
                """
                INSERT INTO sanciones (
                    id, reporte_id, tipo, duracion_dias, usuario_afectado,
                    contenido_id, evidencia, observacion, fecha, apelable
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sanction.id,
                    sanction.reporte_id,
                    sanction.tipo,
                    sanction.duracion_dias,
                    sanction.usuario_afectado,
                    sanction.contenido_id,
                    _encode(sanction.evidencia),
                    sanction.observacion,
                    _iso(sanction.fecha),
                    int(sanction.apelable),
                ),
            )
        return sanction

    def get_sanction(self, sanction_id: str) -> Sanction | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM sanciones WHERE id = ?", (sanction_id,)
            ).fetchone()
        return _sanction(row) if row else None

    def list_sanctions_for_report(self, report_id: str) -> list[Sanction]:
        with self.database.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM sanciones WHERE reporte_id = ? ORDER BY fecha ASC, id ASC",
                (report_id,),
            ).fetchall()
        return [_sanction(row) for row in rows]
