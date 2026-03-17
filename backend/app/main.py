"""
main.py — Application entry point.

Startup order:
  1. Configure structured logging
  2. Create FastAPI app (docs hidden in production)
  3. Register global exception handlers
  4. Add middleware (order matters — outermost runs first):
       RateLimitMiddleware → RequestLoggingMiddleware → CORSMiddleware
  5. Register API routers
  6. Lifespan: create DB tables on startup, dispose engine on shutdown
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.exceptions import register_exception_handlers
from app.db.session import engine, Base
from app.middleware.logging import RequestLoggingMiddleware
from app.middleware.rate_limit import RateLimitMiddleware
from app.api.v1.routers import auth, documents, chat
import app.models  # noqa: F401 — registers all ORM models with Base

settings = get_settings()

# ── Logging must be configured before anything else logs ─────────────────────
configure_logging(debug=settings.DEBUG)
logger = logging.getLogger(__name__)


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "Starting %s (env=%s, debug=%s)",
        settings.APP_NAME, settings.ENVIRONMENT, settings.DEBUG,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables verified")
    yield
    await engine.dispose()
    logger.info("Database connections closed — shutdown complete")


# ── App factory ───────────────────────────────────────────────────────────────

app = FastAPI(
    title       = settings.APP_NAME,
    version     = "1.0.0",
    description = "Production-grade RAG knowledge base API",
    # Hide interactive docs in production — expose only in dev/staging
    docs_url    = None if settings.is_production else "/api/docs",
    redoc_url   = None if settings.is_production else "/api/redoc",
    openapi_url = None if settings.is_production else "/api/openapi.json",
    lifespan    = lifespan,
)

# ── Exception handlers ────────────────────────────────────────────────────────
register_exception_handlers(app)

# ── Middleware (added in reverse order — last added = outermost) ──────────────

# 1. CORS — innermost, runs after rate limit and logging
app.add_middleware(
    CORSMiddleware,
    allow_origins     = settings.allowed_origins_list,
    allow_credentials = True,
    allow_methods     = ["*"],
    allow_headers     = ["*"],
    expose_headers    = [
        "X-Request-ID",
        "X-RateLimit-Limit",
        "X-RateLimit-Remaining",
        "X-RateLimit-Reset",
    ],
)

# 2. Request logging — logs every request/response with latency
app.add_middleware(RequestLoggingMiddleware)

# 3. Rate limiting — outermost, rejects before any processing
app.add_middleware(RateLimitMiddleware)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth.router,      prefix="/api/v1")
app.include_router(documents.router, prefix="/api/v1")
app.include_router(chat.router,      prefix="/api/v1")


# ── Health check ──────────────────────────────────────────────────────────────

@app.get("/api/v1/health", tags=["Health"], include_in_schema=False)
async def health():
    return {
        "status":      "ok",
        "app":         settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
        "version":     "1.0.0",
    }
