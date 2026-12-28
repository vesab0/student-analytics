"""Many students send at the same moment: python3 scripts/load_test.py http://localhost:8080

Prints how long the API takes to accept an answer and how long until all are saved.
With --pause the answers are queued while the consumer is stopped, so only saving is timed.
It leaves test teachers and classes behind, so do not run it against real data.
Start the system with a higher limit first: PUBLIC_MAX_REQUESTS=100000 docker compose up -d
"""

import argparse
import json
import secrets
import statistics
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen

args = argparse.ArgumentParser(description=__doc__)
args.add_argument("url", nargs="?", default="http://localhost:8080")
args.add_argument("--checkins", type=int, default=6, help="classes; each check-in goes to one Kafka partition")
args.add_argument("--students", type=int, default=40, help="per class, 5 to 60")
args.add_argument("--at-once", type=int, default=50, help="requests in flight together")
args.add_argument("--pause", action="store_true", help="wait for Enter before timing the saving")
args = args.parse_args()
BASE = args.url.rstrip("/")


def call(path, body=None, token=None, method=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None if body is None else json.dumps(body).encode()
    with urlopen(Request(f"{BASE}/api{path}", data=data, headers=headers, method=method), timeout=60) as response:
        text = response.read()
    return json.loads(text) if text else None


def setup():
    email, password = f"load-{uuid.uuid4().hex}@example.com", secrets.token_urlsafe(16)
    call("/auth/register", {"email": email, "password": password})
    token = call("/auth/login", {"email": email, "password": password})["access_token"]
    questions = [q["id"] for q in call("/teacher/questions", token=token)][:12]
    checkins = []
    for n in range(args.checkins):
        room = call("/teacher/classes", {"name": f"Load {n}", "size": args.students}, token)
        body = {"title": f"Load {n}", "class_id": room["id"], "question_ids": questions}
        checkin = call("/teacher/checkins", body, token)
        call(f"/teacher/checkins/{checkin['id']}/open", token=token, method="POST")
        survey = call(f"/public/survey/{checkin['public_token']}")
        answers = {q["id"]: q["options"][0]["code"] for q in survey["questions"]}
        checkins.append((checkin["id"], checkin["public_token"], answers))
    return token, checkins


def send(job):
    _, public_token, answers = job
    start = time.perf_counter()
    try:
        call(f"/public/survey/{public_token}/answers", {"id": str(uuid.uuid4()), "answers": answers})
    except OSError as error:
        return None, str(error)
    return time.perf_counter() - start, None


def saved(token, checkins):
    return sum(call(f"/teacher/checkins/{c[0]}/report", token=token)["received"] for c in checkins)


def main():
    token, checkins = setup()
    jobs = [c for c in checkins for _ in range(args.students)]
    started = time.perf_counter()
    with ThreadPoolExecutor(args.at_once) as pool:
        results = list(pool.map(send, jobs))
    sending = time.perf_counter() - started
    times = sorted(t for t, _ in results if t is not None)
    errors = [e for _, e in results if e]
    print(f"Sent {len(jobs)} answers, {args.at_once} at once, in {sending:.2f} s; {len(errors)} failed")
    if errors:
        print("First error:", errors[0])
    if not times:
        return
    p95 = times[int(0.95 * (len(times) - 1))]
    print(f"Accepted in: median {1000 * statistics.median(times):.0f} ms, 95% {1000 * p95:.0f} ms, "
          f"slowest {1000 * times[-1]:.0f} ms")

    if args.pause:
        input(f"{saved(token, checkins)} saved so far. Start the consumer(s), then press Enter. ")
    started, first, before = time.perf_counter(), None, saved(token, checkins)
    while True:
        done = saved(token, checkins)
        now = time.perf_counter()
        if done > before and first is None:
            first = (now, done)
        if done >= len(times):
            break
        if now - started > 300:
            raise SystemExit(f"Only {done} of {len(times)} saved after 5 minutes")
        time.sleep(0.1)
    if args.pause and first and done > first[1]:
        print(f"Saving: {(done - first[1]) / (now - first[0]):.0f} answers per second")
    elif not args.pause:
        print(f"All {done} saved {sending + now - started:.2f} s after the first was sent")


if __name__ == "__main__":
    main()
