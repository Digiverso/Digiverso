"""Esquemas Pydantic del catálogo, HU-06 y roles/permisos (HU-04)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.domain.auth import Role
from app.domain.auth_parameters import AUTH_MODULO, AuthParameterVersion
from app.domain.category import Category
from app.domain.commerce_parameters import (
    COMMERCE_MODULE,
    CommerceParameterVersion,
)
from app.domain.product import MEDIO_ELIMINADO, Medio, Product
from app.domain.reporting import Report, Sanction
from app.domain.reviews import Rating, Review


class CategoryNode(BaseModel):
    """Nodo del árbol; ``hijos`` contiene las subcategorías activas."""

    model_config = ConfigDict(populate_by_name=True)

    id: str
    nombre: str
    descripcion: str | None = None
    padre_id: str | None = Field(default=None, alias="padreId")
    estado: str
    orden: int
    hijos: list[CategoryNode] = Field(default_factory=list)

    @classmethod
    def from_category(cls, category: Category) -> CategoryNode:
        return cls(
            id=category.id,
            nombre=category.nombre,
            descripcion=category.descripcion,
            padre_id=category.padre_id,
            estado=category.estado,
            orden=category.orden,
            hijos=[],
        )


class CategoryCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    nombre: str
    descripcion: str | None = None
    padre_id: str | None = Field(default=None, alias="padreId")
    orden: int = 0


class CategoryUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    nombre: str | None = None
    descripcion: str | None = None
    padre_id: str | None = Field(default=None, alias="padreId")
    orden: int | None = None


CategoryNode.model_rebuild()


# ------------------------------------------------------------ HU-08 (SUB-09)
class MedioItem(BaseModel):
    """Medio tal como lo declara el productor; se normaliza en el dominio."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    id: str | None = None
    tipo: str = "imagen"
    url: str
    orden: int = 0


class ProductCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    nombre: str
    descripcion: str
    precio: int
    moneda: str = "COP"
    edad_minima: int = Field(default=0, alias="edadMinima")
    edad_maxima: int = Field(default=99, alias="edadMaxima")
    categorias: list[str] = Field(default_factory=list)
    medios: list[MedioItem | str] = Field(default_factory=list)
    # Se acepta pero se ignora: el autor siempre se toma del token (HU-08).
    autor_id: str | None = Field(
        default=None,
        alias="autorId",
        description="Ignorado: el autor se obtiene del token de autenticación.",
    )


class ProductUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    nombre: str | None = None
    descripcion: str | None = None
    precio: int | None = None
    moneda: str | None = None
    edad_minima: int | None = Field(default=None, alias="edadMinima")
    edad_maxima: int | None = Field(default=None, alias="edadMaxima")
    categorias: list[str] | None = None
    medios: list[MedioItem | str] | None = None
    autor_id: str | None = Field(
        default=None,
        alias="autorId",
        description="Ignorado: no se puede cambiar la autoría del producto.",
    )


class MedioResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str | None = None
    tipo: str
    url: str
    orden: int = 0
    estado: str = "activo"


class LicenciaUsuarioResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    producto_id: str = Field(alias="productoId")
    actor_id: str = Field(default="", alias="actorId")
    tipo: str
    vigente: bool
    creado_en: str = Field(alias="creadoEn")


class ProductResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    nombre: str
    descripcion: str
    precio: int
    moneda: str
    edad_minima: int = Field(alias="edadMinima")
    edad_maxima: int = Field(alias="edadMaxima")
    autor: str = ""
    calificacion: float = 0.0
    miniatura: str | None = None
    categoria: str | None = None
    categorias: list[str]
    estado: str
    # HU-10: el identificador del productor y el total de licencias solo se
    # exponen al propio autor o a un administrador.
    autor_id: str | None = Field(default=None, alias="autorId")
    medios: list[MedioResponse]
    creado_en: datetime = Field(alias="creadoEn")
    actualizado_en: datetime = Field(alias="actualizadoEn")
    licencias_activas: int = Field(default=0, alias="licenciasActivas")
    licencia: LicenciaUsuarioResponse | None = None

    @classmethod
    def from_product(
        cls,
        product: Product,
        *,
        licencias_activas: int = 0,
        incluir_privados: bool = True,
        categoria: str | None = None,
        licencia: dict[str, Any] | None = None,
    ) -> ProductResponse:
        return cls(
            id=product.id,
            nombre=product.nombre,
            descripcion=product.descripcion,
            precio=product.precio,
            moneda=product.moneda,
            edad_minima=product.edad_minima,
            edad_maxima=product.edad_maxima,
            autor=product.autor_nombre or "Autor Digiverso",
            calificacion=product.calificacion,
            miniatura=product.miniatura,
            categoria=categoria,
            categorias=product.categorias,
            estado=product.estado,
            autor_id=product.autor_id if incluir_privados else None,
            medios=[
                MedioResponse(
                    id=medio.id,
                    tipo=medio.tipo,
                    url=medio.url,
                    orden=medio.orden,
                    estado=medio.estado,
                )
                for medio in sorted(product.medios, key=lambda item: item.orden)
                if medio.visible
            ],
            creado_en=product.creado_en,
            actualizado_en=product.actualizado_en,
            licencias_activas=licencias_activas if incluir_privados else 0,
            licencia=LicenciaUsuarioResponse(**licencia) if licencia else None,
        )


class ProductTransition(ProductResponse):
    """Respuesta de una transición: estado resultante y fecha efectiva."""

    estado_anterior: str = Field(alias="estadoAnterior")
    transicion: str
    fecha: datetime

    @classmethod
    def from_product(
        cls,
        product: Product,
        *,
        estado_anterior: str,
        transicion: str,
        licencias_activas: int = 0,
    ) -> ProductTransition:
        return cls(
            **ProductResponse.from_product(
                product, licencias_activas=licencias_activas
            ).model_dump(by_alias=False),
            estado_anterior=estado_anterior,
            transicion=transicion,
            fecha=product.estado_desde,
        )


ProductResponse.model_rebuild()
ProductTransition.model_rebuild()


# ------------------------------------------------------------ HU-15 (SUB-17/18/19)
class LicenseResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    producto_id: str = Field(alias="productoId")
    comprador_id: str = Field(alias="compradorId")
    estado: str
    condiciones: str
    fecha_emision: datetime = Field(alias="fechaEmision")


class DownloadResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    url: str
    expira_en: datetime = Field(alias="expiraEn")
    nombre_archivo: str = Field(alias="nombreArchivo")


