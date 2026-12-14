from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

MIN_CALENDAR_YEAR = 1900
MAX_CALENDAR_YEAR = 2200


def parse_calendar_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    if parsed.year < MIN_CALENDAR_YEAR or parsed.year > MAX_CALENDAR_YEAR:
        return None
    return parsed


def get_timezone(timezone_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("Europe/Moscow")


def local_today(timezone_name: str, now_utc: datetime | None = None) -> date:
    now = now_utc or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now.astimezone(get_timezone(timezone_name)).date()


def to_utc(local_value: datetime, timezone_name: str) -> datetime:
    zone = get_timezone(timezone_name)
    if local_value.tzinfo is not None:
        return local_value.astimezone(timezone.utc)
    first = local_value.replace(tzinfo=zone, fold=0)
    second = local_value.replace(tzinfo=zone, fold=1)
    if first.utcoffset() != second.utcoffset():
        round_trip = first.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None)
        if round_trip != local_value:
            raise ValueError("Это время не существует из-за перехода на летнее время")
        raise ValueError("Это время неоднозначно из-за перехода на зимнее время")
    return local_value.replace(tzinfo=zone).astimezone(timezone.utc)


def from_utc(value: datetime, timezone_name: str) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(get_timezone(timezone_name))
