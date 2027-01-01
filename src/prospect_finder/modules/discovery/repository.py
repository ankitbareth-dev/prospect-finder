from datetime import UTC, datetime, timedelta
from hashlib import sha256

from sqlalchemy import case, select, update
from sqlalchemy.orm import Session

from prospect_finder.modules.discovery.criteria import excluded
from prospect_finder.modules.discovery.models import (
    DiscoveredProspect,
    DiscoveryJob,
    DiscoverySource,
)
from prospect_finder.modules.discovery.providers.openrouter import Candidate
from prospect_finder.modules.discovery.providers.tavily import Page

ACTIVE = ("pending", "running")


def sources(db: Session) -> list[DiscoverySource]:
    return list(db.scalars(select(DiscoverySource).order_by(DiscoverySource.id)))


def source_for_update(db: Session, source_id: int) -> DiscoverySource | None:
    return db.get(DiscoverySource, source_id, with_for_update=True)


def expire_jobs(db: Session) -> None:
    now = datetime.now(UTC)
    db.execute(
        update(DiscoveryJob)
        .where(
            DiscoveryJob.status.in_(ACTIVE),
            DiscoveryJob.created_at < now - timedelta(minutes=30),
        )
        .values(
            status=case(
                (DiscoveryJob.discovered_count > 0, "partially_completed"),
                else_="failed",
            ),
            completed_at=now,
            error_message="Discovery interrupted or timed out.",
        )
        .execution_options(synchronize_session=False)
    )


def active_job(db: Session) -> bool:
    return (
        db.scalar(select(DiscoveryJob.id).where(DiscoveryJob.status.in_(ACTIVE)))
        is not None
    )


def job(db: Session, job_id: int, lock: bool = False) -> DiscoveryJob | None:
    stmt = select(DiscoveryJob).where(DiscoveryJob.id == job_id)
    return db.scalar(stmt.with_for_update() if lock else stmt)


def jobs(db: Session) -> list[DiscoveryJob]:
    return list(db.scalars(select(DiscoveryJob).order_by(DiscoveryJob.id.desc())))


def prospects(
    db: Session, status: str | None, job_id: int | None
) -> list[DiscoveredProspect]:
    stmt = select(DiscoveredProspect)
    if status:
        stmt = stmt.where(DiscoveredProspect.status == status)
    if job_id is not None:
        stmt = stmt.where(DiscoveredProspect.discovery_job_id == job_id)
    return list(db.scalars(stmt.order_by(DiscoveredProspect.id.desc())))


def lock_leads(db: Session, ids: list[int]) -> list[DiscoveredProspect]:
    return list(
        db.scalars(
            select(DiscoveredProspect)
            .where(DiscoveredProspect.id.in_(ids))
            .order_by(DiscoveredProspect.id)
            .with_for_update()
        )
    )


def stage(db: Session, run: DiscoveryJob, page: Page, lead: Candidate) -> None:
    if excluded(
        lead.opportunity_type, lead.requirement, lead.job_title, lead.service_category
    ):
        return
    identity = lead.email or lead.company_name or page.url
    key = sha256(f"{identity}\n{lead.requirement}".casefold().encode()).hexdigest()
    existing = db.scalar(
        select(DiscoveredProspect).where(DiscoveredProspect.fingerprint == key)
    )
    if existing:
        if page.url not in existing.source_urls:
            existing.source_urls = [*existing.source_urls, page.url]
        return
    db.add(
        DiscoveredProspect(
            **lead.model_dump(),
            fingerprint=key,
            discovery_job_id=run.id,
            source_urls=[page.url],
            opportunity_date=page.date(),
        )
    )
    run.discovered_count += 1
    db.flush()
