"""Errores de dominio de órdenes y pagos (HU-14)."""

from __future__ import annotations

from app.domain.exceptions import CatalogError


class OrderError(CatalogError):
    code = "ORDER_ERROR"


class OrderConsumerRequiredError(OrderError):
    status_code = 401
    code = "CONSUMER_REQUIRED"


class ProductUnavailableError(OrderError):
    status_code = 409
    code = "PRODUCT_NOT_AVAILABLE"


class DuplicateOrderError(OrderError):
    status_code = 409
    code = "ORDER_DUPLICATE"


class PendingOrderError(OrderError):
    status_code = 409
    code = "ORDER_PENDING"


class OrderNotFoundError(OrderError):
    status_code = 404
    code = "ORDER_NOT_FOUND"


class OrderExpiredError(OrderError):
    status_code = 409
    code = "ORDER_EXPIRED"


class OrderNotPayableError(OrderError):
    status_code = 409
    code = "ORDER_NOT_PAYABLE"


class OrderNotCancellableError(OrderError):
    status_code = 409
    code = "ORDER_NOT_CANCELLABLE"


class IdempotencyKeyError(OrderError):
    status_code = 400
    code = "IDEMPOTENCY_KEY_REQUIRED"


class IdempotencyConflictError(OrderError):
    status_code = 409
    code = "IDEMPOTENCY_CONFLICT"


class InvalidWebhookError(OrderError):
    status_code = 400
    code = "WEBHOOK_INVALID"
