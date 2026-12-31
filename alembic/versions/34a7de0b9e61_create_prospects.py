"""Store prospects per sender account."""

import sqlalchemy as sa
from alembic import op

revision = "34a7de0b9e61"
down_revision = "e07ef71624bc"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "prospects",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "sender_account_id",
            sa.Integer(),
            sa.ForeignKey("sender_accounts.id"),
            nullable=False,
        ),
        sa.Column("first_name", sa.String()),
        sa.Column("last_name", sa.String()),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("company_name", sa.String()),
        sa.Column("job_title", sa.String()),
        sa.Column("website", sa.String()),
        sa.Column("country", sa.String()),
        sa.Column("industry", sa.String()),
        sa.Column("linkedin_url", sa.String()),
        sa.Column("source", sa.String(), nullable=False, server_default="csv_import"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "sender_account_id", "email", name="uq_prospects_sender_email"
        ),
    )


def downgrade() -> None:
    op.drop_table("prospects")
