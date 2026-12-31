from datetime import UTC, datetime, timedelta
from unittest import TestCase

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from prospect_finder.api.errors import register_error_handlers
from prospect_finder.core.database import Base, get_db
from prospect_finder.core.security import hash_session_token
from prospect_finder.main import app
from prospect_finder.modules.auth.dependencies import CurrentAdmin
from prospect_finder.modules.auth.models import Admin, AdminSession


class ProtectionTests(TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.sessions = sessionmaker(engine)
        with self.sessions.begin() as db:
            db.add(Admin(id=1, email="admin@example.com", password_hash="unused"))
            for token, days in [("valid", 1), ("expired", -1)]:
                db.add(
                    AdminSession(
                        admin_id=1,
                        token_hash=hash_session_token(token),
                        expires_at=datetime.now(UTC) + timedelta(days=days),
                    )
                )

        def database():
            with self.sessions() as db:
                yield db

        test_app = FastAPI(dependencies=app.router.dependencies)
        register_error_handlers(test_app)
        test_app.dependency_overrides[get_db] = database
        self.actions = []

        @test_app.post("/action")
        def action():
            self.actions.append(True)
            return {"ok": True}

        @test_app.get("/me")
        def me(admin: CurrentAdmin):
            return {"id": admin.id}

        self.client = TestClient(test_app)
        self.addCleanup(self.client.close)

    def test_denied_requests_never_run_action(self):
        for token in (None, "unknown", "expired"):
            with self.subTest(token=token):
                if token:
                    self.client.cookies.set("session_id", token)
                result = self.client.post("/action")
                self.assertEqual(result.status_code, 401)
                self.assertEqual(result.json()["error"]["code"], "UNAUTHORIZED")
        self.assertFalse(self.actions)

    def test_valid_session_and_revocation(self):
        self.client.cookies.set("session_id", "valid")
        self.assertEqual(self.client.get("/me").json(), {"id": 1})
        self.assertEqual(self.client.post("/action").status_code, 200)
        with self.sessions.begin() as db:
            db.query(AdminSession).delete()
        self.assertEqual(self.client.post("/action").status_code, 401)
        self.assertEqual(len(self.actions), 1)
