import calendar
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import to_utc
from app.features.calendar.schemas import EventInput
from app.models.calendar import CalendarEvent, DailyNote


@dataclass
class CalendarDayCell:
    local_date: date | None
    is_current_month: bool
    is_selected: bool
    events: list[CalendarEvent]


@dataclass
class CalendarMonthView:
    year: int
    month: int
    selected_date: date
    weeks: list[list[CalendarDayCell]]


def get_calendar_month(db: Session, user_id: int, year: int, month: int, timezone_name: str, selected_date: date | None = None) -> CalendarMonthView:
    if month < 1 or month > 12 or year < 1900 or year > 2200:
        raise ValueError("Выберите корректный месяц.")
    first = date(year, month, 1)
    last = date(year, month, calendar.monthrange(year, month)[1])
    events = list(db.scalars(
        select(CalendarEvent).where(
            CalendarEvent.user_id == user_id,
            CalendarEvent.local_date >= first,
            CalendarEvent.local_date <= last,
        ).order_by(CalendarEvent.local_date, CalendarEvent.start_at, CalendarEvent.id)
    ))
    by_day: dict[date, list[CalendarEvent]] = {}
    for event in events:
        by_day.setdefault(event.local_date, []).append(event)
    chosen = selected_date or date.today()
    weeks: list[list[CalendarDayCell]] = []
    for week in calendar.Calendar(firstweekday=0).monthdatescalendar(year, month):
        cells = []
        for day in week:
            in_month = day.month == month
            cells.append(CalendarDayCell(day, in_month, day == chosen, by_day.get(day, [])))
        weeks.append(cells)
    return CalendarMonthView(year, month, chosen, weeks)


def save_event(db: Session, user_id: int, payload: EventInput, timezone_name: str, event: CalendarEvent | None = None) -> CalendarEvent:
    if not payload.title.strip():
        raise ValueError("Добавьте название события.")
    if len(payload.title.strip()) > 120 or len(payload.description) > 4000:
        raise ValueError("Сократите название или описание события.")
    start_utc = end_utc = None
    if not payload.all_day:
        if payload.end_local and not payload.start_local:
            raise ValueError("Укажите время начала, чтобы задать окончание.")
        if payload.start_local and payload.start_local.date() != payload.local_date:
            raise ValueError("Время начала должно относиться к выбранной дате.")
        if payload.end_local and payload.end_local.date() != payload.local_date:
            raise ValueError("Время окончания должно относиться к выбранной дате.")
        if payload.start_local:
            start_utc = to_utc(payload.start_local, timezone_name)
            if payload.end_local:
                end_utc = to_utc(payload.end_local, timezone_name)
                if end_utc <= start_utc:
                    raise ValueError("Время окончания должно быть позже начала.")
    target = event or CalendarEvent(user_id=user_id)
    target.local_date = payload.local_date
    target.title = payload.title.strip()
    target.description = payload.description.strip()
    target.all_day = payload.all_day
    target.start_at = start_utc
    target.end_at = end_utc
    db.add(target)
    db.commit()
    db.refresh(target)
    return target


def save_daily_note(db: Session, user_id: int, local_date: date, text: str) -> DailyNote:
    value = text.strip()
    if len(value) > 5000:
        raise ValueError("Заметка не должна превышать 5000 символов.")
    note = db.scalar(select(DailyNote).where(DailyNote.user_id == user_id, DailyNote.local_date == local_date))
    if note is None:
        note = DailyNote(user_id=user_id, local_date=local_date)
    note.text = value
    db.add(note)
    db.commit()
    db.refresh(note)
    return note
