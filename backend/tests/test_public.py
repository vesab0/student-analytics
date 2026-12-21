import uuid

import pytest
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import CheckinTotal, FollowUp, HelpRequest, Submission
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
    assert (await send(client, token, answers, sid)).status_code == 204
    assert (await send(client, token, answers, sid)).status_code == 204
    async with SessionLocal() as db:
        subs = (await db.scalars(select(Submission).where(Submission.checkin_id == checkin["id"]))).all()
        totals = (await db.scalars(select(CheckinTotal).where(CheckinTotal.checkin_id == checkin["id"]))).all()
    assert len(subs) == 1 and sum(t.count for t in totals) == len(answers)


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
        assert (await send(client, token, answers)).status_code == 204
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
    assert (await client.post(url, json={"name": "Ana", "topic": "Attendance", "message": "Hi"})).status_code == 204
    r = await client.get("/teacher/help", headers=h)
    assert [(x["name"], x["status"]) for x in r.json()] == [("Ana", "new")]


async def test_follow_up_answers(client, open_checkin):
    checkin, _, _ = open_checkin
    token = uuid.uuid4().hex
    async with SessionLocal() as db:
        db.add(FollowUp(checkin_id=checkin["id"], focus="phones", public_token=token))
        await db.commit()
    r = await client.get(f"/public/follow-up/{token}")
    assert r.status_code == 200 and r.json()["open"] and len(r.json()["options"]) == 6
    url = f"/public/follow-up/{token}/answers"
    aid = str(uuid.uuid4())
    assert (await client.post(url, json={"id": aid, "option": 0})).status_code == 204
    assert (await client.post(url, json={"id": aid, "option": 0})).status_code == 204
    assert (await client.post(url, json={"id": str(uuid.uuid4()), "option": 6})).status_code == 422
    for _ in range(4):
        assert (await client.post(url, json={"id": str(uuid.uuid4()), "option": 1})).status_code == 204
    assert (await client.post(url, json={"id": str(uuid.uuid4()), "option": 1})).status_code == 409
