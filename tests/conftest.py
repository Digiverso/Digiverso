"""Fixtures compartidas de autenticación (HU-01) y categorías (HU-07)."""

from __future__ import annotations

import uuid
import socket
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
import uvicorn

from app.api.dependencies import get_auth_service
from app.cache.auth_parameters import InMemoryAuthParametersCache
from app.cache.commerce_parameters import InMemoryCommerceParametersCache
from app.cache.category_tree import InMemoryCategoryTreeCache
from app.cache.ratings import InMemoryRatingCache
from app.cache.showcase import InMemoryShowcaseCache
from app.core.config import Settings, load_settings
from app.core.rate_limit import RateLimiter
from app.core.security import SessionTokenManager, VerificationTokenManager
from app.main import create_app
from app.repository.audit import SQLiteAuditRepository
from app.repository.auth_parameters import SQLiteAuthParameterRepository
from app.repository.auth_repository import auth_repository
from app.repository.categories import SQLiteCategoryRepository
from app.repository.commerce import SQLiteCommerceRepository
from app.repository.commerce_parameters import SQLiteCommerceParameterRepository
from app.repository.database import Database
from app.repository.email_repository import EmailDelivery
from app.repository.events import InMemoryEventBus
from app.repository.notifications import notification_repository
from app.repository.photo_storage import build_photo_storage
from app.repository.products import SQLiteProductRepository
from app.repository.reports import SQLiteReportRepository
from app.repository.reviews import SQLiteReviewRepository
from app.services.auth_parameters import AuthParametersService
from app.services.auth_service import AuthService
from app.services.categories import CategoryService
from app.services.commerce import CommerceService
from app.services.commerce_parameters import CommerceParametersService
from app.services.media import MediaService
from app.services.notifications import NotificationService
from app.services.products import ProductService
from app.services.publication_control import PublicationControlService
from app.services.profile_service import ProfileService
from app.services.reporting import ModerationService
from app.services.reviews import ReviewService

CATEGORIES_URL = "/api/v1/catalog/categories"
PRODUCTS_URL = "/api/v1/catalog/products"
AUTH_PARAMETERS_URL = "/api/v1/admin/auth/parameters"
PASSWORD = "Abcdef1!"


class FakeEmailGateway:
    def __init__(self) -> None:
        self.sent: list[dict[str, object]] = []
        self.password_resets: list[dict[str, object]] = []

    def send_verification(
        self,
        correo: str,
        nombre: str,
        verification_url: str,
        expires_at: datetime,
    ) -> EmailDelivery:
        message_id = f"fake_{uuid.uuid4().hex[:12]}"
        self.sent.append(
            {
                "correo": correo,
                "nombre": nombre,
                "url": verification_url,
                "expires_at": expires_at,
                "message_id": message_id,
            }
        )
        return EmailDelivery(
            provider="fake",
            message_id=message_id,
            estado="enviado",
            intento_en=datetime.now(timezone.utc),
        )

    def send_password_reset(
        self,
        correo: str,
        nombre: str,
        reset_url: str,
        expires_at: datetime,
    ) -> EmailDelivery:
        message_id = f"fake_reset_{uuid.uuid4().hex[:12]}"
        self.password_resets.append(
            {
                "correo": correo,
                "nombre": nombre,
                "url": reset_url,
                "expires_at": expires_at,
                "message_id": message_id,
            }
        )
        return EmailDelivery(
            provider="fake",
            message_id=message_id,
            estado="enviado",
            intento_en=datetime.now(timezone.utc),
        )


def payload_registro(correo: str = "ana@example.com", **cambios: object) -> dict[str, object]:
    datos: dict[str, object] = {
        "nombre": "Ana Pérez",
        "correo": correo,
        "password": PASSWORD,
        "aceptar_politicas": True,
    }
    datos.update(cambios)
    return datos


def extraer_token(gateway: FakeEmailGateway) -> str:
    url = str(gateway.sent[-1]["url"])
    return parse_qs(urlsplit(url).query)["token"][0]


def extraer_token_recuperacion(gateway: FakeEmailGateway) -> str:
    url = str(gateway.password_resets[-1]["url"])
    return parse_qs(urlsplit(url).query)["token"][0]


# ---------------------------------------------------------------- HU-01
@pytest.fixture
def clock() -> dict[str, datetime]:
    return {"now": datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)}


@pytest.fixture
def email_gateway() -> FakeEmailGateway:
    return FakeEmailGateway()


@pytest.fixture
def service(clock: dict[str, datetime], email_gateway: FakeEmailGateway) -> AuthService:
    settings = load_settings()
    return AuthService(
        repo=auth_repository,
        settings=settings,
        email_gateway=email_gateway,
        rate_limiter=RateLimiter(limit=10, window_seconds=600),
        login_rate_limiter=RateLimiter(
            limit=settings.login_rate_limit,
            window_seconds=settings.rate_limit_window_seconds,
        ),
        password_rate_limiter=RateLimiter(
            limit=settings.password_recovery_rate_limit,
            window_seconds=settings.rate_limit_window_seconds,
        ),
        token_manager=VerificationTokenManager(settings.secret_key),
        session_token_manager=SessionTokenManager(settings),
        clock=lambda: clock["now"],
    )


