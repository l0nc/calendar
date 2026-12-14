from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.csrf import verify_token
from app.core.security import get_current_user
from app.core.time import local_today
from app.db.session import get_db
from app.features.dashboard.router import fragment_response
from app.features.news.feedback import reset_adaptation, save_feedback
from app.features.news.ingest import refresh_all_sources

router = APIRouter(prefix="/news", tags=["news"])


def _selected_date(value: str, user) -> date:
    try:
        selected = date.fromisoformat(value)
        if 1900 <= selected.year <= 2200:
            return selected
    except ValueError:
        pass
    return local_today(user.profile.timezone_name if user.profile else "Europe/Moscow")


@router.post("/refresh", name="news_refresh")
async def refresh_news(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    if not verify_token(str(form.get("csrf_token", "")), "news-refresh", user.id):
        return RedirectResponse("/calendar?error=csrf#news", status_code=303)
    refresh_all_sources(db, datetime.now(timezone.utc), force=True)
    selected = _selected_date(str(form.get("local_date", "")), user)
    response = fragment_response(request, db, user, selected, "news/partials/list.html", "Ленты новостей обновлены.")
    if response:
        return response
    return RedirectResponse("/calendar?notice=news#news", status_code=303)


@router.post("/{article_id}/feedback", name="news_feedback")
async def news_feedback(article_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    if not verify_token(str(form.get("csrf_token", "")), f"news-feedback:{article_id}", user.id):
        return RedirectResponse("/calendar?error=csrf#news", status_code=303)
    try:
        save_feedback(db, user.id, article_id, str(form.get("vote", "")))
    except (ValueError, LookupError):
        return RedirectResponse("/calendar?error=news#news", status_code=303)
    selected = _selected_date(str(form.get("local_date", "")), user)
    response = fragment_response(request, db, user, selected, "news/partials/list.html", "Реакция на новость сохранена.")
    if response:
        return response
    return RedirectResponse("/calendar#news", status_code=303)


@router.post("/reset-adaptation", name="news_reset")
async def reset_news_adaptation(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    if not verify_token(str(form.get("csrf_token", "")), "news-reset", user.id):
        return RedirectResponse("/calendar?error=csrf#news", status_code=303)
    reset_adaptation(db, user.id)
    selected = _selected_date(str(form.get("local_date", "")), user)
    response = fragment_response(request, db, user, selected, "news/partials/list.html", "Реакции очищены.")
    if response:
        return response
    return RedirectResponse("/calendar?notice=reset#news", status_code=303)
