"""Regression tests for NexusERP domain exception hierarchy."""

from __future__ import annotations

from app.core.exceptions import (
    AccountingImbalanceError,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    InsufficientStockError,
    NexusERPException,
    RateLimitExceededError,
    ResourceNotFoundError,
    TenantIsolationError,
)


def test_domain_exception_status_and_codes() -> None:
    assert AuthenticationError("bad").status_code == 401
    assert AuthorizationError("no").status_code == 403
    assert TenantIsolationError("tenant").status_code == 403
    assert ResourceNotFoundError("missing").status_code == 404
    assert ConflictError("dup").status_code == 409
    assert AccountingImbalanceError("imbalance").status_code == 422
    assert InsufficientStockError("stock").error_code == "INVENTORY_INSUFFICIENT_STOCK"
    assert RateLimitExceededError("slow").status_code == 429

    custom = NexusERPException("msg", error_code="CUSTOM_CODE", status_code=418, metadata={"k": 1})
    assert custom.error_code == "CUSTOM_CODE"
    assert custom.status_code == 418
    assert custom.metadata == {"k": 1}
