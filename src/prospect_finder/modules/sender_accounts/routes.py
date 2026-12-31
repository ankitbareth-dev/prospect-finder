from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from prospect_finder.api.responses import Failure, Success
from prospect_finder.core.database import get_db
from prospect_finder.modules.sender_accounts import controller
from prospect_finder.modules.sender_accounts.schemas import SenderCreate, SenderRead

router = APIRouter(
    prefix="/sender-accounts",
    tags=["Sender accounts"],
    responses={
        401: {"model": Failure},
        500: {"model": Failure},
        503: {"model": Failure},
    },
)


@router.post(
    "",
    status_code=201,
    responses={
        409: {"model": Failure},
        422: {"model": Failure},
        502: {"model": Failure},
        504: {"model": Failure},
    },
)
def add_sender_account(
    sender: SenderCreate, db: Annotated[Session, Depends(get_db)]
) -> Success[SenderRead]:
    return controller.add_account(db, sender)


@router.get("")
def list_sender_accounts(
    db: Annotated[Session, Depends(get_db)],
) -> Success[list[SenderRead]]:
    return controller.list_accounts(db)
