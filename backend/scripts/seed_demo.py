"""Seed deterministic, local-only demo data; safe to rerun."""
from datetime import date, datetime, timedelta, timezone
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select

from app.main import (
    Activity, Base, DemoSeedRecord, Priority, Project, ProjectMember, Role,
    SessionLocal, Task, TaskStatus, Team, TeamMember, User, engine, pwd,
)


# These predictable credentials are intentionally only for a local demo database.
USERS = [
    ("System Admin", "admin@taskmanager.com", "Admin@123", Role.admin),
    ("Rahul Sharma", "rahul.manager@taskmanager.com", "Manager@123", Role.manager),
    ("Priya Deshmukh", "priya.manager@taskmanager.com", "Manager@123", Role.manager),
    ("Amit Patil", "amit.employee@taskmanager.com", "Employee@123", Role.employee),
    ("Sneha Kulkarni", "sneha.employee@taskmanager.com", "Employee@123", Role.employee),
    ("Neha Joshi", "neha.employee@taskmanager.com", "Employee@123", Role.employee),
    ("Akash Verma", "akash.employee@taskmanager.com", "Employee@123", Role.employee),
    ("Rohan Mehta", "rohan.employee@taskmanager.com", "Employee@123", Role.employee),
    ("Pooja Shah", "pooja.employee@taskmanager.com", "Employee@123", Role.employee),
    ("Karan Singh", "karan.employee@taskmanager.com", "Employee@123", Role.employee),
    ("Anjali Gupta", "anjali.employee@taskmanager.com", "Employee@123", Role.employee),
]

TEAM_SPECS = [
    ("Web Development Team", "rahul.manager@taskmanager.com", ["amit", "sneha", "neha"]),
    ("Backend Development Team", "priya.manager@taskmanager.com", ["akash", "rohan", "karan"]),
    ("UI/UX Design Team", "rahul.manager@taskmanager.com", ["pooja", "anjali", "sneha"]),
    ("QA & Testing Team", "priya.manager@taskmanager.com", ["neha", "rohan", "pooja", "anjali"]),
]

EMPLOYEE_EMAIL = {key: f"{key}.employee@taskmanager.com" for key in
                  ("amit", "sneha", "neha", "akash", "rohan", "pooja", "karan", "anjali")}

