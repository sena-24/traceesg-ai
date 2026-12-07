import os
import sys
import tempfile
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ["SCRAPE_DELAY_SECONDS"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402

SAMPLE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_data")


@pytest.fixture(scope="session")
def client():
    return TestClient(app)


def make_user(client, n):
    r = client.post("/api/auth/register", json={"email": f"u{n}@test.io", "password": "password123", "name": "T", "organization": f"Org{n}"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="session")
def auth(client):
    return make_user(client, 1)
