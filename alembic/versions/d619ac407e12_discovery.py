"""Stage public opportunities and track discovery runs."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "d619ac407e12"
down_revision = "34a7de0b9e61"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "discovery_jobs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("status", sa.String, nullable=False),
        sa.Column("discovered_count", sa.Integer, nullable=False),
        sa.Column("error_message", sa.Text),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
    )
    active = sa.text("status IN ('pending', 'running')")
    op.create_index(
        "uq_discovery_active",
        "discovery_jobs",
        [sa.text("(1)")],
        unique=True,
        postgresql_where=active,
        sqlite_where=active,
    )
    op.create_table(
        "discovered_prospects",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "discovery_job_id",
            sa.Integer,
            sa.ForeignKey("discovery_jobs.id"),
            nullable=False,
        ),
        sa.Column("fingerprint", sa.String, unique=True, nullable=False),
        *(
            sa.Column(name, sa.String)
            for name in (
                "first_name",
                "last_name",
                "email",
                "company_name",
                "job_title",
                "website",
                "country",
                "industry",
                "linkedin_url",
            )
        ),
        sa.Column("service_category", sa.String, nullable=False),
        sa.Column("opportunity_type", sa.String, nullable=False),
        sa.Column("requirement", sa.Text, nullable=False),
        sa.Column("opportunity_date", sa.DateTime(timezone=True)),
        sa.Column(
            "source_urls", sa.JSON().with_variant(JSONB, "postgresql"), nullable=False
        ),
        sa.Column("status", sa.String, nullable=False),
        sa.Column("prospect_id", sa.Integer, sa.ForeignKey("prospects.id")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
    )
    for field in ("discovery_job_id", "status", "prospect_id"):
        op.create_index(
            f"ix_discovered_prospects_{field}", "discovered_prospects", [field]
        )


def downgrade() -> None:
    op.drop_table("discovered_prospects")
    op.drop_table("discovery_jobs")
