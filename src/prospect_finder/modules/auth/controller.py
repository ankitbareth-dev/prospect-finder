from fastapi import HTTPException, Response, status
from sqlalchemy.orm import Session

from prospect_finder.api.responses import Success
from prospect_finder.core.config import settings
from prospect_finder.modules.auth.schemas import AuthStatus, LoginRequest
from prospect_finder.modules.auth.service import (
    authenticate_admin,
    check_admin_session,
    logout_admin,
)


def login(
    db: Session,
    request: LoginRequest,
    response: Response,
    previous_token: str | None = None,
) -> Success[None]:
    session_token = authenticate_admin(
        db=db,
        email=request.email,
        password=request.password,
        previous_token=previous_token,
    )

    if session_token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    response.set_cookie(
        key="session_id",
        value=session_token,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
        max_age=settings.session_expire_seconds,
        path="/",
    )

    return Success[None](message="Login successful", data=None)


def logout(
    db: Session,
    session_token: str | None,
    response: Response,
) -> Success[None]:
    if session_token:
        logout_admin(db=db, session_token=session_token)

    clear_session_cookie(response)
    return Success[None](message="Logout successful", data=None)


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key="session_id",
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
        path="/",
    )


def check_auth(
    db: Session,
    session_token: str | None,
    response: Response,
) -> Success[AuthStatus]:
    is_authenticated = session_token is not None and check_admin_session(
        db=db,
        session_token=session_token,
    )

    if session_token is not None and not is_authenticated:
        clear_session_cookie(response)
    return Success(
        message="Session checked", data=AuthStatus(authenticated=is_authenticated)
    )
