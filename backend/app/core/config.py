"""
core/config.py

All application settings loaded from environment variables / .env file.
Uses pydantic-settings for type-safe config with validation.
"""

from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ── App ───────────────────────────────────────────────────────────
    APP_NAME:    str  = "AI Knowledge Workspace"
    ENVIRONMENT: str  = "development"   # development | staging | production
    DEBUG:       bool = False
    LOG_LEVEL:   str  = "INFO"

    # ── JWT ───────────────────────────────────────────────────────────
    SECRET_KEY:                   str
    ALGORITHM:                    str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES:  int = 15
    REFRESH_TOKEN_EXPIRE_DAYS:    int = 7

    # ── Database ──────────────────────────────────────────────────────
    DATABASE_URL: str

    # ── OpenAI ────────────────────────────────────────────────────────
    OPENAI_API_KEY: str
    LLM_MODEL:      str = "gpt-4o"
    LLM_TEMPERATURE: float = 0.2
    LLM_MAX_TOKENS:  int   = 1024

    # ── File storage ──────────────────────────────────────────────────
    UPLOAD_DIR:       str = "uploads"
    MAX_FILE_SIZE_MB: int = 20

    # ── CORS ──────────────────────────────────────────────────────────
    ALLOWED_ORIGINS: str = "http://localhost:3000"

    # ── Rate limiting ─────────────────────────────────────────────────
    # Requests per window per IP (unauthenticated endpoints)
    RATE_LIMIT_REQUESTS:       int = 60
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    # Stricter limit for chat (LLM calls are expensive)
    CHAT_RATE_LIMIT_REQUESTS:       int = 20
    CHAT_RATE_LIMIT_WINDOW_SECONDS: int = 60

    # ── RAG ───────────────────────────────────────────────────────────
    RAG_TOP_K_CHUNKS:   int   = 5
    RAG_HISTORY_WINDOW: int   = 6
    RAG_SCORE_THRESHOLD: float = 1.5

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",")]

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    class Config:
        env_file = ".env"


@lru_cache
def get_settings() -> Settings:
    return Settings()
