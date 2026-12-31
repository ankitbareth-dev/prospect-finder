from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator


class ProspectRow(BaseModel):
    email: EmailStr
    first_name: str | None = None
    last_name: str | None = None
    company_name: str | None = None
    job_title: str | None = None
    website: str | None = None
    country: str | None = None
    industry: str | None = None
    linkedin_url: str | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, email: str) -> str:
        return email.lower()


class ProspectRead(ProspectRow):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sender_account_id: int
    source: str
    created_at: datetime


class ImportSummary(BaseModel):
    total: int = 0
    imported: int = 0
    duplicate: int = 0
    invalid: int = 0
