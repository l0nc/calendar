from datetime import timedelta
from urllib.parse import quote

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.csrf import make_token, verify_token
from app.core.security import get_current_user
from app.core.time import local_today, parse_calendar_date
from app.db.session import get_db
from app.features.dashboard.router import build_dashboard_context, fragment_response
from app.main import templates
from app.models.goal import Goal
from app.models.habit import HabitCompletion
from app.features.habits.service import archive_habit, create_habit, set_completion, update_habit

router = APIRouter(prefix="/habits", tags=["habits"])

HABIT_PAGE_ERRORS = {
    "goal": "Проверьте название и число шагов цели.",
    "habit": "Проверьте название и описание привычки.",
    "csrf": "Форма устарела. Обновите страницу и повторите действие.",
    "date": "Выберите корректную дату.",
    "missing": "Цель или привычка не найдена.",
    "action": "Не удалось выполнить это действие.",
}


def build_habits_context(request: Request, db: Session, user, selected, error: str | None = None) -> dict:
    context = build_dashboard_context(request, db, user, selected, refresh_news=False)
    logs = list(db.scalars(select(HabitCompletion).where(
        HabitCompletion.user_id == user.id,
        HabitCompletion.is_done.is_(True),
        HabitCompletion.local_date <= selected,
    )))
    dates = {entry.local_date for entry in logs}
    streak = 0
    cursor = selected if selected in dates else selected - timedelta(days=1)
    while cursor in dates:
        streak += 1
        cursor -= timedelta(days=1)
    goals = list(db.scalars(select(Goal).where(Goal.user_id == user.id).order_by(Goal.id.desc())))
    completed_goals = sum(goal.progress == goal.target for goal in goals)
    points = len(logs) * 10 + completed_goals * 50
    active_habit_ids = {habit.id for habit in context["habits"]}
    week = []
    for offset in range(6, -1, -1):
        day = selected - timedelta(days=offset)
        week.append({
            "date": day,
            "label": ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"][day.weekday()],
            "count": sum(log.local_date == day and log.habit_id in active_habit_ids for log in logs),
        })
    done_today = sum(bool(context["habit_status"].get(habit.id)) for habit in context["habits"])
    week_done = sum(day["count"] for day in week)
    week_target = len(context["habits"]) * 7
    context.update({
        "active_page": "habits",
        "week": week,
        "streak": streak,
        "points": points,
        "level": points // 100 + 1,
        "done_today": done_today,
        "day_progress": round(done_today / len(context["habits"]) * 100) if context["habits"] else 0,
        "week_done": week_done,
        "week_target": week_target,
        "week_progress": round(week_done / week_target * 100) if week_target else 0,
        "goals": goals,
        "completed_goals": completed_goals,
        "completion_count": len(logs),
        "level_progress": points % 100,
        "habit_week_counts": {
            habit.id: sum(log.habit_id == habit.id and log.local_date >= selected - timedelta(days=6) for log in logs)
            for habit in context["habits"]
        },
        "goal_create_token": make_token("goal-create", user.id),
        "goal_tokens": {goal.id: make_token(f"goal-change:{goal.id}", user.id) for goal in goals},
        "page_error": HABIT_PAGE_ERRORS.get(error or ""),
    })
    return context


def habit_page_fragment_response(request: Request, db: Session, user, selected, notice: str, error: str | None = None):
    if (
        request.headers.get("x-fragment-request") != "true"
        or request.headers.get("x-fragment-target") != "habits-content"
    ):
        return None
    context = build_habits_context(request, db, user, selected, error)
    response = templates.TemplateResponse(request, "habits/partials/shell.html", context)
    response.headers["X-Fragment-Response"] = "true"
    response.headers["X-Fragment-Notice"] = quote(HABIT_PAGE_ERRORS[error] if error in HABIT_PAGE_ERRORS else notice, safe="")
    return response


