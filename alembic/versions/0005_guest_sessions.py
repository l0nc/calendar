"""Mark accounts created for no-registration demo sessions."""
from alembic import op
import sqlalchemy as sa

revision = "0005_guest_sessions"
down_revision = "0004_goals_news_images"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_guest", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("users", "is_guest")
