from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from prospect_finder.core.database import get_db
from prospect_finder.modules.auth.controller import login
from prospect_finder.modules.auth.schemas import LoginRequest

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login")
def login_route(
    request: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    return login(db=db, request=request)
