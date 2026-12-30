from sqlalchemy import select
from sqlalchemy.orm import Session

from prospect_finder.modules.auth.models import Admin


def get_admin_by_email(db: Session, email: str) -> Admin | None:
    result: Admin | None = db.scalar(select(Admin).where(Admin.email == email))
    return result
