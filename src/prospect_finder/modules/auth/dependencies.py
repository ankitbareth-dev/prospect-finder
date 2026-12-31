from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from prospect_finder.core.database import get_db
from prospect_finder.modules.auth.models import Admin
from prospect_finder.modules.auth.routes import (
    check_auth_route,
    login_route,
    logout_route,
)
from prospect_finder.modules.auth.service import resolve_admin


def require_session(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    session_token: Annotated[str | None, Cookie(alias="session_id")] = None,
) -> Admin | None:
    """Protect every application endpoint except the existing session handlers."""
    if request.scope.get("endpoint") in (login_route, check_auth_route, logout_route):
        return None
    admin = resolve_admin(db, session_token) if session_token else None
    if admin is None:
        raise HTTPException(401, "Authentication required")
    return admin


def get_current_admin(
    admin: Annotated[Admin | None, Depends(require_session)],
) -> Admin:
    """Reuse FastAPI's cached session lookup when a route needs the admin."""
    if admin is None:
        raise HTTPException(401, "Authentication required")
    return admin


CurrentAdmin = Annotated[Admin, Depends(get_current_admin)]