class PurchaseLicenseSummary(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    estado: str
    condiciones: str
    fecha_emision: datetime = Field(alias="fechaEmision")


class PurchaseHistoryItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    comprador_id: str = Field(alias="compradorId")
    producto_id: str = Field(alias="productoId")
    estado: str
    precio: int
    moneda: str
    nombre_archivo: str = Field(alias="nombreArchivo")
    descargas: int
    fecha_compra: datetime = Field(alias="fechaCompra")
    licencia: PurchaseLicenseSummary | None = None


class PurchaseHistoryPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[PurchaseHistoryItem]
    total: int
    pagina: int
    tamanio_pagina: int = Field(alias="tamanioPagina")


LicenseResponse.model_rebuild()
DownloadResponse.model_rebuild()
PurchaseHistoryItem.model_rebuild()
PurchaseHistoryPage.model_rebuild()

# ------------------------------------------------------------ HU-16 (SUB-20)
class ProducerSaleItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    venta_id: str = Field(alias="ventaId")
    orden_id: str = Field(alias="ordenId")
    productor_id: str = Field(alias="productorId")
    producto_id: str = Field(alias="productoId")
    producto: str
    monto: int
    comision: int
    neto: int
    moneda: str
    fecha: datetime
    liquidacion_id: str | None = Field(default=None, alias="liquidacionId")


class ProducerSalesPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[ProducerSaleItem]
    total: int
    total_monto: int = Field(alias="totalMonto")
    total_comision: int = Field(alias="totalComision")
    total_neto: int = Field(alias="totalNeto")
    pagina: int
    tamanio_pagina: int = Field(alias="tamanioPagina")


class PayoutPeriod(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    desde: datetime
    hasta: datetime


class ProducerPayoutItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    payout_id: str = Field(alias="payoutId")
    periodo: PayoutPeriod
    total: int
    moneda: str
    estado: str
    creada_en: datetime = Field(alias="creadaEn")


class ProducerPayoutsPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[ProducerPayoutItem]
    total: int
    pagina: int
    tamanio_pagina: int = Field(alias="tamanioPagina")


ProducerSalesPage.model_rebuild()
ProducerPayoutItem.model_rebuild()
ProducerPayoutsPage.model_rebuild()


# ------------------------------------------------------------ HU-09 (SUB-10)
class MediaUploadResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    producto_id: str = Field(alias="productoId")
    tipo: str
    url: str
    orden: int
    estado: str
    total_medios: int = Field(alias="totalMedios")

    @classmethod
    def from_medio(
        cls, producto_id: str, medio: Medio, *, total_medios: int
    ) -> MediaUploadResponse:
        return cls(
            id=medio.id,
            producto_id=producto_id,
            tipo=medio.tipo,
            url=medio.url,
            orden=medio.orden,
            estado=medio.estado,
            total_medios=total_medios,
        )


class MediaDeleteResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    producto_id: str = Field(alias="productoId")
    estado: str = MEDIO_ELIMINADO
    total_medios: int = Field(alias="totalMedios")
    medios: list[MedioResponse]


MediaUploadResponse.model_rebuild()
MediaDeleteResponse.model_rebuild()


# ------------------------------------------------------------ HU-06 (SUB-07)
class AuthParameterValidationSchema(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    tipo: str
    minimo: int | None = None
    maximo: int | None = None
    requerido: bool = True


class AuthParameterDetail(BaseModel):
    """Metadato completo de un parámetro: código, valor, tipo y validación."""

    model_config = ConfigDict(populate_by_name=True)

    codigo: str
    nombre: str
    descripcion: str
    modulo: str
    valor: int
    tipo: str
    validacion: AuthParameterValidationSchema
    dependencias: list[str] = Field(default_factory=list)


class AuthParametersData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    version: int
    vigente_desde: datetime = Field(alias="vigenteDesde")
    modulo: str
    parametros: dict[str, int]
    definiciones: list[AuthParameterDetail]
    actualizado_por: str | None = Field(default=None, alias="actualizadoPor")
    motivo: str = ""

    @classmethod
    def from_version(
        cls, version: AuthParameterVersion, definiciones: list[AuthParameterDetail]
    ) -> AuthParametersData:
        return cls(
            version=version.version,
            vigente_desde=version.vigente_desde,
            modulo=version.modulo,
            parametros=dict(version.valores),
            definiciones=definiciones,
            actualizado_por=version.actor_id or None,
            motivo=version.motivo,
        )


class AuthParameterVersionItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    version: int
    vigente_desde: datetime = Field(alias="vigenteDesde")
    modulo: str
    parametros: dict[str, int]
    anteriores: dict[str, int]
    actor_id: str = Field(alias="actorId")
    actor_roles: list[str] = Field(alias="actorRoles")
    motivo: str = ""
    actual: bool = False

    @classmethod
    def from_version(
        cls, version: AuthParameterVersion, *, actual: bool = False
    ) -> AuthParameterVersionItem:
        return cls(
            version=version.version,
            vigente_desde=version.vigente_desde,
            modulo=version.modulo,
            parametros=dict(version.valores),
            anteriores=dict(version.anteriores),
            actor_id=version.actor_id,
            actor_roles=list(version.actor_roles),
            motivo=version.motivo,
            actual=actual,
        )


class AuthParametersHistoryData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    version_actual: int = Field(alias="versionActual")
    total: int
    versiones: list[AuthParameterVersionItem]


class AuthParametersUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    modulo: str = AUTH_MODULO
    parametros: dict[str, Any]
    motivo: str | None = None


class CommerceParameterDetail(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    codigo: str
    nombre: str
    descripcion: str
    modulo: str = COMMERCE_MODULE
    valor: int | str
    tipo: str
    validacion: dict[str, Any]


class CommerceParametersData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    version: int
    vigente_desde: datetime = Field(alias="vigenteDesde")
    modulo: str = COMMERCE_MODULE
    parametros: dict[str, int | str]
    definiciones: list[CommerceParameterDetail]
    actualizado_por: str | None = Field(default=None, alias="actualizadoPor")
    motivo: str = ""

    @classmethod
    def from_version(
        cls,
        version: CommerceParameterVersion,
        definiciones: list[CommerceParameterDetail],
    ) -> CommerceParametersData:
        return cls(
            version=version.version,
            vigente_desde=version.vigente_desde,
            parametros=dict(version.valores),
            definiciones=definiciones,
            actualizado_por=version.actor_id or None,
            motivo=version.motivo,
        )


class CommerceParameterVersionItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    version: int
    vigente_desde: datetime = Field(alias="vigenteDesde")
    modulo: str = COMMERCE_MODULE
    parametros: dict[str, int | str]
    anteriores: dict[str, int | str]
    actor_id: str = Field(alias="actorId")
    actor_roles: list[str] = Field(alias="actorRoles")
    motivo: str = ""
    actual: bool = False

    @classmethod
    def from_version(
        cls, version: CommerceParameterVersion, *, actual: bool = False
    ) -> CommerceParameterVersionItem:
        return cls(
            version=version.version,
            vigente_desde=version.vigente_desde,
            parametros=dict(version.valores),
            anteriores=dict(version.anteriores),
            actor_id=version.actor_id,
            actor_roles=list(version.actor_roles),
            motivo=version.motivo,
            actual=actual,
        )


class CommerceParametersHistoryData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    version_actual: int = Field(alias="versionActual")
    total: int
    versiones: list[CommerceParameterVersionItem]


class CommerceParametersUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    parametros: dict[str, Any]
    motivo: str | None = None


class ReviewCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    calificacion: Any
    texto: Any


class ReviewItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    product_id: str = Field(alias="productId")
    user_id: str = Field(alias="userId")
    calificacion: int
    texto: str
    fecha: datetime

    @classmethod
    def from_review(cls, review: Review) -> ReviewItem:
        return cls(
            id=review.id,
            product_id=review.product_id,
            user_id=review.user_id,
            calificacion=review.calificacion,
            texto=review.texto,
            fecha=review.fecha,
        )


class ReviewPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[ReviewItem]
    total: int
    pagina: int
    tamanio_pagina: int = Field(alias="tamanioPagina")


class RatingData(BaseModel):
    promedio: float
    total: int
    distribucion: dict[int, int]

    @classmethod
    def from_rating(cls, rating: Rating) -> RatingData:
        return cls(
            promedio=rating.promedio,
            total=rating.total,
            distribucion=dict(rating.distribucion),
        )


# ------------------------------------------------------------ HU-10 (SUB-11/12)
class ProductSearchItem(BaseModel):
    """Ítem público de búsqueda/vitrina: sin identificadores privados."""

    model_config = ConfigDict(populate_by_name=True)

    id: str
    nombre: str
    precio: int
    moneda: str
    autor: str
    categoria: str | None = None
    categoria_id: str | None = Field(default=None, alias="categoriaId")
    calificacion: float = 0.0
    miniatura: str | None = None
    edad_minima: int = Field(alias="edadMinima")
    edad_maxima: int = Field(alias="edadMaxima")

    @classmethod
    def from_product(
        cls, product: Product, *, categoria: str | None = None
    ) -> ProductSearchItem:
        return cls(
            id=product.id,
            nombre=product.nombre,
            precio=product.precio,
            moneda=product.moneda,
            autor=product.autor_nombre or "Autor Digiverso",
            categoria=categoria or product.categoria_id,
            categoria_id=product.categoria_id,
            calificacion=product.calificacion,
            miniatura=product.miniatura,
            edad_minima=product.edad_minima,
            edad_maxima=product.edad_maxima,
        )


class ProductSearchPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[ProductSearchItem]
    total: int
    pagina: int
    tamanio_pagina: int = Field(alias="tamanioPagina")


class ShowcaseCategory(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    nombre: str
    total: int
    productos: list[ProductSearchItem]


class ShowcaseData(BaseModel):
    categorias: list[ShowcaseCategory]
    total: int


# ------------------------------------------------------------ HU-04 (SUB-05)
class RoleAssignmentRequest(BaseModel):
    """Cuerpo de PRC-09; ``rol`` se valida en el servicio contra AUT-09."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    rol: str = Field(
        ...,
        validation_alias=AliasChoices("rol", "role"),
        description="Rol permitido por AUT-09: consumidor, productor o administrador.",
    )


class RoleAssignmentData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    usuario_id: str = Field(alias="usuarioId")
    rol_anterior: Role = Field(alias="rolAnterior")
    rol_nuevo: Role = Field(alias="rolNuevo")


class UserPermissionsData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    usuario_id: str = Field(alias="usuarioId")
    rol: Role
    permisos: list[str]
    recursos: list[str]


# ------------------------------------------------------------ HU-05 (SUB-06)
class NotificationPreferencesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    canales: list[str]
    tipos: list[str]


class NotificationPreferencesData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    canales: list[str]
    tipos: list[str]


class NotificationItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    tipo: str
    mensaje: str
    canal: str
    leida: bool
    fecha: datetime

    @classmethod
    def from_notification(cls, notification) -> NotificationItem:
        return cls(
            id=notification.id,
            tipo=notification.tipo.value,
            mensaje=notification.mensaje,
            canal=notification.canal.value,
            leida=notification.leida,
            fecha=notification.creado_en,
        )


class NotificationListData(BaseModel):
    items: list[NotificationItem]
    pagina: int
    total: int


class NotificationReadData(BaseModel):
    id: str
    leida: bool


# ------------------------------------------------------------ HU-11 (SUB-13)
class ReviewChecklistRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    autoria: bool = False
    edad: bool = False
    derechos: bool = False
    contenido: bool = False
    funciones: bool = False


class PublicationRejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    motivo: str | None = None
    observacion: str | None = None


class ReviewProductData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    nombre: str
    descripcion: str
    precio: int
    moneda: str
    edad_minima: int = Field(alias="edadMinima")
    edad_maxima: int = Field(alias="edadMaxima")
    categorias: list[str]
    estado: str

    @classmethod
    def from_product(cls, product: Product) -> ReviewProductData:
        return cls(
            id=product.id,
            nombre=product.nombre,
            descripcion=product.descripcion,
            precio=product.precio,
            moneda=product.moneda,
            edad_minima=product.edad_minima,
            edad_maxima=product.edad_maxima,
            categorias=list(product.categorias),
            estado=product.estado,
        )


class ReviewQueueItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    producto: ReviewProductData
    producto_id: str = Field(alias="productoId")
    autor_id: str = Field(alias="autorId")
    autor: str
    fecha_envio: datetime = Field(alias="fechaEnvio")
    medios: list[MedioResponse]
    politicas: list[str]

    @classmethod
    def from_product(cls, product: Product, *, autor: str, politicas: list[str]) -> ReviewQueueItem:
        return cls(
            producto=ReviewProductData.from_product(product),
            producto_id=product.id,
            autor_id=product.autor_id,
            autor=autor,
            fecha_envio=product.estado_desde,
            medios=[
                MedioResponse(
                    id=medio.id,
                    tipo=medio.tipo,
                    url=medio.url,
                    orden=medio.orden,
                    estado=medio.estado,
                )
                for medio in product.medios
                if medio.visible
            ],
            politicas=list(politicas),
        )


class ReviewQueueData(BaseModel):
    items: list[ReviewQueueItem]
    total: int


class PublicationApprovalData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    producto_id: str = Field(alias="productoId")
    estado: str
    fecha_publicacion: datetime = Field(alias="fechaPublicacion")
    notificado: bool


class PublicationRejectionData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    producto_id: str = Field(alias="productoId")
    estado: str
    motivo: str
    observacion: str
    notificado: bool

# ------------------------------------------------------------ HU-12 (SUB-13)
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


ReportData.model_rebuild()
ReportQueueData.model_rebuild()
ReportResolutionData.model_rebuild()
