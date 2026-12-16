# MediTriage AI

**A hospital emergency workflow and patient triage management portfolio project.** It combines a React dashboard, FastAPI REST service, SQLAlchemy data model, staff authentication, patient and visit records, vital signs, queue assignments, clinician notes, audit events, and an explainable rules based decision support demo.

> **Clinical safety:** This is an educational portfolio demonstration, not a medical device or clinical protocol. The rules in `backend/app/data/triage_rules.json` are illustrative examples and have not been validated by healthcare professionals. The system does not diagnose, prescribe, automatically discharge or downgrade a case, or tell anyone that it is safe to wait. A qualified clinician makes every clinical decision. Use synthetic records only.

## Problem and objectives

Emergency teams need a shared view of arrivals, symptoms, vital signs, assignments, and consultation status. MediTriage demonstrates how a student can build that workflow end to end while applying role based access, relational modeling, input validation, audit logging, and clear limits around AI assisted decision support.

## Features

- JWT staff login, Argon2 password hashing, role checked routes, and administrator created staff accounts. There is no public staff registration endpoint.
- Roles for administrator, doctor, receptionist, and triage nurse, with separate patient record permissions.
- Patient registration, search, edits, patient codes, and chronological visit history.
- Emergency registration, a live queue, staff assignments, case status transitions, vital sign history, and doctor notes.
- A configurable JSON rules file that explains each symptom or observation that triggered a review flag. The ruleset is explicitly illustrative and has no clinical validation claim.
- Database backed dashboard cards, priority counts, rolling 30 day reports, defined waiting time, and aggregate CSV export.
- Audit events for sensitive staff and care workflow changes; administrators can view recent events.
- Responsive React UI, loading and error states, and a MySQL 8 Docker Compose setup. SQLite is available for a low setup local demo.
- Synthetic sample patients are created on first run when the database is empty.

## Technology and architecture

| Layer | Technology |
| --- | --- |
| Frontend | React 19, JavaScript, Vite, Tailwind CSS, Recharts, Axios, React Router |
| API | Python 3.14, FastAPI, Pydantic, JWT, Argon2 |
| Persistence | SQLAlchemy 2, Alembic, MySQL 8 (PyMySQL); SQLite for the local quick start and tests |
| Delivery | Git, Docker, Docker Compose |

```mermaid
flowchart LR
  Staff[Hospital staff] --> UI[React + Vite UI]
  UI -->|JWT REST requests| API[FastAPI routers]
  API --> Auth[Role checks + audit events]
  API --> Services[Triage + analytics services]
  API --> ORM[SQLAlchemy models]
  ORM --> DB[(MySQL 8 or SQLite)]
```

## Data model

The initial Alembic revision creates `users`, `departments`, `patients`, `emergency_visits`, `vital_signs`, `triage_assessments`, `clinical_notes`, and `audit_logs`. Foreign keys link staff, departments, patient visits, observations, assessments, notes, and audit actors. Frequently searched identifiers and queue fields are indexed; staff email, department names, patient codes, and visit codes are unique.

## Project structure

```text
backend/
  app/                FastAPI app, routers, ORM, schemas, security and services
  migrations/         Alembic environment and initial schema revision
  tests/              API workflow and triage engine tests
frontend/
  src/components/     Shared navigation and UI primitives
  src/context/        Session authentication state
  src/pages/           Dashboard, queue, patient, doctor, staff and report screens
  src/services/        Axios API client
docker-compose.yml    MySQL 8, API and frontend for local containers
```

## Run locally on Windows PowerShell

### 1. Start the API with SQLite

```powershell
Set-Location C:\Users\ashis\MediTriage-AI\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
$env:DISABLE_SQLALCHEMY_CEXT = '1'
.\.venv\Scripts\python.exe -m pip install --no-binary=sqlalchemy -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The API starts at `http://localhost:8000`; Swagger UI is at `http://localhost:8000/docs`. Tables and demo records are also initialized safely on first API startup. Edit `backend\.env` to change the demo administrator password or provide a new long random `JWT_SECRET` before sharing the app. When setting MySQL passwords through Docker Compose, use URL safe values or encode special characters in the `DATABASE_URL`.

