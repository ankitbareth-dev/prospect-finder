from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response
from sqlalchemy.orm import Session

from prospect_finder.api.responses import Failure, Success
from prospect_finder.core.database import get_db
from prospect_finder.modules.auth.controller import check_auth, login, logout
from prospect_finder.modules.auth.limiter import limit_login
from prospect_finder.modules.auth.schemas import AuthStatus, LoginRequest

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
    responses={
        422: {"model": Failure},
        500: {"model": Failure},
        503: {"model": Failure},
    },
)


@router.post(
    "/login",
    dependencies=[Depends(limit_login)],
    responses={401: {"model": Failure}, 429: {"model": Failure}},
)
def login_route(
    request: LoginRequest,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    session_token: Annotated[str | None, Cookie(alias="session_id")] = None,
) -> Success[None]:
    return login(
        db=db, request=request, response=response, previous_token=session_token
    )


@router.post("/logout", name="auth_logout")
def logout_route(
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    session_token: Annotated[str | None, Cookie(alias="session_id")] = None,
) -> Success[None]:
    return logout(
        db=db,
        session_token=session_token,
        response=response,
    )


@router.get("/check")
def check_auth_route(
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    session_token: Annotated[str | None, Cookie(alias="session_id")] = None,
) -> Success[AuthStatus]:
    return check_auth(db=db, session_token=session_token, response=response)
