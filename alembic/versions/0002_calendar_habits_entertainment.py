"""Add personal dates, habits and entertainment records."""
from alembic import op
import sqlalchemy as sa

revision = "0002_calendar"
down_revision = "0001_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "calendar_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("all_day", sa.Boolean(), nullable=False),
    )
    op.create_index("ix_calendar_events_user_id", "calendar_events", ["user_id"])
    op.create_index("ix_calendar_events_local_date", "calendar_events", ["local_date"])
    op.create_index("ix_calendar_events_user_date", "calendar_events", ["user_id", "local_date"])
    op.create_table(
        "daily_notes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.UniqueConstraint("user_id", "local_date", name="uq_daily_note_user_date"),
    )
    op.create_index("ix_daily_notes_user_id", "daily_notes", ["user_id"])
    op.create_index("ix_daily_notes_local_date", "daily_notes", ["local_date"])
    op.create_table(
        "habits",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("archived", sa.Boolean(), nullable=False),
    )
    op.create_index("ix_habits_user_id", "habits", ["user_id"])
    op.create_index("ix_habits_user_archived", "habits", ["user_id", "archived"])
    op.create_table(
        "habit_completions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("habit_id", sa.Integer(), sa.ForeignKey("habits.id", ondelete="CASCADE"), nullable=False),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("is_done", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("habit_id", "local_date", name="uq_habit_completion_day"),
    )
    op.create_index("ix_habit_completions_user_id", "habit_completions", ["user_id"])
    op.create_index("ix_habit_completions_habit_id", "habit_completions", ["habit_id"])
    op.create_index("ix_habit_completions_local_date", "habit_completions", ["local_date"])
    op.create_index("ix_habit_completions_user_date", "habit_completions", ["user_id", "local_date"])
    op.create_table(
        "tarot_draws",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("card_key", sa.String(length=60), nullable=False),
        sa.Column("drawn_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "local_date", name="uq_tarot_user_date"),
    )
    op.create_index("ix_tarot_draws_user_id", "tarot_draws", ["user_id"])
    op.create_index("ix_tarot_draws_local_date", "tarot_draws", ["local_date"])
    op.create_table(
        "dice_rolls",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.Column("rolled_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("value BETWEEN 1 AND 6", name="ck_dice_value"),
    )
    op.create_index("ix_dice_rolls_user_id", "dice_rolls", ["user_id"])
    op.create_index("ix_dice_rolls_local_date", "dice_rolls", ["local_date"])


def downgrade() -> None:
    op.drop_index("ix_dice_rolls_local_date", table_name="dice_rolls")
    op.drop_index("ix_dice_rolls_user_id", table_name="dice_rolls")
    op.drop_table("dice_rolls")
    op.drop_index("ix_tarot_draws_local_date", table_name="tarot_draws")
    op.drop_index("ix_tarot_draws_user_id", table_name="tarot_draws")
    op.drop_table("tarot_draws")
    op.drop_index("ix_habit_completions_user_date", table_name="habit_completions")
    op.drop_index("ix_habit_completions_local_date", table_name="habit_completions")
    op.drop_index("ix_habit_completions_habit_id", table_name="habit_completions")
    op.drop_index("ix_habit_completions_user_id", table_name="habit_completions")
    op.drop_table("habit_completions")
    op.drop_index("ix_habits_user_archived", table_name="habits")
    op.drop_index("ix_habits_user_id", table_name="habits")
    op.drop_table("habits")
    op.drop_index("ix_daily_notes_local_date", table_name="daily_notes")
    op.drop_index("ix_daily_notes_user_id", table_name="daily_notes")
    op.drop_table("daily_notes")
    op.drop_index("ix_calendar_events_user_date", table_name="calendar_events")
    op.drop_index("ix_calendar_events_local_date", table_name="calendar_events")
    op.drop_index("ix_calendar_events_user_id", table_name="calendar_events")
    op.drop_table("calendar_events")
