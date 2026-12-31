from datetime import UTC, datetime, timedelta
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from prospect_finder.core.database import Base, get_db
from prospect_finder.core.security import hash_session_token
from prospect_finder.main import app
from prospect_finder.modules.auth.models import Admin, AdminSession
from prospect_finder.modules.prospects import repository
from prospect_finder.modules.sender_accounts.models import SenderAccount

IMPORT = "/api/v1/prospects/import"
LIST = "/api/v1/sender-accounts/{}/prospects"


class ProspectTests(TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        sessions = sessionmaker(engine)
        with sessions.begin() as db:
            db.add(Admin(id=1, email="admin@example.com", password_hash="unused"))
            db.add(
                AdminSession(
                    admin_id=1,
                    token_hash=hash_session_token("session"),
                    expires_at=datetime.now(UTC) + timedelta(days=1),
                )
            )
            for i in (1, 2):
                db.add(
                    SenderAccount(
                        id=i,
                        email=f"sender{i}@gmail.com",
                        display_name="Test",
                        encrypted_app_password="unused",
                        verified_at=datetime.now(UTC),
                    )
                )

        def database():
            with sessions() as db:
                yield db

        self.enterContext(patch.dict(app.dependency_overrides, {get_db: database}))
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.client.cookies.set("session_id", "session")

    def upload(self, content, mapping='{"Contact":"email"}', sender=1):
        return self.client.post(
            IMPORT,
            files={"file": ("input.csv", content, "text/csv")},
            data={"sender_account_id": str(sender), "column_mapping": mapping},
        )

    def rows(self, sender=1):
        response = self.client.get(LIST.format(sender))
        self.assertEqual(response.status_code, 200)
        return response.json()["data"]

    def test_mixed_rows(self):
        content = (
            '\ufeffContact,Company,Name\r\n Team@EXAMPLE.com ,"Example, Inc.",Ada\r\n'
            "team@example.com,Other,Bob\r\ninvalid,Co,Joe\r\n,Co,Joe\r\n"
            "next@example.org,  ,\r\n"
        )
        mapping = '{"Contact":"email","Name":"first_name","Company":"company_name"}'
        result = self.upload(content, mapping)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(
            result.json()["data"], dict(total=5, imported=2, duplicate=1, invalid=2)
        )
        first, second = self.rows()
        self.assertEqual(first["email"], "team@example.com")
        self.assertEqual(first["first_name"], "Ada")
        self.assertEqual(first["company_name"], "Example, Inc.")
        self.assertEqual(first["source"], "csv_import")
        self.assertIsNone(first["linkedin_url"])
        self.assertIsNone(second["company_name"])
        self.assertEqual(self.upload(content, mapping).json()["data"]["duplicate"], 3)
        self.assertEqual(len(self.rows()), 2)

    def test_sender_isolation(self):
        for i in (1, 2):
            result = self.upload("Name;Contact\nA;one@example.com", sender=i)
            self.assertEqual(result.json()["data"]["imported"], 1)
            self.assertEqual([p["sender_account_id"] for p in self.rows(i)], [i])

    def test_auth_and_sender(self):
        csv = "Contact\ntest@example.com"
        self.assertEqual(self.upload(csv, sender=3).status_code, 404)
        self.assertEqual(self.client.get(LIST.format(3)).status_code, 404)
        self.client.cookies.clear()
        self.assertEqual(self.upload(csv).status_code, 401)
        self.assertEqual(self.client.get(LIST.format(1)).status_code, 401)

    def test_invalid_mapping(self):
        for mapping in [
            "[]",
            "{",
            "{}",
            '{"Contact":null}',
            '{"Contact":"id"}',
            '{"Contact":"email","Contact":"email"}',
            '{"Contact":"email","Name":"email"}',
            '{"Name":"first_name"}',
        ]:
            with self.subTest(mapping=mapping):
                result = self.upload("Contact,Name\na@example.com,A", mapping)
                self.assertEqual(result.status_code, 422, result.text)
                self.assertEqual(result.json()["error"]["code"], "INVALID_MAPPING")

    def test_malformed_files(self):
        for content in [
            b"",
            b"Contact\n\xff",
            b"Contact,Contact\n",
            b"Wrong\na@example.com",
        ]:
            self.assertEqual(self.upload(content).status_code, 422)
        batch = "Contact\n" + "".join(f"a{i}@example.com\n" for i in range(500))
        self.assertEqual(self.upload(batch + '"unterminated').status_code, 422)
        self.assertEqual(self.rows(), [])

    def test_database_failure(self):
        with patch.object(
            repository,
            "insert_new",
            side_effect=OperationalError(None, None, Exception("private")),
        ):
            result = self.upload("Contact\na@example.com")
        self.assertEqual(result.status_code, 503)
        self.assertNotIn("private", result.text)

    def test_swagger_form(self):
        schema = app.openapi()
        content = schema["paths"][IMPORT]["post"]["requestBody"]["content"]
        ref = content["multipart/form-data"]["schema"]["$ref"].split("/")[-1]
        form = schema["components"]["schemas"][ref]
        self.assertEqual(
            set(form["required"]), {"file", "sender_account_id", "column_mapping"}
        )
        self.assertEqual(form["properties"]["column_mapping"]["type"], "string")
