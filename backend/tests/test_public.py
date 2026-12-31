import uuid

import pytest
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import FollowUp, HelpRequest, Submission
from tests.test_admin import make_user
from tests.test_teacher import client, make_checkin, make_class, teacher  # noqa: F401


@pytest.fixture
async def open_checkin(client, teacher):  # noqa: F811
    room = await make_class(client, teacher, size=5)
    checkin = await make_checkin(client, teacher, room["id"])
    r = await client.post(f"/teacher/checkins/{checkin['id']}/open", headers=teacher)
    assert r.status_code == 200
    return checkin, room, teacher


async def survey(client, token):
    r = await client.get(f"/public/survey/{token}")
    assert r.status_code == 200, r.text
    return r.json()


def first_answers(s, n=3):
    return {q["id"]: q["options"][0]["code"] for q in s["questions"][:n]}


async def send(client, token, answers, sid=None):
    return await client.post(
        f"/public/survey/{token}/answers", json={"id": str(sid or uuid.uuid4()), "answers": answers}
    )


async def test_draft_and_unknown_links_are_404(client, teacher):  # noqa: F811
    room = await make_class(client, teacher)
    checkin = await make_checkin(client, teacher, room["id"])
    assert (await client.get(f"/public/survey/{checkin['public_token']}")).status_code == 404
    assert (await client.get("/public/survey/nope")).status_code == 404
    assert (await client.get("/public/follow-up/nope")).status_code == 404


async def test_survey_shows_questions_in_order(client, open_checkin):
    checkin, _, _ = open_checkin
    s = await survey(client, checkin["public_token"])
    assert s["open"] and [q["id"] for q in s["questions"]] == checkin["question_ids"]
    assert all(q["options"] for q in s["questions"])


async def test_submit_counts_once_and_repeat_is_ignored(client, open_checkin):
    checkin, _, _ = open_checkin
    token = checkin["public_token"]
    answers = first_answers(await survey(client, token))
    sid = uuid.uuid4()
    assert (await send(client, token, answers, sid)).status_code == 202
    assert (await send(client, token, answers, sid)).status_code == 202
    async with SessionLocal() as db:
        subs = (await db.scalars(select(Submission).where(Submission.checkin_id == checkin["id"]))).all()
    assert len(subs) == 1


async def test_invalid_answers_rejected(client, open_checkin):
    checkin, _, _ = open_checkin
    token = checkin["public_token"]
    s = await survey(client, token)
    q = s["questions"][0]
    assert (await send(client, token, {q["id"]: 99})).status_code == 422
    assert (await send(client, token, {999999: 1})).status_code == 422
    assert (await send(client, token, {})).status_code == 422


async def test_class_size_limit(client, open_checkin):
    checkin, _, _ = open_checkin
    token = checkin["public_token"]
    answers = first_answers(await survey(client, token))
    for _ in range(5):
        assert (await send(client, token, answers)).status_code == 202
    assert (await send(client, token, answers)).status_code == 409


async def test_closed_checkin_refuses_answers_but_still_viewable(client, open_checkin):
    checkin, _, h = open_checkin
    token = checkin["public_token"]
    answers = first_answers(await survey(client, token))
    await client.post(f"/teacher/checkins/{checkin['id']}/close", headers=h)
    assert (await survey(client, token))["open"] is False
    assert (await send(client, token, answers)).status_code == 409


async def test_help_request_reaches_teacher(client, open_checkin):
    checkin, _, h = open_checkin
    token = checkin["public_token"]
    url = f"/public/survey/{token}/help"
    assert (await client.post(url, json={"name": " ", "topic": "Attendance"})).status_code == 422
    assert (await client.post(url, json={"name": "Ana", "topic": "Nope"})).status_code == 422
    assert (await client.post(url, json={"name": "A" * 101, "topic": "Attendance"})).status_code == 422
    assert (await client.post(url, json={"name": " " + "B" * 100 + " ", "topic": "Attendance"})).status_code == 204
    assert (await client.post(url, json={"name": "Ana", "topic": "Attendance", "message": "Hi"})).status_code == 204
    r = await client.get("/teacher/help", headers=h)
    assert [(x["name"], x["status"]) for x in r.json()] == [("Ana", "new"), ("B" * 100, "new")]


async def test_follow_up_answers(client, open_checkin):
    checkin, _, _ = open_checkin
    async with SessionLocal() as db:
        asked = [FollowUp(checkin_id=checkin["id"], focus=f, ask=f, suggestions=[], public_token=uuid.uuid4().hex) for f in ("phones", "lateness")]
        db.add_all(asked)
        await db.commit()
        phones, lateness = (str(f.id) for f in asked)

    page = f"/public/follow-up/{checkin['public_token']}"
    r = await client.get(page)
    assert r.status_code == 200 and r.json()["open"] and [q["id"] for q in r.json()["questions"]] == [int(phones), int(lateness)]

    async def send(answers, sid=None):
        return (await client.post(f"{page}/answers", json={"id": sid or str(uuid.uuid4()), "answers": answers})).status_code

    sid = str(uuid.uuid4())
    both = {phones: "The lesson is boring", lateness: "Transport is bad"}
    assert await send(both, sid) == 204
    assert await send(both, sid) == 204
    assert await send({phones: "   "}) == 422
    assert await send({phones: "a" * 501}) == 422
    assert await send({"999999": "Hi"}) == 422
    for _ in range(4):
        assert await send({phones: "More group work", lateness: ""}) == 204
    assert await send({phones: "One too many"}) == 409
    assert await send({lateness: "Still room here"}) == 204


async def test_cached_survey_follows_status_and_question_edits(client, open_checkin):
    checkin, _, teacher_headers = open_checkin
    token = checkin["public_token"]
    first = await survey(client, token)
    assert await survey(client, token) == first

    r = await client.post(f"/teacher/checkins/{checkin['id']}/close", headers=teacher_headers)
    assert r.status_code == 200
    assert await survey(client, token) == {**first, "open": False}

    q = first["questions"][0]
    _, admin_headers = await make_user(client, "admin")
    url = f"/admin/questions/{q['id']}"
    assert (await client.patch(url, json={"text": "New wording"}, headers=admin_headers)).status_code == 200
    try:
        assert (await survey(client, token))["questions"][0]["text"] == "New wording"
    finally:
        await client.patch(url, json={"text": q["text"]}, headers=admin_headers)
