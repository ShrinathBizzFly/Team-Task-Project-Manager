# API reference

Base URL: `http://localhost:8000/api/v1` · Interactive reference: `/docs`

Send `Authorization: Bearer <access_token>` after `POST /auth/login`.

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/`, `/api/v1` | Public | API status and links to docs/health |
| POST | `/auth/login` | Public | Validate email/password; return JWT and current user |
| POST | `/auth/logout` | Signed in | Client ends the bearer-token session |
| GET | `/auth/me` | Signed in | Current user |
| GET, POST | `/users` | Admin (read also manager, limited to employees) | List/search users; create user |
| GET | `/users/{id}` | Admin, self, or authorized manager | Read user details |
| PUT, PATCH | `/users/{id}`, `/users/{id}/status` | Admin | Edit user; activate/deactivate |
| DELETE | `/users/{id}` | Admin | Soft-deactivate account to retain historical relations |
| GET, POST | `/projects` | Signed in / admin or manager | List authorized projects; create project |
| GET, PUT, DELETE | `/projects/{id}` | authorized / admin or owner | Project detail, update, delete (delete admin-only) |
| GET, POST | `/projects/{id}/members` | Authorized / admin or owner | List and add project members |
| DELETE | `/projects/{id}/members/{user_id}` | Admin or owner | Remove member when they have no project tasks |
| GET, POST | `/tasks` | Signed in / admin or manager | List assigned or authorized tasks; create task |
| GET, PUT, PATCH, DELETE | `/tasks/{id}` | assigned/authorized | View, update status; full edit/delete for managers/admins |
| GET, POST | `/teams` | Signed in / admin or manager | List and create teams |
| GET | `/teams/{id}` | Admin or owning manager | View team, members, and project summary |
| PUT, DELETE | `/teams/{id}` | Admin or team manager | Edit team and membership; delete team |
| POST, DELETE | `/teams/{id}/members[/user_id]` | Admin or team manager | Add or remove a team member |
| GET | `/dashboard/summary` | Signed in | Role-filtered live task and project metrics |
| GET, PUT | `/profile` | Signed in | Read/update own profile |
| PATCH | `/profile/password` | Signed in | Change own password after current-password check |
| GET | `/activity` | Signed in | Recent role-filtered activity |

`GET /dashboard/summary` returns role-scoped task/project totals, status counts, overdue and upcoming tasks, per-project completion, recent activity, and overall task completion. For Admin it also includes active manager and employee counts plus total users.

Task listing supports `status`, `project_id`, `priority`, `assignee_id`, `team_id`, `due_before`, `due_after`, `overdue`, `sort_by`, `descending`, `offset`, and `limit` (maximum 500). `overdue=true` returns tasks due before the server's current date whose status is not `done`. User listing supports `search`, `role`, `is_active`, `sort_by`, `descending`, `offset`, and `limit`; projects support `sort_by`, `descending`, offset, and limit. Allowed sort fields are whitelisted per endpoint. Errors use FastAPI's standard JSON `detail` response. Dates use ISO 8601 calendar dates. Project completion is completed tasks divided by all project tasks, rounded to a whole percent, and is zero for empty projects. Overdue means the due date is before the server's current date and the task is not done.

The dashboard also links to role-scoped task and project listings. Task links may include `status=todo`, `status=in_progress`, or `status=done`, or `filter=overdue`. Role-specific overall completion detail is available at `/{role}/progress`.

Project create and update accept optional `team_id`; project responses include `team_id` and the team name. A project can belong to one team. Teams list their linked projects and total tasks across those projects. The task `team_id` filter follows each task's project's assigned team.

Data export is not included.
