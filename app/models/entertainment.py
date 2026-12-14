from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import UTCDateTime


class TarotDraw(Base):
    __tablename__ = "tarot_draws"
    __table_args__ = (UniqueConstraint("user_id", "local_date", name="uq_tarot_user_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    local_date: Mapped[date] = mapped_column(Date, index=True)
    card_key: Mapped[str] = mapped_column(String(60))
    drawn_at: Mapped[datetime] = mapped_column(UTCDateTime())


class DiceRoll(Base):
    __tablename__ = "dice_rolls"
    __table_args__ = (CheckConstraint("value BETWEEN 1 AND 6", name="ck_dice_value"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    local_date: Mapped[date] = mapped_column(Date, index=True)
    value: Mapped[int] = mapped_column()
    rolled_at: Mapped[datetime] = mapped_column(UTCDateTime())
