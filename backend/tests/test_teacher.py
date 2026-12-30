import uuid
from datetime import date

import pytest
from httpx import ASGITransport, AsyncClient

from app.db.session import SessionLocal
from app.main import app
from app.models import HelpRequest
from app.scripts import seed_questions
from tests.test_auth import register_and_login


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
async def teacher(client):
    await seed_questions.main()
    _, token = await register_and_login(client)
    return {"Authorization": f"Bearer {token}"}


async def make_class(client, h, name=None, size=25):
    r = await client.post("/teacher/classes", json={"name": name or uuid.uuid4().hex[:8], "size": size}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


async def question_ids(client, h, n=10):
    r = await client.get("/teacher/questions", headers=h)
    assert r.status_code == 200
    return [q["id"] for q in r.json()][:n]


async def make_checkin(client, h, class_id, n=10):
    ids = await question_ids(client, h, n)
    r = await client.post(
        "/teacher/checkins", json={"title": "Week 1", "class_id": class_id, "question_ids": ids}, headers=h
    )
    assert r.status_code == 201, r.text
    return r.json()


async def test_requires_teacher_login(client):
    assert (await client.get("/teacher/classes")).status_code == 401


async def test_class_crud_and_validation(client, teacher):
    room = await make_class(client, teacher, "9-A")
    assert (await client.post("/teacher/classes", json={"name": "9-A", "size": 20}, headers=teacher)).status_code == 409
    assert (await client.post("/teacher/classes", json={"name": "x", "size": 4}, headers=teacher)).status_code == 422
    assert (await client.post("/teacher/classes", json={"name": "  ", "size": 20}, headers=teacher)).status_code == 422
    r = await client.put(f"/teacher/classes/{room['id']}", json={"name": "9-B", "size": 30}, headers=teacher)
    assert r.status_code == 200 and r.json()["name"] == "9-B"
    r = await client.get("/teacher/classes", headers=teacher)
    assert [c["name"] for c in r.json()] == ["9-B"]
    assert (await client.delete(f"/teacher/classes/{room['id']}", headers=teacher)).status_code == 204


async def test_teachers_cannot_see_each_others_data(client, teacher):
    room = await make_class(client, teacher)
    checkin = await make_checkin(client, teacher, room["id"])
    _, token = await register_and_login(client)
    other = {"Authorization": f"Bearer {token}"}
    assert (await client.get("/teacher/classes", headers=other)).json() == []
    assert (await client.get(f"/teacher/checkins/{checkin['id']}", headers=other)).status_code == 404
    assert (await client.put(f"/teacher/classes/{room['id']}", json={"name": "z", "size": 9}, headers=other)).status_code == 404
    assert (await client.post(f"/teacher/checkins/{checkin['id']}/open", headers=other)).status_code == 404
    body = {"title": "t", "class_id": room["id"], "question_ids": await question_ids(client, other)}
    assert (await client.post("/teacher/checkins", json=body, headers=other)).status_code == 404


async def test_checkin_lifecycle(client, teacher):
    room = await make_class(client, teacher)
    checkin = await make_checkin(client, teacher, room["id"])
    assert checkin["status"] == "draft" and len(checkin["question_ids"]) == 10 and checkin["received"] == 0
    url = f"/teacher/checkins/{checkin['id']}"
    assert (await client.post(f"{url}/close", headers=teacher)).status_code == 409
    r = await client.post(f"{url}/open", headers=teacher)
    assert r.status_code == 200 and r.json()["status"] == "open" and r.json()["opened_at"]
    assert (await client.post(f"{url}/open", headers=teacher)).status_code == 409
    body = {"title": "New", "class_id": room["id"], "question_ids": checkin["question_ids"]}
    assert (await client.put(url, json=body, headers=teacher)).status_code == 409
    r = await client.post(f"{url}/close", headers=teacher)
    assert r.status_code == 200 and r.json()["closed_at"]
    assert (await client.delete(url, headers=teacher)).status_code == 204
    assert (await client.get(url, headers=teacher)).status_code == 404


async def test_draft_checkin_can_change_questions(client, teacher):
    room = await make_class(client, teacher)
    checkin = await make_checkin(client, teacher, room["id"])
    ids = (await question_ids(client, teacher, 12))[2:12]
    body = {"title": "Renamed", "class_id": room["id"], "question_ids": ids}
    r = await client.put(f"/teacher/checkins/{checkin['id']}", json=body, headers=teacher)
    assert r.status_code == 200 and r.json()["question_ids"] == ids and r.json()["title"] == "Renamed"


async def test_checkin_needs_10_to_12_different_questions(client, teacher):
    room = await make_class(client, teacher)
    ids = await question_ids(client, teacher, 12)
    for bad in (ids[:9], ids + ids[:1], ids[:9] + ids[:1]):
        body = {"title": "t", "class_id": room["id"], "question_ids": bad}
        assert (await client.post("/teacher/checkins", json=body, headers=teacher)).status_code == 422
    body = {"title": "t", "class_id": room["id"], "question_ids": ids[:9] + [999999]}
    assert (await client.post("/teacher/checkins", json=body, headers=teacher)).status_code == 422


async def test_class_with_checkins_cannot_be_deleted(client, teacher):
    room = await make_class(client, teacher)
    checkin = await make_checkin(client, teacher, room["id"])
    assert (await client.delete(f"/teacher/classes/{room['id']}", headers=teacher)).status_code == 409
    await client.delete(f"/teacher/checkins/{checkin['id']}", headers=teacher)
    assert (await client.delete(f"/teacher/classes/{room['id']}", headers=teacher)).status_code == 204


async def test_action_plans(client, teacher):
    room = await make_class(client, teacher)
    checkin = await make_checkin(client, teacher, room["id"])
    url = f"/teacher/checkins/{checkin['id']}/plans"
    due = date.today().isoformat()
    r = await client.post(url, json={"text": "Talk about lateness", "due_date": due}, headers=teacher)
    assert r.status_code == 201 and r.json()["status"] == "open"
    plan_id = r.json()["id"]
    r = await client.post(url, json={"text": "x", "goal": 10, "due_date": due}, headers=teacher)
    assert r.status_code == 422
    r = await client.post(url, json={"text": "x", "question_id": 999999, "due_date": due}, headers=teacher)
    assert r.status_code == 422
    r = await client.patch(f"/teacher/plans/{plan_id}", json={"status": "done"}, headers=teacher)
    assert r.json()["status"] == "done"
    r = await client.put(f"/teacher/plans/{plan_id}/note", json={"note": " Went well "}, headers=teacher)
    assert r.json()["note"] == "Went well"
    r = await client.put(f"/teacher/plans/{plan_id}", json={"text": "Edited", "due_date": due}, headers=teacher)
    assert r.json()["note"] == "Went well"
    assert len((await client.get(url, headers=teacher)).json()) == 1
    assert (await client.delete(f"/teacher/plans/{plan_id}", headers=teacher)).status_code == 204


async def test_help_requests(client, teacher):
    room = await make_class(client, teacher)
    async with SessionLocal() as db:
        db.add(HelpRequest(class_id=room["id"], name="Ana", topic="Bullying", message="Hi"))
        await db.commit()
    r = await client.get("/teacher/help", headers=teacher)
    assert [h["name"] for h in r.json()] == ["Ana"]
    request_id = r.json()[0]["id"]
    r = await client.patch(f"/teacher/help/{request_id}", json={"status": "talked"}, headers=teacher)
    assert r.json()["status"] == "talked"
    r = await client.put(f"/teacher/help/{request_id}/note", json={"note": "Met after class"}, headers=teacher)
    assert r.json()["note"] == "Met after class"
    r = await client.put(f"/teacher/help/{request_id}/note", json={"note": "x" * 2001}, headers=teacher)
    assert r.status_code == 422
    assert (await client.delete(f"/teacher/help/{request_id}", headers=teacher)).status_code == 204
    assert (await client.delete(f"/teacher/classes/{room['id']}", headers=teacher)).status_code == 204


async def test_checkin_list_keeps_each_checkins_questions(client, teacher):
    room = await make_class(client, teacher)
    first = await make_checkin(client, teacher, room["id"], 10)
    second = await make_checkin(client, teacher, room["id"], 12)
    listed = (await client.get("/teacher/checkins", headers=teacher)).json()
    assert listed == [second, first]
