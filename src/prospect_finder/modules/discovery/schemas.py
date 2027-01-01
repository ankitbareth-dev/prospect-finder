import re
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    HttpUrl,
    PositiveInt,
    field_validator,
)

from prospect_finder.modules.discovery.providers.tavily import public_url

Opportunity = Literal[
    "freelance_project",
    "job_posting",
    "service_requirement",
    "request_for_proposal",
    "other",
]
Review = Literal["pending", "approved", "rejected"]


class SourceWrite(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    url: str = Field(max_length=2083, examples=["https://example.org/jobs"])

    @field_validator("url")
    @classmethod
    def normalize_url(cls, value: str) -> str:
        if not re.fullmatch(r"https?://[^/\\\s?#][^\\\s]*", value, re.I):
            raise ValueError("Expected an HTTP or HTTPS URL")
        url = HttpUrl(value)
        host = url.host or ""
        if not public_url(str(url)):
            raise ValueError("Expected a public URL")
        if not host.startswith("[") and not all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in host.split(".")
        ):
            raise ValueError("Invalid hostname")
        normalized = str(url).split("#", 1)[0]
        if len(normalized) > 2083:
            raise ValueError("URL too long")
        return normalized


class SourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    url: str
    created_at: datetime


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: Literal["pending", "running", "completed", "partially_completed", "failed"]
    discovered_count: int
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None


class Contact(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, from_attributes=True
    )
    first_name: str | None = None
    last_name: str | None = None
    email: EmailStr | None = None
    company_name: str | None = None
    job_title: str | None = None
    website: str | None = None
    country: str | None = None
    industry: str | None = None
    linkedin_url: str | None = None

    @field_validator("email")
    @classmethod
    def normalize(cls, value: str | None) -> str | None:
        return value.lower() if value else None

    @field_validator("website", "linkedin_url")
    @classmethod
    def validate_url(cls, value: str | None) -> str | None:
        if value:
            HttpUrl(value)
        return value

    @field_validator("*", mode="before")
    @classmethod
    def safe_text(cls, value: object) -> object:
        if isinstance(value, str) and "\x00" in value:
            raise ValueError("Invalid character")
        return value


class Edit(Contact):
    service_category: str | None = Field(default=None, min_length=1)
    opportunity_type: Opportunity | None = None
    requirement: str | None = Field(default=None, min_length=1)
    opportunity_date: datetime | None = None


class LeadRead(Contact):
    id: int
    discovery_job_id: int
    service_category: str
    opportunity_type: Opportunity
    requirement: str
    opportunity_date: datetime | None
    source_urls: list[str]
    status: Review
    prospect_id: int | None
    created_at: datetime
    reviewed_at: datetime | None


class Approval(BaseModel):
    sender_account_id: PositiveInt


class BulkApproval(Approval):
    prospect_ids: list[PositiveInt] = Field(min_length=1)