# ---------------------------------------------------------------- HU-06
@pytest.fixture()
def auth_parameters_service(category_settings: Settings) -> AuthParametersService:
    database = Database(category_settings.database_path)
    return AuthParametersService(
        repository=SQLiteAuthParameterRepository(database),
        audit_repository=SQLiteAuditRepository(database),
        cache=InMemoryAuthParametersCache(),
        settings=category_settings,
    )


@pytest.fixture()
def commerce_parameters_service(
    category_settings: Settings,
) -> CommerceParametersService:
    database = Database(category_settings.database_path)
    return CommerceParametersService(
        repository=SQLiteCommerceParameterRepository(database),
        audit_repository=SQLiteAuditRepository(database),
        cache=InMemoryCommerceParametersCache(),
        settings=category_settings,
    )


# ---------------------------------------------------------------- HU-07
@pytest.fixture()
def category_settings(tmp_path: Path) -> Settings:
    return Settings(
        app_name="Digiverso API Test",
        app_env="test",
        app_debug=False,
        database_path=tmp_path / "catalog-test.db",
        category_name_min_length=2,
        category_name_max_length=80,
        category_description_max_length=500,
        require_explicit_actor=False,
        default_actor_id="usr_admin",
        media_storage_dir=tmp_path / "media",
        media_url_base="https://cdn.test/products",
        profile_photo_storage_path=tmp_path / "photos",
    )


@pytest.fixture()
def category_service(category_settings: Settings) -> CategoryService:
    database = Database(category_settings.database_path)
    return CategoryService(
        repository=SQLiteCategoryRepository(database),
        audit_repository=SQLiteAuditRepository(database),
        cache=InMemoryCategoryTreeCache(),
        settings=category_settings,
    )


@pytest.fixture()
def create_category(client: TestClient) -> Callable[..., Any]:
    def _create(
        nombre: str,
        *,
        padre_id: str | None = None,
        descripcion: str | None = None,
        orden: int = 0,
        headers: dict[str, str] | None = None,
    ):
        payload: dict[str, Any] = {"nombre": nombre, "orden": orden}
        if padre_id is not None:
            payload["padreId"] = padre_id
        if descripcion is not None:
            payload["descripcion"] = descripcion
        return client.post(CATEGORIES_URL, json=payload, headers=headers or {})

    return _create


# ---------------------------------------------------------------- HU-08
@pytest.fixture()
def showcase_cache() -> InMemoryShowcaseCache:
    return InMemoryShowcaseCache()


@pytest.fixture()
def product_service(
    category_settings: Settings, showcase_cache: InMemoryShowcaseCache
) -> ProductService:
    database = Database(category_settings.database_path)
    return ProductService(
        repository=SQLiteProductRepository(database),
        category_repository=SQLiteCategoryRepository(database),
        audit_repository=SQLiteAuditRepository(database),
        settings=category_settings,
        showcase_cache=showcase_cache,
    )


@pytest.fixture()
def commerce_service(
    category_settings: Settings,
    product_service: ProductService,
    commerce_parameters_service: CommerceParametersService,
    clock: dict[str, datetime],
    publication_control_service: PublicationControlService,
) -> CommerceService:
    return CommerceService(
        repository=SQLiteCommerceRepository(Database(category_settings.database_path)),
        product_service=product_service,
        settings=category_settings,
        parameter_service=commerce_parameters_service,
        notification_publisher=publication_control_service.notifier,
        clock=lambda: clock["now"],
    )


@pytest.fixture()
def event_bus() -> InMemoryEventBus:
    return InMemoryEventBus()


@pytest.fixture()
def review_service(
    category_settings: Settings,
    product_service: ProductService,
    commerce_service: CommerceService,
    showcase_cache: InMemoryShowcaseCache,
    event_bus: InMemoryEventBus,
    clock: dict[str, datetime],
) -> ReviewService:
    return ReviewService(
        repository=SQLiteReviewRepository(Database(category_settings.database_path)),
        product_repository=product_service.repository,
        purchase_gateway=commerce_service,
        cache=InMemoryRatingCache(),
        event_bus=event_bus,
        settings=category_settings,
        clock=lambda: clock["now"],
        showcase_cache=showcase_cache,
    )


