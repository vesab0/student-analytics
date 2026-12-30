import uuid

import pytest
from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.models import Benchmark, ImportRun, Question
from tests.test_public import send
from tests.test_teacher import client, make_class, teacher  # noqa: F401


@pytest.fixture
async def benchmarks():
    async with SessionLocal() as db:
        run = ImportRun(label="made-up shares", status="done")
        db.add(run)
        await db.flush()
        for q in (await db.scalars(select(Question))).all():
            db.add_all(
                Benchmark(
                    import_run_id=run.id, population=population, question_id=q.id,
                    option_code=o.code, share=100 / len(q.options), answers=100,
                )
                for population in ("world", "kosovo")
                for o in q.options
            )
        await db.commit()
    yield
    async with SessionLocal() as db:
        await db.execute(delete(ImportRun).where(ImportRun.id == run.id))
        await db.commit()


async def open_checkin(client, h, room_id):  # noqa: F811
    bank = (await client.get("/teacher/questions", headers=h)).json()
    ids = [q["id"] for q in bank if q["in_template"]]
    body = {"title": uuid.uuid4().hex[:8], "class_id": room_id, "question_ids": ids}
    r = await client.post("/teacher/checkins", json=body, headers=h)
    assert r.status_code == 201, r.text
    checkin = r.json()
    assert (await client.post(f"/teacher/checkins/{checkin['id']}/open", headers=h)).status_code == 200
    return checkin


async def answer(client, checkin, students, last_option=False):  # noqa: F811
    survey = (await client.get(f"/public/survey/{checkin['public_token']}")).json()
    answers = {q["id"]: q["options"][-1 if last_option else 0]["code"] for q in survey["questions"]}
    for _ in range(students):
        assert (await send(client, checkin["public_token"], answers)).status_code == 202


async def get_report(client, h, checkin):  # noqa: F811
    r = await client.get(f"/teacher/checkins/{checkin['id']}/report", headers=h)
    assert r.status_code == 200, r.text
    return r.json()


async def test_report_is_hidden_until_five_answer(client, teacher, benchmarks):  # noqa: F811
    room = await make_class(client, teacher)
    checkin = await open_checkin(client, teacher, room["id"])
    await answer(client, checkin, 4)
    found = await get_report(client, teacher, checkin)
    assert (found["received"], found["report"], found["unavailable"]) == (4, None, None)

    await answer(client, checkin, 1)
    report = (await get_report(client, teacher, checkin))["report"]
    assert len(report["results"]) == len(checkin["question_ids"])
    first = report["results"][0]
    assert first["share"] == 0 and first["answered"] == 5 and first["options"][0]["count"] == 5
    assert first["world"] == pytest.approx(75) and first["verdict"] == "better"
    assert 0 <= report["risk"]["share"] <= 100
    assert sum(p["share"] for p in report["profiles"]) == pytest.approx(100)


async def test_report_compares_with_the_earlier_checkin_and_tracks_a_goal(client, teacher, benchmarks):  # noqa: F811
    room = await make_class(client, teacher)
    before = await open_checkin(client, teacher, room["id"])
    await answer(client, before, 5, last_option=True)
    plan = {"text": "Talk about it", "question_id": before["question_ids"][0], "goal": 20, "due_date": "2027-01-15"}
    r = await client.post(f"/teacher/checkins/{before['id']}/plans", json=plan, headers=teacher)
    assert r.status_code == 201, r.text

    after = await open_checkin(client, teacher, room["id"])
    await answer(client, after, 5)
    report = (await get_report(client, teacher, after))["report"]
    assert report["previous_title"] == before["title"] and report["results"][0]["previous"] == 100

    listed = (await client.get(f"/teacher/checkins/{before['id']}/plans", headers=teacher)).json()
    assert listed[0]["progress"] == {
        "start": 100, "latest": {"title": after["title"], "pct": 0, "reached": True, "unsure": False},
    }


