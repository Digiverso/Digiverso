from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import get_actor, get_moderation_service
from app.core.responses import ApiResponse, ok
from app.domain.actor import Actor
from app.domain.reporting import Report, Sanction
from app.services.reporting import ModerationService

router = APIRouter(
    prefix="/api/v1/catalog",
    tags=["Catálogo — Control de publicaciones"],
)

_ERROR_RESPONSES = {
    400: {"description": "Motivo/evidencia inválidos, decisión o sanción inválida (CAT-14/15/16)."},
    403: {"description": "Se requiere rol administrador para gestionar reportes."},
    404: {"description": "El reporte o producto no existe."},
    409: {"description": "Reporte duplicado o ya resuelto."},
    422: {"description": "Datos de la petición inválidos."},
}


class ReportCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    contenido_id: str = Field(alias="contenidoId")
    tipo_contenido: str = Field(default="producto", alias="tipoContenido")
    motivo: str | None = None
    evidencia: Any | None = None


class SanctionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    tipo: str | None = None
    duracion_dias: int | None = Field(default=None, alias="duracionDias")
    usuario_afectado: str | None = Field(default=None, alias="usuarioAfectado")
    observacion: str | None = None
    evidencia: Any | None = None


class SanctionCreateRequest(SanctionRequest):
    reporte_id: str = Field(alias="reporteId")


class ReportResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    decision: str | None = None
    observacion: str | None = None
    sancion: SanctionRequest | None = None


class SanctionData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    reporte_id: str = Field(alias="reporteId")
    tipo: str
    duracion_dias: int | None = Field(default=None, alias="duracionDias")
    usuario_afectado: str = Field(alias="usuarioAfectado")
    contenido_id: str = Field(alias="contenidoId")
    fecha: datetime
    apelable: bool
    canal_apelacion: str = Field(alias="canalApelacion")

    @classmethod
    def from_sanction(cls, sanction: Sanction) -> SanctionData:
        return cls(
            id=sanction.id,
            reporte_id=sanction.reporte_id,
            tipo=sanction.tipo,
            duracion_dias=sanction.duracion_dias,
            usuario_afectado=sanction.usuario_afectado,
            contenido_id=sanction.contenido_id,
            fecha=sanction.fecha,
            apelable=sanction.apelable,
            canal_apelacion=sanction.canal_apelacion,
        )


class ReportData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    contenido_id: str = Field(alias="contenidoId")
    tipo_contenido: str = Field(alias="tipoContenido")
    motivo: str
    evidencia: Any
    estado: str
    fecha: datetime
    decision: str | None = None
    observacion: str | None = None
    sancion: SanctionData | None = None

    @classmethod
    def from_report(
        cls, report: Report, *, sancion: Sanction | None = None
    ) -> ReportData:
        return cls(
            id=report.id,
            contenido_id=report.contenido_id,
            tipo_contenido=report.tipo_contenido,
            motivo=report.motivo,
            evidencia=report.evidencia,
            estado=report.estado,
            fecha=report.fecha,
            decision=report.decision,
            observacion=report.observacion,
            sancion=SanctionData.from_sanction(sancion) if sancion else None,
        )


class ReportQueueData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[ReportData]
    total: int
    pagina: int
    tamanio_pagina: int = Field(alias="tamanioPagina")


class ReportResolutionData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    reporte_id: str = Field(alias="reporteId")
    contenido_id: str = Field(alias="contenidoId")
    estado: str
    decision: str
    sancion: SanctionData | None = None
    observacion: str
    notificado: bool


