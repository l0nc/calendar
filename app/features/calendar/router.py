from datetime import datetime

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.csrf import verify_token
from app.core.security import get_current_user
from app.core.time import local_today, parse_calendar_date
from app.db.session import get_db
from app.features.calendar.schemas import EventInput
from app.features.calendar.service import save_daily_note, save_event
from app.features.dashboard.router import fragment_response
from app.models.calendar import CalendarEvent

router = APIRouter(tags=["calendar"])


def _dt(value: str) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("Проверьте формат времени события.") from None


def _user(request: Request, db: Session):
    return get_current_user(request, db)


@router.post("/events", name="event_create")
async def create_event(request: Request, db: Session = Depends(get_db)):
    user = _user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    requested_date = parse_calendar_date(str(form.get("local_date", "")))
    selected = requested_date or local_today(user.profile.timezone_name)
    if not verify_token(str(form.get("csrf_token", "")), "event-create", user.id):
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=csrf", status_code=303)
    if requested_date is None:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=date", status_code=303)
    try:
        payload = EventInput(
            local_date=selected,
            title=str(form.get("title", "")),
            description=str(form.get("description", "")),
            all_day=form.get("all_day") == "on",
            start_local=_dt(str(form.get("start_local", ""))),
            end_local=_dt(str(form.get("end_local", ""))),
        )
        save_event(db, user.id, payload, user.profile.timezone_name)
    except ValueError as exc:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=event", status_code=303)
    response = fragment_response(request, db, user, selected, "calendar/partials/events.html", "Событие сохранено.")
    if response:
        return response
    return RedirectResponse(f"/calendar?date={selected.isoformat()}&notice=event", status_code=303)


@router.post("/events/{event_id}/edit", name="event_edit")
async def edit_event(event_id: int, request: Request, db: Session = Depends(get_db)):
    user = _user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    requested_date = parse_calendar_date(str(form.get("local_date", "")))
    selected = requested_date or local_today(user.profile.timezone_name)
    if not verify_token(str(form.get("csrf_token", "")), f"event-edit:{event_id}", user.id):
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=csrf", status_code=303)
    if requested_date is None:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=date", status_code=303)
    event = db.scalar(select(CalendarEvent).where(CalendarEvent.id == event_id, CalendarEvent.user_id == user.id))
    if event is None:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=missing", status_code=303)
    try:
        payload = EventInput(selected, str(form.get("title", "")), str(form.get("description", "")), form.get("all_day") == "on", _dt(str(form.get("start_local", ""))), _dt(str(form.get("end_local", ""))))
        save_event(db, user.id, payload, user.profile.timezone_name, event)
    except ValueError:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=event", status_code=303)
    response = fragment_response(request, db, user, selected, "calendar/partials/events.html", "Событие сохранено.")
    if response:
        return response
    return RedirectResponse(f"/calendar?date={selected.isoformat()}&notice=event", status_code=303)


@router.post("/events/{event_id}/delete", name="event_delete")
async def delete_event(event_id: int, request: Request, db: Session = Depends(get_db)):
    user = _user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    requested_date = parse_calendar_date(str(form.get("local_date", "")))
    selected = requested_date or local_today(user.profile.timezone_name)
    if not verify_token(str(form.get("csrf_token", "")), f"event-delete:{event_id}", user.id):
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=csrf", status_code=303)
    if requested_date is None:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=date", status_code=303)
    event = db.scalar(select(CalendarEvent).where(CalendarEvent.id == event_id, CalendarEvent.user_id == user.id))
    if event is not None:
        db.delete(event)
        db.commit()
    response = fragment_response(request, db, user, selected, "calendar/partials/events.html", "Событие удалено.")
    if response:
        return response
    return RedirectResponse(f"/calendar?date={selected.isoformat()}&notice=deleted", status_code=303)


@router.post("/notes", name="note_save")
async def save_note(request: Request, db: Session = Depends(get_db)):
    user = _user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    requested_date = parse_calendar_date(str(form.get("local_date", "")))
    selected = requested_date or local_today(user.profile.timezone_name)
    if not verify_token(str(form.get("csrf_token", "")), "daily-note", user.id):
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=csrf", status_code=303)
    if requested_date is None:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=date", status_code=303)
    try:
        save_daily_note(db, user.id, selected, str(form.get("text", "")))
    except ValueError:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=note", status_code=303)
    response = fragment_response(request, db, user, selected, "calendar/partials/note.html", "Заметка сохранена.")
    if response:
        return response
    return RedirectResponse(f"/calendar?date={selected.isoformat()}&notice=note", status_code=303)
