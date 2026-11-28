"""Verify seeded demo records through the role-scoped API on DATABASE_URL."""
import sys
import traceback
from pathlib import Path
from datetime import date
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.main import app
from scripts.seed_demo import PROJECT_SPECS, TEAM_SPECS, USERS


def login(client, email, password):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, f"Login failed for {email}: {response.text}"
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def main():
    credentials = {email: password for _, email, password, _ in USERS}
    expected_project_names = {spec["name"] for spec in PROJECT_SPECS}
    with TestClient(app) as client:
        for _, email, password, role in USERS:
            headers = login(client, email, password)
            current = client.get("/api/v1/auth/me", headers=headers)
            assert current.status_code == 200 and current.json()["role"] == role.value
        admin_headers = login(client, "admin@taskmanager.com", credentials["admin@taskmanager.com"])
        users = client.get("/api/v1/users", headers=admin_headers).json()
        projects = client.get("/api/v1/projects", headers=admin_headers).json()
        tasks = client.get("/api/v1/tasks", headers=admin_headers, params={"limit": 500}).json()
        teams = client.get("/api/v1/teams", headers=admin_headers).json()
        activity = client.get("/api/v1/activity", headers=admin_headers).json()
        summary = client.get("/api/v1/dashboard/summary", headers=admin_headers).json()
        assert {p["name"] for p in projects} >= expected_project_names
        assert {team["name"] for team in teams} >= {spec[0] for spec in TEAM_SPECS}
        assert summary["total_users"] == len(users)
        assert summary["total_tasks"] == len(tasks)
        assert summary["total_managers"] >= 2 and summary["total_employees"] >= 8
        demo_projects = {p["id"]: p for p in projects if p["name"] in expected_project_names}
        demo_tasks = [task for task in tasks if task["project_id"] in demo_projects]
        assert len(demo_projects) == 6 and len(demo_tasks) == 36
        team_by_name = {team["name"]: team for team in teams}
        for team_name, manager_email, member_keys in TEAM_SPECS:
            expected_members = {next(user["id"] for user in users if user["email"] == f"{key}.employee@taskmanager.com") for key in member_keys}
            assert {member["id"] for member in team_by_name[team_name]["members"]} >= expected_members
        for spec in PROJECT_SPECS:
            project = next(item for item in demo_projects.values() if item["name"] == spec["name"])
            assert project["team_id"] == team_by_name[spec["team"]]["id"]
            assert project["owner_id"] == team_by_name[spec["team"]]["manager_id"]
            expected_members = {next(user["id"] for user in users if user["email"] == f"{key}.employee@taskmanager.com") for key in spec["members"]}
            member_rows = client.get(f"/api/v1/projects/{project['id']}/members", headers=admin_headers).json()
            assert {member["id"] for member in member_rows} >= expected_members
        assert Counter(task["status"] for task in demo_tasks) == {"todo": 12, "in_progress": 14, "done": 10}
        assert Counter(task["priority"] for task in demo_tasks) == {"low": 9, "medium": 16, "high": 11}
        assert sum(task["due_date"] < date.today().isoformat() and task["status"] != "done"
                   for task in demo_tasks) == 4
        demo_project_ids = set(demo_projects)
        assert any(item["project_id"] in demo_project_ids for item in activity)
        assert any(item["project_id"] in demo_project_ids and item["action"] == "task_completed" for item in activity)
        for project in demo_projects.values():
            project_tasks = [task for task in demo_tasks if task["project_id"] == project["id"]]
            assert all(task["created_by"] == project["owner_id"] for task in project_tasks)
            complete = sum(task["status"] == "done" for task in project_tasks)
            expected = round(100 * complete / len(project_tasks)) if project_tasks else 0
            assert project["progress"] == expected
            members = client.get(f"/api/v1/projects/{project['id']}/members", headers=admin_headers).json()
            member_ids = {member["id"] for member in members}
            assert all(task["assignee_id"] in member_ids for task in project_tasks)
        overdue = [task for task in tasks if task["due_date"] < date.today().isoformat()
                   and task["status"] != "done"]
        assert summary["overdue"] == len(overdue)
        assert all(task["due_date"] >= date.today().isoformat()
                   and task["status"] != "done" for task in summary["tasks"])

        manager_checks = [
            ("rahul.manager@taskmanager.com", {"Food Waste Management", "E-Commerce Website", "Hospital Management System"}, 19),
            ("priya.manager@taskmanager.com", {"Employee Management System", "Task Management Application", "Student Learning Portal"}, 17),
        ]
        for email, expected_names, expected_task_count in manager_checks:
            headers = login(client, email, credentials[email])
            visible_projects = client.get("/api/v1/projects", headers=headers).json()
            visible_tasks = client.get("/api/v1/tasks", headers=headers, params={"limit": 500}).json()
            manager_summary = client.get("/api/v1/dashboard/summary", headers=headers).json()
            manager_activity = client.get("/api/v1/activity", headers=headers).json()
            assert {p["name"] for p in visible_projects} == expected_names
            assert len(visible_tasks) == expected_task_count
            assert all(task["project_id"] in {p["id"] for p in visible_projects} for task in visible_tasks)
            assert manager_summary["total_tasks"] == len(visible_tasks)
            assert all(item["project_id"] in {p["id"] for p in visible_projects} for item in manager_activity)

        employee_email = "amit.employee@taskmanager.com"
        employee_headers = login(client, employee_email, credentials[employee_email])
        employee_tasks = client.get("/api/v1/tasks", headers=employee_headers, params={"limit": 500}).json()
        employee_summary = client.get("/api/v1/dashboard/summary", headers=employee_headers).json()
        employee_user = next(user for user in users if user["email"] == employee_email)
        assert employee_tasks and all(task["assignee_id"] == employee_user["id"] for task in employee_tasks)
        assert employee_summary["total_tasks"] == len(employee_tasks)
        print("Demo API verification passed: all 11 account logins, admin totals, status/priority and overdue distributions, project membership/progress, activity, both manager scopes, and employee task privacy.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Demo verification failed: {exc}", file=sys.stderr)
        traceback.print_exc()
        raise SystemExit(1) from exc