PROJECT_SPECS = [
    {
        "name": "Food Waste Management",
        "description": "Develop a platform to monitor food waste, coordinate food donations, and connect restaurants with NGOs.",
        "manager": "rahul.manager@taskmanager.com", "team": "Web Development Team",
        "members": ["amit", "sneha", "neha"],
        "tasks": [
            ("Design Login and Registration UI", "Create accessible sign-in and account registration screens.", "done"),
            ("Create Authentication API", "Add secure registration, login, and token refresh endpoints.", "in_progress"),
            ("Build Food Donation Dashboard", "Show available food, claims, and donation activity.", "in_progress"),
            ("Implement Restaurant Registration", "Capture restaurant details and validate onboarding documents.", "in_progress"),
            ("Create NGO Management Module", "Manage NGO profiles, service areas, and contacts.", "in_progress"),
            ("Integrate Donation Tracking API", "Track donation pickup, handoff, and delivery status.", "todo"),
            ("Design Database Schema", "Model restaurants, NGOs, food listings, and donations.", "done"),
            ("Test Donation Workflow", "Verify the full listing-to-delivery donation flow.", "todo"),
        ],
    },
    {
        "name": "Employee Management System",
        "description": "Develop an employee platform for attendance, employee records, leave requests, and reporting.",
        "manager": "priya.manager@taskmanager.com", "team": "Backend Development Team",
        "members": ["akash", "rohan", "pooja"],
        "tasks": [
            ("Design Employee Dashboard", "Summarize attendance, leave balances, and employee notices.", "done"),
            ("Implement Employee Registration", "Create validated employee onboarding and profile forms.", "todo"),
            ("Create Attendance API", "Record clock-in, clock-out, and daily attendance summaries.", "in_progress"),
            ("Build Leave Request Module", "Submit and review employee leave requests.", "todo"),
            ("Implement Employee Search", "Filter employee records by name, team, and status.", "in_progress"),
            ("Create Admin Reports", "Generate headcount, attendance, and leave reports.", "done"),
        ],
    },
    {
        "name": "E-Commerce Website",
        "description": "Build an online shopping platform with product catalog, cart, checkout, and order management.",
        "manager": "rahul.manager@taskmanager.com", "team": "Web Development Team",
        "members": ["karan", "anjali", "amit"],
        "tasks": [
            ("Create Product Listing Page", "Display catalog items with price, stock, and category filters.", "done"),
            ("Implement Shopping Cart", "Add quantity controls and persisted cart contents.", "in_progress"),
            ("Create Checkout Page", "Collect delivery details and validate the checkout summary.", "todo"),
            ("Integrate Payment API", "Connect the checkout flow to the payment provider sandbox.", "in_progress"),
            ("Build Order Management", "Show order history and fulfillment status to customers.", "todo"),
            ("Implement Product Search", "Add keyword search, sorting, and empty-result handling.", "done"),
        ],
    },
    {
        "name": "Task Management Application",
        "description": "Develop a collaborative task system with project tracking, team assignments, and progress reporting.",
        "manager": "priya.manager@taskmanager.com", "team": "Backend Development Team",
        "members": ["sneha", "akash", "neha"],
        "tasks": [
            ("Create Login Page", "Build the sign-in interface and validation states.", "done"),
            ("Build Project Dashboard", "Summarize project progress and tasks by status.", "in_progress"),
            ("Implement Task Assignment", "Assign project tasks to eligible team members.", "todo"),
            ("Create Task Status Board", "Organize tasks into to-do, in-progress, and done columns.", "in_progress"),
            ("Build Team Management", "Manage team membership and linked project access.", "done"),
            ("Implement Project Progress", "Calculate and display progress from completed tasks.", "todo"),
        ],
    },
    {
        "name": "Hospital Management System",
        "description": "Build a hospital system for patient records, appointment scheduling, and administration.",
        "manager": "rahul.manager@taskmanager.com", "team": "UI/UX Design Team",
        "members": ["pooja", "karan", "rohan"],
        "tasks": [
            ("Create Patient Registration", "Capture patient details with duplicate-record checks.", "in_progress"),
            ("Build Appointment Booking", "Book and reschedule appointments by department.", "todo"),
            ("Create Doctor Dashboard", "Show today's appointments and patient queue.", "in_progress"),
            ("Implement Patient Records", "Securely organize patient history and visit notes.", "todo"),
            ("Build Billing Module", "Prepare itemized invoices for completed visits.", "done"),
        ],
    },
    {
        "name": "Student Learning Portal",
        "description": "Create a learning portal for course enrollment, materials, assignments, and student progress.",
        "manager": "priya.manager@taskmanager.com", "team": "QA & Testing Team",
        "members": ["anjali", "amit", "sneha"],
        "tasks": [
            ("Create Course Listing", "Present courses with instructor, schedule, and enrollment status.", "done"),
            ("Implement Student Registration", "Onboard students and validate their course access.", "in_progress"),
            ("Build Assignment Submission", "Allow students to submit work and review submission status.", "todo"),
            ("Create Course Progress Dashboard", "Visualize lesson completion and assignment progress.", "in_progress"),
            ("Implement Learning Materials", "Organize course documents and recorded lessons.", "todo"),
        ],
    },
]

OVERDUE_TITLES = {
    "Implement Restaurant Registration", "Build Leave Request Module",
    "Integrate Payment API", "Implement Project Progress",
}
MODEL_BY_TYPE = {"user": User, "team": Team, "project": Project,
                 "task": Task, "activity": Activity}


def utc_now():
    return datetime.now(timezone.utc)


def marked_record(session, key, model):
    marker = session.scalar(select(DemoSeedRecord).where(DemoSeedRecord.seed_key == key))
    if not marker:
        return None
    if marker.record_type != model.__name__.lower():
        raise RuntimeError(f"Seed key {key!r} is registered to the wrong record type")
    record = session.get(model, marker.record_id)
    if record is None:
        session.delete(marker)
        session.flush()
    return record


def register(session, key, record):
    if not session.scalar(select(DemoSeedRecord.id).where(DemoSeedRecord.seed_key == key)):
        session.add(DemoSeedRecord(seed_key=key, record_type=type(record).__name__.lower(), record_id=record.id))


