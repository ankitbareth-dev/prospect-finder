from fastapi import HTTPException, Response, status
from sqlalchemy.orm import Session

from prospect_finder.core.config import settings
from prospect_finder.modules.auth.schemas import LoginRequest
from prospect_finder.modules.auth.service import (
    authenticate_admin,
    check_admin_session,
    logout_admin,
)


def login(
    db: Session,
    request: LoginRequest,
    response: Response,
) -> dict[str, str]:
    session_token = authenticate_admin(
        db=db,
        email=request.email,
        password=request.password,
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
        max_age=7 * 24 * 60 * 60,
        path="/",
    )

    return {"message": "Login successful"}


def logout(
    db: Session,
    session_token: str | None,
    response: Response,
) -> dict[str, str]:
    if session_token:
        logout_admin(db=db, session_token=session_token)

    clear_session_cookie(response)
    return {"message": "Logout successful"}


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
) -> dict[str, bool]:
    if not session_token:
        return {"authenticated": False}

    is_authenticated = check_admin_session(
        db=db,
        session_token=session_token,
    )

    return {"authenticated": is_authenticated}