@router.post("", name="habit_create")
async def habit_create(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    requested_date = parse_calendar_date(str(form.get("local_date", "")))
    selected = requested_date or local_today(user.profile.timezone_name)
    if not verify_token(str(form.get("csrf_token", "")), "habit-create", user.id):
        response = habit_page_fragment_response(request, db, user, selected, "", "csrf")
        if response:
            return response
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=csrf", status_code=303)
    if requested_date is None:
        response = habit_page_fragment_response(request, db, user, selected, "", "date")
        if response:
            return response
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=date", status_code=303)
    try:
        create_habit(db, user.id, str(form.get("title", "")), str(form.get("description", "")))
    except ValueError:
        response = habit_page_fragment_response(request, db, user, selected, "", "habit")
        if response:
            return response
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=habit", status_code=303)
    response = habit_page_fragment_response(request, db, user, selected, "Привычка добавлена.")
    if response:
        return response
    if form.get("return_to") == "habits":
        return RedirectResponse(f"/habits?date={selected.isoformat()}", status_code=303)
    response = fragment_response(request, db, user, selected, "habits/partials/list.html", "Привычка сохранена.")
    if response:
        return response
    return RedirectResponse(f"/calendar?date={selected.isoformat()}&notice=habit", status_code=303)


@router.post("/{habit_id}/edit", name="habit_edit")
async def habit_edit(habit_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    requested_date = parse_calendar_date(str(form.get("local_date", "")))
    selected = requested_date or local_today(user.profile.timezone_name)
    if not verify_token(str(form.get("csrf_token", "")), f"habit-edit:{habit_id}", user.id):
        response = habit_page_fragment_response(request, db, user, selected, "", "csrf")
        if response:
            return response
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=csrf", status_code=303)
    if requested_date is None:
        response = habit_page_fragment_response(request, db, user, selected, "", "date")
        if response:
            return response
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=date", status_code=303)
    try:
        update_habit(db, user.id, habit_id, str(form.get("title", "")), str(form.get("description", "")))
    except (ValueError, LookupError):
        response = habit_page_fragment_response(request, db, user, selected, "", "habit")
        if response:
            return response
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=habit", status_code=303)
    response = habit_page_fragment_response(request, db, user, selected, "Привычка обновлена.")
    if response:
        return response
    if form.get("return_to") == "habits":
        return RedirectResponse(f"/habits?date={selected.isoformat()}", status_code=303)
    response = fragment_response(request, db, user, selected, "habits/partials/list.html", "Привычка обновлена.")
    if response:
        return response
    return RedirectResponse(f"/calendar?date={selected.isoformat()}&notice=habit", status_code=303)


@router.post("/{habit_id}/archive", name="habit_archive")
async def habit_archive(habit_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    requested_date = parse_calendar_date(str(form.get("local_date", "")))
    selected = requested_date or local_today(user.profile.timezone_name)
    if not verify_token(str(form.get("csrf_token", "")), f"habit-archive:{habit_id}", user.id):
        response = habit_page_fragment_response(request, db, user, selected, "", "csrf")
        if response:
            return response
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=csrf", status_code=303)
    if requested_date is None:
        response = habit_page_fragment_response(request, db, user, selected, "", "date")
        if response:
            return response
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=date", status_code=303)
    try:
        archive_habit(db, user.id, habit_id)
    except LookupError:
        pass
    response = habit_page_fragment_response(request, db, user, selected, "Привычка перенесена в архив.")
    if response:
        return response
    if form.get("return_to") == "habits":
        return RedirectResponse(f"/habits?date={selected.isoformat()}", status_code=303)
    response = fragment_response(request, db, user, selected, "habits/partials/list.html", "Привычка перенесена в архив.")
    if response:
        return response
    return RedirectResponse(f"/calendar?date={selected.isoformat()}&notice=archived", status_code=303)


@router.post("/{habit_id}/completion", name="habit_completion")
async def habit_completion(habit_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    requested_date = parse_calendar_date(str(form.get("local_date", "")))
    selected = requested_date or local_today(user.profile.timezone_name)
    if not verify_token(str(form.get("csrf_token", "")), f"habit-completion:{habit_id}", user.id):
        response = habit_page_fragment_response(request, db, user, selected, "", "csrf")
        if response:
            return response
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=csrf", status_code=303)
    if requested_date is None:
        response = habit_page_fragment_response(request, db, user, selected, "", "date")
        if response:
            return response
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=date", status_code=303)
    try:
        is_done = form.get("is_done") == "on"
        set_completion(db, user.id, habit_id, selected, is_done)
    except LookupError:
        response = habit_page_fragment_response(request, db, user, selected, "", "missing")
        if response:
            return response
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=missing", status_code=303)
    response = habit_page_fragment_response(request, db, user, selected, "Привычка отмечена." if is_done else "Отметка снята.")
    if response:
        return response
    if form.get("return_to") == "habits":
        return RedirectResponse(f"/habits?date={selected.isoformat()}", status_code=303)
    response = fragment_response(request, db, user, selected, "habits/partials/list.html", "Отметка привычки обновлена.")
    if response:
        return response
    return RedirectResponse(f"/calendar?date={selected.isoformat()}#habits", status_code=303)


@router.get("", name="habits_page")
def habits_page(request: Request, date: str | None = None, error: str | None = None, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    selected = parse_calendar_date(date or "") or local_today(user.profile.timezone_name if user.profile else "Europe/Moscow")
    context = build_habits_context(request, db, user, selected, error)
    return templates.TemplateResponse(request, "habits/page.html", context)


@router.post("/goals", name="goal_create")
async def goal_create(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    selected = parse_calendar_date(str(form.get("local_date", ""))) or local_today(user.profile.timezone_name)
    if not verify_token(str(form.get("csrf_token", "")), "goal-create", user.id):
        response = habit_page_fragment_response(request, db, user, selected, "", "csrf")
        if response:
            return response
        return RedirectResponse("/habits?error=csrf#goals", status_code=303)
    title = str(form.get("title", "")).strip()
    try:
        target = int(str(form.get("target", "")))
    except ValueError:
        target = 0
    if not title or len(title) > 120 or not 1 <= target <= 10000:
        response = habit_page_fragment_response(request, db, user, selected, "", "goal")
        if response:
            return response
        return RedirectResponse("/habits?error=goal#goals", status_code=303)
    db.add(Goal(user_id=user.id, title=title, target=target, progress=0))
    db.commit()
    response = habit_page_fragment_response(request, db, user, selected, "Цель добавлена.")
    if response:
        return response
    return RedirectResponse(f"/habits?date={selected.isoformat()}#goals", status_code=303)


@router.post("/goals/{goal_id}", name="goal_change")
async def goal_change(goal_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    selected = parse_calendar_date(str(form.get("local_date", ""))) or local_today(user.profile.timezone_name)
    if not verify_token(str(form.get("csrf_token", "")), f"goal-change:{goal_id}", user.id):
        response = habit_page_fragment_response(request, db, user, selected, "", "csrf")
        if response:
            return response
        return RedirectResponse("/habits?error=csrf#goals", status_code=303)
    goal = db.scalar(select(Goal).where(Goal.id == goal_id, Goal.user_id == user.id))
    if goal is None:
        response = habit_page_fragment_response(request, db, user, selected, "", "missing")
        if response:
            return response
        return RedirectResponse("/habits?error=missing#goals", status_code=303)
    action = str(form.get("action", ""))
    if action == "delete":
        db.delete(goal)
    elif action in {"add", "subtract"}:
        goal.progress = min(goal.target, max(0, goal.progress + (1 if action == "add" else -1)))
    else:
        response = habit_page_fragment_response(request, db, user, selected, "", "action")
        if response:
            return response
        return RedirectResponse("/habits?error=action#goals", status_code=303)
    db.commit()
    response = habit_page_fragment_response(request, db, user, selected, {
        "add": "Шаг добавлен.",
        "subtract": "Шаг убран.",
        "delete": "Цель удалена.",
    }[action])
    if response:
        return response
    return RedirectResponse(f"/habits?date={selected.isoformat()}#goals", status_code=303)
