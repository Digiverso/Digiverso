"""Validación, versionamiento y auditoría de parámetros comerciales (HU-17)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal
from threading import Lock
from typing import Any

from app.cache.commerce_parameters import CommerceParametersCache
from app.core.config import Settings
from app.domain.actor import ADMIN_ROLE, Actor
from app.domain.audit import AuditEvent
from app.domain.commerce_parameters import (
    COMMERCE_DEFINITIONS_BY_CODE,
    COMMERCE_MODULE,
    COMMERCE_PARAMETERS_ENTITY,
    COMMERCE_PARAMETERS_WRITE_SCOPE,
    COMMISSION,
    CURRENCY,
    DOWNLOAD_TTL_MINUTES,
    MAX_DOWNLOADS,
    MINIMUM_PAYOUT,
    PAYOUT_DELAY_DAYS,
    PRODUCER_NET,
    CommerceParameterSnapshot,
    CommerceParameterVersion,
)
from app.domain.exceptions import (
    CommerceParameterVersionNotFoundError,
    CommerceParametersForbiddenError,
    InvalidCommerceParameterError,
)
from app.repository.audit import SQLiteAuditRepository
from app.repository.commerce_parameters import SQLiteCommerceParameterRepository


class CommerceParametersService:
    def __init__(
        self,
        *,
        repository: SQLiteCommerceParameterRepository,
        audit_repository: SQLiteAuditRepository,
        cache: CommerceParametersCache,
        settings: Settings,
    ) -> None:
        self.repository = repository
        self.audit_repository = audit_repository
        self.cache = cache
        self.settings = settings
        self._seed_lock = Lock()

    def _initial_values(self) -> dict[str, int | str]:
        commission = self.settings.commerce_commission_rate * 100
        producer_net = self.settings.commerce_producer_rate * 100
        if commission != commission.to_integral_value() or producer_net != producer_net.to_integral_value():
            raise ValueError("COM-01 y COM-02 deben ser porcentajes enteros.")
        return {
            COMMISSION: int(commission),
            PRODUCER_NET: int(producer_net),
            CURRENCY: self.settings.commerce_currency,
            DOWNLOAD_TTL_MINUTES: self.settings.commerce_download_url_minutes,
            MAX_DOWNLOADS: self.settings.commerce_max_downloads,
            PAYOUT_DELAY_DAYS: self.settings.commerce_payout_delay_days,
            MINIMUM_PAYOUT: self.settings.commerce_minimum_payout,
        }

    def _ensure_ready(self) -> CommerceParameterVersion:
        version = self.repository.latest()
        if version is not None:
            return version
        with self._seed_lock:
            version = self.repository.latest()
            if version is not None:
                return version
            values = self._initial_values()
            self._validate_complete(values)
            return self.repository.save(
                valores=values,
                anteriores={},
                actor_id="sistema",
                actor_roles=(),
                motivo="version_inicial",
                vigente_desde=datetime.now(timezone.utc),
            )

    def snapshot(self) -> CommerceParameterSnapshot:
        version = self._ensure_ready()
        cached = self.cache.get(version.version)
        if cached is not None:
            return cached
        snapshot = CommerceParameterSnapshot(
            version=version.version,
            vigente_desde=version.vigente_desde,
            valores=dict(version.valores),
        )
        self.cache.set(snapshot)
        return snapshot

    def effective_settings(self) -> Settings:
        values = self.snapshot().valores
        return replace(
            self.settings,
            commerce_commission_rate=Decimal(values[COMMISSION]) / Decimal(100),
            commerce_producer_rate=Decimal(values[PRODUCER_NET]) / Decimal(100),
            commerce_currency=str(values[CURRENCY]),
            commerce_download_url_minutes=int(values[DOWNLOAD_TTL_MINUTES]),
            commerce_max_downloads=int(values[MAX_DOWNLOADS]),
            commerce_payout_delay_days=int(values[PAYOUT_DELAY_DAYS]),
            commerce_minimum_payout=int(values[MINIMUM_PAYOUT]),
        )

    def current(self) -> CommerceParameterVersion:
        return self.repository.latest() or self._ensure_ready()

    def history(self, *, limit: int = 50) -> list[CommerceParameterVersion]:
        self._ensure_ready()
        return self.repository.list_versions(limit=limit)

    def get_version(self, version: int) -> CommerceParameterVersion:
        self._ensure_ready()
        found = self.repository.get(version)
        if found is None:
            raise CommerceParameterVersionNotFoundError(
                f"No existe la versión {version} de los parámetros de Comercio.",
                details={"version": version},
            )
        return found

    @staticmethod
    def ensure_admin(actor: Actor) -> None:
        roles = set(actor.roles)
        if ADMIN_ROLE not in roles and COMMERCE_PARAMETERS_WRITE_SCOPE not in roles:
            raise CommerceParametersForbiddenError(
                "Se requiere rol administrador o el permiso "
                "admin.commerce.parameters.write.",
                details={"actorId": actor.id, "roles": list(actor.roles)},
            )

    @staticmethod
    def _validate_complete(values: dict[str, int | str]) -> None:
        errors: list[dict[str, Any]] = []
        for code, definition in COMMERCE_DEFINITIONS_BY_CODE.items():
            try:
                definition.validar_valor(values.get(code))
            except InvalidCommerceParameterError as exc:
                errors.extend(exc.details.get("errores", []))
        commission = values.get(COMMISSION)
        producer_net = values.get(PRODUCER_NET)
        if (
            isinstance(commission, int)
            and not isinstance(commission, bool)
            and isinstance(producer_net, int)
            and not isinstance(producer_net, bool)
            and commission + producer_net != 100
        ):
            errors.append(
                {
                    "codigo": f"{COMMISSION}+{PRODUCER_NET}",
                    "motivo": "dependencia",
                    "mensaje": "COM-01 y COM-02 deben sumar exactamente 100.",
                }
            )
        if errors:
            raise InvalidCommerceParameterError(
                "La configuración comercial vigente no es válida.",
                details={"errores": errors},
            )

    def _validate_changes(
        self,
        parametros: dict[str, Any],
        actual: CommerceParameterVersion,
    ) -> tuple[dict[str, int | str], dict[str, int | str]]:
        if not parametros:
            raise InvalidCommerceParameterError(
                "Se requiere al menos un parámetro para actualizar.",
                details={"motivo": "sin_parametros", "versionActual": actual.version},
            )
        errores: list[dict[str, Any]] = []
        nuevos: dict[str, int | str] = {}
        for codigo, valor in parametros.items():
            definicion = COMMERCE_DEFINITIONS_BY_CODE.get(codigo)
            if definicion is None:
                modulo = (
                    "autenticacion"
                    if codigo.startswith("AUT-")
                    else "catalogo"
                    if codigo.startswith("CAT-")
                    else COMMERCE_MODULE
                )
                errores.append(
                    {
                        "codigo": codigo,
                        "motivo": (
                            "modulo_ajeno"
                            if modulo != COMMERCE_MODULE
                            else "desconocido"
                        ),
                        "modulo": modulo,
                        "moduloPermitido": COMMERCE_MODULE,
                    }
                )
                continue
            try:
                definicion.validar_valor(valor)
            except InvalidCommerceParameterError as exc:
                errores.extend(exc.details.get("errores", []))
                continue
            nuevos[codigo] = valor
        if errores:
            raise InvalidCommerceParameterError(
                "Los valores propuestos no son válidos.",
                details={"errores": errores, "versionActual": actual.version},
            )

        valores = dict(actual.valores)
        valores.update(nuevos)
        try:
            self._validate_complete(valores)
        except InvalidCommerceParameterError as exc:
            raise InvalidCommerceParameterError(
                "Los valores propuestos no son válidos.",
                details={**exc.details, "versionActual": actual.version},
            ) from exc
        anteriores = {codigo: actual.valores[codigo] for codigo in nuevos}
        return valores, anteriores

    def update(
        self,
        actor: Actor,
        *,
        parametros: dict[str, Any],
        motivo: str | None = None,
    ) -> CommerceParameterVersion:
        roles = set(actor.roles)
        if (
            ADMIN_ROLE not in roles
            or COMMERCE_PARAMETERS_WRITE_SCOPE not in roles
        ):
            raise CommerceParametersForbiddenError(
                "La escritura requiere rol administrador y el permiso explícito "
                "admin.commerce.parameters.write.",
                details={"actorId": actor.id, "roles": list(actor.roles)},
            )
        actual = self.current()
        valores, anteriores = self._validate_changes(parametros, actual)
        fecha = datetime.now(timezone.utc)
        version = self.repository.save(
            valores=valores,
            anteriores=anteriores,
            actor_id=actor.id,
            actor_roles=actor.roles,
            motivo=(motivo or "").strip(),
            vigente_desde=fecha,
        )
        self.audit_repository.record(
            AuditEvent(
                entidad=COMMERCE_PARAMETERS_ENTITY,
                entidad_id=f"commerce:version-{version.version}",
                accion="parametros_actualizados",
                actor_id=actor.id,
                actor_roles=actor.roles,
                fecha=fecha,
                cambios={
                    "version": version.version,
                    "versionAnterior": actual.version,
                    "modulo": COMMERCE_MODULE,
                    "motivo": version.motivo,
                    "anteriores": anteriores,
                    "valores": {key: valores[key] for key in parametros},
                },
            )
        )
        self.cache.invalidate()
        return version
