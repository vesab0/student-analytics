import uuid

from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.main import app


def from_new_address():
    """A client with its own address, so earlier requests are not counted."""
    address = f"test-{uuid.uuid4().hex}"
    return AsyncClient(transport=ASGITransport(app=app, client=(address, 123)), base_url="http://test")


async def test_public_pages_are_limited_per_address(monkeypatch):
    monkeypatch.setattr(settings, "public_max_requests", 3)
    async with from_new_address() as one, from_new_address() as other:
        for _ in range(3):
            assert (await one.get("/public/survey/nope")).status_code == 404
        refused = await one.get("/public/survey/nope")
        assert refused.status_code == 429 and int(refused.headers["Retry-After"]) > 0
        assert (await other.get("/public/survey/nope")).status_code == 404


async def test_help_requests_have_a_lower_limit(monkeypatch):
    monkeypatch.setattr(settings, "help_max_requests", 2)
    body = {"name": "Ana", "topic": "Attendance"}
    async with from_new_address() as client:
        for _ in range(2):
            assert (await client.post("/public/survey/nope/help", json=body)).status_code == 404
        assert (await client.post("/public/survey/nope/help", json=body)).status_code == 429
        # Other student pages still work
        assert (await client.get("/public/survey/nope")).status_code == 404
