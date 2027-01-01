from datetime import datetime

from sqlalchemy import DateTime, String, Text, func, true
from sqlalchemy.orm import Mapped, mapped_column

from prospect_finder.core.database import Base


class SenderAccount(Base):
    __tablename__ = "sender_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    display_name: Mapped[str] = mapped_column(String(128))
    country: Mapped[str | None] = mapped_column(String(128))
    encrypted_app_password: Mapped[str] = mapped_column(Text, deferred=True)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
