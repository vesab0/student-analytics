import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from app.core.config import settings
from app.db.session import SessionLocal
from app.main import app
from app.models import ImportRun, RejectedRow
from app.scripts import seed_questions
from tests.test_auth import PASSWORD, create_account, new_email


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def login(client, email):
    r = await client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def make_user(client, role="teacher"):
    email = new_email()
    r = await create_account(client, email, role)
    assert r.status_code == 201
    return r.json()["id"], await login(client, email)


@pytest.fixture
async def admin(client):
    await seed_questions.main()
    return await make_user(client, "admin")


async def test_teacher_is_refused_everywhere(client):
    _, h = await make_user(client)
    for path in ("/admin/imports", "/admin/imports/test"):
        assert (await client.post(path, headers=h)).status_code == 403
        assert (await client.post(path)).status_code == 401
    for path in ("/admin/users", "/admin/questions", "/admin/imports"):
        assert (await client.get(path, headers=h)).status_code == 403
        assert (await client.get(path)).status_code == 401


async def test_change_role_and_deactivate(client, admin):
    _, ah = admin
    uid, th = await make_user(client)
    r = await client.patch(f"/admin/users/{uid}", json={"role": "admin"}, headers=ah)
    assert r.status_code == 200 and r.json()["role"] == "admin"
    r = await client.patch(f"/admin/users/{uid}", json={"role": "teacher", "is_active": False}, headers=ah)
    assert r.json()["is_active"] is False
    assert (await client.get("/auth/me", headers=th)).status_code == 401


async def test_user_update_rules(client, admin):
    aid, ah = admin
    assert (await client.patch(f"/admin/users/{aid}", json={"is_active": False}, headers=ah)).status_code == 409
    assert (await client.patch("/admin/users/999999", json={"is_active": False}, headers=ah)).status_code == 404
    uid, _ = await make_user(client)
    assert (await client.patch(f"/admin/users/{uid}", json={}, headers=ah)).status_code == 422
    assert (await client.patch(f"/admin/users/{uid}", json={"role": "owner"}, headers=ah)).status_code == 422


async def test_question_edit_and_switch_off(client, admin):
    _, ah = admin
    r = await client.get("/admin/questions", headers=ah)
    assert r.status_code == 200 and len(r.json()) >= 24
    q = r.json()[0]
    r = await client.patch(f"/admin/questions/{q['id']}", json={"text": "  New wording  "}, headers=ah)
    assert r.json()["text"] == "New wording" and r.json()["options"]
    assert (await client.patch(f"/admin/questions/{q['id']}", json={"text": " "}, headers=ah)).status_code == 422
    assert (await client.patch(f"/admin/questions/{q['id']}", json={"text": "x" * 501}, headers=ah)).status_code == 422
    assert (await client.patch(f"/admin/questions/{q['id']}", json={"text": None}, headers=ah)).status_code == 422
    r = await client.patch(f"/admin/questions/{q['id']}", json={"text": None, "active": True}, headers=ah)
    assert r.status_code == 200 and r.json()["text"] == "New wording"
    assert (await client.patch("/admin/questions/999999", json={"active": False}, headers=ah)).status_code == 404

    _, th = await make_user(client)
    await client.patch(f"/admin/questions/{q['id']}", json={"active": False}, headers=ah)
    assert q["id"] not in [x["id"] for x in (await client.get("/teacher/questions", headers=th)).json()]
    await client.patch(f"/admin/questions/{q['id']}", json={"active": True, "text": q["text"]}, headers=ah)


async def test_import_reports(client, admin):
    _, ah = admin
    label = uuid.uuid4().hex
    async with SessionLocal() as db:
        run = ImportRun(label=label, is_test=True, status="done", rows_read=10, rows_saved=7, rows_rejected=3)
        db.add(run)
        await db.flush()
        db.add_all(RejectedRow(import_run_id=run.id, row_number=n, reason=f"bad {n}") for n in (6, 3))
        await db.commit()
    runs = (await client.get("/admin/imports", headers=ah)).json()
    mine = next(r for r in runs if r["label"] == label)
    assert mine["rows_rejected"] == 3 and mine["issues"] == []
    assert [x["row_number"] for x in mine["rejected"]] == [3, 6]


async def test_upload_and_test_import_are_queued_one_at_a_time(client, admin, tmp_path, monkeypatch):
    _, ah = admin
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    upload = lambda name, body: client.post("/admin/imports", params={"filename": name}, content=body, headers=ah)
    try:
        assert (await upload("notes.txt", b"x")).status_code == 422
        assert (await upload("empty.sav", b"")).status_code == 422
        monkeypatch.setattr(settings, "max_upload_bytes", 3)
        assert (await upload("big.sav", b"1234")).status_code == 413
        assert not list(tmp_path.iterdir())

        monkeypatch.setattr(settings, "max_upload_bytes", 100)
        assert (await upload("pytest upload.sav", b"data")).status_code == 202
        [saved] = tmp_path.iterdir()
        assert saved.read_bytes() == b"data"
        assert (await upload("second.sav", b"data")).status_code == 409
        assert (await client.post("/admin/imports/test", headers=ah)).status_code == 409
        newest = (await client.get("/admin/imports", headers=ah)).json()[0]
        assert (newest["label"], newest["status"], newest["error"]) == ("pytest upload.sav", "queued", None)
    finally:
        async with SessionLocal() as db:
            await db.execute(delete(ImportRun).where(ImportRun.source.is_not(None)))
            await db.commit()
