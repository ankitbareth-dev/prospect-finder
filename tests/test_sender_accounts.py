import smtplib
from datetime import UTC, datetime, timedelta
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from prospect_finder.core.config import settings
from prospect_finder.core.database import Base, get_db
from prospect_finder.core.security import hash_session_token
from prospect_finder.main import app
from prospect_finder.modules.auth.models import Admin, AdminSession
from prospect_finder.modules.sender_accounts import service
from prospect_finder.modules.sender_accounts.models import SenderAccount

PATH = "/api/v1/sender-accounts"
BODY = {
    "email": "Sender@gmail.com",
    "display_name": "Test Sender",
    "country": "India",
    "app_password": "aaaa bbbb cccc dddd",
}


class SenderTests(TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.sessions = sessionmaker(engine)
        with self.sessions.begin() as db:
            db.add(Admin(id=1, email="admin@example.com", password_hash="unused"))
            db.add(
                AdminSession(
                    admin_id=1,
                    token_hash=hash_session_token("session"),
                    expires_at=datetime.now(UTC) + timedelta(days=1),
                )
            )

        def database():
            with self.sessions() as db:
                yield db

        self.enterContext(patch.dict(app.dependency_overrides, {get_db: database}))
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.client.cookies.set("session_id", "session")
        self.enterContext(
            patch.multiple(
                settings,
                smtp_host="smtp.gmail.com",
                smtp_port="465",
                smtp_timeout="10",
                smtp_test_recipient="test@example.com",
                sender_account_encryption_key=SecretStr(""),
            )
        )
        self.ssl = self.enterContext(patch.object(smtplib, "SMTP_SSL"))
        self.start = self.enterContext(patch.object(smtplib, "SMTP"))
        self.smtp = self.ssl.return_value
        self.smtp.send_message.return_value = {}

    def mock_cipher(self):
        cipher = self.enterContext(patch.object(service, "Fernet")).return_value
        cipher.encrypt.return_value = b"mock-ciphertext"
        return cipher

    def test_session_required(self):
        self.client.cookies.clear()
        self.assertEqual(self.client.get(PATH).status_code, 401)
        self.assertEqual(self.client.post(PATH, json=BODY).status_code, 401)
        self.assertEqual(self.client.get(PATH + "/countries").status_code, 401)
        self.assertEqual(
            self.client.patch(
                PATH + "/1/country", json={"country": "India"}
            ).status_code,
            401,
        )
        self.ssl.assert_not_called()

    def test_country_required(self):
        body = BODY.copy()
        del body["country"]
        for extra in [{}, {"country": None}, {"country": ""}, {"country": "Mars"}]:
            self.assertEqual(self.client.post(PATH, json=body | extra).status_code, 422)
            self.assertEqual(
                self.client.patch(PATH + "/1/country", json=extra).status_code, 422
            )
        self.ssl.assert_not_called()

    def test_country_options_and_update(self):
        countries = self.client.get(PATH + "/countries").json()["data"]
        self.assertEqual(len(set(countries)), 249)
        self.assertTrue({"India", "United States", "Australia"}.issubset(countries))
        self.mock_cipher()
        for email in ("one@gmail.com", "two@gmail.com"):
            self.assertEqual(
                self.client.post(PATH, json=BODY | {"email": email}).status_code, 201
            )
        update = {"country": "Australia"}
        self.assertEqual(
            self.client.patch(PATH + "/999/country", json=update).status_code, 404
        )
        path = PATH + "/1/country"
        self.assertEqual(
            self.client.patch(
                path, json=update | {"email": "test@gmail.com"}
            ).status_code,
            422,
        )
        result = self.client.patch(path, json=update)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["data"]["country"], "Australia")
        self.assertNotIn("password", result.text)
        rows = self.client.get(PATH).json()["data"]
        self.assertEqual([row["country"] for row in rows], ["Australia", "India"])
        self.assertEqual(self.ssl.call_count, 2)

    def test_invalid_input(self):
        for extra in [
            {"email": "me@example.com"},
            {"display_name": "  "},
            {"app_password": "invalid-secret"},
            {"display_name": "bad\nheader"},
        ]:
            response = self.client.post(PATH, json=BODY | extra)
            self.assertEqual(response.status_code, 422)
            self.assertNotIn("invalid-secret", response.text)
            self.assertNotIn(BODY["app_password"], response.text)
        self.ssl.assert_not_called()

    def test_missing_configuration(self):
        for key, value in [
            ("smtp_host", ""),
            ("smtp_port", ""),
            ("smtp_timeout", "nan"),
            ("smtp_host", "other.example.com"),
            ("smtp_test_recipient", ""),
            ("sender_account_encryption_key", SecretStr("")),
        ]:
            with patch.object(settings, key, value):
                response = self.client.post(PATH, json=BODY)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(
                    response.json()["error"]["code"], "SENDER_NOT_CONFIGURED"
                )
                self.assertEqual(self.client.get(PATH).json()["data"], [])
        self.ssl.assert_not_called()
        self.start.assert_not_called()

    def test_success_and_duplicate(self):
        cipher = self.mock_cipher()
        response = self.client.post(PATH, json=BODY)
        self.assertEqual(response.status_code, 201)
        self.smtp.login.assert_called_once_with("sender@gmail.com", "aaaabbbbccccdddd")
        message = self.smtp.send_message.call_args.args[0]
        self.assertEqual(message["To"], "test@example.com")
        self.assertEqual(message["From"], "sender@gmail.com")
        self.assertNotIn("aaaabbbbccccdddd", str(message))
        cipher.encrypt.assert_called_once_with(b"aaaabbbbccccdddd")
        with self.sessions() as db:
            self.assertEqual(
                db.scalar(select(SenderAccount.encrypted_app_password)),
                "mock-ciphertext",
            )
        listing = self.client.get(PATH)
        self.assertEqual(listing.status_code, 200)
        for row in [response.json()["data"], listing.json()["data"][0]]:
            self.assertEqual(
                set(row),
                {
                    "id",
                    "email",
                    "display_name",
                    "country",
                    "is_active",
                    "created_at",
                    "verified_at",
                },
            )
            self.assertTrue(row["is_active"])
            self.assertEqual(row["country"], "India")
        duplicate = self.client.post(PATH, json=BODY | {"email": "sender@gmail.com"})
        self.assertEqual(duplicate.status_code, 409)
        self.ssl.assert_called_once()

    def test_starttls(self):
        self.mock_cipher()
        settings.smtp_port = "587"
        client = self.start.return_value
        client.send_message.return_value = {}
        self.assertEqual(self.client.post(PATH, json=BODY).status_code, 201)
        self.assertEqual(
            [c[0] for c in client.method_calls], ["starttls", "login", "send_message"]
        )

    def test_smtp_failures(self):
        cipher = self.mock_cipher()
        for exc, status in [
            (smtplib.SMTPAuthenticationError(535, b"secret"), 422),
            (TimeoutError("secret"), 504),
            (ConnectionError("secret"), 502),
        ]:
            self.smtp.login.side_effect = exc
            response = self.client.post(PATH, json=BODY)
            self.assertEqual(response.status_code, status)
            self.assertNotIn("secret", response.text)
        self.smtp.login.side_effect = None
        self.smtp.send_message.return_value = {"test@example.com": (550, b"secret")}
        self.assertEqual(self.client.post(PATH, json=BODY).status_code, 502)
        cipher.encrypt.assert_not_called()
        self.assertEqual(self.client.get(PATH).json()["data"], [])

    def test_database_failure(self):
        self.mock_cipher()
        with patch.object(
            service.repository,
            "insert",
            side_effect=OperationalError(None, None, Exception("secret")),
        ):
            response = self.client.post(PATH, json=BODY)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("secret", response.text)
        self.assertEqual(self.client.get(PATH).json()["data"], [])

    def test_smtp_error_reports_step_without_raw_reply(self):
        self.mock_cipher()
        self.smtp.send_message.side_effect = smtplib.SMTPDataError(
            550, b"private reply"
        )
        with self.assertLogs(service.__name__, level="WARNING") as logs:
            response = self.client.post(PATH, json=BODY)
        self.assertEqual(response.status_code, 502)
        self.assertIn("message submission", response.json()["message"])
        self.assertIn("550", response.json()["message"])
        self.assertNotIn("private reply", response.text + str(logs.output))
