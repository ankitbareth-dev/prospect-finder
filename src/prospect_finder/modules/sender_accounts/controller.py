from sqlalchemy.orm import Session

from prospect_finder.api.responses import Success
from prospect_finder.modules.sender_accounts import service
from prospect_finder.modules.sender_accounts.schemas import (
    CountryUpdate,
    SenderCreate,
    SenderRead,
)


def add_account(db: Session, sender: SenderCreate) -> Success[SenderRead]:
    return Success(
        message="Sender account verified and added",
        data=service.add_account(db, sender),
    )


def list_accounts(db: Session) -> Success[list[SenderRead]]:
    return Success(message="Sender accounts retrieved", data=service.get_accounts(db))


def update_country(
    db: Session, sender_id: int, update: CountryUpdate
) -> Success[SenderRead]:
    return Success(
        message="Sender country updated",
        data=service.update_country(db, sender_id, update.country),
    )
