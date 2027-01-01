"""Add sender country, leaving pre-existing accounts unassigned."""

import sqlalchemy as sa
from alembic import op

revision = "8b73f8120acd"
down_revision = "d619ac407e12"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "sender_accounts", sa.Column("country", sa.String(128), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("sender_accounts", "country")
