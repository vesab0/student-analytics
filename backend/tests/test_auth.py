import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy.exc import OperationalError

from app import main
from app.core.security import create_invite_token
from app.main import app

PASSWORD = "correct-horse-battery"


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


def new_email() -> str:
    return f"{uuid.uuid4().hex[:12]}@example.com"


async def create_account(client, email, role="teacher", password=PASSWORD):
    token = create_invite_token(email, role)
    return await client.post("/auth/invite/accept", json={"token": token, "password": password})


async def register_and_login(client, email=None):
    email = email or new_email()
    r = await create_account(client, email)
    assert r.status_code == 201
    r = await client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200
    return email, r.json()["access_token"]


async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "db": "ok", "redis": "ok"}


@pytest.mark.parametrize("db_error", [OSError("refused"), OperationalError("SELECT 1", {}, OSError("refused"))])
async def test_health_reports_what_is_down(client, monkeypatch, db_error):
    class NoDatabase:
        def connect(self):
            raise db_error

    async def no_redis():
        raise RedisConnectionError("refused")

    monkeypatch.setattr(main, "engine", NoDatabase())
    monkeypatch.setattr(main.redis_client, "ping", no_redis)
    r = await client.get("/health")
    assert r.status_code == 503
    assert r.json() == {"status": "degraded", "db": "unavailable", "redis": "unavailable"}


async def test_login_me(client):
    email, token = await register_and_login(client)
    r = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    body = r.json()
    assert body["email"] == email and body["role"] == "teacher"
    assert "hashed_password" not in body


async def test_nobody_can_register_without_an_invite(client):
    body = {"email": new_email(), "password": PASSWORD}
    assert (await client.post("/auth/register", json=body)).status_code == 404


async def test_invite_rejects_short_password(client):
    assert (await create_account(client, new_email(), password="short")).status_code == 422


async def test_wrong_password_401(client):
    email, _ = await register_and_login(client)
    r = await client.post("/auth/login", json={"email": email, "password": "wrong-password"})
    assert r.status_code == 401


async def test_me_without_or_with_bad_token_401(client):
    assert (await client.get("/auth/me")).status_code == 401
    r = await client.get("/auth/me", headers={"Authorization": "Bearer garbage"})
    assert r.status_code == 401


async def test_logout_revokes_token(client):
    _, token = await register_and_login(client)
    h = {"Authorization": f"Bearer {token}"}
    assert (await client.post("/auth/logout", headers=h)).status_code == 204
    assert (await client.get("/auth/me", headers=h)).status_code == 401


async def test_refresh_until_logout(client):
    email, _ = await register_and_login(client)
    r = await client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert "HttpOnly" in r.headers["set-cookie"]
    cookie = {"Cookie": f"refresh_token={r.cookies['refresh_token']}"}

    r = await client.post("/auth/refresh", headers=cookie)
    assert r.status_code == 200
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert (await client.get("/auth/me", headers=h)).json()["email"] == email

    assert (await client.post("/auth/logout", headers={**h, **cookie})).status_code == 204
    assert (await client.post("/auth/refresh", headers=cookie)).status_code == 401


async def test_refresh_without_a_valid_cookie_401(client):
    assert (await client.post("/auth/refresh")).status_code == 401
    r = await client.post("/auth/refresh", headers={"Cookie": "refresh_token=garbage"})
    assert r.status_code == 401


async def test_login_rate_limited_after_repeated_failures(client):
    email, _ = await register_and_login(client)
    codes = []
    for _ in range(7):
        r = await client.post("/auth/login", json={"email": email, "password": "wrong-password"})
        codes.append(r.status_code)
    assert codes[:5] == [401] * 5
    assert codes[5:] == [429, 429]
