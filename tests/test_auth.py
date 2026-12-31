from unittest import TestCase
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from prospect_finder.core.config import settings
from prospect_finder.main import app
from prospect_finder.modules.auth import limiter

AUTH = "/api/v1/auth"
LOGIN = {"email": "admin@example.com", "password": "test"}


class AuthTests(TestCase):
    def setUp(self):
        self.client = TestClient(app, base_url="https://testserver")
        self.addCleanup(self.client.close)
        self.db = Mock()
        sessions = patch(
            "prospect_finder.core.database.SessionLocal", return_value=self.db
        )
        sessions.start()
        self.addCleanup(sessions.stop)
        limiter._attempts.clear()
        self.addCleanup(limiter._attempts.clear)

    @patch(
        "prospect_finder.modules.auth.controller.authenticate_admin",
        return_value="token",
    )
    def test_cookie_flags(self, login):
        for environment in ("local", "prod", "production"):
            with patch.object(settings, "environment", environment):
                response = self.client.post(AUTH + "/login", json=LOGIN)
                logout = self.client.post(AUTH + "/logout")
                for result in (response, logout):
                    self.assertEqual(result.status_code, 200)
                    self.assertTrue(result.json()["success"])
                    self.assertIsNone(result.json()["error"])
                    self.assertIsNone(result.json()["data"])
                    cookie = result.headers["set-cookie"]
                    self.assertEqual("Secure" in cookie, environment != "local")
                    self.assertIn("HttpOnly", cookie)
                self.assertIn("Max-Age=0", logout.headers["set-cookie"])

    def test_failed_logout(self):
        self.db.commit.side_effect = OperationalError(None, None, Exception("secret"))
        with patch.object(settings, "environment", "production"):
            self.client.cookies.set("session_id", "token", domain="testserver.local")
            response = self.client.post(AUTH + "/logout")
        self.assertEqual(response.status_code, 503)
        self.assertFailure(response, "LOGOUT_UNCONFIRMED")
        self.assertIn("Max-Age=0", response.headers["set-cookie"])
        self.assertIn("Secure", response.headers["set-cookie"])
        self.assertNotIn("secret", response.text)
        self.assertNotIn("session_id", self.client.cookies)
        self.db.rollback.assert_called_once()

    def test_database_error(self):
        self.db.scalars.side_effect = SQLAlchemyError("secret")
        response = self.client.post(AUTH + "/login", json=LOGIN)
        self.assertEqual(response.status_code, 500)
        self.assertFailure(response, "INTERNAL_ERROR")
        self.db.rollback.assert_called_once()

    @patch.object(limiter, "monotonic", return_value=100)
    def test_limit_and_recovery(self, clock):
        self.db.scalars.return_value.one_or_none.return_value = None
        for _ in range(10):
            self.assertEqual(
                self.client.post(AUTH + "/login", json=LOGIN).status_code, 401
            )
        response = self.client.post(AUTH + "/login", json=LOGIN)
        self.assertEqual(response.status_code, 429)
        self.assertFailure(response, "RATE_LIMITED")
        self.assertEqual(response.headers["retry-after"], "60")
        self.assertEqual(self.db.scalars.call_count, 10)
        clock.return_value += 60
        self.assertEqual(self.client.post(AUTH + "/login", json=LOGIN).status_code, 401)

    def test_invalid_hash(self):
        self.db.scalars.return_value.one_or_none.return_value = Mock(
            password_hash="broken"
        )
        response = self.client.post(AUTH + "/login", json=LOGIN)
        self.assertEqual(response.status_code, 401)
        self.assertFailure(response, "INVALID_CREDENTIALS")
        self.db.execute.assert_not_called()

    def test_invalid_cookie(self):
        self.db.scalar.return_value = None
        self.client.cookies.set("session_id", "missing", domain="testserver.local")
        response = self.client.get(AUTH + "/check")
        self.assertEqual(response.json()["data"], {"authenticated": False})
        self.assertTrue(response.json()["success"])
        self.assertNotIn("session_id", self.client.cookies)

    def test_validation_redacts_input(self):
        response = self.client.post(AUTH + "/login", json={"password": "secret"})
        self.assertEqual(response.status_code, 422)
        self.assertFailure(response, "VALIDATION_ERROR")
        self.assertEqual(
            response.json()["error"]["fields"][0]["location"], ["body", "email"]
        )
        self.assertNotIn("secret", response.text)

    @patch("prospect_finder.modules.auth.service.verify_password", return_value=True)
    def test_rotation_and_expiration(self, verify):
        from datetime import UTC, datetime, timedelta

        from sqlalchemy import create_engine, select
        from sqlalchemy.orm import Session
        from sqlalchemy.pool import StaticPool

        from prospect_finder.core.database import Base
        from prospect_finder.core.security import hash_session_token
        from prospect_finder.modules.auth.models import Admin, AdminSession
        from prospect_finder.modules.auth.schemas import AdminEmail

        engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        now = datetime.now(UTC)
        with Session(engine) as db:
            email = AdminEmail(email=" Admin@EXAMPLE.COM ").email
            self.assertEqual(email, LOGIN["email"])
            db.add(Admin(id=1, email=email, password_hash="mock"))
            for key, days in [("old", 1), ("expired", -1), ("other", 1)]:
                db.add(
                    AdminSession(
                        admin_id=1,
                        token_hash=hash_session_token(key),
                        expires_at=now + timedelta(days=days),
                    )
                )
            db.commit()
            self.client.cookies.set("session_id", "old", domain="testserver.local")
            with (
                patch("prospect_finder.core.database.SessionLocal", return_value=db),
                patch.object(settings, "session_expire_seconds", 300),
            ):
                response = self.client.post(
                    AUTH + "/login", json={**LOGIN, "email": "ADMIN@example.com"}
                )
            self.assertEqual(response.status_code, 200)
            self.assertIn("Max-Age=300", response.headers["set-cookie"])
            active = {
                s.token_hash: s.expires_at for s in db.scalars(select(AdminSession))
            }
            token = hash_session_token(response.cookies["session_id"])
            self.assertEqual(set(active), {token, hash_session_token("other")})
            self.assertAlmostEqual(
                (active[token].replace(tzinfo=UTC) - now).total_seconds(), 300, delta=5
            )

    def assertFailure(self, response, code):
        body = response.json()
        self.assertEqual(set(body), {"success", "message", "data", "error"})
        self.assertFalse(body["success"])
        self.assertIsNone(body["data"])
        self.assertEqual(body["error"]["code"], code)
        self.assertNotIn("secret", response.text)

    def test_unexpected_error(self):
        self.db.scalars.side_effect = RuntimeError("secret")
        client = TestClient(app, raise_server_exceptions=False)
        self.addCleanup(client.close)
        response = client.post(AUTH + "/login", json=LOGIN)
        self.assertEqual(response.status_code, 500)
        self.assertFailure(response, "INTERNAL_ERROR")

    def test_method_error(self):
        response = self.client.get(AUTH + "/login")
        self.assertFailure(response, "METHOD_NOT_ALLOWED")
        self.assertIn("POST", response.headers["allow"])

    def test_documented_errors(self):
        responses = app.openapi()["paths"][AUTH + "/login"]["post"]["responses"]
        for status in ("401", "422", "429", "500", "503"):
            schema = responses[status]["content"]["application/json"]["schema"]
            self.assertEqual(schema["$ref"], "#/components/schemas/Failure")
