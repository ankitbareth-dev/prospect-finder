from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from prospect_finder.core.database import Base
from prospect_finder.modules.sender_accounts.models import SenderAccount


class Prospect(Base):
    __tablename__ = "prospects"
    __table_args__ = (
        UniqueConstraint(
            "sender_account_id", "email", name="uq_prospects_sender_email"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    sender_account_id: Mapped[int] = mapped_column(ForeignKey("sender_accounts.id"))
    sender_account: Mapped[SenderAccount] = relationship()
    first_name: Mapped[str | None]
    last_name: Mapped[str | None]
    email: Mapped[str]
    company_name: Mapped[str | None]
    job_title: Mapped[str | None]
    website: Mapped[str | None]
    country: Mapped[str | None]
    industry: Mapped[str | None]
    linkedin_url: Mapped[str | None]
    source: Mapped[str] = mapped_column(server_default="csv_import")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
