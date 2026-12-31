import json
import uuid

from sqlalchemy import select

from app.core import kafka
from app.db import queue_state
from app.db.session import SessionLocal
from app.models import RejectedSubmission, Submission, SubmissionAnswer
from app.worker import save as worker_save
from tests.test_public import first_answers, open_checkin, send, survey  # noqa: F401
from tests.test_teacher import client, teacher  # noqa: F401


async def saved(checkin_id):
    async with SessionLocal() as db:
        subs = (await db.scalars(select(Submission).where(Submission.checkin_id == checkin_id))).all()
        answers = await db.scalars(
            select(SubmissionAnswer.question_id)
            .join(Submission, Submission.id == SubmissionAnswer.submission_id)
            .where(Submission.checkin_id == checkin_id)
        )
    return len(subs), len(answers.all())


async def page(client, checkin, h):
    return (await client.get(f"/teacher/checkins/{checkin['id']}/report", headers=h)).json()


async def ready(client, checkin):
    return checkin["public_token"], first_answers(await survey(client, checkin["public_token"]))


async def test_answers_wait_until_the_consumer_runs(client, open_checkin, queue):  # noqa: F811
    checkin, _, h = open_checkin
    token, answers = await ready(client, checkin)
    queue.paused = True
    assert (await send(client, token, answers)).status_code == 202
    state = await page(client, checkin, h)
    assert (state["received"], state["waiting"]) == (0, 1)

    await client.post(f"/teacher/checkins/{checkin['id']}/close", headers=h)
    assert await queue.consume() == [None]
    state = await page(client, checkin, h)
    assert (state["received"], state["waiting"], state["rejected"]) == (1, 0, [])


async def test_redelivered_message_changes_nothing(client, open_checkin, queue):  # noqa: F811
    checkin, _, h = open_checkin
    token, answers = await ready(client, checkin)
    await send(client, token, answers)
    queue.waiting = [queue.sent[0]]
    assert await queue.consume() == [None]
    assert await saved(checkin["id"]) == (1, len(answers))
    assert (await page(client, checkin, h))["rejected"] == []


async def test_second_send_of_the_same_answers_is_rejected_once(client, open_checkin, queue):  # noqa: F811
    checkin, _, h = open_checkin
    token, answers = await ready(client, checkin)
    sid = uuid.uuid4()
    queue.paused = True
    await send(client, token, answers, sid)
    await send(client, token, answers, sid)
    again = queue.waiting[1]
    assert await queue.consume() == [None, "Repeated submission"]
    queue.waiting = [again]
    await queue.consume()
    assert await saved(checkin["id"]) == (1, len(answers))
    assert (await page(client, checkin, h))["rejected"] == ["Repeated submission"]


async def test_consumer_checks_what_the_api_did_not(client, open_checkin, queue):  # noqa: F811
    checkin, _, h = open_checkin
    token, answers = await ready(client, checkin)
    await send(client, token, answers)
    good = json.loads(queue.sent[0])

    def changed(**values):
        return json.dumps({**good, "submission_id": str(uuid.uuid4()), **values}).encode()

    question = next(iter(good["answers"]))
    queue.waiting = [
        changed(answers={question: 99}),
        changed(answers={"999999": 1}),
        changed(checkin_id=999999),
        changed(answers={question: 10**9}),
        b"not json",
    ]
    reasons = await queue.consume()
    assert reasons == [
        f"Answer 99 does not exist for question {question}",
        "Question 999999 is not in this check-in",
        "The check-in no longer exists",
        "The message is not a set of answers",
        "The message is not a set of answers",
    ]
    assert await saved(checkin["id"]) == (1, len(answers))
    assert len((await page(client, checkin, h))["rejected"]) == 2
    async with SessionLocal() as db:
        unlinked = await db.scalars(select(RejectedSubmission).where(RejectedSubmission.checkin_id.is_(None)))
        assert unlinked.all()


async def test_waiting_answers_take_places_in_the_class(client, open_checkin, queue):  # noqa: F811
    checkin, _, _ = open_checkin
    token, answers = await ready(client, checkin)
    queue.paused = True
    for _ in range(5):
        assert (await send(client, token, answers)).status_code == 202
    assert (await send(client, token, answers)).status_code == 409
    assert await queue.consume() == [None] * 5


async def test_student_is_told_when_the_queue_is_down(client, open_checkin, monkeypatch):  # noqa: F811
    checkin, _, h = open_checkin
    token, answers = await ready(client, checkin)

    async def down(key, value):
        raise kafka.QueueUnavailable

    monkeypatch.setattr(kafka, "publish", down)
    r = await send(client, token, answers)
    assert r.status_code == 503 and "Press send again" in r.json()["detail"]
    assert (await page(client, checkin, h))["waiting"] == 0


async def test_answers_the_database_refuses_are_rejected_not_retried(client, open_checkin, queue, monkeypatch):  # noqa: F811
    checkin, _, h = open_checkin
    token, answers = await ready(client, checkin)
    question = next(iter(answers))

    async def checks_nothing(db, checkin_id, answers):
        return None

    monkeypatch.setattr(worker_save, "invalid_answer", checks_nothing)
    queue.paused = True
    await send(client, token, answers)
    message = json.loads(queue.waiting[0])
    queue.waiting = [json.dumps({**message, "answers": {str(question): 99}}).encode()]
    assert await queue.consume() == ["The answers could not be saved"]
    assert await saved(checkin["id"]) == (0, 0)
    assert await queue_state.pending(checkin["id"]) == set()
    assert (await page(client, checkin, h))["rejected"] == ["The answers could not be saved"]
