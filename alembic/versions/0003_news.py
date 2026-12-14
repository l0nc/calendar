"""Add shared RSS cache and user feedback."""
from alembic import op
import sqlalchemy as sa

revision = "0003_news"
down_revision = "0002_calendar"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "news_articles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_key", sa.String(length=40), nullable=False),
        sa.Column("external_id", sa.String(length=300), nullable=True),
        sa.Column("canonical_url", sa.String(length=1000), nullable=False),
        sa.Column("publisher", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("categories", sa.JSON(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("canonical_url", name="uq_news_articles_canonical_url"),
    )
    op.create_index("ix_news_articles_source_key", "news_articles", ["source_key"])
    op.create_index("ix_news_articles_canonical_url", "news_articles", ["canonical_url"])
    op.create_index("ix_news_articles_published_at", "news_articles", ["published_at"])
    op.create_table(
        "news_source_states",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_key", sa.String(length=40), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=500), nullable=True),
        sa.UniqueConstraint("source_key", name="uq_news_source_states_source_key"),
    )
    op.create_index("ix_news_source_states_source_key", "news_source_states", ["source_key"])
    op.create_table(
        "news_feedback",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("article_id", sa.Integer(), sa.ForeignKey("news_articles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vote", sa.String(length=20), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "article_id", name="uq_news_feedback_user_article"),
        sa.CheckConstraint("vote IN ('interested', 'not_interested')", name="ck_news_feedback_vote"),
    )
    op.create_index("ix_news_feedback_user_id", "news_feedback", ["user_id"])
    op.create_index("ix_news_feedback_article_id", "news_feedback", ["article_id"])


def downgrade() -> None:
    op.drop_index("ix_news_feedback_article_id", table_name="news_feedback")
    op.drop_index("ix_news_feedback_user_id", table_name="news_feedback")
    op.drop_table("news_feedback")
    op.drop_index("ix_news_source_states_source_key", table_name="news_source_states")
    op.drop_table("news_source_states")
    op.drop_index("ix_news_articles_published_at", table_name="news_articles")
    op.drop_index("ix_news_articles_canonical_url", table_name="news_articles")
    op.drop_index("ix_news_articles_source_key", table_name="news_articles")
    op.drop_table("news_articles")
