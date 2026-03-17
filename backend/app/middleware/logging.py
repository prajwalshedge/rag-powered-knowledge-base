"""
middleware/logging.py

Per-request structured logging middleware.

For every HTTP request it:
  1. Generates a unique request_id and injects it into the log context
  2. Logs the incoming request (method, path, user-agent)
  3. Measures wall-clock latency
  4. Logs the outgoing response (status, latency)
  5. Sets X-Request-ID response header so clients can correlate errors
"""

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import request_id_var

logger = logging.getLogger("app.request")

# Paths that are too noisy to log at INFO level
_SILENT_PATHS = {"/api/v1/health"}


class RequestLoggingMiddleware(BaseHTTPMiddleware):

    async def dispatch(self, request: Request, call_next) -> Response:
        # Honour an upstream request-id (e.g. from a load balancer) or generate one
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        token = request_id_var.set(request_id)

        start = time.perf_counter()

        # Log incoming request (skip health checks)
        if request.url.path not in _SILENT_PATHS:
            logger.info(
                "→ %s %s",
                request.method,
                request.url.path,
                extra={
                    "http.method":     request.method,
                    "http.path":       request.url.path,
                    "http.query":      str(request.query_params),
                    "http.user_agent": request.headers.get("user-agent", ""),
                    "http.ip":         _get_client_ip(request),
                },
            )

        try:
            response: Response = await call_next(request)
        except Exception:
            logger.exception("Unhandled exception during request processing")
            raise
        finally:
            request_id_var.reset(token)

        latency_ms = (time.perf_counter() - start) * 1000

        if request.url.path not in _SILENT_PATHS:
            log_fn = logger.warning if response.status_code >= 400 else logger.info
            log_fn(
                "← %s %s %d (%.1fms)",
                request.method,
                request.url.path,
                response.status_code,
                latency_ms,
                extra={
                    "http.status":     response.status_code,
                    "http.latency_ms": round(latency_ms, 2),
                },
            )

        response.headers["X-Request-ID"] = request_id
        return response


def _get_client_ip(request: Request) -> str:
    """Extract real client IP, respecting X-Forwarded-For from proxies."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
