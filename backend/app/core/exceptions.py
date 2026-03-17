"""
core/exceptions.py

Typed exception hierarchy + global FastAPI exception handler.

All API errors return a consistent JSON envelope:
  {
    "error":   "SHORT_CODE",
    "message": "Human-readable description",
    "detail":  <optional extra context>
  }

This makes frontend error handling trivial — always check `error` field.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

logger = logging.getLogger(__name__)


# ── Base ──────────────────────────────────────────────────────────────────────

class AppException(Exception):
    """Base class for all application exceptions."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code:  str = "INTERNAL_ERROR"
    message:     str = "An unexpected error occurred."

    def __init__(self, message: str | None = None, detail: Any = None):
        self.message = message or self.__class__.message
        self.detail  = detail
        super().__init__(self.message)


# ── 4xx Client Errors ─────────────────────────────────────────────────────────

class AuthenticationError(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code  = "AUTHENTICATION_FAILED"
    message     = "Could not validate credentials."


class TokenExpiredError(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code  = "TOKEN_EXPIRED"
    message     = "Your session has expired. Please log in again."


class PermissionDeniedError(AppException):
    status_code = status.HTTP_403_FORBIDDEN
    error_code  = "PERMISSION_DENIED"
    message     = "You do not have permission to perform this action."


class NotFoundError(AppException):
    status_code = status.HTTP_404_NOT_FOUND
    error_code  = "NOT_FOUND"
    message     = "The requested resource was not found."


class ConflictError(AppException):
    status_code = status.HTTP_409_CONFLICT
    error_code  = "CONFLICT"
    message     = "A resource with this identifier already exists."


class ValidationError(AppException):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    error_code  = "VALIDATION_ERROR"
    message     = "The request data is invalid."


class FileTooLargeError(AppException):
    status_code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
    error_code  = "FILE_TOO_LARGE"
    message     = "The uploaded file exceeds the maximum allowed size."


class UnsupportedFileTypeError(AppException):
    status_code = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    error_code  = "UNSUPPORTED_FILE_TYPE"
    message     = "This file type is not supported. Use PDF, DOCX, or TXT."


class RateLimitError(AppException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    error_code  = "RATE_LIMIT_EXCEEDED"
    message     = "Too many requests. Please slow down."


# ── 5xx Server Errors ─────────────────────────────────────────────────────────

class LLMError(AppException):
    status_code = status.HTTP_502_BAD_GATEWAY
    error_code  = "LLM_ERROR"
    message     = "The AI service is temporarily unavailable."


class IngestionError(AppException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code  = "INGESTION_FAILED"
    message     = "Document processing failed."


# ── Backwards-compatible aliases (used by existing code) ─────────────────────

CredentialsException    = AuthenticationError
ForbiddenException      = PermissionDeniedError
NotFoundException       = NotFoundError
ConflictException       = ConflictError
UnprocessableException  = UnsupportedFileTypeError


# ── Response builder ──────────────────────────────────────────────────────────

def _error_response(status_code: int, error_code: str, message: str, detail: Any = None) -> JSONResponse:
    body: dict[str, Any] = {"error": error_code, "message": message}
    if detail is not None:
        body["detail"] = detail
    return JSONResponse(status_code=status_code, content=body)


# ── Global handler registration ───────────────────────────────────────────────

def register_exception_handlers(app: FastAPI) -> None:
    """Attach all exception handlers to the FastAPI app."""

    @app.exception_handler(AppException)
    async def handle_app_exception(request: Request, exc: AppException) -> JSONResponse:
        # Log 5xx as errors, 4xx as warnings
        if exc.status_code >= 500:
            logger.error(
                "Server error: %s — %s",
                exc.error_code, exc.message,
                extra={"path": request.url.path, "detail": exc.detail},
                exc_info=True,
            )
        else:
            logger.warning(
                "Client error: %s — %s",
                exc.error_code, exc.message,
                extra={"path": request.url.path},
            )
        return _error_response(exc.status_code, exc.error_code, exc.message, exc.detail)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Flatten Pydantic validation errors into readable messages
        errors = [
            {"field": " → ".join(str(l) for l in e["loc"][1:]), "issue": e["msg"]}
            for e in exc.errors()
        ]
        logger.warning("Request validation failed", extra={"path": request.url.path, "errors": errors})
        return _error_response(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "VALIDATION_ERROR",
            "Request validation failed.",
            errors,
        )

    @app.exception_handler(Exception)
    async def handle_unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "Unhandled exception on %s %s",
            request.method, request.url.path,
        )
        return _error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "INTERNAL_ERROR",
            "An unexpected error occurred. Please try again later.",
        )
