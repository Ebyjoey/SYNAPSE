import os
import tempfile

import pytest

_tmp = tempfile.mkdtemp()
# TEST_DATABASE_URL lets CI run the same suite against PostgreSQL. That database is dropped!
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ.update(
    LLM_MODE="mock", ANTHROPIC_API_KEY="", EMBEDDING_BACKEND="tfidf", SEED_DEMO="true", DEMO_PASSWORD="Synapse-demo-1"
)

from fastapi.testclient import TestClient  # noqa: E402

from app.database.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def login(client):
    def _login(who: str) -> dict:
        res = client.post("/api/v1/auth/login", json={"email": f"{who}@synapse.dev", "password": "Synapse-demo-1"})
        return {"Authorization": f"Bearer {res.json()['data']['access_token']}"}

    return _login
