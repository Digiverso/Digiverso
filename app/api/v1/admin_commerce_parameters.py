"""Compatibility contract for the original commerce parameters API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from app.api.commerce_parameter_schemas import (
    CommerceParameterDetail,
    CommerceParametersData,
    CommerceParametersHistoryData,
    CommerceParametersUpdateRequest,
    CommerceParameterVersionItem,
)
from app.api.deps import get_actor
from app.core.responses import ApiResponse, ok
from app.domain.actor import Actor
from app.domain.commerce_parameters import PARAMETROS_COMERCIO
from app.services.commerce_parameters import CommerceParametersService

router = APIRouter(
    prefix="/api/v1/admin/commerce/parameters",
    tags=["Administración · Parámetros de comercio"],
)

_ERROR_RESPONSES = {
    400: {"description": "Valor o módulo de parámetros inválido."},
    403: {"description": "Se requiere rol administrador o permiso explícito."},
    404: {"description": "No existe la versión solicitada."},
}


def get_commerce_parameters_service(
    request: Request,
) -> CommerceParametersService:
    return request.app.state.commerce_parameters_service


def _definitions(
    service: CommerceParametersService,
) -> list[CommerceParameterDetail]:
    snapshot = service.snapshot()
    return [
        CommerceParameterDetail(
            **definition.as_dict(snapshot.value(definition.codigo))
        )
        for definition in PARAMETROS_COMERCIO
    ]


@router.get(
    "",
    response_model=ApiResponse[CommerceParametersData],
    responses=_ERROR_RESPONSES,
    summary="Consultar parámetros vigentes de comercio",
)
def get_parameters(
    service: CommerceParametersService = Depends(get_commerce_parameters_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[CommerceParametersData]:
    service.ensure_admin(actor)
    version = service.current()
    return ok(
        "Parámetros de comercio consultados correctamente.",
        CommerceParametersData.from_version(version, _definitions(service)),
    )


@router.put(
    "",
    response_model=ApiResponse[CommerceParametersData],
    responses=_ERROR_RESPONSES,
    summary="Actualizar parámetros de comercio",
)
def update_parameters(
    payload: CommerceParametersUpdateRequest,
    service: CommerceParametersService = Depends(get_commerce_parameters_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[CommerceParametersData]:
    version = service.update(
        actor,
        parametros=payload.parametros,
        modulo=payload.modulo,
        motivo=payload.motivo,
    )
    return ok(
        "Parámetros de comercio actualizados.",
        CommerceParametersData.from_version(version, _definitions(service)),
    )


@router.get(
    "/history",
    response_model=ApiResponse[CommerceParametersHistoryData],
    responses=_ERROR_RESPONSES,
    summary="Consultar historial de parámetros de comercio",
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
        "Historial de parámetros de comercio consultado correctamente.",
        CommerceParametersHistoryData(
            version_actual=current.version,
            total=len(versions),
            versiones=[
                CommerceParameterVersionItem.from_version(
                    version,
                    actual=version.version == current.version,
                )
                for version in versions
            ],
        ),
    )


@router.get(
    "/history/{version}",
    response_model=ApiResponse[CommerceParameterVersionItem],
    responses=_ERROR_RESPONSES,
    summary="Consultar una versión del historial de comercio",
)
def get_historical_version(
    version: int,
    service: CommerceParametersService = Depends(get_commerce_parameters_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[CommerceParameterVersionItem]:
    service.ensure_admin(actor)
    found = service.get_version(version)
    return ok(
        f"Versión {version} de los parámetros de comercio consultada correctamente.",
        CommerceParameterVersionItem.from_version(
            found, actual=found.version == service.current().version
        ),
    )
