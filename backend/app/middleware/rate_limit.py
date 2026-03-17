"""
middleware/rate_limit.py

Sliding-window rate limiter.

Two tiers:
  - Global:  applied to every request, keyed by client IP
  - Chat:    stricter limit on /chat endpoints, keyed by user_id (from JWT)

Uses an in-memory store (collections.deque per key).
For multi-process deployments, swap the store for Redis.

Headers returned on every response:
  X-RateLimit-Limit     — max requests allowed in the window
  X-RateLimit-Remaining — requests left in the current window
  X-RateLimit-Reset     — Unix timestamp when the window resets
  Retry-After           — seconds to wait (only on 429)
"""

import logging
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import get_settings
from app.core.security import decode_token

logger = logging.getLogger("app.rate_limit")
settings = get_settings()


class RateLimitMiddleware(BaseHTTPMiddleware):

    def __init__(self, app):
        super().__init__(app)
        # { key: deque([timestamp, ...]) }
        self._store: dict[str, deque] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next) -> Response:
        # ── Determine which limit tier applies ────────────────────────
        is_chat = request.url.path.startswith("/api/v1/chat")

        if is_chat:
            limit  = settings.CHAT_RATE_LIMIT_REQUESTS
            window = settings.CHAT_RATE_LIMIT_WINDOW_SECONDS
            key    = self._chat_key(request)
        else:
            limit  = settings.RATE_LIMIT_REQUESTS
            window = settings.RATE_LIMIT_WINDOW_SECONDS
            key    = self._ip_key(request)

        now = time.time()
        window_start = now - window
        bucket = self._store[key]

        # Evict timestamps outside the current window
        while bucket and bucket[0] < window_start:
            bucket.popleft()

        remaining = max(0, limit - len(bucket))
        reset_at  = int(now + window)

        if len(bucket) >= limit:
            retry_after = int(bucket[0] + window - now) + 1
            logger.warning("Rate limit exceeded for key=%s", key)
            return JSONResponse(
                status_code=429,
                content={
                    "error":   "RATE_LIMIT_EXCEEDED",
                    "message": f"Too many requests. Retry after {retry_after}s.",
                },
                headers={
                    "X-RateLimit-Limit":     str(limit),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset":     str(reset_at),
                    "Retry-After":           str(retry_after),
                },
            )

        bucket.append(now)
        response = await call_next(request)

        # Attach rate-limit headers to every response
        response.headers["X-RateLimit-Limit"]     = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining - 1)
        response.headers["X-RateLimit-Reset"]     = str(reset_at)
        return response

    @staticmethod
    def _ip_key(request: Request) -> str:
        forwarded = request.headers.get("X-Forwarded-For")
        ip = forwarded.split(",")[0].strip() if forwarded else (
            request.client.host if request.client else "unknown"
        )
        return f"ip:{ip}"

    @staticmethod
    def _chat_key(request: Request) -> str:
        """Key chat limits by user_id so limits are per-user, not per-IP."""
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            payload = decode_token(auth[7:])
            if payload and "sub" in payload:
                return f"user:{payload['sub']}"
        # Fall back to IP if token is missing/invalid
        return RateLimitMiddleware._ip_key(request)
