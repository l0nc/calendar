from dataclasses import dataclass

from app.core.config import get_settings


@dataclass(frozen=True)
class NewsSource:
    key: str
    publisher: str
    feed_url: str


def configured_sources() -> list[NewsSource]:
    settings = get_settings()
    return [
        NewsSource("tass", "ТАСС", settings.rss_tass_url),
        NewsSource("vedomosti", "Ведомости", settings.rss_vedomosti_url),
    ]
