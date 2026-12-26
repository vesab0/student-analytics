"""Checks a running system from the outside: python3 scripts/smoke_test.py http://localhost:8080

It goes through the frontend, the API, Kafka, the consumer and the database. Needs no extra libraries.
It leaves a test teacher and class behind, so do not run it against real data.
"""

import json
import secrets
import sys
import time
import uuid
from urllib.request import Request, urlopen

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8080"


def call(path, body=None, token=None, method=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None if body is None else json.dumps(body).encode()
    with urlopen(Request(f"{BASE}/api{path}", data=data, headers=headers, method=method), timeout=30) as response:
        text = response.read()
    return json.loads(text) if text else None


def main():
    with urlopen(f"{BASE}/login", timeout=30) as response:
        assert b'id="root"' in response.read(), "the frontend did not return the app"
    assert call("/health")["status"] == "ok"

    email, password = f"smoke-{uuid.uuid4().hex}@example.com", secrets.token_urlsafe(16)
    call("/auth/register", {"email": email, "password": password})
    token = call("/auth/login", {"email": email, "password": password})["access_token"]
    room = call("/teacher/classes", {"name": "Smoke test", "size": 5}, token)
    questions = [q["id"] for q in call("/teacher/questions", token=token)][:10]
    checkin = call(
        "/teacher/checkins", {"title": "Smoke test", "class_id": room["id"], "question_ids": questions}, token
    )
    call(f"/teacher/checkins/{checkin['id']}/open", token=token, method="POST")

    survey = call(f"/public/survey/{checkin['public_token']}")
    answers = {q["id"]: q["options"][0]["code"] for q in survey["questions"]}
    call(f"/public/survey/{checkin['public_token']}/answers", {"id": str(uuid.uuid4()), "answers": answers})

    for _ in range(60):
        state = call(f"/teacher/checkins/{checkin['id']}/report", token=token)
        if state["received"] == 1:
            print("OK: an answer went through the queue and was saved")
            return
        time.sleep(1)
    sys.exit(f"The answer was not saved: {state}")


if __name__ == "__main__":
    main()
