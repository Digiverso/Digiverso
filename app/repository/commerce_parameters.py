"""Persistencia versionada e inmutable de los parámetros de comercio (HU-17)."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any

from app.domain.commerce_parameters import CommerceParameterVersion
from app.repository.database import Database

_COMMERCE_VERSION_TABLE = """
CREATE TABLE IF NOT EXISTS commerce_parameter_versions (
    version        INTEGER PRIMARY KEY,
    vigente_desde  TEXT NOT NULL,
    modulo         TEXT NOT NULL,
    actor_id       TEXT NOT NULL,
    actor_roles    TEXT NOT NULL,
    motivo         TEXT NOT NULL DEFAULT '',
    anteriores     TEXT NOT NULL DEFAULT '{}',
    valores        TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_commerce_parameter_versions_modulo
    ON commerce_parameter_versions(modulo, version DESC);
"""


def _parse_datetime(raw: str) -> datetime:
    value = datetime.fromisoformat(raw)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class SQLiteCommerceParameterRepository:
    """Solo inserta versiones; nunca actualiza ni borra filas."""

    def __init__(
        self, database: Database, *, table_name: str = "commerce_parameter_versions"
    ) -> None:
        if re.fullmatch(r"[a-z][a-z0-9_]*", table_name) is None:
            raise ValueError("Nombre de tabla de parámetros no válido.")
        self.database = database
        self.table_name = table_name
        index_name = f"idx_{table_name}_modulo"
        # La tabla se crea aquí, en lugar de ampliar el esquema compartido,
        # para que esta historia no modifique un archivo tocado por otras HU.
        with self.database.connection() as connection:
            schema = _COMMERCE_VERSION_TABLE.replace(
                "commerce_parameter_versions", table_name
            ).replace("idx_" + table_name + "_modulo", index_name)
            connection.executescript(schema)

    @staticmethod
    def _to_domain(row: Any) -> CommerceParameterVersion:
        return CommerceParameterVersion(
            version=int(row["version"]),
            vigente_desde=_parse_datetime(row["vigente_desde"]),
            modulo=row["modulo"],
            valores=dict(json.loads(row["valores"])),
            anteriores=dict(json.loads(row["anteriores"])),
            actor_id=row["actor_id"],
            actor_roles=tuple(json.loads(row["actor_roles"])),
            motivo=row["motivo"],
        )

    def save(
        self,
        *,
        valores: dict[str, Any],
        anteriores: dict[str, Any],
        actor_id: str,
        actor_roles: tuple[str, ...],
        motivo: str,
        vigente_desde: datetime,
        modulo: str,
    ) -> CommerceParameterVersion:
        """Inserta una versión nueva calculando su número dentro de la transacción."""

        fecha = vigente_desde.astimezone(timezone.utc).isoformat()
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                f"SELECT COALESCE(MAX(version), 0) + 1 AS siguiente "
                f"FROM {self.table_name}"
            ).fetchone()
            version = int(row["siguiente"])
            connection.execute(
                f"""
                INSERT INTO {self.table_name}
                    (version, vigente_desde, modulo, actor_id, actor_roles,
                     motivo, anteriores, valores)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    version,
                    fecha,
                    modulo,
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
            modulo=modulo,
            valores=dict(valores),
            anteriores=dict(anteriores),
            actor_id=actor_id,
            actor_roles=tuple(actor_roles),
            motivo=motivo,
        )

    def latest(self) -> CommerceParameterVersion | None:
        with self.database.connection() as connection:
            row = connection.execute(
                f"SELECT * FROM {self.table_name} ORDER BY version DESC LIMIT 1"
            ).fetchone()
        return self._to_domain(row) if row is not None else None

    def get(self, version: int) -> CommerceParameterVersion | None:
        with self.database.connection() as connection:
            row = connection.execute(
                f"SELECT * FROM {self.table_name} WHERE version = ?", (version,)
            ).fetchone()
        return self._to_domain(row) if row is not None else None

    def list_versions(self, *, limit: int = 50) -> list[CommerceParameterVersion]:
        with self.database.connection() as connection:
            rows = connection.execute(
                f"SELECT * FROM {self.table_name} ORDER BY version DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._to_domain(row) for row in rows]
