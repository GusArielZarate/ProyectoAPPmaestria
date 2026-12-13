import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="maestria-test-")
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/test.db")  # TEST_DATABASE_URL permite usar PostgreSQL
if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ.update({
    "STORAGE_LOCAL_PATH": f"{_tmp}/storage",
    "EMAIL_OUTBOX_PATH": f"{_tmp}/outbox",
    "SCHEDULER_ENABLED": "false",
    "SECRET_KEY": "test-secret",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import seed  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.services.email import EmailBackend, set_email_backend  # noqa: E402


class MemoryEmail(EmailBackend):
    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    def send(self, to, subject, body):
        self.sent.append((to, subject))


@pytest.fixture(scope="session")
def mailbox():
    m = MemoryEmail()
    set_email_backend(m)
    return m


@pytest.fixture(scope="session")
def client(mailbox):
    seed.run(reset=True)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


def login(client, email, password="Maestria2026"):
    r = client.post("/api/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def admin(client):
    return login(client, "admin@maestria.edu")


@pytest.fixture(scope="session")
def coord(client):
    return login(client, "coordinador@maestria.edu")


@pytest.fixture(scope="session")
def coord2(client):
    return login(client, "coordinadora2@maestria.edu")


@pytest.fixture(scope="session")
def tutor(client):
    return login(client, "tutor@maestria.edu")


@pytest.fixture(scope="session")
def tutor3(client):
    return login(client, "tutor3@maestria.edu")
