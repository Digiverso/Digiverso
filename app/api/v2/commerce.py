"""Version 2 commerce API: payment, producer sales, and downloads."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.commerce_deps import (
    get_commerce_actor,
    get_commerce_client_ip,
    get_commerce_service,
    get_producer_actor,
)
from app.api.commerce_schemas import (
    DownloadData,
    LicenseData,
    PayoutsData,
    SalesData,
)
from app.api.v1.commerce import get_license
from app.core.responses import ApiResponse, ok
from app.domain.actor import Actor
from app.domain.exceptions import LicenseForbiddenError, PurchaseNotFoundError
from app.services.commerce import CommerceService

DOWNLOADS_PATH = "/api/v2/commerce/downloads"

router = APIRouter(
    prefix="/api/v2/commerce",
    tags=["Comercio · API v2"],
)


class PurchaseLicenseData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    estado: str


class PurchaseItemData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    producto_id: str = Field(alias="productoId")
    estado: str
    fecha_compra: str = Field(alias="fechaCompra")
    precio: int
    moneda: str
    licencia: PurchaseLicenseData | None = None


class HistoryData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[PurchaseItemData]
    pagina: int
    tamanio_pagina: int = Field(alias="tamanioPagina")
    total: int
    total_paginas: int = Field(alias="totalPaginas")


_ERROR_RESPONSES = {
    400: {"description": "Paginación inválida."},
    401: {"description": "Se requiere un actor autenticado."},
    403: {"description": "Operación no autorizada."},
    404: {"description": "La licencia o la compra no existe."},
    409: {"description": "La operación requiere una orden pagada."},
    410: {"description": "La URL firmada expiró."},
}


router.add_api_route(
    "/licenses/{license_id}",
    get_license,
    methods=["GET"],
    response_model=ApiResponse[LicenseData],
    responses=_ERROR_RESPONSES,
    summary="Consultar licencia",
)


@router.get(
    "/purchases/{purchase_id}/download",
    response_model=ApiResponse[DownloadData],
    responses=_ERROR_RESPONSES,
    summary="Solicitar una descarga firmada",
)
def download_product(
    purchase_id: str,
    request: Request,
    actor: Actor = Depends(get_commerce_actor),
    ip: str = Depends(get_commerce_client_ip),
    service: CommerceService = Depends(get_commerce_service),
) -> ApiResponse[DownloadData]:
    try:
        result = service.download(
            purchase_id,
            actor,
            ip=ip,
            base_url=str(request.base_url),
            download_path=DOWNLOADS_PATH,
            ttl_minutes=int(service.settings.commerce_download_ttl_minutes),
            reserve_on_issue=False,
        )
    except PurchaseNotFoundError as exc:
        raise LicenseForbiddenError(
            "La compra no está disponible para este usuario.",
            details={"codigo": "LICENSE_FORBIDDEN"},
        ) from exc
    return ok("Descarga autorizada correctamente.", DownloadData.from_result(result))


@router.get(
    "/purchases",
    response_model=ApiResponse[HistoryData],
    responses=_ERROR_RESPONSES,
    summary="Consultar historial de compras",
)
def purchase_history(
    pagina: str | None = Query(default=None, description="Página, desde 1."),
    tamanio_pagina: str | None = Query(
        default=None, alias="tamanioPagina", description="Elementos por página."
    ),
    orden: str = Query(default="fecha_desc", pattern="^fecha_(asc|desc)$"),
    actor: Actor = Depends(get_commerce_actor),
    service: CommerceService = Depends(get_commerce_service),
) -> ApiResponse[HistoryData]:
    data = service.history(
        actor,
        pagina=pagina,
        tamanio_pagina=tamanio_pagina,
        order=orden,
    )
    return ok("Historial de compras consultado correctamente.", HistoryData(**data))


@router.get(
    "/downloads/{token}",
    responses=_ERROR_RESPONSES,
    summary="Validar y acceder a una descarga firmada",
)
def resolve_signed_download(
    token: str,
    ip: str = Depends(get_commerce_client_ip),
    service: CommerceService = Depends(get_commerce_service),
) -> Response:
    payload = service.resolve_download(token, ip=ip, count_download=True)
    local_file = Path(payload.object_key)
    if local_file.is_file():
        return FileResponse(
            local_file,
            filename=local_file.name,
            media_type="application/octet-stream",
        )
    return RedirectResponse(service.storage_url(payload.object_key), status_code=307)


@router.get(
    "/producer/sales",
    response_model=ApiResponse[SalesData],
    responses=_ERROR_RESPONSES,
    summary="Consultar ventas del productor",
)
def producer_sales(
    pagina: str | None = Query(default=None, description="Página, desde 1."),
    tamanio_pagina: str | None = Query(
        default=None, alias="tamanioPagina", description="Elementos por página."
    ),
    actor: Actor = Depends(get_producer_actor),
    service: CommerceService = Depends(get_commerce_service),
) -> ApiResponse[SalesData]:
    data = service.list_sales(actor, pagina=pagina, tamanio_pagina=tamanio_pagina)
    return ok("Ventas consultadas correctamente.", SalesData(**data))


@router.get(
    "/producer/sales/export.csv",
    responses=_ERROR_RESPONSES,
    summary="Exportar ventas del productor a CSV",
)
def export_producer_sales(
    actor: Actor = Depends(get_producer_actor),
    service: CommerceService = Depends(get_commerce_service),
) -> Response:
    return Response(
        content=service.exportar_ventas_csv(actor, product_id_header="productoId"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="ventas.csv"'},
    )


@router.get(
    "/producer/payouts",
    response_model=ApiResponse[PayoutsData],
    responses=_ERROR_RESPONSES,
    summary="Consultar liquidaciones del productor",
)
def producer_payouts(
    pagina: str | None = Query(default=None, description="Página, desde 1."),
    tamanio_pagina: str | None = Query(
        default=None, alias="tamanioPagina", description="Elementos por página."
    ),
    actor: Actor = Depends(get_producer_actor),
    service: CommerceService = Depends(get_commerce_service),
) -> ApiResponse[PayoutsData]:
    data = service.list_payouts(actor, pagina=pagina, tamanio_pagina=tamanio_pagina)
    return ok("Liquidaciones consultadas correctamente.", PayoutsData(**data))


@router.get(
    "/producer/payouts/export.csv",
    responses=_ERROR_RESPONSES,
    summary="Exportar liquidaciones del productor a CSV",
)
def export_producer_payouts(
    actor: Actor = Depends(get_producer_actor),
    service: CommerceService = Depends(get_commerce_service),
) -> Response:
    return Response(
        content=service.exportar_liquidaciones_csv(actor),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="liquidaciones.csv"'},
    )
