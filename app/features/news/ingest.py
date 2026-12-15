import re
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import feedparser
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.features.news.sources import NewsSource, configured_sources
from app.models.news import NewsArticle, NewsSourceState

TRACKING_KEYS = {"fbclid", "gclid", "yclid", "mc_cid", "mc_eid", "ref_src"}


@dataclass
class SourceRefreshResult:
    key: str
    fetched_count: int
    used_cache: bool
    last_success_at: datetime | None
    error: str | None


@dataclass
class RefreshSummary:
    results: list[SourceRefreshResult]


def canonicalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
        raise ValueError("Новость должна иметь безопасную ссылку http или https.")
    hostname = parts.hostname.encode("idna").decode("ascii").lower()
    port = f":{parts.port}" if parts.port and parts.port not in {80, 443} else ""
    netloc = hostname + port
    query = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        low = key.casefold()
        if low.startswith("utm_") or low in TRACKING_KEYS:
            continue
        query.append((key, value))
    query.sort()
    path = parts.path or "/"
    return urlunsplit((parts.scheme.lower(), netloc, path, urlencode(query, doseq=True), ""))


def _clean_text(value: str, limit: int) -> str:
    text = re.sub(r"<[^>]*>", " ", value or "")
    text = unescape(re.sub(r"\s+", " ", text)).strip()
    return text[:limit]


class _ImageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.src = None

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "img" and self.src is None:
            self.src = dict(attrs).get("src")


def _image_url(entry, article_url: str) -> str | None:
    candidates = []
    for key in ("media_content", "media_thumbnail", "enclosures"):
        for item in entry.get(key, []):
            mime = str(item.get("type", ""))
            if key != "enclosures" or mime.startswith("image/"):
                candidates.append(item.get("url") or item.get("href"))
    for link in entry.get("links", []):
        if str(link.get("type", "")).startswith("image/"):
            candidates.append(link.get("href"))
    parser = _ImageParser()
    parser.feed(entry.get("summary", "") or entry.get("description", ""))
    candidates.append(parser.src)
    for content in entry.get("content", []):
        parser = _ImageParser()
        parser.feed(content.get("value", ""))
        candidates.append(parser.src)
    for candidate in candidates:
        if not isinstance(candidate, str):
            continue
        url = urljoin(article_url, candidate.strip())
        parts = urlsplit(url)
        if parts.scheme in {"http", "https"} and parts.hostname and not parts.username and not parts.password and len(url) <= 2000:
            return url
    return None


def _published(entry) -> datetime | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        try:
            return datetime(*parsed[:6], tzinfo=timezone.utc)
        except (TypeError, ValueError):
            pass
    raw = entry.get("published") or entry.get("updated")
    if raw:
        try:
            value = parsedate_to_datetime(raw)
            return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
        except (TypeError, ValueError, OverflowError):
            return None
    return None


def _read_limited_response(client: httpx.Client, feed_url: str, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total_bytes = 0
    with client.stream("GET", feed_url) as response:
        response.raise_for_status()
        for chunk in response.iter_bytes():
            total_bytes += len(chunk)
            if total_bytes > max_bytes:
                raise ValueError("Источник RSS превысил допустимый размер.")
            chunks.append(chunk)
    return b"".join(chunks)


def refresh_source(db: Session, source: NewsSource, now_utc: datetime, force: bool = False) -> SourceRefreshResult:
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    settings = get_settings()
    state = db.scalar(select(NewsSourceState).where(NewsSourceState.source_key == source.key))
    if state is None:
        state = NewsSourceState(source_key=source.key)
        db.add(state)
        db.flush()
    if not force and state.checked_at and (now_utc - state.checked_at).total_seconds() < settings.rss_refresh_seconds:
        return SourceRefreshResult(source.key, 0, True, state.last_success_at, state.last_error)
    fetched = 0
    error: str | None = None
    try:
        if urlsplit(source.feed_url).scheme not in {"http", "https"}:
            raise ValueError("Адрес RSS должен начинаться с http:// или https://")
        with httpx.Client(timeout=settings.rss_timeout_seconds, follow_redirects=True, headers={"User-Agent": "PersonalCalendar/1.0 RSS reader"}) as client:
            body = _read_limited_response(client, source.feed_url, max(1, settings.rss_max_bytes))
        parsed = feedparser.parse(body)
        if parsed.bozo and not parsed.entries:
            raise ValueError("Источник вернул некорректный RSS.")
        for entry in parsed.entries[:settings.rss_max_items]:
            raw_url = entry.get("link") or ""
            try:
                canonical = canonicalize_url(raw_url)
            except ValueError:
                continue
            title = _clean_text(entry.get("title", ""), 500)
            if not title:
                continue
            summary = _clean_text(entry.get("summary", "") or entry.get("description", ""), 700)
            categories = []
            for tag in entry.get("tags", [])[:12]:
                term = _clean_text(str(tag.get("term", "")), 80)
                if term and term.casefold() not in {item.casefold() for item in categories}:
                    categories.append(term)
            article = db.scalar(select(NewsArticle).where(NewsArticle.canonical_url == canonical))
            if article is None:
                article = NewsArticle(canonical_url=canonical)
            article.source_key = source.key
            article.external_id = str(entry.get("id", ""))[:300] or None
            article.publisher = source.publisher
            article.title = title
            article.summary = summary
            article.image_url = _image_url(entry, canonical)
            article.categories = categories
            article.published_at = _published(entry)
            article.fetched_at = now_utc
            db.add(article)
            fetched += 1
        state.checked_at = now_utc
        state.last_success_at = now_utc
        state.last_error = None
        db.commit()
    except (httpx.HTTPError, ValueError, OSError) as exc:
        db.rollback()
        error = "Источник временно недоступен. Сохранённые новости оставлены в подборке."
        state = db.scalar(select(NewsSourceState).where(NewsSourceState.source_key == source.key))
        if state is None:
            state = NewsSourceState(source_key=source.key)
            db.add(state)
        state.checked_at = now_utc
        state.last_error = error
        db.commit()
    state = db.scalar(select(NewsSourceState).where(NewsSourceState.source_key == source.key))
    return SourceRefreshResult(source.key, fetched, fetched == 0, state.last_success_at if state else None, error)


def refresh_all_sources(db: Session, now_utc: datetime, force: bool = False) -> RefreshSummary:
    results = []
    for source in configured_sources():
        try:
            results.append(refresh_source(db, source, now_utc, force))
        except Exception:
            db.rollback()
            results.append(SourceRefreshResult(source.key, 0, True, None, "Не удалось обновить источник."))
    return RefreshSummary(results)


def articles_for_user(db: Session, user_id: int) -> list[NewsArticle]:
    return list(db.scalars(select(NewsArticle).order_by(NewsArticle.published_at.desc().nullslast(), NewsArticle.fetched_at.desc()).limit(100)))


def source_states(db: Session) -> dict[str, NewsSourceState]:
    return {state.source_key: state for state in db.scalars(select(NewsSourceState))}
