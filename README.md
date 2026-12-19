# Class Check-in

Teachers run a 2-minute anonymous survey with their class and compare the answers with real PISA 2025 data from about 750,000 students in 90 countries and economies.

## Progress so far

### Working in the real app

- **Accounts:** register, log in, log out, hashed passwords and a limit on failed logins
- **Roles:** teacher and admin, and only admins can list users
- **Admin setup:** the admin account is created at startup, with no default password
- **Database:** all the planned tables exist, with rules that reject invalid data
- **Question bank:** 24 PISA questions with their answer options, 12 of them marked for the ready-made check-in
- **PISA import:** Spark checks 755,721 students, calculates the world and Kosovo shares and loads them into PostgreSQL in about 41 seconds
- **Import checks:** bad rows are rejected with a reason, every run saves a report, and the import stops if the maths results don't match the published ones
- **Error test file:** 12 made-up students, 4 with deliberate errors, to show rejection in the demo
- **Docker:** the API, PostgreSQL, Redis and the import all run in containers
- **Tests:** 24 backend tests, all passing

### Demo only (simulated in the browser, not connected to the backend)

- **Teacher pages:** classes, check-ins, live results, report, "What if", action plans, follow-up questions and help requests
- **Student pages:** the survey, the follow-up question and asking for help
- **Admin pages:** users, question bank and import reports

## Try the demo

```bash
cd frontend
npm install
npm run demo
```

The demo runs in the browser without a backend. The comparison numbers are real PISA 2025 data. Kafka and the consumer are simulated. Open the student link in a second tab of the same browser: the two tabs share their data, but a phone or another browser does not.


| Directory | Contents |
|---|---|
| `backend/` | FastAPI + PostgreSQL + Redis API (see `backend/README.md`) |
| `frontend/` | React + TypeScript + Vite client |

- [FEATURES.md](FEATURES.md): the idea, the data and each feature
- [PLAN.md](PLAN.md): architecture, steps and timeline
