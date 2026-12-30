from sqlalchemy.orm import Session

from prospect_finder.core.security import verify_password
from prospect_finder.modules.auth.repository import get_admin_by_email


def authenticate_admin(db: Session, email: str, password: str) -> bool:
    admin = get_admin_by_email(db, email)

    if admin is None:
        return False

    return verify_password(password, admin.password_hash)
