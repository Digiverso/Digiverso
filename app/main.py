"""Punto de entrada de la API Digiverso (autenticación + catálogo)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

from app.api.auth_router import router as auth_router
from app.api.dependencies import build_auth_service
from app.api.errors import register_exception_handlers
from app.api.v1.admin_auth_parameters import router as admin_auth_parameters_router
from app.api.v1.admin_catalog_parameters import router as admin_catalog_parameters_router
from app.api.v1.admin_commerce_parameters import (
    router as admin_commerce_parameters_v1_router,
)
from app.api.v2.admin_commerce_parameters import (
    router as admin_commerce_parameters_router,
)
<<<<<<< HEAD
from app.api.v1.admin_community_parameters import (
    router as admin_community_parameters_router,
)
=======
from app.api.v1.admin_community_parameters import router as admin_community_parameters_router
>>>>>>> origin/development
from app.api.v1.admin_users import router as admin_users_router
from app.api.v1.categories import router as categories_router
from app.api.v1.commerce import router as commerce_router
from app.api.v1.media import router as media_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.orders import router as orders_router
from app.api.v1.products import router as products_router
from app.api.v1.publication_control import router as publication_control_router
<<<<<<< HEAD
from app.api.v1.reporting import router as legacy_reporting_router
from app.api.v2.reviews import router as reviews_router
from app.api.v2.reports import control_router as publication_control_reports_router
from app.api.v2.reports import reports_router
=======
from app.api.v1.reviews import router as reviews_router
from app.api.v1.reports import control_router as publication_control_reports_router
from app.api.v1.reports import reports_router
>>>>>>> origin/development
from app.api.v1.showcase import router as showcase_router
from app.api.v1.users import router as users_router
from app.api.v2.commerce import router as commerce_v2_router
from app.cache.auth_parameters import InMemoryAuthParametersCache
from app.cache.catalog_parameters import InMemoryCatalogParametersCache
from app.cache.category_tree import InMemoryCategoryTreeCache
from app.cache.commerce_parameters import InMemoryCommerceParametersCache
<<<<<<< HEAD
=======
from app.cache.ratings import InMemoryRatingCache
>>>>>>> origin/development
from app.cache.community_parameters import InMemoryCommunityParametersCache
from app.cache.showcase import InMemoryShowcaseCache
from app.cache.ratings import InMemoryRatingCache
from app.core.config import Settings, get_settings, settings as default_settings
from app.core.responses import ApiResponse, ok
from app.domain.exceptions import CatalogError
from app.repository.audit import SQLiteAuditRepository
from app.repository.auth_parameters import SQLiteAuthParameterRepository
from app.repository.commerce_parameters import SQLiteCommerceParameterRepository
from app.repository.community_parameters import SQLiteCommunityParameterRepository
from app.repository.email_repository import build_notification_sender
from app.repository.events import InMemoryEventBus
from app.repository.notifications import notification_repository
from app.repository.orders import SQLiteOrderRepository
from app.repository.categories import SQLiteCategoryRepository
from app.repository.auth_repository import auth_repository
from app.repository.commerce import SQLiteCommerceRepository
# Se importa después de las líneas compartidas para no colisionar con HU-11/HU-12.
from app.repository.catalog_parameters import SQLiteCatalogParameterRepository
from app.repository.community_parameters import SQLiteCommunityParameterRepository
from app.repository.database import Database
from app.repository.photo_storage import build_photo_storage
from app.repository.products import SQLiteProductRepository
from app.repository.reviews import SQLiteReviewRepository
from app.repository.reports import ReportRepository
from app.repository.reporting import SQLiteReportRepository
from app.services.auth_parameters import AuthParametersService
from app.services.catalog_parameters import CatalogParametersService
from app.services.categories import CategoryService
from app.services.commerce import CommerceService, LicensePurchaseGateway
from app.services.commerce_parameters import CommerceParametersService
from app.services.community_parameters import (
    CommunityParametersService,
    bind_community_consumers,
)
from app.services.media import MediaService
from app.services.notifications import NotificationService
from app.services.orders import OrderService
from app.services.products import ProductService
from app.services.publication_control import PublicationControlService
from app.services.reviews import ReviewService
from app.services.profile_service import ProfileService
from app.services.reports import ReportService
from app.services.reporting import ModerationService
from app.services.reviews import ReviewService

# HU-19: se agrupan al final para no solapar las importaciones que añaden
# otras historias (HU-11/HU-12/HU-13/HU-18) en los mismos bloques.
from app.api.v1.community import router as community_router
from app.cache.community_feed import InMemoryCommunityFeedCache
from app.domain.community import CommunitySettings
from app.repository.community import SQLiteCommunityRepository
from app.services.community import CommunityService

DESCRIPTION = """
API REST de Digiverso con arquitectura de capas.

