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
        self.assertIn("Max-Age=0", response.headers["set-cookie"])
        self.assertIn("Secure", response.headers["set-cookie"])
        self.assertNotIn("secret", response.text)
        self.assertNotIn("session_id", self.client.cookies)
        self.db.rollback.assert_called_once()

    def test_database_error(self):
        self.db.scalar.side_effect = SQLAlchemyError("secret")
        response = self.client.post(AUTH + "/login", json=LOGIN)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {"detail": "Internal server error"})
        self.db.rollback.assert_called_once()

    @patch.object(limiter, "monotonic", return_value=100)
    def test_limit_and_recovery(self, clock):
        self.db.scalar.return_value = None
        for _ in range(10):
            self.assertEqual(
                self.client.post(AUTH + "/login", json=LOGIN).status_code, 401
            )
        response = self.client.post(AUTH + "/login", json=LOGIN)
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.headers["retry-after"], "60")
        self.assertEqual(self.db.scalar.call_count, 10)
        clock.return_value += 60
        self.assertEqual(self.client.post(AUTH + "/login", json=LOGIN).status_code, 401)
