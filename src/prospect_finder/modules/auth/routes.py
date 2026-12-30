from fastapi import APIRouter

from prospect_finder.modules.auth.controller import login
from prospect_finder.modules.auth.schemas import LoginRequest

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login")
def login_route(request: LoginRequest) -> dict[str, str]:
    return login(request)
