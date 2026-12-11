"""Centralized domain exceptions and RFC-7807 compliant FastAPI error handlers."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import correlation_id_ctx, get_logger

logger = get_logger("nexuserp.exceptions")


class NexusERPException(Exception):
    """Base domain exception across all NexusERP services."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    error_code: str = "NEXUS_BAD_REQUEST"
    title: str = "Application Error"

    def __init__(
        self,
        detail: str,
        *,
        error_code: str | None = None,
        status_code: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        if error_code is not None:
            self.error_code = error_code
        if status_code is not None:
            self.status_code = status_code
        self.metadata = metadata or {}


class AuthenticationError(NexusERPException):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "AUTH_INVALID_CREDENTIALS"
    title = "Authentication Failed"


class AuthorizationError(NexusERPException):
    status_code = status.HTTP_403_FORBIDDEN
    error_code = "AUTH_FORBIDDEN"
    title = "Permission Denied"


class TenantIsolationError(AuthorizationError):
    error_code = "TENANT_ISOLATION_VIOLATION"
    title = "Cross-Tenant Access Blocked"


class ResourceNotFoundError(NexusERPException):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "RESOURCE_NOT_FOUND"
    title = "Resource Not Found"


class ConflictError(NexusERPException):
    status_code = status.HTTP_409_CONFLICT
    error_code = "RESOURCE_CONFLICT"
    title = "Conflict Error"


class BusinessRuleViolationError(NexusERPException):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    error_code = "BUSINESS_RULE_VIOLATION"
    title = "Business Rule Violation"


class AccountingImbalanceError(BusinessRuleViolationError):
    error_code = "FINANCE_JOURNAL_IMBALANCE"
    title = "Double-Entry Accounting Imbalance"


class InsufficientStockError(BusinessRuleViolationError):
    error_code = "INVENTORY_INSUFFICIENT_STOCK"
    title = "Insufficient Inventory"


class RateLimitExceededError(NexusERPException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    error_code = "RATE_LIMIT_EXCEEDED"
    title = "Too Many Requests"


def _build_problem_payload(
    *,
    status_code: int,
    title: str,
    detail: str,
    error_code: str,
    instance: str,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "type": f"https://nexuserp.internal/errors/{error_code.lower()}",
        "title": title,
        "status": status_code,
        "detail": detail,
        "error_code": error_code,
        "instance": instance,
        "correlation_id": correlation_id_ctx.get(),
        "metadata": metadata or {},
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers for domain, validation, and unhandled errors."""

    @app.exception_handler(NexusERPException)
    async def handle_domain_exception(
        request: Request, exc: NexusERPException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_build_problem_payload(
                status_code=exc.status_code,
                title=exc.title,
                detail=exc.detail,
                error_code=exc.error_code,
                instance=str(request.url.path),
                metadata=exc.metadata,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_exception(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=_build_problem_payload(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                title="Validation Failed",
                detail="One or more request parameters failed schema validation.",
                error_code="REQUEST_VALIDATION_ERROR",
                instance=str(request.url.path),
                metadata={"errors": jsonable_encoder(exc.errors())},
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("unhandled_application_error", exc_info=exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_build_problem_payload(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                title="Internal Server Error",
                detail="An unexpected server error occurred. Reference the correlation ID.",
                error_code="INTERNAL_SERVER_ERROR",
                instance=str(request.url.path),
            ),
        )
