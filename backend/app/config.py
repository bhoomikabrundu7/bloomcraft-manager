from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "BloomCraft Manager"
    secret_key: str = "change-this-secret-in-production"
    database_url: str = "sqlite:///./bloomcraft.db"
    access_token_minutes: int = 30
    refresh_token_days: int = 7
    allowed_origins: str = "*"
    cors_origins: str | None = None
    app_env: str = "development"
    backup_dir: str = "./backups"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_origin_list(self) -> list[str]:
        configured = self.allowed_origins
        if configured == "*" and self.cors_origins:
            configured = self.cors_origins
        return [item.strip() for item in configured.split(",") if item.strip()]

    @property
    def backup_path(self) -> Path:
        return Path(self.backup_dir)

    @property
    def cookie_secure(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def cookie_samesite(self) -> str:
        return "none" if self.cookie_secure else "lax"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

