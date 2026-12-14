from datetime import date, datetime, timezone
from urllib.parse import quote

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.csrf import make_token
from app.core.security import get_current_user
from app.core.time import from_utc, local_today, parse_calendar_date
from app.db.session import get_db
from app.features.calendar.service import get_calendar_month
from app.features.entertainment.service import daily_text, dice_history, tarot_card, tarot_for_date
from app.features.habits.service import completions_for_date, habit_history, list_habits
from app.features.news.ingest import refresh_all_sources, source_states
from app.features.news.ranking import rank_articles
from app.features.profile.service import calculate_age, list_interests, zodiac_for_date
from app.main import templates
from app.models.calendar import CalendarEvent, DailyNote
from app.models.habit import Habit
from app.models.news import NewsFeedback

router = APIRouter(tags=["dashboard"])

MONTHS = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь"]
MONTHS_GENITIVE = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
WEEKDAYS = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]


def _selected_date(raw: str | None, timezone_name: str) -> date:
    return parse_calendar_date(raw) or local_today(timezone_name)


def _month_shift(year: int, month: int, delta: int) -> tuple[int, int]:
    index = year * 12 + month - 1 + delta
    return index // 12, index % 12 + 1


def build_dashboard_context(
    request: Request,
    db: Session,
    user,
    selected: date,
    notice: str | None = None,
    error: str | None = None,
    refresh_news: bool = True,
) -> dict:
    profile = user.profile
    timezone_name = profile.timezone_name if profile else "Europe/Moscow"
    local_now = local_today(timezone_name)
    month_view = get_calendar_month(db, user.id, selected.year, selected.month, timezone_name, selected)
    events = list(db.scalars(select(CalendarEvent).where(
        CalendarEvent.user_id == user.id,
        CalendarEvent.local_date == selected,
    ).order_by(CalendarEvent.all_day.desc(), CalendarEvent.start_at, CalendarEvent.id)))
    event_cards = []
    for event in events:
        start_local = from_utc(event.start_at, timezone_name) if event.start_at else None
        end_local = from_utc(event.end_at, timezone_name) if event.end_at else None
        event_cards.append({
            "event": event,
            "time_label": "Весь день" if event.all_day else (start_local.strftime("%H:%M") if start_local else "Без времени"),
            "end_label": end_local.strftime("%H:%M") if end_local else "",
            "start_input": start_local.strftime("%Y-%m-%dT%H:%M") if start_local else "",
            "end_input": end_local.strftime("%Y-%m-%dT%H:%M") if end_local else "",
        })
    note = db.scalar(select(DailyNote).where(DailyNote.user_id == user.id, DailyNote.local_date == selected))
    habits = list_habits(db, user.id)
    habit_status = completions_for_date(db, user.id, selected)
    habit_logs = habit_history(db, user.id)
    habit_name_by_id = {habit.id: habit.title for habit in db.scalars(select(Habit).where(Habit.user_id == user.id))}
    interests = list_interests(db, user.id)
    age = calculate_age(profile.birth_date, local_now) if profile and profile.birth_date else None
    zodiac = zodiac_for_date(profile.birth_date) if profile and profile.birth_date else ""
    daily = daily_text(user.id, selected, zodiac)
    tarot = tarot_for_date(db, user.id, selected)
    selected_card = tarot_card(tarot.card_key) if tarot else None
    dice = dice_history(db, user.id, selected)

    if refresh_news:
        refresh_all_sources(db, datetime.now(timezone.utc), force=False)
    ranked_news = rank_articles(db, user.id, datetime.now(timezone.utc))
    states = source_states(db)
    feedback = {row.article_id: row.vote for row in db.scalars(select(NewsFeedback).where(NewsFeedback.user_id == user.id))}
    positive_count = sum(1 for vote in feedback.values() if vote == "interested")
    negative_count = sum(1 for vote in feedback.values() if vote == "not_interested")
    previous_year, previous_month = _month_shift(selected.year, selected.month, -1)
    next_year, next_month = _month_shift(selected.year, selected.month, 1)
    selected_label = f"{WEEKDAYS[selected.weekday()].capitalize()}, {selected.day} {MONTHS_GENITIVE[selected.month - 1]}"
    current_label = f"{MONTHS[selected.month - 1].capitalize()} {selected.year}"
    messages = {
        "profile": "Профиль сохранён.", "event": "Событие сохранено.", "deleted": "Событие удалено.",
        "note": "Заметка сохранена.", "habit": "Привычка сохранена.", "archived": "Привычка перенесена в архив.",
        "news": "Ленты новостей обновлены.", "reset": "Реакции очищены. Подборка снова учитывает интересы и свежесть.",
    }
    errors = {
        "csrf": "Форма устарела. Обновите страницу и повторите действие.", "event": "Проверьте название и время события.",
        "date": "Выберите дату в календаре между 1900 и 2200 годами.", "note": "Заметка слишком длинная.", "habit": "Проверьте название привычки.", "news": "Не удалось сохранить реакцию на публикацию.",
        "missing": "Запись не найдена или у вас нет к ней доступа.",
    }
    return {
        "user": user, "profile": profile, "age": age, "zodiac": zodiac, "interests": interests,
        "timezone_name": timezone_name, "selected_date": selected, "selected_label": selected_label,
        "calendar": month_view, "month_label": current_label, "previous_month": f"{previous_year:04d}-{previous_month:02d}",
        "next_month": f"{next_year:04d}-{next_month:02d}", "today": local_now,
        "weekdays": ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"], "events": event_cards, "note": note,
        "months_genitive": MONTHS_GENITIVE, "habits": habits, "habit_status": habit_status, "habit_logs": habit_logs,
        "habit_name_by_id": habit_name_by_id, "daily": daily,
        "tarot": selected_card, "dice": dice, "news": ranked_news, "source_states": states, "feedback": feedback,
        "positive_count": positive_count, "negative_count": negative_count,
        "notice": messages.get(notice or ""), "error": errors.get(error or ""),
        "csrf_logout": make_token("logout", user.id), "csrf_profile": make_token("profile", user.id),
        "csrf_event_create": make_token("event-create", user.id), "csrf_note": make_token("daily-note", user.id),
        "csrf_habit_create": make_token("habit-create", user.id), "csrf_news_refresh": make_token("news-refresh", user.id),
        "csrf_news_reset": make_token("news-reset", user.id), "csrf_tarot": make_token("tarot-draw", user.id),
        "csrf_dice": make_token("dice-roll", user.id),
        "csrf_event_edit": {item["event"].id: make_token(f"event-edit:{item['event'].id}", user.id) for item in event_cards},
        "csrf_event_delete": {item["event"].id: make_token(f"event-delete:{item['event'].id}", user.id) for item in event_cards},
        "csrf_habit_edit": {habit.id: make_token(f"habit-edit:{habit.id}", user.id) for habit in habits},
        "csrf_habit_archive": {habit.id: make_token(f"habit-archive:{habit.id}", user.id) for habit in habits},
        "csrf_habit_completion": {habit.id: make_token(f"habit-completion:{habit.id}", user.id) for habit in habits},
        "csrf_feedback": {item.article.id: make_token(f"news-feedback:{item.article.id}", user.id) for item in ranked_news},
    }


def fragment_response(
    request: Request,
    db: Session,
    user,
    selected: date,
    template_name: str,
    notice: str,
):
    if request.headers.get("x-fragment-request") != "true":
        return None
    context = build_dashboard_context(request, db, user, selected, refresh_news=False)
    response = templates.TemplateResponse(request, template_name, context)
    response.headers["X-Fragment-Response"] = "true"
    response.headers["X-Fragment-Notice"] = quote(notice, safe="")
    return response


@router.get("/calendar", name="calendar_dashboard")
def calendar_dashboard(request: Request, date_value: str | None = None, date: str | None = None, notice: str | None = None, error: str | None = None, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    selected = _selected_date(date or date_value, user.profile.timezone_name if user.profile else "Europe/Moscow")
    context = build_dashboard_context(request, db, user, selected, notice, error)
    return templates.TemplateResponse(request, "dashboard.html", context)
