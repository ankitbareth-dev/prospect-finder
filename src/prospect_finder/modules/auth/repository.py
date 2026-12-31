from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from prospect_finder.modules.auth.models import Admin, AdminSession


def get_admin_by_email(db: Session, email: str) -> Admin | None:
    return db.scalars(
        select(Admin).where(func.lower(func.trim(Admin.email)) == email)
    ).one_or_none()


def prune_sessions(db: Session, now: datetime, previous_hash: str | None) -> None:
    condition = AdminSession.expires_at <= now
    if previous_hash:
        condition = condition | (AdminSession.token_hash == previous_hash)
    db.execute(delete(AdminSession).where(condition))


def create_admin_session(
    db: Session,
    admin_id: int,
    token_hash: str,
    expires_at: datetime,
) -> AdminSession:
    session = AdminSession(
        admin_id=admin_id,
        token_hash=token_hash,
        expires_at=expires_at,
    )

    db.add(session)
    db.flush()

    return session


def get_admin_session_by_token_hash(
    db: Session,
    token_hash: str,
) -> AdminSession | None:
    result: AdminSession | None = db.scalar(
        select(AdminSession).where(AdminSession.token_hash == token_hash)
    )
    return result


def delete_admin_session(db: Session, token_hash: str) -> None:
    session = db.scalar(
        select(AdminSession).where(AdminSession.token_hash == token_hash)
    )

    if session is not None:
        db.delete(session)
        db.flush()
