from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.news.ingest import articles_for_user
from app.models.news import NewsArticle, NewsFeedback
from app.models.profile import UserInterest


@dataclass
class RankedArticle:
    article: NewsArticle
    score: int
    reasons: list[str]


def _age_bonus(published_at: datetime | None, now_utc: datetime) -> int:
    if published_at is None:
        return 0
    if published_at.tzinfo is None:
        published_at = published_at.replace(tzinfo=timezone.utc)
    hours = max(0.0, (now_utc - published_at).total_seconds() / 3600)
    if hours <= 6:
        return 3
    if hours <= 24:
        return 2
    if hours <= 72:
        return 1
    return 0


def rank_articles(db: Session, user_id: int, now_utc: datetime) -> list[RankedArticle]:
    articles = articles_for_user(db, user_id)
    interests = [name.casefold() for name in db.scalars(select(UserInterest.name).where(UserInterest.user_id == user_id))]
    feedback_rows = list(db.scalars(select(NewsFeedback).where(NewsFeedback.user_id == user_id)))
    votes = {row.article_id: row.vote for row in feedback_rows}
    by_id = {article.id: article for article in articles}
    positive = [by_id[row.article_id] for row in feedback_rows if row.vote == "interested" and row.article_id in by_id]
    negative = [by_id[row.article_id] for row in feedback_rows if row.vote == "not_interested" and row.article_id in by_id]
    ranked = []
    for article in articles:
        score = 0
        reasons: list[str] = []
        searchable = " ".join([article.title, article.summary, *article.categories]).casefold()
        matched = [interest for interest in interests if interest and interest in searchable]
        if matched:
            distinct = list(dict.fromkeys(matched))
            score += 4 * len(distinct)
            reasons.append("Интерес: " + ", ".join(distinct[:4]) + f" (+{4 * len(distinct)})")
        own_vote = votes.get(article.id)
        if own_vote == "interested":
            score += 5
            reasons.append("Вы отметили эту новость (+5)")
        elif own_vote == "not_interested":
            score -= 5
            reasons.append("Вы отметили эту новость (−5)")
        categories = {category.casefold() for category in article.categories if category}
        positive_matches = sum(1 for other in positive if other.id != article.id and categories.intersection(item.casefold() for item in other.categories))
        negative_matches = sum(1 for other in negative if other.id != article.id and categories.intersection(item.casefold() for item in other.categories))
        positive_points = 2 * min(positive_matches, 3)
        negative_points = 3 * min(negative_matches, 3)
        if positive_points:
            score += positive_points
            reasons.append(f"Похожие новости вам интересны (+{positive_points})")
        if negative_points:
            score -= negative_points
            reasons.append(f"Похожие новости вам не интересны (−{negative_points})")
        freshness = _age_bonus(article.published_at, now_utc)
        if freshness:
            score += freshness
            reasons.append(f"Свежая публикация (+{freshness})")
        ranked.append(RankedArticle(article, score, reasons))
    ranked.sort(key=lambda item: (-item.score, item.article.published_at is None, -(item.article.published_at.timestamp() if item.article.published_at else 0), item.article.canonical_url))
    return ranked
