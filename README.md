## Cka esht e kryme deri tash: 

### Working in the real app

- **Accounts:** register, log in, log out, hashed passwords and a limit on failed logins
- **Roles:** teacher and admin, each with their own pages
- **Admin setup:** the admin account is created at startup, with no default password
- **Database:** all the planned tables exist, with rules that reject invalid data
- **Question bank:** 24 PISA questions with their answer options, 12 of them marked for the ready-made check-in
- **PISA import:** Spark checks 755,721 students, calculates the world and Kosovo shares and loads them into PostgreSQL in about 41 seconds
- **Import checks:** bad rows are rejected with a reason, every run saves a report, and the import stops if the maths results don't match the published ones
- **Error test file:** 12 made-up students, 4 with deliberate errors, to show rejection in the demo
- **Kafka:** students' answers go through a topic, and a consumer checks and saves them
- **Docker:** the API, the consumer, Kafka, PostgreSQL, Redis and the import all run in containers
- **Tests:** backend tests (51 passing, 2 skipped)
- **Kubernetes:** manifests and a script that deploys the whole system to a local cluster
- **CI/CD:** GitHub Actions builds, tests, deploys to a new cluster and checks it
- **Teacher pages:** classes, check-ins, live results, report, "What if", action plans, follow-up questions and help requests
- **Student pages:** the survey, the follow-up question and asking for help
- **Admin pages:** users, question bank and import reports

The report compares with the world and Kosovo only after the PISA import has run (see `backend/data/README.md`).

### Demo only (simulated in the browser, not connected to the backend)

- **Replay:** replaying a real PISA school, and made-up answers

## Per me run: 

```bash
cd frontend
npm install
npm run demo   # demo, no backend needed
npm run dev    # real app, needs the backend: cd backend && docker compose up --build
```

Everything in Docker, then open <http://localhost:8080> (needs `backend/.env`, see `backend/.env.example`):

```bash
cd backend && docker compose up --build
```

On Kubernetes (needs Docker, `kind` and `kubectl`):

```bash
sh k8s/deploy.sh
kubectl port-forward service/frontend 8080:8080
python3 scripts/smoke_test.py http://localhost:8080   # in another terminal
kind delete cluster --name class-checkin               # when finished
```

The API (2 copies), consumer (3, one per Kafka partition) and frontend (2) can be scaled. PostgreSQL, Kafka and Redis run as one copy each, so they are single points of failure.

| Directory | Contents |
|---|---|
| `backend/` | FastAPI + PostgreSQL + Redis + Kafka API and consumer |
| `frontend/` | React + TypeScript + Vite client |
| `k8s/` | Kubernetes manifests and deploy script |
| `.github/workflows/` | CI/CD |
| `scripts/` | Smoke test and test settings |
