"""Dependencias compartidas de la API de catálogo."""

from __future__ import annotations

from fastapi import Header, Request

from app.core.config import Settings
from app.core.security import ActorTokenManager
from app.cache.ratings import InMemoryRatingCache
from app.domain.actor import ADMIN_ROLE, Actor
from app.domain.exceptions import ForbiddenError
from app.repository.audit import SQLiteAuditRepository
from app.repository.auth_repository import auth_repository
from app.repository.email_repository import build_notification_sender
from app.repository.events import InMemoryEventBus
from app.repository.notifications import notification_repository
from app.repository.reports import ReportRepository
from app.repository.reviews import SQLiteReviewRepository
from app.repository.reporting import SQLiteReportRepository
from app.services.auth_parameters import AuthParametersService
from app.services.categories import CategoryService
from app.services.community import CommunityService
from app.services.media import MediaService
from app.services.notifications import NotificationService
from app.services.products import ProductService
from app.services.publication_control import PublicationControlService
from app.services.reviews import ReviewService
from app.services.reports import ReportService
from app.services.reviews import ReviewService
from app.services.reporting import ModerationService


def get_community_service(request: Request) -> CommunityService:
    return request.app.state.community_service


def get_auth_parameters_service(request: Request) -> AuthParametersService:
    return request.app.state.auth_parameters_service


def get_category_service(request: Request) -> CategoryService:
    return request.app.state.category_service


def get_product_service(request: Request) -> ProductService:
    return request.app.state.product_service


def get_media_service(request: Request) -> MediaService:
    return request.app.state.media_service


def get_review_service(request: Request) -> ReviewService:
    return request.app.state.review_service


def get_report_service(request: Request) -> ReportService:
    """Servicio de HU-12; se construye perezosamente si el factory no lo inyectó."""

    service = getattr(request.app.state, "report_service", None)
    if isinstance(service, ReportService):
        return service

    settings: Settings = request.app.state.settings
    database = request.app.state.database
    product_service = getattr(request.app.state, "product_service", None)
    auth_service = getattr(request.app.state, "auth_service", None)
    clock = getattr(auth_service, "clock", None)

    event_bus = getattr(request.app.state, "event_bus", None)
    if event_bus is None:
        event_bus = InMemoryEventBus()
        request.app.state.event_bus = event_bus

    service = ReportService(
        repository=ReportRepository(database),
        audit_repository=SQLiteAuditRepository(database),
        settings=settings,
        event_bus=event_bus,
        product_repository=getattr(product_service, "repository", None),
        notifier=NotificationService(
            repo=notification_repository,
            settings=settings,
            clock=clock,
            sender=build_notification_sender(settings),
        ),
        clock=clock,
        showcase_cache=getattr(product_service, "showcase_cache", None),
    )
    request.app.state.report_service = service
    return service


def get_moderation_service(request: Request) -> ModerationService:
    service = getattr(request.app.state, "moderation_service", None)
    if isinstance(service, ModerationService):
        return service

    settings: Settings = request.app.state.settings
    database = request.app.state.database
    product_service = request.app.state.product_service
    auth_service = getattr(request.app.state, "auth_service", None)
    notification_service = getattr(request.app.state, "notification_service", None)
    service = ModerationService(
        repository=SQLiteReportRepository(database),
        product_repository=product_service.repository,
        audit_repository=SQLiteAuditRepository(database),
        settings=settings,
        notifier=notification_service,
        clock=getattr(auth_service, "clock", None),
        account_repository=auth_repository,
        showcase_cache=product_service.showcase_cache,
    )
    request.app.state.moderation_service = service
    return service


def get_review_service(request: Request) -> ReviewService:
    return request.app.state.review_service


def get_publication_control_service(request: Request) -> PublicationControlService:
    return request.app.state.publication_control_service


def get_actor(
    request: Request,
    x_actor_id: str | None = Header(default=None, alias="X-Actor-Id"),
    x_actor_roles: str | None = Header(default=None, alias="X-Actor-Roles"),
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> Actor:
    """Construye el actor de la operación.

    Si llega ``Authorization: Bearer <token>`` se verifica la firma del token y
    el autor sale de ``sub``. Hasta que HU-01/HU-04 emitan tokens de acceso, las
    cabeceras ``X-Actor-Id`` y ``X-Actor-Roles`` permiten simular al productor.
    Sin ninguna de ellas y fuera de producción se usa el administrador por
    defecto, de modo que el flujo documentado de las HU siga siendo válido.
    """

    settings: Settings = request.app.state.settings
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(None, 1)[1]
        manager = ActorTokenManager(
            settings.secret_key, ttl_seconds=settings.actor_token_ttl_seconds
        )
        actor = manager.parse(token)
        if actor is None:
            raise ForbiddenError("El token de actor es inválido o expiró.")
        return actor

    if x_actor_id is None:
        if settings.require_explicit_actor:
            raise ForbiddenError("Se requiere un actor autenticado para esta operación.")
        return Actor(id=settings.default_actor_id, roles=(ADMIN_ROLE,))

    roles = tuple(
        role.strip() for role in (x_actor_roles or "").split(",") if role.strip()
    )
    return Actor(id=x_actor_id, roles=roles)
