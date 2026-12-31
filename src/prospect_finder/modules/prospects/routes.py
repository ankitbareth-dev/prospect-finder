from typing import Annotated

from fastapi import APIRouter, Depends, Form, Path, UploadFile
from sqlalchemy.orm import Session

from prospect_finder.api.responses import Failure, Success
from prospect_finder.core.database import get_db
from prospect_finder.modules.prospects import controller
from prospect_finder.modules.prospects.schemas import ImportSummary, ProspectRead

router = APIRouter(
    tags=["Prospects"],
    responses={
        401: {"model": Failure},
        404: {"model": Failure},
        422: {"model": Failure},
        500: {"model": Failure},
        503: {"model": Failure},
    },
)


@router.post("/prospects/import")
def import_prospects(
    file: UploadFile,
    sender_account_id: Annotated[int, Form(gt=0)],
    column_mapping: Annotated[
        str,
        Form(
            description="JSON mapping CSV headers to fields, e.g. "
            '{"Email":"email","Name":"first_name"}. Only email is required.'
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> Success[ImportSummary]:
    return controller.import_csv(db, sender_account_id, file, column_mapping)


@router.get("/sender-accounts/{sender_account_id}/prospects")
def list_prospects(
    sender_account_id: Annotated[int, Path(gt=0)],
    db: Annotated[Session, Depends(get_db)],
) -> Success[list[ProspectRead]]:
    return controller.list_prospects(db, sender_account_id)
