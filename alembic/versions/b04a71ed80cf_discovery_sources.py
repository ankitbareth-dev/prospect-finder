"""Store manually selected discovery URLs."""

import sqlalchemy as sa
from alembic import op

revision = "b04a71ed80cf"
down_revision = "8b73f8120acd"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "discovery_sources",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("url", sa.String(2083), nullable=False, unique=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade() -> None:
    op.drop_table("discovery_sources")
