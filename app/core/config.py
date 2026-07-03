"""
Centralized application configuration.

All environment-dependent values are loaded here via pydantic-settings.
Never hardcode secrets elsewhere in the codebase — import `settings` instead.
"""

from functools import lru_cache
from typing import List, Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # App
    APP_ENV: Literal["development", "staging", "production"] = "development"
    APP_SECRET_KEY: str = Field(..., description="Used for signing sessions / tokens")
    LOG_LEVEL: str = "INFO"

    # Database
    DATABASE_URL: str

    # Redis (short-term memory / cache / task queue)
    REDIS_URL: str = "redis://localhost:6379/0"

    # Vector DB
    CHROMA_PERSIST_DIR: str = "./data/chroma"

    # LLM
    LLM_PROVIDER: Literal["openai", "gemini"] = "openai"
    OPENAI_API_KEY: str | None = None
    OPENAI_MODEL: str = "gpt-4o-mini"
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-1.5-pro"

    # Google OAuth
    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: str
    GOOGLE_REDIRECT_URI: str
    GOOGLE_SCOPES: str = (
        "https://www.googleapis.com/auth/gmail.modify,"
        "https://www.googleapis.com/auth/calendar,"
        "https://www.googleapis.com/auth/tasks"
    )

    # Token encryption
    FERNET_KEY: str

    @property
    def google_scopes_list(self) -> List[str]:
        return [s.strip() for s in self.GOOGLE_SCOPES.split(",") if s.strip()]


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance — import this, not Settings() directly."""
    return Settings()


settings = get_settings()