## Módulos

- **Autenticación**: registro, verificación de correo, sesión y perfil de usuario.
<<<<<<< HEAD
- **Comunidad**: seguimiento, feed, intereses, recomendaciones y parámetros versionados (HU-21).
=======
- **Comunidad**: seguimiento, feed de seguidos, intereses, recomendaciones y parametrización versionada (HU-19/HU-21).
>>>>>>> origin/development
- **Roles y permisos**: asignación de roles (AUT-09) y consulta/validación de permisos.
- **Notificaciones**: preferencias, bandeja, lectura y cola de entrega (AUT-10/AUT-11).
- **Administración**: consulta y actualización versionada de los parámetros de autenticación.
- **Catálogo**: árbol de categorías, ciclo de vida de productos, medios del producto, búsqueda/vitrina y control de publicaciones (HU-11).
- **Comercio**: licencias de uso, descargas con URL firmada e historial de compras (HU-15).
- **Comunidad**: reseñas verificadas, consulta paginada y calificación promedio (HU-18).
- **Catálogo**: reportes y sanciones (HU-12).
- **Comercio**: órdenes y pagos (HU-14).
- **Parámetros de comercio**: consulta y actualización versionada de los parámetros de comisión, pagos y liquidaciones (HU-17).
- **Root**: estado del servicio.

