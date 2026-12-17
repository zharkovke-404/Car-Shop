from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Car Shop API"
    environment: str = "development"
    debug: bool = False
    database_url: str = "postgresql+asyncpg://shop:shop@localhost:5432/shop"
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    webhook_secret: str = "test-webhook-secret"
    cors_origins: str = "http://localhost:3000"
    log_level: str = "INFO"
    admin_email: str = "admin@example.com"
    admin_password: str = "Admin12345!"
    admin_name: str = "Administrator"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