def add_activity(session, key, *, user_id, project_id, task_id, action, description, days_ago):
    row = marked_record(session, key, Activity)
    if row is None:
        row = Activity(user_id=user_id, project_id=project_id, task_id=task_id,
                       action=action, description=description)
        session.add(row)
        session.flush()
        register(session, key, row)
    row.user_id = user_id
    row.project_id = project_id
    row.task_id = task_id
    row.action = action
    row.description = description
    row.created_at = utc_now() - timedelta(days=days_ago, hours=(days_ago * 3) % 9)


def main():
    today = date.today()
    now = utc_now()
    created_users = 0
    reused_users = 0
    try:
        Base.metadata.create_all(engine)
        with SessionLocal.begin() as session:
            users = {}
            for name, email, password, role in USERS:
                key = f"user:{email}"
                user = marked_record(session, key, User)
                if user is None:
                    collision = session.scalar(
                        select(User).where(func.lower(User.email) == email.lower())
                    )
                    if collision:
                        user = collision
                        reused_users += 1
                    else:
                        user = User(full_name=name, email=email,
                                    hashed_password=pwd.hash(password), role=role,
                                    is_active=True)
                        session.add(user)
                        session.flush()
                        register(session, key, user)
                        created_users += 1
                else:
                    reused_users += 1

                # Existing accounts are deliberately preserved. Refuse to seed
                # linked demo data if an account cannot serve its expected role
                # or authenticate with the documented demo credential.
                try:
                    password_matches = pwd.verify(password, user.hashed_password)
                except Exception:
                    password_matches = False
                if (user.email != email or user.role != role or not user.is_active
                        or not password_matches):
                    raise RuntimeError(
                        f"Existing demo account {email} has a conflicting email, role, "
                        "active state, or password; it was left unchanged"
                    )
                users[email] = user

            employees = {key: users[email] for key, email in EMPLOYEE_EMAIL.items()}
            teams = {}
            for name, manager_email, member_keys in TEAM_SPECS:
                key = f"team:{manager_email}:{name}"
                team = marked_record(session, key, Team)
                manager = users[manager_email]
                if team is None:
                    collision = session.scalar(select(Team).where(Team.manager_id == manager.id, Team.name == name))
                    if collision:
                        raise RuntimeError(f"Team {name!r} already exists but is not tracked by this seed")
                    team = Team(name=name, description=f"Demo delivery team managed by {manager.full_name}.", manager_id=manager.id)
                    session.add(team)
                    session.flush()
                    register(session, key, team)
                team.name = name
                team.description = f"Demo delivery team managed by {manager.full_name}."
                team.manager_id = manager.id
                expected = {employees[name_key].id for name_key in member_keys}
                demo_employee_ids = {user.id for user in employees.values()}
                for row in session.scalars(select(TeamMember).where(TeamMember.team_id == team.id)).all():
                    if row.user_id in demo_employee_ids and row.user_id not in expected:
                        session.delete(row)
                for user_id in expected:
                    if not session.get(TeamMember, (team.id, user_id)):
                        session.add(TeamMember(team_id=team.id, user_id=user_id))
                teams[name] = team

            projects = {}
            task_index = 0
            priorities = [Priority.low] * 9 + [Priority.medium] * 16 + [Priority.high] * 11
            for project_index, spec in enumerate(PROJECT_SPECS):
                manager = users[spec["manager"]]
                key = f"project:{spec['manager']}:{spec['name']}"
                project = marked_record(session, key, Project)
                if project is None:
                    collision = session.scalar(select(Project).where(Project.owner_id == manager.id, Project.name == spec["name"]))
                    if collision:
                        raise RuntimeError(f"Project {spec['name']!r} already exists but is not tracked by this seed")
                    project = Project(name=spec["name"], description=spec["description"], owner_id=manager.id,
                                      team_id=teams[spec["team"]].id, start_date=today - timedelta(days=24 + project_index),
                                      target_date=today + timedelta(days=18 + (project_index % 3) * 7))
                    session.add(project)
                    session.flush()
                    register(session, key, project)
                project.name = spec["name"]
                project.description = spec["description"]
                project.owner_id = manager.id
                project.team_id = teams[spec["team"]].id
                project.start_date = today - timedelta(days=24 + project_index)
                project.target_date = today + timedelta(days=18 + (project_index % 3) * 7)
                expected_member_ids = {employees[name].id for name in spec["members"]}
                demo_employee_ids = {user.id for user in employees.values()}
                for row in session.scalars(select(ProjectMember).where(ProjectMember.project_id == project.id)).all():
                    if row.user_id in demo_employee_ids and row.user_id not in expected_member_ids:
                        session.delete(row)
                for user_id in expected_member_ids:
                    if not session.get(ProjectMember, (project.id, user_id)):
                        session.add(ProjectMember(project_id=project.id, user_id=user_id))
                projects[spec["name"]] = project
                add_activity(session, f"activity:project:{key}", user_id=manager.id, project_id=project.id,
                             task_id=None, action="project_created",
                             description=f"{manager.full_name} created {project.name}.", days_ago=15 - project_index)

                member_cycle = [employees[name] for name in spec["members"]]
                for index_in_project, (title, description, status_name) in enumerate(spec["tasks"]):
                    task_key = f"task:{key}:{title}"
                    task = marked_record(session, task_key, Task)
                    if task is None:
                        collision = session.scalar(select(Task).where(Task.project_id == project.id, Task.title == title))
                        if collision:
                            raise RuntimeError(f"Task {title!r} already exists but is not tracked by this seed")
                        task = Task(title=title, project_id=project.id, assignee_id=member_cycle[index_in_project % len(member_cycle)].id,
                                    created_by=manager.id, priority=priorities[(task_index * 13) % len(priorities)],
                                    status=TaskStatus(status_name), due_date=today + timedelta(days=1))
                        session.add(task)
                        session.flush()
                        register(session, task_key, task)
                    task.title = title
                    task.description = description
                    task.project_id = project.id
                    task.assignee_id = member_cycle[index_in_project % len(member_cycle)].id
                    task.created_by = manager.id
                    task.priority = priorities[(task_index * 13) % len(priorities)]
                    task.status = TaskStatus(status_name)
                    if title in OVERDUE_TITLES:
                        task.due_date = today - timedelta(days=2 + (task_index % 3))
                    elif status_name == "done":
                        task.due_date = today - timedelta(days=1 + (task_index % 7))
                    else:
                        task.due_date = today + timedelta(days=2 + (task_index % 16))
                    task.created_at = now - timedelta(days=20 - (task_index % 17), hours=task_index % 8)
                    task.updated_at = now - timedelta(days=task_index % 6, hours=(task_index * 2) % 8)
                    add_activity(session, f"activity:task-created:{task_key}", user_id=manager.id,
                                 project_id=project.id, task_id=task.id, action="task_created",
                                 description=f"{manager.full_name} assigned {title} to {task.assignee.full_name}.",
                                 days_ago=task_index % 8)
                    if status_name == "done":
                        add_activity(session, f"activity:task-done:{task_key}", user_id=task.assignee_id,
                                     project_id=project.id, task_id=task.id, action="task_completed",
                                     description=f"{task.assignee.full_name} completed {title}.",
                                     days_ago=1 + task_index % 5)
                    elif status_name == "in_progress":
                        add_activity(session, f"activity:task-progress:{task_key}", user_id=task.assignee_id,
                                     project_id=project.id, task_id=task.id, action="task_updated",
                                     description=f"{task.assignee.full_name} moved {title} to In Progress.",
                                     days_ago=task_index % 4)
                    task_index += 1

            session.flush()
            assert len(users) == 11 and len(teams) == 4 and len(projects) == 6 and task_index == 36

        with SessionLocal() as session:
            summary = {kind: session.query(DemoSeedRecord).filter_by(record_type=kind).count()
                       for kind in ("user", "team", "project", "task", "activity")}
            print("Demo seed complete (local demonstration only).")
            print(f"Demo accounts: {created_users} created, {reused_users} existing accounts reused unchanged.")
            print(f"Seed-managed records: {summary['user']} users, {summary['team']} teams, {summary['project']} projects, {summary['task']} tasks, {summary['activity']} activities.")
            print("Task mix: 12 To Do, 14 In Progress, 10 Done; 4 unfinished tasks have past due dates.")
            print("Existing demo passwords and account fields were preserved.")
    except Exception as exc:
        detail = str(exc) if isinstance(exc, RuntimeError) else "database or seed operation failed"
        print(f"Demo seed failed; transaction was rolled back ({detail}).", file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
