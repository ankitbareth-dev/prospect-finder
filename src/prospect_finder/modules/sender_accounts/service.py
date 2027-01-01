import logging
import smtplib
import ssl
from datetime import UTC, datetime
from email.message import EmailMessage
from math import isfinite

from cryptography.fernet import Fernet
from pydantic import EmailStr, TypeAdapter
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from prospect_finder.api.errors import PublicAPIError
from prospect_finder.core.config import settings
from prospect_finder.modules.sender_accounts import repository
from prospect_finder.modules.sender_accounts.models import SenderAccount
from prospect_finder.modules.sender_accounts.schemas import SenderCreate, SenderRead


def sender_config() -> tuple[str, int, float, str, Fernet]:
    try:
        host = settings.smtp_host.strip().lower()
        port = int(settings.smtp_port)
        timeout = float(settings.smtp_timeout)
        recipient = TypeAdapter(EmailStr).validate_python(settings.smtp_test_recipient)
        if (
            host != "smtp.gmail.com"
            or port not in (465, 587)
            or not isfinite(timeout)
            or not 0 < timeout <= 300
        ):
            raise ValueError
        cipher = Fernet(
            settings.sender_account_encryption_key.get_secret_value().encode()
        )
    except ValueError:
        raise PublicAPIError(
            503,
            "SENDER_NOT_CONFIGURED",
            "Sender account configuration is missing or invalid",
        ) from None

    return host, port, timeout, recipient, cipher


def verify_sender(
    sender: SenderCreate, host: str, port: int, timeout: float, recipient: str
) -> None:
    message = EmailMessage()
    message["From"] = sender.email
    message["To"] = recipient
    message["Subject"] = "Prospect Finder sender verification"
    message.set_content("This email verifies your Gmail connection to Prospect Finder.")

    stage = "connection"
    try:
        context = ssl.create_default_context()
        client = (
            smtplib.SMTP_SSL(host, port, timeout=timeout, context=context)
            if port == 465
            else smtplib.SMTP(host, port, timeout=timeout)
        )
        with client:
            if port == 587:
                stage = "TLS negotiation"
                client.starttls(context=context)
            stage = "authentication"
            client.login(sender.email, sender.app_password.get_secret_value())
            stage = "message submission"
            if client.send_message(message):
                raise PublicAPIError(
                    502,
                    "SMTP_VERIFICATION_FAILED",
                    "Gmail rejected the verification email",
                )
            stage = "connection shutdown"
    except smtplib.SMTPAuthenticationError:
        raise PublicAPIError(
            422, "SMTP_AUTH_FAILED", "Gmail rejected the sender credentials"
        ) from None
    except TimeoutError:
        raise PublicAPIError(
            504, "SMTP_TIMEOUT", "Gmail verification timed out"
        ) from None
    except (OSError, UnicodeError) as exc:
        # SMTP replies can include email addresses and other private data.
        code = exc.smtp_code if isinstance(exc, smtplib.SMTPResponseException) else None
        logging.getLogger(__name__).warning(
            "Gmail %s failed (%s, SMTP status %s)", stage, type(exc).__name__, code
        )
        detail = f"Gmail verification failed during {stage}"
        if code is not None:
            detail += f" (SMTP {code})"
        raise PublicAPIError(502, "SMTP_VERIFICATION_FAILED", detail) from None


def add_account(db: Session, sender: SenderCreate) -> SenderRead:
    if repository.exists(db, sender.email):
        raise PublicAPIError(
            409, "SENDER_ALREADY_EXISTS", "Sender account already exists"
        )

    host, port, timeout, recipient, cipher = sender_config()
    verify_sender(sender, host, port, timeout, recipient)
    encrypted = cipher.encrypt(sender.app_password.get_secret_value().encode())
    account = SenderAccount(
        email=sender.email,
        display_name=sender.display_name,
        country=sender.country,
        encrypted_app_password=encrypted.decode("ascii"),
        verified_at=datetime.now(UTC),
    )
    try:
        repository.insert(db, account)
        result = SenderRead.model_validate(account)
        db.commit()
    except IntegrityError:
        db.rollback()
        if repository.exists(db, sender.email):
            raise PublicAPIError(
                409, "SENDER_ALREADY_EXISTS", "Sender account already exists"
            ) from None
        raise
    return result


def get_accounts(db: Session) -> list[SenderRead]:
    return [SenderRead.model_validate(row) for row in repository.list_accounts(db)]


def update_country(db: Session, sender_id: int, country: str) -> SenderRead:
    account = db.get(SenderAccount, sender_id)
    if account is None:
        raise PublicAPIError(404, "SENDER_NOT_FOUND", "Sender account not found")
    account.country = country
    result = SenderRead.model_validate(account)
    db.commit()
    return result
