from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.csrf import verify_token
from app.core.security import get_current_user
from app.core.time import local_today, parse_calendar_date
from app.db.session import get_db
from app.features.dashboard.router import fragment_response
from app.features.habits.service import archive_habit, create_habit, set_completion, update_habit

router = APIRouter(prefix="/habits", tags=["habits"])


@router.post("", name="habit_create")
async def habit_create(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    requested_date = parse_calendar_date(str(form.get("local_date", "")))
    selected = requested_date or local_today(user.profile.timezone_name)
    if not verify_token(str(form.get("csrf_token", "")), "habit-create", user.id):
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=csrf", status_code=303)
    if requested_date is None:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=date", status_code=303)
    try:
        create_habit(db, user.id, str(form.get("title", "")), str(form.get("description", "")))
    except ValueError:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=habit", status_code=303)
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
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=csrf", status_code=303)
    if requested_date is None:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=date", status_code=303)
    try:
        update_habit(db, user.id, habit_id, str(form.get("title", "")), str(form.get("description", "")))
    except (ValueError, LookupError):
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=habit", status_code=303)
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
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=csrf", status_code=303)
    if requested_date is None:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=date", status_code=303)
    try:
        archive_habit(db, user.id, habit_id)
    except LookupError:
        pass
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
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=csrf", status_code=303)
    if requested_date is None:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=date", status_code=303)
    try:
        set_completion(db, user.id, habit_id, selected, form.get("is_done") == "on")
    except LookupError:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=missing", status_code=303)
    response = fragment_response(request, db, user, selected, "habits/partials/list.html", "Отметка привычки обновлена.")
    if response:
        return response
    return RedirectResponse(f"/calendar?date={selected.isoformat()}#habits", status_code=303)
