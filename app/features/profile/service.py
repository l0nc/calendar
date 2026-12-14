from datetime import date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.time import local_today
from app.models.profile import Profile, UserInterest

INTEREST_CATEGORIES = ["Культура", "Наука", "Технологии", "Книги", "Бизнес", "Общество", "Спорт", "Путешествия"]


def calculate_age(birth_date: date, today: date) -> int:
    return today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))


def zodiac_for_date(birth_date: date) -> str:
    month_day = (birth_date.month, birth_date.day)
    boundaries = [
        ((1, 20), "Водолей"), ((2, 19), "Рыбы"), ((3, 21), "Овен"), ((4, 20), "Телец"),
        ((5, 21), "Близнецы"), ((6, 21), "Рак"), ((7, 23), "Лев"), ((8, 23), "Дева"),
        ((9, 23), "Весы"), ((10, 23), "Скорпион"), ((11, 22), "Стрелец"), ((12, 22), "Козерог"),
    ]
    sign = "Козерог"
    for boundary, candidate in boundaries:
        if month_day >= boundary:
            sign = candidate
    return sign


def save_profile(
    db: Session,
    user_id: int,
    display_name: str,
    birth_date: date | None,
    timezone_name: str,
    interests: list[str],
) -> Profile:
    try:
        ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Выберите часовой пояс из списка.") from None
    if birth_date and birth_date > local_today(timezone_name):
        raise ValueError("Дата рождения не может быть в будущем.")
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))
    if profile is None:
        profile = Profile(user_id=user_id)
        db.add(profile)
    profile.display_name = display_name.strip()[:80]
    profile.birth_date = birth_date
    profile.timezone_name = timezone_name
    normalized = []
    seen = set()
    for value in interests:
        text = " ".join(value.strip().split())[:80]
        key = text.casefold()
        if text and key not in seen:
            normalized.append(text)
            seen.add(key)
    db.execute(delete(UserInterest).where(UserInterest.user_id == user_id))
    db.add_all(UserInterest(user_id=user_id, name=name) for name in normalized[:30])
    db.commit()
    db.refresh(profile)
    return profile


def list_interests(db: Session, user_id: int) -> list[str]:
    return list(db.scalars(select(UserInterest.name).where(UserInterest.user_id == user_id).order_by(UserInterest.name)))
