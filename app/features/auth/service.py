import re
import secrets

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.calendar import CalendarEvent, DailyNote
from app.models.entertainment import DiceRoll, TarotDraw
from app.models.goal import Goal
from app.models.habit import Habit, HabitCompletion
from app.models.news import NewsFeedback
from app.models.profile import Profile, UserInterest
from app.core.security import hash_password, verify_password
from app.models.user import User

USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")


class AuthError(ValueError):
    pass


def create_guest_user(db: Session) -> User:
    user = User(
        username=f"guest_{secrets.token_hex(12)}",
        password_hash=hash_password(secrets.token_urlsafe(32)),
        is_guest=True,
    )
    user.profile = Profile(display_name="Гость", timezone_name="Europe/Moscow")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _transfer_guest_data(db: Session, guest: User, user: User, username: str) -> None:
    guest_profile = guest.profile
    if guest_profile:
        user.profile.display_name = guest_profile.display_name if guest_profile.display_name not in {"", "Гость"} else username
        user.profile.birth_date = guest_profile.birth_date
        user.profile.timezone_name = guest_profile.timezone_name or "Europe/Moscow"
        db.delete(guest_profile)

    for model in (
        UserInterest,
        CalendarEvent,
        DailyNote,
        Habit,
        HabitCompletion,
        Goal,
        TarotDraw,
        DiceRoll,
        NewsFeedback,
    ):
        db.execute(update(model).where(model.user_id == guest.id).values(user_id=user.id))
    db.delete(guest)


def create_user(db: Session, username: str, password: str, guest_user: User | None = None) -> User:
    normalized = username.strip().lower()
    if not USERNAME_PATTERN.fullmatch(normalized):
        raise AuthError("Логин: от 3 до 32 латинских букв, цифр или символов . _ -.")
    if len(password) < 10 or len(password) > 128:
        raise AuthError("Пароль должен содержать от 10 до 128 символов.")
    if db.scalar(select(User.id).where(User.username == normalized)):
        raise AuthError("Этот логин уже занят.")
    user = User(username=normalized, password_hash=hash_password(password), is_guest=False)
    user.profile = Profile(timezone_name="Europe/Moscow")
    db.add(user)
    if guest_user is not None and guest_user.is_guest:
        db.flush()
        _transfer_guest_data(db, guest_user, user, normalized)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, username: str, password: str) -> User | None:
    normalized = username.strip().lower()
    user = db.scalar(select(User).where(User.username == normalized))
    if not user or user.is_guest or not verify_password(password, user.password_hash):
        return None
    return user
