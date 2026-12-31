from sqlalchemy import select
from sqlalchemy.orm import Session

from prospect_finder.modules.sender_accounts.models import SenderAccount


def exists(db: Session, email: str) -> bool:
    return (
        db.scalar(select(SenderAccount.id).where(SenderAccount.email == email))
        is not None
    )


def list_accounts(db: Session) -> list[SenderAccount]:
    return list(db.scalars(select(SenderAccount).order_by(SenderAccount.id)))


def insert(db: Session, account: SenderAccount) -> None:
    db.add(account)
    db.flush()