@router.post(
    "/reports",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[ReportData],
    summary="Reportar contenido (FUN-35 / PRC-35)",
    description=(
        "Registra un reporte con motivo CAT-14 y evidencia. No permite más de "
        "un reporte abierto del mismo usuario sobre el mismo contenido y no "
        "expone la identidad del reportante."
    ),
    responses=_ERROR_RESPONSES,
)
def create_report(
    payload: ReportCreateRequest,
    service: ModerationService = Depends(get_moderation_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[ReportData]:
    report = service.create_report(
        actor=actor,
        contenido_id=payload.contenido_id,
        tipo_contenido=payload.tipo_contenido,
        motivo=payload.motivo,
        evidencia=payload.evidencia,
    )
    return ok(
        "Reporte registrado correctamente.",
        ReportData.from_report(report),
    )


@router.get(
    "/publication-control/reports",
    response_model=ApiResponse[ReportQueueData],
    summary="Consultar reportes (FUN-36 / PRC-36)",
    description=(
        "Solo administradores. Devuelve los reportes ordenados por antigüedad, "
        "con evidencia restringida y sin revelar la identidad del reportante."
    ),
    responses=_ERROR_RESPONSES,
)
def list_reports(
    estado: str | None = Query(default=None, description="Estado del reporte."),
    pagina: int = Query(default=1, ge=1, description="Página (base 1)."),
    tamanio: int = Query(default=20, ge=1, le=100, description="Elementos por página."),
    service: ModerationService = Depends(get_moderation_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[ReportQueueData]:
    reports, total, pagina_actual = service.list_reports(
        actor, estado=estado, pagina=pagina, tamanio=tamanio
    )
    return ok(
        "Reportes consultados correctamente.",
        ReportQueueData(
            items=[
                ReportData.from_report(report, sancion=service.sanction_of(report))
                for report in reports
            ],
            total=total,
            pagina=pagina_actual,
            tamanio_pagina=tamanio,
        ),
    )


@router.patch(
    "/publication-control/reports/{report_id}",
    response_model=ApiResponse[ReportResolutionData],
    summary="Resolver reporte (FUN-36 / PRC-36)",
    description=(
        "Solo administradores. Desestima el reporte o registra la decisión de "
        "sancionar, opcionalmente con la sanción CAT-15 en la misma operación. "
        "Notifica a las partes y audita la decisión."
    ),
    responses=_ERROR_RESPONSES,
)
def resolve_report(
    report_id: str,
    payload: ReportResolveRequest,
    service: ModerationService = Depends(get_moderation_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[ReportResolutionData]:
    sancion_payload = (
        payload.sancion.model_dump(exclude_none=True) if payload.sancion else None
    )
    report, sanction, notificado = service.resolve_report(
        report_id,
        actor=actor,
        decision=payload.decision,
        observacion=payload.observacion,
        sancion=sancion_payload,
    )
    return ok(
        "Reporte resuelto correctamente.",
        ReportResolutionData(
            reporte_id=report.id,
            contenido_id=report.contenido_id,
            estado=report.estado,
            decision=report.decision or "",
            sancion=SanctionData.from_sanction(sanction) if sanction else None,
            observacion=report.observacion or "",
            notificado=notificado,
        ),
    )


@router.post(
    "/publication-control/sanctions",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[SanctionData],
    summary="Aplicar sanción (FUN-37 / PRC-37)",
    description=(
        "Solo administradores. Aplica una sanción CAT-15; la suspensión "
        "temporal exige días dentro del máximo CAT-16. El contenido sancionado "
        "se archiva o restringe y las partes son notificadas."
    ),
    responses=_ERROR_RESPONSES,
)
def apply_sanction(
    payload: SanctionCreateRequest,
    service: ModerationService = Depends(get_moderation_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[SanctionData]:
    sanction, _, _ = service.apply_sanction(
        payload.reporte_id,
        actor=actor,
        tipo=payload.tipo,
        duracion_dias=payload.duracion_dias,
        usuario_afectado=payload.usuario_afectado,
        observacion=payload.observacion,
        evidencia=payload.evidencia,
    )
    return ok(
        "Sanción aplicada correctamente.",
        SanctionData.from_sanction(sanction),
    )
