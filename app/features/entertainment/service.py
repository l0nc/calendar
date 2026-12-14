import hashlib
import secrets
from dataclasses import dataclass
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.features.entertainment.content import AFFIRMATIONS, HOROSCOPE_LINES, TAROT_CARDS
from app.models.entertainment import DiceRoll, TarotDraw


@dataclass
class DailyText:
    horoscope: str
    affirmation: str


def daily_text(user_id: int, local_date: date, zodiac_sign: str) -> DailyText:
    seed = hashlib.sha256(f"{user_id}:{local_date.isoformat()}".encode()).digest()
    horoscope_index = int.from_bytes(seed[:4], "big") % len(HOROSCOPE_LINES)
    affirmation_index = int.from_bytes(seed[4:8], "big") % len(AFFIRMATIONS)
    zodiac = zodiac_sign or ""
    return DailyText(horoscope=f"{zodiac}. {HOROSCOPE_LINES[horoscope_index]}".strip(" ."), affirmation=AFFIRMATIONS[affirmation_index])


def draw_tarot(db: Session, user_id: int, local_date: date) -> TarotDraw:
    existing = db.scalar(select(TarotDraw).where(TarotDraw.user_id == user_id, TarotDraw.local_date == local_date))
    if existing:
        return existing
    card_key = secrets.choice(TAROT_CARDS)[0]
    draw = TarotDraw(user_id=user_id, local_date=local_date, card_key=card_key, drawn_at=datetime.now(timezone.utc))
    db.add(draw)
    try:
        db.commit()
        db.refresh(draw)
        return draw
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(TarotDraw).where(TarotDraw.user_id == user_id, TarotDraw.local_date == local_date))
        if existing is None:
            raise
        return existing


def tarot_card(card_key: str):
    return next((card for card in TAROT_CARDS if card[0] == card_key), None)


def roll_dice(db: Session, user_id: int, local_date: date) -> DiceRoll:
    result = DiceRoll(user_id=user_id, local_date=local_date, value=secrets.randbelow(6) + 1, rolled_at=datetime.now(timezone.utc))
    db.add(result)
    db.commit()
    db.refresh(result)
    return result


def dice_history(db: Session, user_id: int, local_date: date) -> list[DiceRoll]:
    return list(db.scalars(select(DiceRoll).where(DiceRoll.user_id == user_id, DiceRoll.local_date == local_date).order_by(DiceRoll.rolled_at.desc()).limit(12)))


def tarot_for_date(db: Session, user_id: int, local_date: date) -> TarotDraw | None:
    return db.scalar(select(TarotDraw).where(TarotDraw.user_id == user_id, TarotDraw.local_date == local_date))
