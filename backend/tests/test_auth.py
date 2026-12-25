from datetime import UTC, datetime, timedelta

import jwt

from app.config import get_settings


def test_register_is_always_analyst_and_password_is_hidden(client):
    body = {"email": "new@synapse.dev", "name": "New Person", "password": "long-enough-pw", "role": "ADMIN"}
    res = client.post("/api/v1/auth/register", json=body)
    assert res.status_code == 201
    assert res.json()["data"]["role"] == "ANALYST"
    assert "password_hash" not in res.json()["data"]
    assert client.post("/api/v1/auth/register", json=body).status_code == 409


def test_bad_password_and_validation(client):
    assert client.post("/api/v1/auth/login", json={"email": "admin@synapse.dev", "password": "nope"}).status_code == 401
    res = client.post("/api/v1/auth/register", json={"email": "x", "name": "a", "password": "1"})
    assert res.status_code == 422 and res.json()["error"]["details"]


def test_missing_and_expired_tokens_are_rejected(client):
    assert client.get("/api/v1/transactions").status_code == 401
    old = jwt.encode({"sub": "1", "exp": datetime.now(UTC) - timedelta(minutes=1)}, get_settings().jwt_secret, algorithm="HS256")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old}"}).status_code == 401


def test_backend_enforces_roles(client, login):
    analyst, reviewer = login("analyst"), login("reviewer")
    assert client.get("/api/v1/audit", headers=analyst).status_code == 403
    assert client.post("/api/v1/rl/train", json={}, headers=analyst).status_code == 403
    assert client.patch("/api/v1/users/1", json={"role": "ADMIN"}, headers=analyst).status_code == 403
    assert client.post("/api/v1/ai/investigate", json={"investigation_id": 1}, headers=reviewer).status_code == 403


def test_long_multibyte_password(client):
    body = {"email": "long@synapse.dev", "name": "Long Password", "password": "é" * 60}
    assert client.post("/api/v1/auth/register", json=body).status_code == 201
    assert client.post("/api/v1/auth/login", json={k: body[k] for k in ("email", "password")}).status_code == 200
