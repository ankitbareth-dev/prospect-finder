from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from prospect_finder.modules.auth.schemas import LoginRequest
from prospect_finder.modules.auth.service import authenticate_admin


def login(db: Session, request: LoginRequest) -> dict[str, str]:
    is_authenticated = authenticate_admin(
        db=db,
        email=request.email,
        password=request.password,
    )

    if not is_authenticated:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    return {"message": "Login successful"}
