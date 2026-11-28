# Teamspace · Team Task & Project Manager

A role-based workspace for planning projects, assigning tasks, and tracking delivery. The dashboard uses the requested charcoal, warm ivory, soft yellow, green, and peach palette.

## Features

- JWT sign-in, protected routes, and separate Admin, Manager, and Employee navigation.
- Public TeamFlow landing page and login, with Manager/Employee accounts created by Admins or the development seed.
- Role-aware dashboards with live counts, project completion, overdue work, and recent activity.
- User management, explicit team-to-project assignment, project/team membership, task assignment, filtering, search, and pagination.
- Employees can view their assigned work and update only its status.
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
4. Run database migrations from `backend` with `alembic upgrade head`.
5. Create the initial administrator with `python -m scripts.create_admin` (the script prompts securely for the first admin credentials).
6. Optionally populate the local PostgreSQL database with the demo dataset using `python -m scripts.seed_demo` from `backend` (credentials are listed below).
7. Start the API from `backend` with `uvicorn app.main:app --reload`. Swagger docs are at `http://localhost:8000/docs`.
8. In `frontend`, run `npm install`, copy `.env.example` to `.env`, then run `npm run dev`.

The API calls SQLAlchemy `create_all` at startup as a bootstrap for empty development databases. Alembic revisions track the schema and should be applied after changes.

## Local demo data

After migrations (`alembic upgrade head`), run `python -m scripts.seed_demo` from `backend`. The seed synchronizes 11 demo accounts, 4 teams, 6 projects, 36 tasks, project/team memberships, and recent project/task activity into PostgreSQL. Tasks include To Do, In Progress, and Done states; four unfinished tasks have due dates before today so they appear as overdue. Progress and dashboard data are calculated from database rows through the normal APIs. Verify the role-scoped API data with `python -m scripts.check_demo`.

These predictable credentials are only for a local development database. Do not use them in production; change them or remove the demo accounts before deployment. Running the seed again updates only seed-managed demo records and does not reset the database. If one of the demo emails already belongs to an untracked account, the seed stops and preserves it.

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

To optionally remove demo rows that are still unambiguously tracked and have no links to untracked workspace data, run `python -m scripts.cleanup_demo`. The cleanup reports anything it preserved, including the only active administrator, rather than deleting it. Unrelated users, projects, tasks, and memberships are not reset.

## Main routes

- Public landing page: `/` (also `/home`)
- Login: `/login`
- Admin: `/admin/dashboard`, `/admin/users`, `/admin/projects`, `/admin/tasks`, `/admin/team`, `/admin/profile`
- Manager: `/manager/dashboard`, `/manager/projects`, `/manager/tasks`, `/manager/team`, `/manager/profile`
- Employee: `/employee/dashboard`, `/employee/tasks`, `/employee/projects`, `/employee/profile`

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
- If the browser reports a network or CORS error, confirm the API is on port 8000 and `CORS_ORIGINS` includes the Vite origin (`http://localhost:5173`).
- If sign-in fails, create an Admin with `python -m scripts.create_admin` or run the demo seed and use one of the local demo accounts listed above.
- If a schema change is missing, run `alembic upgrade head` from `backend`.
