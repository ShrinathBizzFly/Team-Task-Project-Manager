# Teamspace · Team Task & Project Manager

A role-based workspace for planning projects, assigning tasks, and tracking delivery. The dashboard uses the requested charcoal, warm ivory, soft yellow, green, and peach palette.

## Features

- JWT sign-in, protected routes, and separate Admin, Manager, and Employee navigation.
- Public TeamFlow landing page and login, with Manager/Employee accounts created by Admins or the development seed.
- Role-aware dashboards with live counts, project completion, overdue work, and recent activity.
- User management, explicit team-to-project assignment, project/team membership, task assignment, filtering, search, and pagination.
- Employees can view their assigned work and update only its status.
- In-app notifications with recipient-scoped inboxes, unread counts, read controls, and deadline reminders.
- Confirmation before deleting projects, tasks, or deactivating users; deactivation preserves history.

## Stack

- React 18, Vite, React Router, Axios, Lucide React
- FastAPI, Pydantic, SQLAlchemy 2, Alembic, PostgreSQL
- JWT bearer authentication and bcrypt password hashing

## Run locally

Prerequisites: Python 3.11+, Node 20+, and PostgreSQL 14+.

1. Create a PostgreSQL database named `team_tasks` (for example, `CREATE DATABASE team_tasks;`).
2. In `backend`, create and activate a virtual environment, then run `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and set `DATABASE_URL` and a long random `SECRET_KEY`.
4. For an existing database with schema revisions, run `alembic upgrade head` from `backend`. Empty development databases are bootstrapped at API startup.
5. For a demo workspace, run `python -m scripts.seed_demo` from `backend`; it creates the demo administrator along with the users and workspace data below. For a non-demo installation, create the first administrator with `python -m scripts.create_admin` instead.
6. Start the API from `backend` with `uvicorn app.main:app --reload`. Swagger docs are at `http://localhost:8000/docs`.
7. In `frontend`, run `npm install`, copy `.env.example` to `.env`, then run `npm run dev`.

The API calls SQLAlchemy `create_all` at startup as a bootstrap for empty development databases. Alembic revisions track the schema and should be applied after changes.

Notifications are stored per recipient. The API exposes `GET /api/v1/notifications` with `state`, `offset`, `limit`, and `order` parameters, plus unread count, read/unread, read-all, and delete operations. The API process scans PostgreSQL deadlines immediately and every five minutes by default; a PostgreSQL advisory transaction lock and unique dedupe keys prevent duplicate deadline notifications across workers. Configure `NOTIFICATIONS_SCHEDULER_ENABLED`, `NOTIFICATION_SCAN_INTERVAL_SECONDS`, and `NOTIFICATION_DEADLINE_SOON_DAYS` in `backend/.env` to adjust this behavior. The scanner is disabled automatically for SQLite.

## Local demo data

Run `python -m scripts.seed_demo` from `backend`. It fills the local PostgreSQL database with 11 demo accounts, 4 teams, 6 projects, 36 tasks, memberships, and linked recent activity. Dates are relative to the day the seed runs. Tasks use To Do, In Progress, and Done states; four unfinished tasks are overdue. Progress and dashboard data are calculated from database rows through the normal APIs. Run `python -m scripts.check_demo` to verify logins, role-scoped API results, memberships, chart counts, project progress, and overdue calculations.

These predictable credentials are only for a local development database. Do not use them in production. Existing demo accounts are reused only when their role, active status, and password match the documented demo account; the seed leaves their account fields and password hash unchanged. If a matching email has a conflicting role, status, or password, the run aborts and preserves the database. New demo accounts receive a hash from the existing password-hashing context and are tracked; seeded workspace records are tracked as well. Seed-managed projects, teams, tasks, memberships, and activity are updated in place on reruns; an untracked record with a conflicting project, team, or task identity causes the transaction to abort rather than overwrite it.

| Role | Name | Email | Password |
|---|---|---|---|
| Admin | System Admin | `admin@taskmanager.com` | `Admin@123` |
| Manager | Rahul Sharma | `rahul.manager@taskmanager.com` | `Manager@123` |
| Manager | Priya Deshmukh | `priya.manager@taskmanager.com` | `Manager@123` |
| Employee | Amit Patil | `amit.employee@taskmanager.com` | `Employee@123` |
| Employee | Sneha Kulkarni | `sneha.employee@taskmanager.com` | `Employee@123` |
| Employee | Neha Joshi | `neha.employee@taskmanager.com` | `Employee@123` |
| Employee | Akash Verma | `akash.employee@taskmanager.com` | `Employee@123` |
| Employee | Rohan Mehta | `rohan.employee@taskmanager.com` | `Employee@123` |
| Employee | Pooja Shah | `pooja.employee@taskmanager.com` | `Employee@123` |
| Employee | Karan Singh | `karan.employee@taskmanager.com` | `Employee@123` |
| Employee | Anjali Gupta | `anjali.employee@taskmanager.com` | `Employee@123` |

Demo projects: Food Waste Management, Employee Management System, E-Commerce Website, Task Management Application, Hospital Management System, and Student Learning Portal. Demo teams: Web Development, Backend Development, UI/UX Design, and QA & Testing. Projects use dates relative to the day the seed runs.

To optionally remove records created and tracked by the full demo seed, run `python -m scripts.cleanup_demo`. It preserves reused, pre-existing demo accounts and any tracked records linked to untracked workspace data; it also protects the only active administrator. Cleanup never runs automatically.

## Main routes

- Public landing page: `/` (also `/home`)
- Login: `/login`
- Admin: `/admin/dashboard`, `/admin/users`, `/admin/projects`, `/admin/tasks`, `/admin/team`, `/admin/profile`, `/admin/notifications`
- Manager: `/manager/dashboard`, `/manager/projects`, `/manager/tasks`, `/manager/team`, `/manager/profile`, `/manager/notifications`
- Employee: `/employee/dashboard`, `/employee/tasks`, `/employee/projects`, `/employee/profile`, `/employee/notifications`

The frontend persists access tokens in browser local storage. Use HTTPS in deployed environments and rotate the development secret before deployment. For a non-demo installation, create an administrator interactively with `python -m scripts.create_admin`; predictable demo credentials are documented above for local development only.

## Project structure

```text
backend/      FastAPI application, SQLAlchemy models, endpoints, scripts, Alembic
frontend/     React/Vite app, API client, pages, shared styles
docs/         API reference and role permissions
```

## Current scope

Working flows include login/current-user, role-checked user creation/editing/deactivation, project and member CRUD, task creation/editing/deletion/status updates, team and member CRUD, profile/password updates, role-scoped activity, and live dashboard totals. The manager and employee access checks are enforced by the API. PostgreSQL is the configured default database; local SQLite is only used by automated tests.

Run backend checks with `python -m pip install -r requirements-dev.txt` and `python -m pytest` from the `backend` folder. To smoke-test the configured PostgreSQL database and the login/project/task/status API flow, run `python -m scripts.smoke_postgres` from `backend` (it removes its temporary records). Build the frontend with `npm run build` from `frontend`.

## Troubleshooting

- If the API cannot connect, check that PostgreSQL is running, `team_tasks` exists, and `DATABASE_URL` credentials match your local server.
- If the browser reports a network or CORS error, confirm the API is on port 8000 and `CORS_ORIGINS` includes the Vite origin (`http://localhost:5173` or `http://127.0.0.1:5173`).
- If sign-in fails, create an Admin with `python -m scripts.create_admin` or run the demo seed and use one of the local demo accounts listed above.
- If a schema change is missing, run `alembic upgrade head` from `backend`.
