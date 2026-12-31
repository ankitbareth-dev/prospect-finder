from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from prospect_finder.core.config import settings
from prospect_finder.core.security import (
    generate_session_token,
    hash_session_token,
    verify_password,
)
from prospect_finder.modules.auth.repository import (
    create_admin_session,
    delete_admin_session,
    get_admin_by_email,
    get_admin_session_by_token_hash,
    prune_sessions,
)


def authenticate_admin(
    db: Session,
    email: str,
    password: str,
    previous_token: str | None = None,
) -> str | None:
    admin = get_admin_by_email(db, email)

    if admin is None or not verify_password(password, admin.password_hash):
        return None

    session_token = generate_session_token()
    token_hash = hash_session_token(session_token)
    now = datetime.now(UTC)
    expires_at = now + timedelta(seconds=settings.session_expire_seconds)
    prune_sessions(
        db, now, hash_session_token(previous_token) if previous_token else None
    )

    create_admin_session(
        db=db,
        admin_id=admin.id,
        token_hash=token_hash,
        expires_at=expires_at,
    )

    db.commit()

    return session_token


def logout_admin(db: Session, session_token: str) -> None:
    token_hash = hash_session_token(session_token)

    delete_admin_session(
        db=db,
        token_hash=token_hash,
    )

    db.commit()


def check_admin_session(db: Session, session_token: str) -> bool:
    token_hash = hash_session_token(session_token)

    admin_session = get_admin_session_by_token_hash(
        db=db,
        token_hash=token_hash,
    )

    if admin_session is None:
        return False

    return admin_session.expires_at > datetime.now(UTC)
