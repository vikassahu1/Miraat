from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    # Validation errors must not echo the other values, which include secrets.
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)

    database_url: SecretStr
    gemini_api_key: SecretStr
    # "fake" answers with keywords instead of calling Gemini, for browser tests.
    llm_mode: Literal["gemini", "fake"] = "gemini"
    encryption_key: SecretStr
    # Comma-separated, newest first. Replaces encryption_key once v2 storage is gone.
    encryption_keys: SecretStr | None = None
    base_url: str | None = None
    # No daily limit when unset.
    daily_spend_cap_usd: Decimal | None = Field(default=None, ge=0)
    session_token_cap: int = Field(default=20_000, ge=0)
    langfuse_public_key: SecretStr | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_host: str | None = None
    sentry_dsn: SecretStr | None = None
    # Sends what people wrote to Langfuse, so only for a demo that says so.
    demo_mode: bool = False
    app_env: str = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @property
    def fernet_keys(self) -> list[str]:
        keys = self.encryption_keys or self.encryption_key
        return [key.strip() for key in keys.get_secret_value().split(",") if key.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
