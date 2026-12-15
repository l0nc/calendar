"""Add goal tracking and optional RSS image URLs."""
from alembic import op
import sqlalchemy as sa

revision = "0004_goals_news_images"
down_revision = "0003_news"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("news_articles", sa.Column("image_url", sa.String(length=2000), nullable=True))
    op.create_table(
        "goals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("target", sa.Integer(), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.CheckConstraint("target > 0 AND progress >= 0 AND progress <= target", name="ck_goal_progress"),
    )
    op.create_index("ix_goals_user_id", "goals", ["user_id"])


def downgrade():
    op.drop_index("ix_goals_user_id", table_name="goals")
    op.drop_table("goals")
    op.drop_column("news_articles", "image_url")
