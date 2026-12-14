import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.profile import Profile
from app.models.user import User

USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")


class AuthError(ValueError):
    pass


def create_user(db: Session, username: str, password: str) -> User:
    normalized = username.strip().lower()
    if not USERNAME_PATTERN.fullmatch(normalized):
        raise AuthError("Логин: от 3 до 32 латинских букв, цифр или символов . _ -.")
    if len(password) < 10 or len(password) > 128:
        raise AuthError("Пароль должен содержать от 10 до 128 символов.")
    if db.scalar(select(User.id).where(User.username == normalized)):
        raise AuthError("Этот логин уже занят.")
    user = User(username=normalized, password_hash=hash_password(password))
    user.profile = Profile(timezone_name="Europe/Moscow")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, username: str, password: str) -> User | None:
    normalized = username.strip().lower()
    user = db.scalar(select(User).where(User.username == normalized))
    if not user or not verify_password(password, user.password_hash):
        return None
    return user
