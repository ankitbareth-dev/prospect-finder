from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from prospect_finder.core.database import Base

ACTIVE = "status IN ('pending', 'running')"


class DiscoverySource(Base):
    __tablename__ = "discovery_sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(String(2083), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class DiscoveryJob(Base):
    __tablename__ = "discovery_jobs"
    __table_args__ = (
        Index(
            "uq_discovery_active",
            text("(1)"),
            unique=True,
            postgresql_where=text(ACTIVE),
            sqlite_where=text(ACTIVE),
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[str] = mapped_column(default="pending")
    discovered_count: Mapped[int] = mapped_column(default=0)
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DiscoveredProspect(Base):
    __tablename__ = "discovered_prospects"
    id: Mapped[int] = mapped_column(primary_key=True)
    discovery_job_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_jobs.id"), index=True
    )
    fingerprint: Mapped[str] = mapped_column(unique=True)
    first_name: Mapped[str | None]
    last_name: Mapped[str | None]
    email: Mapped[str | None]
    company_name: Mapped[str | None]
    job_title: Mapped[str | None]
    website: Mapped[str | None]
    country: Mapped[str | None]
    industry: Mapped[str | None]
    linkedin_url: Mapped[str | None]
    service_category: Mapped[str]
    opportunity_type: Mapped[str]
    requirement: Mapped[str] = mapped_column(Text)
    opportunity_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_urls: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql")
    )
    status: Mapped[str] = mapped_column(default="pending", index=True)
    prospect_id: Mapped[int | None] = mapped_column(
        ForeignKey("prospects.id"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
