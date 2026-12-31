from pydantic import BaseModel, EmailStr, field_validator


class AdminEmail(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, email: str) -> str:
        return email.lower()


class LoginRequest(AdminEmail):
    password: str


class AuthStatus(BaseModel):
    authenticated: bool
