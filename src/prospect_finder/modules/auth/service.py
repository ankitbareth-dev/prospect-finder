from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from prospect_finder.core.security import (
    generate_session_token,
    hash_session_token,
    verify_password,
)
from prospect_finder.modules.auth.repository import (
    create_admin_session,
    delete_admin_session,
    get_admin_by_email,
)


def authenticate_admin(
    db: Session,
    email: str,
    password: str,
) -> str | None:
    admin = get_admin_by_email(db, email)

    if admin is None or not verify_password(password, admin.password_hash):
        return None

    session_token = generate_session_token()
    token_hash = hash_session_token(session_token)
    expires_at = datetime.now(UTC) + timedelta(days=7)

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
