from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.orm import Session

from prospect_finder.api.responses import Failure, Success
from prospect_finder.core.database import get_db
from prospect_finder.modules.discovery import controller
from prospect_finder.modules.discovery.schemas import (
    Approval,
    BulkApproval,
    Edit,
    JobRead,
    LeadRead,
    Review,
    SourceRead,
    SourceWrite,
)

router = APIRouter(
    prefix="/discovery",
    tags=["Discovery"],
    responses={
        401: {"model": Failure},
        404: {"model": Failure},
        409: {"model": Failure},
        422: {"model": Failure},
        500: {"model": Failure},
        503: {"model": Failure},
    },
)
Database = Annotated[Session, Depends(get_db)]


@router.get("/sources")
def list_sources(db: Database) -> Success[list[SourceRead]]:
    return controller.sources(db)


@router.post("/sources", status_code=201)
def add_source(request: SourceWrite, db: Database) -> Success[SourceRead]:
    return controller.save_source(db, request.url)


@router.patch("/sources/{source_id}")
def edit_source(
    source_id: int, request: SourceWrite, db: Database
) -> Success[SourceRead]:
    return controller.save_source(db, request.url, source_id)


@router.delete("/sources/{source_id}")
def delete_source(source_id: int, db: Database) -> Success[None]:
    return controller.delete_source(db, source_id)


@router.post("/jobs", status_code=202)
def start_discovery(db: Database, tasks: BackgroundTasks) -> Success[JobRead]:
    return controller.start(db, tasks)


@router.get("/jobs")
def list_jobs(db: Database) -> Success[list[JobRead]]:
    return controller.jobs(db)


@router.get("/jobs/{id}")
def get_job(id: int, db: Database) -> Success[JobRead]:
    return controller.job(db, id)


@router.get("/prospects")
def list_discovered(
    db: Database, status: Review | None = None, job_id: int | None = None
) -> Success[list[LeadRead]]:
    return controller.prospects(db, status, job_id)


@router.post("/prospects/bulk-approve")
def bulk_approve(request: BulkApproval, db: Database) -> Success[list[LeadRead]]:
    return controller.bulk_approve(db, request.prospect_ids, request.sender_account_id)


@router.patch("/prospects/{id}")
def edit_discovered(id: int, request: Edit, db: Database) -> Success[LeadRead]:
    return controller.edit(db, id, request)


@router.post("/prospects/{id}/approve")
def approve_discovered(id: int, request: Approval, db: Database) -> Success[LeadRead]:
    return controller.approve(db, id, request.sender_account_id)


@router.post("/prospects/{id}/reject")
def reject_discovered(id: int, db: Database) -> Success[LeadRead]:
    return controller.reject(db, id)
