"""Remove seed-managed demo records without touching untracked workspace data."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.main import Activity, DemoSeedRecord, Project, ProjectMember, Role, SessionLocal, Task, Team, TeamMember, User

MODELS = {"user": User, "team": Team, "project": Project, "task": Task, "activity": Activity}


def main():
    deleted = {kind: 0 for kind in MODELS}
    preserved = []
    with SessionLocal.begin() as session:
        markers = session.scalars(select(DemoSeedRecord).order_by(DemoSeedRecord.id)).all()
        by_type = {kind: [m for m in markers if m.record_type == kind] for kind in MODELS}
        ids = {kind: {m.record_id for m in rows} for kind, rows in by_type.items()}
        demo_user_ids = ids["user"]

        for marker in by_type["activity"]:
            row = session.get(Activity, marker.record_id)
            if row:
                session.delete(row)
            session.delete(marker)
            deleted["activity"] += 1
        session.flush()

        for marker in by_type["task"]:
            row = session.get(Task, marker.record_id)
            if row:
                session.delete(row)
            session.delete(marker)
            deleted["task"] += 1
        session.flush()

        deletable_project_ids = set()
        for marker in by_type["project"]:
            project = session.get(Project, marker.record_id)
            if not project:
                session.delete(marker)
                continue
            remaining_tasks = session.scalar(select(Task.id).where(Task.project_id == project.id).limit(1))
            external_members = session.scalars(select(ProjectMember.user_id).where(
                ProjectMember.project_id == project.id, ProjectMember.user_id.not_in(demo_user_ids))).all()
            if remaining_tasks or external_members:
                preserved.append(f"project {project.name}: has untracked tasks or non-demo members")
                continue
            deletable_project_ids.add(project.id)
            session.delete(project)
            session.delete(marker)
            deleted["project"] += 1
        session.flush()

        deletable_team_ids = set()
        for marker in by_type["team"]:
            team = session.get(Team, marker.record_id)
            if not team:
                session.delete(marker)
                continue
            used_by_other_project = session.scalar(select(Project.id).where(
                Project.team_id == team.id, Project.id.not_in(deletable_project_ids)).limit(1))
            external_members = session.scalars(select(TeamMember.user_id).where(
                TeamMember.team_id == team.id, TeamMember.user_id.not_in(demo_user_ids))).all()
            if used_by_other_project or external_members:
                preserved.append(f"team {team.name}: linked to a retained project or non-demo member")
                continue
            deletable_team_ids.add(team.id)
            session.delete(team)
            session.delete(marker)
            deleted["team"] += 1
        session.flush()

        for marker in by_type["user"]:
            user = session.get(User, marker.record_id)
            if not user:
                session.delete(marker)
                continue
            blockers = []
            if session.scalar(select(Project.id).where(Project.owner_id == user.id,
                                                       Project.id.not_in(deletable_project_ids)).limit(1)):
                blockers.append("owns a retained project")
            if session.scalar(select(Task.id).where(
                (Task.assignee_id == user.id) | (Task.created_by == user.id),
                Task.id.not_in(ids["task"])).limit(1)):
                blockers.append("is linked to an untracked task")
            if session.scalar(select(Team.id).where(Team.manager_id == user.id,
                                                    Team.id.not_in(deletable_team_ids)).limit(1)):
                blockers.append("manages a retained team")
            if session.scalar(select(ProjectMember.project_id).where(
                ProjectMember.user_id == user.id, ProjectMember.project_id.not_in(deletable_project_ids)).limit(1)):
                blockers.append("belongs to a retained project")
            if session.scalar(select(TeamMember.team_id).where(
                TeamMember.user_id == user.id, TeamMember.team_id.not_in(deletable_team_ids)).limit(1)):
                blockers.append("belongs to a retained team")
            if session.scalar(select(Activity.id).where(
                Activity.user_id == user.id, Activity.id.not_in(ids["activity"])).limit(1)):
                blockers.append("has untracked activity")
            if user.role == Role.admin and user.is_active:
                active_admins = session.scalar(select(User.id).where(
                    User.role == Role.admin, User.is_active.is_(True), User.id != user.id).limit(1))
                if not active_admins:
                    blockers.append("is the only active administrator")
            if blockers:
                preserved.append(f"user {user.email}: {', '.join(blockers)}")
                continue
            session.delete(user)
            session.delete(marker)
            deleted["user"] += 1

    print("Demo cleanup complete.")
    print("Deleted tracked records: " + ", ".join(f"{count} {kind}(s)" for kind, count in deleted.items()))
    if preserved:
        print("Preserved records because they are linked to untracked data:")
        for item in preserved:
            print(f"- {item}")
    else:
        print("No untracked records needed protection.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Demo cleanup failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
