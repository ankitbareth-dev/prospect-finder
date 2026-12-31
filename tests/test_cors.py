from unittest import TestCase

from fastapi.testclient import TestClient
from pydantic import ValidationError

from prospect_finder.core.config import Settings, settings
from prospect_finder.main import app


class CorsTests(TestCase):
    def test_defaults_and_override(self):
        def origins(environment, value=None):
            return Settings.model_validate(
                dict(
                    database_url="sqlite://",
                    environment=environment,
                    cors_origins=value,
                )
            ).allowed_origins

        self.assertIn("http://localhost:5173", origins("local"))
        self.assertIn("http://127.0.0.1:3000", origins("local"))
        self.assertEqual(origins("production"), [])
        self.assertEqual(origins("prod"), [])
        self.assertEqual(origins("local", ""), [])
        self.assertEqual(
            origins("prod", "https://app.example.com/, https://second.example.com"),
            ["https://app.example.com", "https://second.example.com"],
        )
        for value in ("*", "https://*.example.com", "https://example.com/path"):
            with self.assertRaises(ValidationError):
                origins("prod", value)

    def test_preflight_and_auth(self):
        client = TestClient(app)
        self.addCleanup(client.close)
        path = "/api/v1/discovery/prospects/1"
        headers = {
            "Origin": "https://untrusted.invalid",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "content-type",
        }
        denied = client.options(path, headers=headers)
        self.assertEqual(denied.status_code, 400)
        self.assertNotIn("access-control-allow-origin", denied.headers)
        for origin in settings.allowed_origins:
            headers["Origin"] = origin
            response = client.options(path, headers=headers)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["access-control-allow-origin"], origin)
            self.assertEqual(
                response.headers["access-control-allow-credentials"], "true"
            )
            protected = client.get("/api/v1/discovery/jobs", headers={"Origin": origin})
            self.assertEqual(protected.status_code, 401)
            self.assertEqual(protected.headers["access-control-allow-origin"], origin)
            self.assertIn(
                "Retry-After", protected.headers["access-control-expose-headers"]
            )
