from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    # Validation errors must not echo the other values, which include secrets.
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)

    database_url: SecretStr
    google_api_key: SecretStr
    # Spare keys, tried in order when a call on an earlier one fails.
    google_api_key_2: SecretStr | None = None
    google_api_key_3: SecretStr | None = None
    google_api_key_4: SecretStr | None = None
    google_api_key_5: SecretStr | None = None
    secret_key: SecretStr
    encryption_key: SecretStr
    # Comma-separated, newest first. Replaces encryption_key once v2 storage is gone.
    encryption_keys: SecretStr | None = None
    base_url: str | None = None
    app_env: str = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @property
    def google_api_keys(self) -> list[str]:
        keys = (
            self.google_api_key,
            self.google_api_key_2,
            self.google_api_key_3,
            self.google_api_key_4,
            self.google_api_key_5,
        )
        return [key.get_secret_value() for key in keys if key and key.get_secret_value()]

    @property
    def fernet_keys(self) -> list[str]:
        keys = self.encryption_keys or self.encryption_key
        return [key.strip() for key in keys.get_secret_value().split(",") if key.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
