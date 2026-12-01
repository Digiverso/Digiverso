"""Persistencia inmutable de versiones de parámetros comerciales."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from app.domain.commerce_parameters import CommerceParameterVersion
from app.repository.database import Database


def _parse_datetime(raw: str) -> datetime:
    value = datetime.fromisoformat(raw)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class SQLiteCommerceParameterRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    @staticmethod
    def _to_domain(row: Any) -> CommerceParameterVersion:
        return CommerceParameterVersion(
            version=int(row["version"]),
            vigente_desde=_parse_datetime(row["vigente_desde"]),
            valores=dict(json.loads(row["valores"])),
            anteriores=dict(json.loads(row["anteriores"])),
            actor_id=row["actor_id"],
            actor_roles=tuple(json.loads(row["actor_roles"])),
            motivo=row["motivo"],
        )

    def save(
        self,
        *,
        valores: dict[str, int | str],
        anteriores: dict[str, int | str],
        actor_id: str,
        actor_roles: tuple[str, ...],
        motivo: str,
        vigente_desde: datetime,
    ) -> CommerceParameterVersion:
        fecha = vigente_desde.astimezone(timezone.utc).isoformat()
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT COALESCE(MAX(version), 0) + 1 AS siguiente "
                "FROM commerce_parameter_versions"
            ).fetchone()
            version = int(row["siguiente"])
            connection.execute(
                """
                INSERT INTO commerce_parameter_versions
                    (version, vigente_desde, modulo, actor_id, actor_roles,
                     motivo, anteriores, valores)
                VALUES (?, ?, 'comercio', ?, ?, ?, ?, ?)
                """,
                (
                    version,
                    fecha,
                    actor_id,
                    json.dumps(list(actor_roles), ensure_ascii=False),
                    motivo,
                    json.dumps(anteriores, ensure_ascii=False, sort_keys=True),
                    json.dumps(valores, ensure_ascii=False, sort_keys=True),
                ),
            )
        return CommerceParameterVersion(
            version=version,
            vigente_desde=vigente_desde.astimezone(timezone.utc),
            valores=dict(valores),
            anteriores=dict(anteriores),
            actor_id=actor_id,
            actor_roles=tuple(actor_roles),
            motivo=motivo,
        )

    def latest(self) -> CommerceParameterVersion | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM commerce_parameter_versions "
                "ORDER BY version DESC LIMIT 1"
            ).fetchone()
        return self._to_domain(row) if row is not None else None

    def get(self, version: int) -> CommerceParameterVersion | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM commerce_parameter_versions WHERE version = ?",
                (version,),
            ).fetchone()
        return self._to_domain(row) if row is not None else None

    def list_versions(self, *, limit: int = 50) -> list[CommerceParameterVersion]:
        with self.database.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM commerce_parameter_versions "
                "ORDER BY version DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._to_domain(row) for row in rows]