@pytest.fixture()
def create_product(client: TestClient) -> Callable[..., Any]:
    """Crea un producto válido; genera una categoría si no se indica una."""

    def _create(
        *,
        headers: dict[str, str] | None = None,
        categoria_id: str | None = None,
        **cambios: object,
    ):
        if categoria_id is None:
            # La creación de categorías (HU-07) requiere rol administrador;
            # el producto se crea después con el actor productor.
            response = client.post(
                CATEGORIES_URL,
                json={"nombre": f"Cat {uuid.uuid4().hex[:8]}"},
            )
            categoria_id = response.json()["data"]["id"]
        payload: dict[str, Any] = {
            "nombre": "Pack de ilustraciones",
            "descripcion": "Pack de ilustraciones digitales en alta resolución.",
            "precio": 45000,
            "categorias": [categoria_id],
            "medios": [{"tipo": "imagen", "url": "https://cdn.test/uno.webp"}],
        }
        payload.update(cambios)
        return client.post(PRODUCTS_URL, json=payload, headers=headers or {})

    return _create


# ---------------------------------------------------------------- HU-09
@pytest.fixture()
def media_service(
    category_settings: Settings, showcase_cache: InMemoryShowcaseCache
) -> MediaService:
    database = Database(category_settings.database_path)
    return MediaService(
        repository=SQLiteProductRepository(database),
        audit_repository=SQLiteAuditRepository(database),
        settings=category_settings,
        showcase_cache=showcase_cache,
    )


# ------------------------------------------------------------- compartido
@pytest.fixture()
def publication_control_service(
    category_settings: Settings, service: AuthService
) -> PublicationControlService:
    database = Database(category_settings.database_path)
    notifier = NotificationService(
        repo=notification_repository,
        settings=category_settings,
        clock=service.clock,
    )
    return PublicationControlService(
        repository=SQLiteProductRepository(database),
        audit_repository=SQLiteAuditRepository(database),
        notifier=notifier,
        clock=service.clock,
        author_name_provider=lambda user_id: (
            account.nombre
            if (account := auth_repository.obtener_cuenta_por_id(user_id))
            else None
        ),
    )


@pytest.fixture()
def moderation_service(
    category_settings: Settings,
    service: AuthService,
    publication_control_service: PublicationControlService,
) -> ModerationService:
    database = Database(category_settings.database_path)
    return ModerationService(
        repository=SQLiteReportRepository(database),
        product_repository=SQLiteProductRepository(database),
        audit_repository=SQLiteAuditRepository(database),
        settings=category_settings,
        notifier=publication_control_service.notifier,
        clock=service.clock,
        account_repository=auth_repository,
    )


@pytest.fixture()
def client(
    service: AuthService,
    auth_parameters_service: AuthParametersService,
    category_service: CategoryService,
    product_service: ProductService,
    media_service: MediaService,
    publication_control_service: PublicationControlService,
    moderation_service: ModerationService,
    commerce_service: CommerceService,
    commerce_parameters_service: CommerceParametersService,
    review_service: ReviewService,
    event_bus: InMemoryEventBus,
    category_settings: Settings,
) -> TestClient:
    auth_repository.reset()
    notification_repository.reset()
    test_app = create_app(category_settings)
    test_app.dependency_overrides[get_auth_service] = lambda: service
    with TestClient(test_app) as test_client:
        # El factory crea su propio servicio; usamos el de la fixture para
        # poder inspeccionar repositorio, caché y auditoría desde las pruebas.
        test_client.app.state.auth_parameters_service = auth_parameters_service
        test_client.app.state.auth_service = service
        test_client.app.state.category_service = category_service
        test_client.app.state.product_service = product_service
        test_client.app.state.commerce_service = commerce_service
        test_client.app.state.commerce_parameters_service = commerce_parameters_service
        test_client.app.state.review_service = review_service
        test_client.app.state.event_bus = event_bus
        test_client.app.state.media_service = media_service
        test_client.app.state.publication_control_service = publication_control_service
        test_client.app.state.moderation_service = moderation_service
        test_client.app.state.notifications_service = publication_control_service.notifier
        test_client.app.state.profile_service = ProfileService(
            repo=auth_repository,
            settings=category_settings,
            photo_storage=build_photo_storage(category_settings),
            clock=service.clock,
        )
        yield test_client
    test_app.dependency_overrides.clear()


@pytest.fixture()
def playwright_api(playwright, client: TestClient):
    """Publica la app de pruebas en un puerto efímero para solicitudes Playwright."""

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 0))
    sock.listen()
    port = sock.getsockname()[1]
    server = uvicorn.Server(
        uvicorn.Config(
            client.app,
            host="127.0.0.1",
            port=port,
            lifespan="off",
            log_level="error",
            access_log=False,
        )
    )
    thread = threading.Thread(
        target=server.run, kwargs={"sockets": [sock]}, daemon=True
    )
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started and thread.is_alive() and time.monotonic() < deadline:
        time.sleep(0.05)
    if not server.started:
        server.should_exit = True
        thread.join(timeout=5)
        sock.close()
        raise RuntimeError("Uvicorn no pudo iniciar la API para Playwright.")

    request_context = playwright.request.new_context(
        base_url=f"http://127.0.0.1:{port}"
    )
    try:
        yield request_context
    finally:
        request_context.dispose()
        server.should_exit = True
        thread.join(timeout=5)
        sock.close()
