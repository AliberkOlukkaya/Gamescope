from functools import lru_cache

from pydantic import Field, PostgresDsn, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    project_name: str = "GameScope Intelligence Platform API"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    database_url: PostgresDsn
    backend_cors_origins: list[str] = Field(default_factory=list)
    steam_api_base_url: str = "https://api.steampowered.com"
    steam_api_key: SecretStr | None = None
    steam_api_timeout_seconds: float = Field(default=60.0, gt=0)
    steam_api_max_results: int = Field(default=50000, ge=1, le=50000)
    steam_api_max_pages: int = Field(default=100, ge=1, le=1000)
    steam_sync_batch_size: int = Field(default=1000, ge=1, le=5000)
    steam_store_base_url: str = "https://store.steampowered.com"
    steam_country_code: str = Field(default="TR", min_length=2, max_length=2)
    steam_price_timeout_seconds: float = Field(default=20.0, gt=0)
    steam_price_max_retries: int = Field(default=2, ge=0, le=5)
    steam_price_retry_delay_seconds: float = Field(default=0.5, ge=0, le=30)
    steam_player_count_base_url: str = "https://api.steampowered.com"
    steam_player_timeout_seconds: float = Field(default=20.0, gt=0)
    steam_player_max_retries: int = Field(default=2, ge=0, le=5)
    steam_player_retry_delay_seconds: float = Field(default=0.5, ge=0, le=30)
    player_count_min_interval_minutes: int = Field(default=15, ge=0, le=1440)
    rawg_api_base_url: str = "https://api.rawg.io/api"
    rawg_api_key: SecretStr | None = None
    rawg_api_timeout_seconds: float = Field(default=20.0, gt=0)
    rawg_search_results: int = Field(default=5, ge=1, le=20)

    @field_validator("api_v1_prefix")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        """Ensure the API prefix is an absolute path without a trailing slash."""
        if not value.startswith("/"):
            raise ValueError("API_V1_PREFIX must start with '/'")
        return value.rstrip("/")

    @field_validator("steam_country_code")
    @classmethod
    def validate_country_code(cls, value: str) -> str:
        value = value.strip().upper()
        if not value.isalpha() or len(value) != 2:
            raise ValueError("STEAM_COUNTRY_CODE must be a two-letter country code")
        return value


@lru_cache
def get_settings() -> Settings:
    """Return a cached settings instance."""
    return Settings()  # type: ignore[call-arg]
