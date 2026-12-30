import smtplib

import pytest

from app.api import admin as admin_api
from app.core.config import settings
from app.core.email import EmailError, send_email
from app.core.security import create_access_token, create_invite_token
from tests.test_admin import admin, client, make_user  # noqa: F401
from tests.test_auth import PASSWORD, new_email


@pytest.fixture
def outbox(monkeypatch):
    sent = []

    async def send(to, subject, text, html):
        assert 'href="https://school.example/signup#' in html
        sent.append((to, text))

    monkeypatch.setattr(admin_api, "send_email", send)
    monkeypatch.setattr(settings, "brevo_smtp_login", "login@example.com")
    monkeypatch.setattr(settings, "brevo_api_key", "test-key")
    monkeypatch.setattr(settings, "email_from", "school@example.com")
    monkeypatch.setattr(settings, "app_url", "https://school.example/")
    return sent


@pytest.mark.parametrize("role", ["teacher", "admin"])
async def test_invited_user_sets_a_password_once(client, admin, outbox, role):
    email = new_email()
    r = await client.post("/admin/invites", json={"email": email.upper(), "role": role}, headers=admin[1])
    assert r.status_code == 204
    [(to, text)] = outbox
    assert to == email
    token = text.split("https://school.example/signup#")[1].split()[0]

    body = {"token": token, "password": PASSWORD}
    r = await client.post("/auth/invite/accept", json=body)
    assert r.status_code == 201
    assert r.json()["email"] == email and r.json()["role"] == role
    assert (await client.post("/auth/login", json={"email": email, "password": PASSWORD})).status_code == 200
    assert (await client.post("/auth/invite/accept", json=body)).status_code == 409
    assert (await client.post("/admin/invites", json={"email": email, "role": role}, headers=admin[1])).status_code == 409


async def test_only_admins_can_invite(client, outbox):
    _, teacher = await make_user(client)
    body = {"email": new_email(), "role": "teacher"}
    assert (await client.post("/admin/invites", json=body, headers=teacher)).status_code == 403
    assert (await client.post("/admin/invites", json=body)).status_code == 401
    assert outbox == []


async def test_invite_and_login_tokens_are_not_interchangeable(client):
    login_token = create_access_token(1, "admin")[0]
    for token in ("garbage", login_token):
        r = await client.post("/auth/invite/accept", json={"token": token, "password": PASSWORD})
        assert r.status_code == 400
    h = {"Authorization": f"Bearer {create_invite_token(new_email(), "admin")}"}
    assert (await client.get("/auth/me", headers=h)).status_code == 401


async def test_expired_invite_is_refused(client, monkeypatch):
    monkeypatch.setattr(settings, "invite_expire_days", -1)
    token = create_invite_token(new_email(), "teacher")
    r = await client.post("/auth/invite/accept", json={"token": token, "password": PASSWORD})
    assert r.status_code == 400


async def test_email_problems_are_reported(client, admin, outbox, monkeypatch):
    async def fail(*_):
        raise EmailError("refused")

    monkeypatch.setattr(admin_api, "send_email", fail)
    body = {"email": new_email(), "role": "teacher"}
    assert (await client.post("/admin/invites", json=body, headers=admin[1])).status_code == 502
    monkeypatch.setattr(settings, "brevo_api_key", "")
    assert (await client.post("/admin/invites", json=body, headers=admin[1])).status_code == 503


async def test_email_goes_through_smtp_over_tls(monkeypatch):
    steps = []

    class Server:
        def __init__(self, host, port, timeout):
            steps.append((host, port))

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def starttls(self, context):
            steps.append("tls")

        def login(self, user, password):
            steps.append("login")

        def send_message(self, message):
            steps.append((message["To"], *(part.get_content().strip() for part in message.iter_parts())))

    monkeypatch.setattr(smtplib, "SMTP", Server)
    await send_email("new@example.com", "Hello", "The link", "<a>The link</a>")
    assert steps == [("smtp-relay.brevo.com", 587), "tls", "login", ("new@example.com", "The link", "<a>The link</a>")]

    def refuse(self, user, password):
        raise smtplib.SMTPAuthenticationError(535, b"Authentication failed")

    monkeypatch.setattr(Server, "login", refuse)
    with pytest.raises(EmailError):
        await send_email("new@example.com", "Hello", "The link", "<a>The link</a>")
