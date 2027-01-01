from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator

from prospect_finder.modules.sender_accounts.countries import Country


class CountryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    country: Country


class SenderCreate(CountryUpdate):
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=128)
    app_password: SecretStr

    @field_validator("email")
    @classmethod
    def gmail_only(cls, email: str) -> str:
        if not email.isascii() or not email.endswith("@gmail.com"):
            raise ValueError("A Gmail address is required")
        return email.lower()

    @field_validator("display_name")
    @classmethod
    def printable_name(cls, name: str) -> str:
        if not name.isprintable():
            raise ValueError("Invalid display name")
        return name

    @field_validator("app_password")
    @classmethod
    def normalize_password(cls, password: SecretStr) -> SecretStr:
        value = password.get_secret_value().replace(" ", "")
        if len(value) != 16 or not value.isascii() or not value.isalnum():
            raise ValueError("Invalid Google App Password format")
        return SecretStr(value)


class SenderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    display_name: str
    country: str | None
    is_active: bool
    verified_at: datetime
    created_at: datetime
