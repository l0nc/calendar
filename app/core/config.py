from functools import lru_cache
import secrets

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./calendar.db"
    secret_key: str = secrets.token_urlsafe(32)
    debug: bool = True
    rss_refresh_seconds: int = 900
    rss_tass_url: str = "https://tass.ru/rss/v2.xml"
    rss_vedomosti_url: str = "https://www.vedomosti.ru/rss/news"
    rss_timeout_seconds: float = 8.0
    rss_max_items: int = 30
    rss_max_bytes: int = 2_000_000


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
