"""Endpoints de Comercio: licencias, descargas e historial (HU-15)."""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import FileResponse, StreamingResponse

from app.api.deps import get_actor, get_commerce_service
from app.api.schemas import (
    DownloadResponse,
    LicenseResponse,
    ProducerPayoutsPage,
    ProducerSalesPage,
    PurchaseHistoryPage,
)
from app.core.responses import ApiResponse, ok
from app.domain.actor import Actor
from app.domain.exceptions import CommerceForbiddenError
from app.services.commerce import CommerceService

router = APIRouter(prefix="/api/v1/commerce", tags=["Comercio · Licencias y compras"])


def _require_producer(actor: Actor) -> None:
    if not actor.is_producer:
        raise CommerceForbiddenError("Esta operación requiere el rol productor.")


def _csv_cell(value: object) -> object:
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


@router.get(
    "/licenses/{license_id}",
    response_model=ApiResponse[LicenseResponse],
    summary="Consultar licencia (FUN-45 / PRC-45)",
)
def get_license(
    license_id: str,
    service: CommerceService = Depends(get_commerce_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[LicenseResponse]:
    license_data = service.get_license(license_id, actor=actor)
    return ok(
        "Licencia consultada correctamente.",
        LicenseResponse(**license_data),
    )


@router.get(
    "/purchases/{purchase_id}/download",
    response_model=ApiResponse[DownloadResponse],
    summary="Solicitar URL de descarga (FUN-46 / PRC-46)",
)
def request_download(
    purchase_id: str,
    request: Request,
    service: CommerceService = Depends(get_commerce_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[DownloadResponse]:
    download = service.prepare_download(
        purchase_id, actor=actor, base_url=str(request.base_url)
    )
    return ok("URL de descarga generada correctamente.", DownloadResponse(**download))


@router.get(
    "/downloads/{token}",
    response_class=FileResponse,
    summary="Descargar archivo mediante URL firmada",
    responses={
        403: {"description": "Firma inválida o límite alcanzado."},
        410: {"description": "URL expirada."},
    },
)
def download_file(
    token: str,
    request: Request,
    service: CommerceService = Depends(get_commerce_service),
) -> Response:
    asset, filename = service.consume_download(
        token, remote_ip=request.client.host if request.client else None
    )
    if not isinstance(asset, Path):

        def stream():
            try:
                yield from asset.iter_chunks(chunk_size=64 * 1024)
            finally:
                asset.close()

        return StreamingResponse(
            stream(),
            media_type="application/octet-stream",
            headers={
                "Content-Disposition": (
                    "attachment; filename*=UTF-8''" + quote(filename)
                )
            },
        )
    return FileResponse(
        path=asset,
        filename=filename,
        media_type="application/octet-stream",
    )


@router.get(
    "/purchases",
    response_model=ApiResponse[PurchaseHistoryPage],
    summary="Consultar historial de compras (FUN-47 / PRC-47)",
)
def list_purchases(
    pagina: int = Query(default=1, ge=1),
    tamanio_pagina: int = Query(default=20, alias="tamanioPagina", ge=1, le=100),
    orden: Literal["fecha_asc", "fecha_desc"] = Query(default="fecha_desc"),
    service: CommerceService = Depends(get_commerce_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[PurchaseHistoryPage]:
    page = service.list_purchases(
        actor=actor,
        pagina=pagina,
        tamanio_pagina=tamanio_pagina,
        orden=orden,
    )
    return ok(
        "Historial de compras consultado correctamente.",
        PurchaseHistoryPage(**page),
    )


@router.get(
    "/producer/sales",
    response_model=ApiResponse[ProducerSalesPage],
    summary="Consultar ventas del productor (FUN-50 / PRC-50)",
)
def list_producer_sales(
    pagina: int = Query(default=1, ge=1),
    tamanio_pagina: int = Query(default=20, alias="tamanioPagina", ge=1, le=100),
    orden: Literal["fecha_asc", "fecha_desc"] = Query(default="fecha_desc"),
    service: CommerceService = Depends(get_commerce_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[ProducerSalesPage]:
    _require_producer(actor)
    sales = service.list_sales(
        actor=actor,
        pagina=pagina,
        tamanio_pagina=tamanio_pagina,
        orden=orden,
    )
    return ok("Ventas consultadas correctamente.", ProducerSalesPage(**sales))


@router.get(
    "/producer/payouts",
    response_model=ApiResponse[ProducerPayoutsPage],
    summary="Consultar liquidaciones del productor (FUN-51 / PRC-51)",
)
def list_producer_payouts(
    pagina: int = Query(default=1, ge=1),
    tamanio_pagina: int = Query(default=20, alias="tamanioPagina", ge=1, le=100),
    orden: Literal["fecha_asc", "fecha_desc"] = Query(default="fecha_desc"),
    service: CommerceService = Depends(get_commerce_service),
    actor: Actor = Depends(get_actor),
) -> ApiResponse[ProducerPayoutsPage]:
    _require_producer(actor)
    payouts = service.list_payouts(
        actor=actor,
        pagina=pagina,
        tamanio_pagina=tamanio_pagina,
        orden=orden,
    )
    return ok("Liquidaciones consultadas correctamente.", ProducerPayoutsPage(**payouts))


@router.get(
    "/producer/sales/export.csv",
    response_class=Response,
    summary="Exportar ventas del productor a CSV",
)
def export_producer_sales(
    service: CommerceService = Depends(get_commerce_service),
    actor: Actor = Depends(get_actor),
) -> Response:
    _require_producer(actor)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(
        ["ventaId", "ordenId", "productoId", "producto", "monto", "comision", "neto", "moneda", "fecha"]
    )
    for sale in service.sales_export(actor=actor):
        writer.writerow(
            _csv_cell(sale[key])
            for key in (
                "ventaId",
                "ordenId",
                "productoId",
                "producto",
                "monto",
                "comision",
                "neto",
                "moneda",
                "fecha",
            )
        )
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="ventas.csv"'},
    )


@router.get(
    "/producer/payouts/export.csv",
    response_class=Response,
    summary="Exportar liquidaciones del productor a CSV",
)
def export_producer_payouts(
    service: CommerceService = Depends(get_commerce_service),
    actor: Actor = Depends(get_actor),
) -> Response:
    _require_producer(actor)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["payoutId", "periodoDesde", "periodoHasta", "total", "moneda", "estado"])
    for payout in service.payouts_export(actor=actor):
        writer.writerow(
            [
                _csv_cell(payout["payoutId"]),
                _csv_cell(payout["periodo"]["desde"]),
                _csv_cell(payout["periodo"]["hasta"]),
                payout["total"],
                _csv_cell(payout["moneda"]),
                _csv_cell(payout["estado"]),
            ]
        )
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="liquidaciones.csv"'},
    )