Todas las respuestas usan el sobre `message`, `data` y `success`.
"""


class _CommerceV2Settings:
    """Translate legacy COM settings into the v2 parameter field names."""

    _FIELD_ALIASES = {
        "commerce_download_ttl_minutes": "commerce_download_url_minutes",
        "commerce_max_downloads_v1": "commerce_max_downloads",
        "commerce_payout_days": "commerce_payout_delay_days",
        "commerce_payout_minimum": "commerce_minimum_payout",
    }

    def __init__(self, base: Any) -> None:
        self._base = base

    def __getattr__(self, name: str) -> Any:
        return getattr(self._base, self._FIELD_ALIASES.get(name, name))


def create_app(settings: Settings | None = None) -> FastAPI:
    """Fábrica de aplicación; facilita pruebas con bases de datos aisladas."""

    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        # HU-13: ``settings`` pasa a ser la vista que relee los parámetros CAT.
        nonlocal settings
        database = Database(settings.database_path)
        application.state.settings = settings
        application.state.database = database
        application.state.auth_parameters_service = AuthParametersService(
            repository=SQLiteAuthParameterRepository(database),
            audit_repository=SQLiteAuditRepository(database),
            cache=InMemoryAuthParametersCache(),
            settings=settings,
        )
        application.state.catalog_parameters_service = CatalogParametersService(
            repository=SQLiteCatalogParameterRepository(database),
            audit_repository=SQLiteAuditRepository(database),
            cache=InMemoryCatalogParametersCache(),
            settings=settings,
        )
        # HU-17: la vista de comercio se encadena con la del catálogo para que
        # ningún módulo pierda sus parámetros vigentes. Se crea con la vista de
        # catálogo como base y se reasigna la variable local antes de construir
        # el resto de servicios.
        application.state.commerce_parameters_service = CommerceParametersService(
            repository=SQLiteCommerceParameterRepository(database),
            audit_repository=SQLiteAuditRepository(database),
            cache=InMemoryCommerceParametersCache(),
            settings=application.state.catalog_parameters_service.settings_view,
        )
        application.state.commerce_parameters_service_v2 = CommerceParametersService(
            repository=SQLiteCommerceParameterRepository(
                database, table_name="commerce_parameter_versions_v2"
            ),
            audit_repository=SQLiteAuditRepository(database),
            cache=InMemoryCommerceParametersCache(),
            settings=_CommerceV2Settings(
                application.state.catalog_parameters_service.settings_view
            ),
        )
        # Los consumidores del catálogo y de comercio releen los parámetros
        # vigentes en cada operación a través de esta vista de Settings
        # (HU-13/HU-17). Se reasigna la variable local para que todos los
        # servicios creados después reciban la misma vista sin tocar sus líneas.
        settings = application.state.commerce_parameters_service.settings_view
        application.state.settings = settings
<<<<<<< HEAD
=======
        # HU-21: parametrización de comunidad. No reemplaza ``settings``: los
        # parámetros COMU se propagan a los consumidores al final del lifespan.
>>>>>>> origin/development
        application.state.community_parameters_service = CommunityParametersService(
            repository=SQLiteCommunityParameterRepository(database),
            audit_repository=SQLiteAuditRepository(database),
            cache=InMemoryCommunityParametersCache(),
            settings=settings,
        )
        auth_service = build_auth_service(
            settings,
            parameters=application.state.auth_parameters_service,
        )
        photo_storage = build_photo_storage(settings)
        application.state.auth_service = auth_service
        application.state.photo_storage = photo_storage
        application.state.profile_service = ProfileService(
            repo=auth_service.repo,
            settings=settings,
            photo_storage=photo_storage,
            clock=auth_service.clock,
        )
        application.state.category_service = CategoryService(
            repository=SQLiteCategoryRepository(database),
            audit_repository=SQLiteAuditRepository(database),
            cache=InMemoryCategoryTreeCache(),
            settings=settings,
        )
        product_repository = SQLiteProductRepository(database)
        # HU-19 se inicializa aquí, lejos del bloque de medios que otras
        # historias insertan justo antes de ``yield``.
        application.state.community_settings = CommunitySettings.from_env()
        application.state.community_feed_cache = InMemoryCommunityFeedCache()
        application.state.community_service = CommunityService(
            repository=SQLiteCommunityRepository(database),
            product_repository=product_repository,
            category_repository=SQLiteCategoryRepository(database),
            account_provider=auth_repository.obtener_cuenta_por_id,
            cache=application.state.community_feed_cache,
            settings=application.state.community_settings,
        )
        audit_repository = SQLiteAuditRepository(database)
        application.state.product_service = ProductService(
            repository=product_repository,
            category_repository=SQLiteCategoryRepository(database),
            audit_repository=audit_repository,
            settings=settings,
            showcase_cache=InMemoryShowcaseCache(),
            author_name_provider=lambda user_id: (
                account.nombre
                if (account := auth_repository.obtener_cuenta_por_id(user_id))
                else None
            ),
        )
        application.state.media_service = MediaService(
            repository=product_repository,
            audit_repository=audit_repository,
            settings=settings,
            showcase_cache=application.state.product_service.showcase_cache,
        )
        # Bus de eventos y notificador compartidos por HU-11 y HU-12 para que
        # ``application.state.event_bus`` exponga todos los eventos de dominio.
        # No se expone como ``notifications_service``: la bandeja construye el
        # suyo con el reloj de la sesión (HU-05).
        event_bus = getattr(application.state, "event_bus", None)
        if event_bus is None:
            event_bus = InMemoryEventBus()
            application.state.event_bus = event_bus
        notification_service = NotificationService(
            repo=notification_repository,
            settings=settings,
            clock=auth_service.clock,
            sender=build_notification_sender(settings),
        )
<<<<<<< HEAD
        application.state.notification_service = notification_service
        application.state.notifications_service = notification_service
=======
        application.state.rating_cache = InMemoryRatingCache()
        application.state.review_service = ReviewService(
            repository=SQLiteReviewRepository(database),
            product_repository=product_repository,
            purchase_gateway=LicensePurchaseGateway(product_repository),
            cache=application.state.rating_cache,
            event_bus=event_bus,
            settings=settings,
            showcase_cache=application.state.product_service.showcase_cache,
        )
>>>>>>> origin/development
        application.state.publication_control_service = PublicationControlService(
            repository=product_repository,
            audit_repository=audit_repository,
            settings=settings,
            event_bus=event_bus,
            notifier=notification_service,
            clock=auth_service.clock,
            showcase_cache=application.state.product_service.showcase_cache,
        )
        application.state.report_service = ReportService(
            repository=ReportRepository(database),
            audit_repository=audit_repository,
            settings=settings,
            event_bus=event_bus,
            product_repository=product_repository,
            notifier=notification_service,
            clock=auth_service.clock,
            showcase_cache=application.state.product_service.showcase_cache,
        )
        application.state.sanction_service = application.state.report_service
        application.state.moderation_service = ModerationService(
            repository=SQLiteReportRepository(database),
            product_repository=product_repository,
            audit_repository=audit_repository,
            settings=settings,
            notifier=notification_service,
            clock=auth_service.clock,
            account_repository=auth_repository,
            showcase_cache=application.state.product_service.showcase_cache,
        )
        application.state.commerce_service = CommerceService(
            repository=SQLiteCommerceRepository(database),
            product_repository=product_repository,
            audit_repository=audit_repository,
            settings=application.state.commerce_parameters_service_v2.settings_view,
            clock=auth_service.clock,
            notifier=notification_service,
        )
        application.state.review_service = ReviewService(
            repository=SQLiteReviewRepository(database),
            product_repository=product_repository,
            purchase_gateway=application.state.commerce_service,
            cache=InMemoryRatingCache(),
            event_bus=event_bus,
            settings=settings,
            clock=auth_service.clock,
            showcase_cache=application.state.product_service.showcase_cache,
        )
        event_bus.subscribe(
            "order.paid", application.state.commerce_service.handle_order_paid
        )
<<<<<<< HEAD
=======
        application.state.order_service = OrderService(
            repository=SQLiteOrderRepository(database),
            product_repository=product_repository,
            audit_repository=audit_repository,
            event_bus=event_bus,
            settings=settings,
            clock=auth_service.clock,
        )
        # HU-21: los servicios de comunidad pueden crearse en otras ramas; si
        # están presentes, sus ajustes y cachés se enlazan aquí sin importarlos.
>>>>>>> origin/development
        bind_community_consumers(
            application, application.state.community_parameters_service
        )
        yield

    application = FastAPI(
        title=settings.app_name,
        description=DESCRIPTION,
        version="1.0.0",
        contact={"name": "Soporte Digiverso", "email": "soporte@example.com"},
        license_info={"name": "Proyecto académico"},
        openapi_tags=[
            {
                "name": "Autenticación",
                "description": "Registro de visitantes, verificación de cuenta y acceso.",
            },
            {
                "name": "Administración · Parámetros de autenticación",
                "description": (
                    "Consulta, validación, versionamiento e historial de los parámetros "
                    "AUT-xx. Solo administradores con permiso explícito."
                ),
            },
            {
                "name": "Administración · Parámetros del catálogo",
                "description": (
                    "Consulta, validación, versionamiento e historial de los parámetros "
                    "CAT-xx. Solo administradores con permiso explícito."
                ),
            },
            {
                "name": "Administración · Parámetros de comercio",
                "description": (
                    "Consulta, validación, versionamiento e historial de los parámetros "
                    "COM-xx. Solo administradores con permiso explícito."
                ),
            },
            {
                "name": "Administración · Parámetros de comunidad",
                "description": (
<<<<<<< HEAD
                    "Consulta, validación, versionamiento e historial de parámetros "
                    "COMU-xx para las funciones de comunidad."
=======
                    "Consulta, validación, versionamiento e historial de los parámetros "
                    "COMU-xx. Solo administradores con permiso explícito."
>>>>>>> origin/development
                ),
            },
            {
                "name": "Administración · Usuarios y roles",
                "description": (
                    "Asignación de roles permitidos por AUT-09 con auditoría y "
                    "protección del último administrador."
                ),
            },
            {
                "name": "Usuarios",
                "description": (
                    "Consulta y edición del perfil, y consulta de permisos efectivos."
                ),
            },
            {
                "name": "Comunidad · Seguimiento y feed",
                "description": (
                    "Seguir/dejar de seguir, feed de seguidos, intereses y "
                    "recomendaciones (HU-19)."
                ),
            },
            {
                "name": "Usuarios · Notificaciones",
                "description": (
                    "Preferencias AUT-10, bandeja con retención AUT-11 y lectura "
                    "de notificaciones propias."
                ),
            },
            {
                "name": "Catálogo · Categorías",
                "description": "Creación, edición, desactivación y consulta del árbol.",
            },
            {
                "name": "Catálogo · Productos",
                "description": "Creación, edición, revisión, archivo y reactivación.",
            },
            {
                "name": "Catálogo · Medios del producto",
                "description": "Carga y eliminación lógica de imágenes y videos.",
            },
            {
                "name": "Catálogo · Búsqueda y vitrina",
                "description": "Búsqueda, filtros, vitrina por categoría y detalle público.",
            },
            {
                "name": "Comunidad · Reseñas y calificaciones",
                "description": (
                    "Publicación de reseñas verificadas, consulta paginada y "
                    "calificación promedio con distribución (HU-18)."
                ),
            },
            {
                "name": "Catálogo · Reportes",
                "description": (
                    "Reportes de contenido (CAT-14) y sanciones (CAT-15/CAT-16) "
                    "con evidencia, auditoría y notificación a las partes."
                ),
            },
            {
                "name": "Catálogo · Control de publicaciones",
                "description": "Cola de revisión, aprobación y rechazo con evidencia, evento y notificación.",
            },
            {
                "name": "Comercio · Licencias, descargas e historial",
                "description": (
                    "Licencias de uso, descargas con URL firmada (COM-08/COM-09) "
                    "e historial paginado de compras."
                ),
            },
            {
                "name": "Comercio · Órdenes y pagos (HU-14)",
                "description": (
                    "Creación de órdenes, checkout idempotente, confirmación de pago "
                    "con firma HMAC y cancelación de órdenes pendientes."
                ),
            },
            {
                "name": "Root",
                "description": "Información básica del servicio.",
            },
        ],
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        swagger_ui_parameters={
            "deepLinking": True,
            "displayRequestDuration": True,
            "persistAuthorization": True,
            "filter": True,
            "tryItOutEnabled": True,
        },
        debug=settings.app_debug,
        lifespan=lifespan,
    )

    # Manejadores de HU-01 (DomainError, HTTPException y Exception).
    register_exception_handlers(application)

    @application.exception_handler(CatalogError)
    async def handle_catalog_error(_: Request, exc: CatalogError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=jsonable_encoder(
                {
                    "message": exc.message,
                    "data": {"codigo": exc.code, **exc.details},
                    "success": False,
                }
            ),
        )

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errores = exc.errors()
        if request.url.path.startswith(
            (
                "/api/v1/auth",
                "/api/v1/admin/auth/",
                "/api/v1/admin/commerce/parameters",
                "/api/v1/admin/community/",
                "/api/v1/admin/users",
                "/api/v1/users",
            )
        ):
            # Formato acordado en HU-01 y reutilizado por HU-03/HU-06: 400 con campo/mensaje.
            detalle = [
                {
                    "campo": ".".join(
                        str(parte)
                        for parte in error.get("loc", ())
                        if parte not in {"body", "query", "path"}
                    ),
                    "mensaje": error.get("msg", "Dato inválido"),
                }
                for error in errores
            ]
            return JSONResponse(
                status_code=400,
                content={
                    "message": "La petición contiene datos inválidos.",
                    "data": {"codigo": "validacion", "detalle": detalle},
                    "success": False,
                },
            )

        # Formato de catálogo: 422 con la lista original de errores.
        return JSONResponse(
            status_code=422,
            content={
                "message": "Datos de la petición inválidos.",
                "data": {"errores": jsonable_encoder(errores)},
                "success": False,
            },
        )

    application.include_router(auth_router)
    application.include_router(community_router)
    application.include_router(admin_auth_parameters_router)
    application.include_router(admin_catalog_parameters_router)
    application.include_router(admin_commerce_parameters_v1_router)
    application.include_router(admin_commerce_parameters_router)
    application.include_router(admin_community_parameters_router)
    application.include_router(admin_users_router)
    application.include_router(users_router)
    application.include_router(notifications_router)
    application.include_router(categories_router)
    application.include_router(products_router)
    application.include_router(media_router)
    application.include_router(showcase_router)
    application.include_router(reviews_router)
    application.include_router(reports_router)
    application.include_router(publication_control_reports_router)
    application.include_router(publication_control_router)
    application.include_router(legacy_reporting_router)
    application.include_router(reviews_router)
    application.include_router(commerce_router)
<<<<<<< HEAD
    application.include_router(commerce_v2_router)
=======
    application.include_router(orders_router)
>>>>>>> origin/development

    @application.get(
        "/",
        tags=["Root"],
        response_model=ApiResponse[dict[str, str]],
        summary="Estado de la API",
    )
    def root() -> ApiResponse[dict[str, str]]:
        return ok(
            "Digiverso funcionando correctamente.",
            {"docs": "/docs", "version": "1.0.0", "status": "ok"},
        )

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=default_settings.app_port,
        reload=default_settings.app_debug,
    )