async def test_what_if_lowers_the_estimate(client, teacher, benchmarks):  # noqa: F811
    room = await make_class(client, teacher)
    checkin = await open_checkin(client, teacher, room["id"])
    await answer(client, checkin, 5, last_option=True)
    url = f"/teacher/checkins/{checkin['id']}/what-if"
    same = (await client.post(url, json={"targets": {}}, headers=teacher)).json()
    assert same["now"] == same["then"]
    better = (await client.post(url, json={"targets": {"skipping": 0}}, headers=teacher)).json()
    assert better["then"] < better["now"]


async def test_follow_up_counts_stay_hidden_until_five(client, teacher):  # noqa: F811
    room = await make_class(client, teacher)
    checkin = await open_checkin(client, teacher, room["id"])
    url = f"/teacher/checkins/{checkin['id']}/follow-ups"
    r = await client.post(url, json={"focus": "phones", "ask": "Phones?"}, headers=teacher)
    assert r.status_code == 201, r.text
    assert (await client.post(url, json={"focus": "phones", "ask": "Again?"}, headers=teacher)).status_code == 409
    info = r.json()["follow_up"]
    assert info["token"] == checkin["public_token"]

    for number in range(5):
        assert (await client.get(url, headers=teacher)).json()[0]["results"] is None
        sent = await client.post(
            f"/public/follow-up/{info['token']}/answers",
            json={"id": str(uuid.uuid4()), "answers": {str(info["id"]): f"Boring {number}"}},
        )
        assert sent.status_code == 204
    results = (await client.get(url, headers=teacher)).json()[0]["results"]
    assert sorted(results) == [f"Boring {n}" for n in range(5)]

    edit = f"/teacher/follow-ups/{info['id']}"
    changed = await client.put(edit, json={"ask": "Phones?", "suggestions": [" Boring ", "", "Boring"]}, headers=teacher)
    assert changed.json()["follow_up"]["suggestions"] == ["Boring"]
    assert (await client.put(edit, json={"ask": "Something new?"}, headers=teacher)).status_code == 409

    own = await client.post(url, json={"ask": "What should we change?"}, headers=teacher)
    assert own.status_code == 201 and own.json()["follow_up"]["focus"] is None
    own_url = f"/teacher/follow-ups/{own.json()['follow_up']['id']}"
    reworded = await client.put(own_url, json={"ask": "What would you change?"}, headers=teacher)
    assert reworded.json()["follow_up"]["ask"] == "What would you change?"
    assert (await client.put(own_url, json={"ask": "  "}, headers=teacher)).status_code == 422
    assert (await client.delete(own_url, headers=teacher)).status_code == 204

    closed = await client.post(f"/teacher/follow-ups/{info['id']}/close", headers=teacher)
    assert closed.json()["follow_up"]["status"] == "closed"
    assert (await client.delete(f"/teacher/follow-ups/{info['id']}", headers=teacher)).status_code == 204
    assert (await client.get(url, headers=teacher)).json() == []


async def test_reports_are_private_to_their_teacher(client, teacher):  # noqa: F811
    room = await make_class(client, teacher)
    checkin = await open_checkin(client, teacher, room["id"])
    from tests.test_auth import register_and_login

    _, token = await register_and_login(client)
    other = {"Authorization": f"Bearer {token}"}
    base = f"/teacher/checkins/{checkin['id']}"
    for path in ("report", "follow-ups"):
        assert (await client.get(f"{base}/{path}", headers=other)).status_code == 404
    assert (await client.post(f"{base}/what-if", json={"targets": {}}, headers=other)).status_code == 404


async def test_cached_report_updates_with_new_answers(client, teacher, benchmarks):  # noqa: F811
    room = await make_class(client, teacher)
    checkin = await open_checkin(client, teacher, room["id"])
    await answer(client, checkin, 5)
    first = await get_report(client, teacher, checkin)
    assert await get_report(client, teacher, checkin) == first

    await answer(client, checkin, 1, last_option=True)
    later = await get_report(client, teacher, checkin)
    assert later["received"] == 6 and later["report"]["results"][0]["answered"] == 6
