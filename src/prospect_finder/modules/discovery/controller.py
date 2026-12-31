from fastapi import BackgroundTasks
from sqlalchemy.orm import Session

from prospect_finder.api.responses import Success
from prospect_finder.modules.discovery import service
from prospect_finder.modules.discovery.schemas import Edit, JobRead, LeadRead, Review


def start(db: Session, tasks: BackgroundTasks) -> Success[JobRead]:
    job = service.start(db)
    tasks.add_task(service.run_job, job.id)
    return Success(message="Discovery scheduled", data=job)


def jobs(db: Session) -> Success[list[JobRead]]:
    return Success(message="Discovery jobs retrieved", data=service.jobs(db))


def job(db: Session, job_id: int) -> Success[JobRead]:
    return Success(message="Job status retrieved", data=service.job(db, job_id))


def prospects(
    db: Session, status: Review | None, job_id: int | None
) -> Success[list[LeadRead]]:
    return Success(
        message="Discovered prospects retrieved",
        data=service.prospects(db, status, job_id),
    )


def edit(db: Session, lead_id: int, changes: Edit) -> Success[LeadRead]:
    return Success(message="Prospect updated", data=service.edit(db, lead_id, changes))


def reject(db: Session, lead_id: int) -> Success[LeadRead]:
    return Success(message="Prospect rejected", data=service.reject(db, lead_id))


def approve(db: Session, lead_id: int, sender_id: int) -> Success[LeadRead]:
    return Success(
        message="Prospect approved", data=service.approve(db, [lead_id], sender_id)[0]
    )


def bulk_approve(
    db: Session, ids: list[int], sender_id: int
) -> Success[list[LeadRead]]:
    return Success(
        message="Prospects approved", data=service.approve(db, ids, sender_id)
    )
