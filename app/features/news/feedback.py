from datetime import datetime, timezone
from typing import Literal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.news import NewsArticle, NewsFeedback


def save_feedback(db: Session, user_id: int, article_id: int, vote: Literal["interested", "not_interested"]) -> NewsFeedback:
    if vote not in {"interested", "not_interested"}:
        raise ValueError("Неизвестная реакция.")
    if db.scalar(select(NewsArticle.id).where(NewsArticle.id == article_id)) is None:
        raise LookupError("Публикация не найдена.")
    record = db.scalar(select(NewsFeedback).where(NewsFeedback.user_id == user_id, NewsFeedback.article_id == article_id))
    if record is None:
        record = NewsFeedback(user_id=user_id, article_id=article_id)
    record.vote = vote
    record.updated_at = datetime.now(timezone.utc)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def reset_adaptation(db: Session, user_id: int) -> int:
    result = db.execute(delete(NewsFeedback).where(NewsFeedback.user_id == user_id))
    db.commit()
    return int(result.rowcount or 0)
