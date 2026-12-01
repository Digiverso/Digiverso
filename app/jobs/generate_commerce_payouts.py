"""Entry point for the scheduled HU-16 payout job."""

from __future__ import annotations

import json

from app.core.config import get_settings
from app.cache.commerce_parameters import InMemoryCommerceParametersCache
from app.repository.audit import SQLiteAuditRepository
from app.repository.categories import SQLiteCategoryRepository
from app.repository.commerce import SQLiteCommerceRepository
from app.repository.commerce_parameters import SQLiteCommerceParameterRepository
from app.repository.database import Database
from app.repository.notifications import notification_repository
from app.repository.products import SQLiteProductRepository
from app.repository.email_repository import build_notification_sender
from app.services.commerce import CommerceService
from app.services.commerce_parameters import CommerceParametersService
from app.services.notifications import NotificationService
from app.services.products import ProductService


def run() -> dict[str, object]:
    settings = get_settings()
    database = Database(settings.database_path)
    audit_repository = SQLiteAuditRepository(database)
    commerce_parameters = CommerceParametersService(
        repository=SQLiteCommerceParameterRepository(database),
        audit_repository=audit_repository,
        cache=InMemoryCommerceParametersCache(),
        settings=settings,
    )
    product_repository = SQLiteProductRepository(database)
    product_service = ProductService(
        repository=product_repository,
        category_repository=SQLiteCategoryRepository(database),
        audit_repository=audit_repository,
        settings=settings,
    )
    notifications = NotificationService(
        repo=notification_repository,
        settings=settings,
        sender=build_notification_sender(settings),
    )
    commerce = CommerceService(
        repository=SQLiteCommerceRepository(database),
        product_service=product_service,
        settings=settings,
        parameter_service=commerce_parameters,
        notification_publisher=notifications,
    )
    return commerce.generate_due_payouts()


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False))
