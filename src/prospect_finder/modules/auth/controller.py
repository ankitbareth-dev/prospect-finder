from fastapi import HTTPException, status

from prospect_finder.modules.auth.schemas import LoginRequest
from prospect_finder.modules.auth.service import authenticate_admin


def login(request: LoginRequest) -> dict[str, str]:
    is_authenticated = authenticate_admin(
        email=request.email,
        password=request.password,
    )

    if not is_authenticated:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    return {"message": "Login successful"}
