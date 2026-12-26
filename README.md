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
- **Docker:** the API, PostgreSQL, Redis and the import all run in containers
- **Tests:** backend tests (40 passing, 2 skipped)
- **Teacher pages:** classes, check-ins, action plans and help requests
- **Student pages:** the survey and asking for help
- **Admin pages:** users, question bank and import reports

### Demo only (simulated in the browser, not connected to the backend)

- **Teacher pages:** live results, report, "What if" and follow-up questions, plus the replay controls

## Per me run: 

```bash
cd frontend
npm install
npm run demo   # demo, no backend needed
npm run dev    # real app, needs the backend: cd backend && docker compose up
```

| Directory | Contents |
|---|---|
| `backend/` | FastAPI + PostgreSQL + Redis API |
| `frontend/` | React + TypeScript + Vite client |