### 2. Start the frontend

Open a second PowerShell terminal:

```powershell
Set-Location C:\Users\ashis\MediTriage-AI\frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173`. The UI holds the expiring access token in memory, so a browser refresh returns to the login page.

### Demo login

- Email: `admin@meditriage.local`
- Password: `ChangeMe-Local-Demo-2026!`

This is a local demo credential only. Change it in `backend\.env` before sharing or exposing the app. The administrator can add doctors, nurses, receptionists, and departments from **Staff & access**.

## MySQL 8 with Docker Compose

From the project root, copy `.env.example` to `.env`, replace every placeholder with local development secrets, and start the stack:

```powershell
Set-Location C:\Users\ashis\MediTriage-AI
Copy-Item .env.example .env
# Edit .env; set distinct strong local passwords and JWT_SECRET.
docker compose up --build
```

Frontend: `http://localhost:5173` · API docs: `http://localhost:8000/docs`. Docker Compose persists MySQL in a named volume. `docker compose down -v` removes that database volume and its contents.

## API overview

All routes are under `/api` unless noted. Swagger describes schemas and response codes.

| Area | Routes |
| --- | --- |
| Auth | `POST /auth/login`, `GET /auth/me` |
| Users / departments / audit | `GET, POST /users`, `GET /users/doctors`, `PATCH /users/{id}/active`, `GET, POST /users/departments`, `GET /users/audit` |
| Patients | `GET, POST /patients`, `GET, PUT /patients/{id}`, `GET /patients/{id}/history` |
| Emergency workflow | `POST /emergency`, `GET /emergency/queue`, `GET /emergency/{id}`, `POST /emergency/{id}/vitals`, `POST /emergency/{id}/assess`, `POST /emergency/{id}/assign`, `PATCH /emergency/{id}/status`, `POST /emergency/{id}/notes` |
| Dashboard / reports | `GET /dashboard`, `GET /reports`, `GET /reports/export.csv` |

The waiting time report is the average number of minutes between a visit's arrival and its first saved triage assessment, among visits that have an assessment. Aggregate reports do not include patient identifiers.

## Triage rules and audit notes

`backend/app/data/triage_rules.json` contains demo symptom phrases and configurable review thresholds. To point the API at another JSON rules file, set `TRIAGE_RULESET_PATH` in `backend\.env`. Rules should remain labeled illustrative until qualified clinicians validate an appropriate local protocol. A rules output is stored with its flags and triggering observations so staff can inspect why it appeared.

Sensitive workflow operations create audit rows. Administrators can inspect the latest rows in **System settings**. The sample app does not claim regulatory compliance or suitability for production patient data.

## Testing

```powershell
Set-Location C:\Users\ashis\MediTriage-AI\backend
.\.venv\Scripts\python.exe -m pytest -q
```

Tests cover login, unauthenticated access, staff access boundaries, patient and visit creation, vital validation, triage flags, queue ordering, doctor assignment and notes, history access, department creation, and report export.

## Screenshots

Add screenshots here after running the local demo (dashboard, emergency queue, patient history, and analytics are useful portfolio captures).

## Resume framing

> Built MediTriage AI, a full stack emergency workflow platform with React, FastAPI, SQLAlchemy, and MySQL; implemented JWT and role based access, normalized patient and visit records, auditable staff workflows, configurable explainable triage flags, and database backed operational analytics.

For an interview, show the API role checks, explain the triage rule boundaries, walk through one emergency visit from registration to doctor review, and describe how you tested the workflow.

## Future enhancements

- Clinical review and versioning workflow for institution approved rules.
- Alembic migration generation for future schema changes and backup / restore operations.
- Rate limiting, password reset with verified staff identity, and production key rotation.
- Additional browser level tests and accessibility review with assistive technology.
- Real deployment hardening only after security, privacy, and clinical governance review.
