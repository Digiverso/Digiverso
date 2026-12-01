"""Errores de dominio de órdenes y pagos (HU-14)."""

from __future__ import annotations

from app.domain.exceptions import CatalogError


class CommerceError(CatalogError):
    code = "COMMERCE_ERROR"


class ConsumerRequiredError(CommerceError):
    status_code = 401
    code = "CONSUMER_REQUIRED"


class ProductUnavailableError(CommerceError):
    status_code = 409
    code = "PRODUCT_NOT_AVAILABLE"


class DuplicateOrderError(CommerceError):
    status_code = 409
    code = "ORDER_DUPLICATE"


class PendingOrderError(CommerceError):
    status_code = 409
    code = "ORDER_PENDING"


class OrderNotFoundError(CommerceError):
    status_code = 404
    code = "ORDER_NOT_FOUND"


class OrderExpiredError(CommerceError):
    status_code = 409
    code = "ORDER_EXPIRED"


class OrderNotPayableError(CommerceError):
    status_code = 409
    code = "ORDER_NOT_PAYABLE"


class OrderNotCancellableError(CommerceError):
    status_code = 409
    code = "ORDER_NOT_CANCELLABLE"


class IdempotencyKeyError(CommerceError):
    status_code = 400
    code = "IDEMPOTENCY_KEY_REQUIRED"


class IdempotencyConflictError(CommerceError):
    status_code = 409
    code = "IDEMPOTENCY_CONFLICT"


class InvalidWebhookError(CommerceError):
    status_code = 400
    code = "WEBHOOK_INVALID"
