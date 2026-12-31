from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from prospect_finder.modules.prospects.models import Prospect
from prospect_finder.modules.prospects.schemas import ProspectRow
from prospect_finder.modules.sender_accounts.models import SenderAccount


def sender_exists(db: Session, sender_id: int) -> bool:
    return (
        db.scalar(select(SenderAccount.id).where(SenderAccount.id == sender_id))
        is not None
    )


def insert_new(db: Session, sender_id: int, rows: list[ProspectRow]) -> int:
    return len(insert_ids(db, sender_id, rows))


def insert_ids(
    db: Session, sender_id: int, rows: list[ProspectRow], source: str = "csv_import"
) -> list[int]:
    # Count only inserted rows, even for simultaneous uploads of the same email.
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else pg_insert
    values = [
        dict(row.model_dump(), sender_account_id=sender_id, source=source)
        for row in rows
    ]
    statement = (
        insert(Prospect)
        .values(values)
        .on_conflict_do_nothing(
            index_elements=[Prospect.sender_account_id, Prospect.email]
        )
        .returning(Prospect.id)
    )
    return list(db.scalars(statement))


def list_prospects(db: Session, sender_id: int) -> list[Prospect]:
    return list(
        db.scalars(
            select(Prospect)
            .where(Prospect.sender_account_id == sender_id)
            .order_by(Prospect.id)
        )
    )
