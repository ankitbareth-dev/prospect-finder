from typing import Annotated, get_args

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from prospect_finder.api.responses import Failure, Success
from prospect_finder.core.database import get_db
from prospect_finder.modules.sender_accounts import controller
from prospect_finder.modules.sender_accounts.countries import Country
from prospect_finder.modules.sender_accounts.schemas import (
    CountryUpdate,
    SenderCreate,
    SenderRead,
)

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


@router.get("/countries")
def list_countries() -> Success[list[str]]:
    return Success(message="Countries retrieved", data=list(get_args(Country)))


@router.patch(
    "/{sender_account_id}/country",
    responses={404: {"model": Failure}, 422: {"model": Failure}},
)
def update_sender_country(
    sender_account_id: int,
    update: CountryUpdate,
    db: Annotated[Session, Depends(get_db)],
) -> Success[SenderRead]:
    return controller.update_country(db, sender_account_id, update)
