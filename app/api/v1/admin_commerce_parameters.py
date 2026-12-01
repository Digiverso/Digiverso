"""Endpoints administrativos de parámetros de Comercio (HU-17)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_actor, get_commerce_parameters_service
from app.api.schemas import (
    CommerceParameterDetail,
    CommerceParametersData,
    CommerceParametersHistoryData,
    CommerceParametersUpdateRequest,
    CommerceParameterVersionItem,
)
from app.core.responses import ApiResponse, ok
from app.domain.actor import Actor
from app.domain.commerce_parameters import COMMERCE_PARAMETER_DEFINITIONS
from app.services.commerce_parameters import CommerceParametersService

router = APIRouter(
    prefix="/api/v1/admin/commerce/parameters",
    tags=["Administración · Parámetros de Comercio"],
)

_ERROR_RESPONSES = {
    400: {"description": "Valor inválido, rango incumplido o porcentajes inconsistentes."},
    403: {"description": "Se requiere rol administrador o permiso explícito de Comercio."},
    404: {"description": "No existe la versión solicitada."},
}


def _definitions(snapshot) -> list[CommerceParameterDetail]:
    return [
        CommerceParameterDetail(
            **definition.as_dict(snapshot.valores[definition.codigo])
        )
        for definition in COMMERCE_PARAMETER_DEFINITIONS
    ]


@router.get(
    "",
    response_model=ApiResponse[CommerceParametersData],
    summary="Consultar parámetros vigentes de Comercio (FUN-53 / PRC-53)",
    description=(
        "Devuelve parámetros, rangos y versión vigente. Requiere rol administrador "
        "o permiso explícito de administración de parámetros de Comercio."
    ),
    responses=_ERROR_RESPONSES,
)
def get_parameters(
    service: CommerceParametersService = Depends(get_commerce_parameters_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[CommerceParametersData]:
    service.ensure_admin(actor)
    version = service.current()
    snapshot = service.snapshot()
    return ok(
        "Parámetros de Comercio consultados correctamente.",
        CommerceParametersData.from_version(version, _definitions(snapshot)),
    )


@router.put(
    "",
    response_model=ApiResponse[CommerceParametersData],
    summary="Actualizar parámetros de Comercio (FUN-53 / PRC-53)",
    description=(
        "Valida tipo, rango y suma COM-01 + COM-02 antes de crear una versión "
        "inmutable, auditar e invalidar la caché. Los valores inválidos responden "
        "400 y no alteran la versión vigente. La escritura requiere rol "
        "administrador y el permiso explícito admin.commerce.parameters.write."
    ),
    responses=_ERROR_RESPONSES,
)
def update_parameters(
    payload: CommerceParametersUpdateRequest,
    service: CommerceParametersService = Depends(get_commerce_parameters_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[CommerceParametersData]:
    version = service.update(
        actor,
        parametros=payload.parametros,
        motivo=payload.motivo,
    )
    return ok(
        "Parámetros de Comercio actualizados.",
        CommerceParametersData.from_version(version, _definitions(service.snapshot())),
    )


@router.get(
    "/history",
    response_model=ApiResponse[CommerceParametersHistoryData],
    summary="Consultar historial de parámetros comerciales",
    responses=_ERROR_RESPONSES,
)
def get_history(
    limit: int = Query(default=50, ge=1, le=200),
    service: CommerceParametersService = Depends(get_commerce_parameters_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[CommerceParametersHistoryData]:
    service.ensure_admin(actor)
    current = service.current()
    versions = service.history(limit=limit)
    return ok(
        "Historial de parámetros de Comercio consultado correctamente.",
        CommerceParametersHistoryData(
            version_actual=current.version,
            total=len(versions),
            versiones=[
                CommerceParameterVersionItem.from_version(
                    version, actual=version.version == current.version
                )
                for version in versions
            ],
        ),
    )


@router.get(
    "/history/{version}",
    response_model=ApiResponse[CommerceParameterVersionItem],
    summary="Consultar versión histórica de parámetros comerciales",
    responses=_ERROR_RESPONSES,
)
def get_historical_version(
    version: int,
    service: CommerceParametersService = Depends(get_commerce_parameters_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[CommerceParameterVersionItem]:
    service.ensure_admin(actor)
    found = service.get_version(version)
    return ok(
        f"Versión {version} de los parámetros de Comercio consultada correctamente.",
        CommerceParameterVersionItem.from_version(
            found, actual=found.version == service.current().version
        ),
    )
