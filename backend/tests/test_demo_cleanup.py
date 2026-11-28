from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.main as main
import scripts.cleanup_demo as cleanup_demo


def test_demo_cleanup_preserves_untracked_project_and_required_admin(monkeypatch, capsys):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    main.Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(cleanup_demo, "SessionLocal", factory)

    with factory.begin() as session:
        admin = main.User(full_name="Demo Admin", email="admin@taskmanager.com",
                          hashed_password=main.pwd.hash("Admin@123"), role=main.Role.admin)
        manager = main.User(full_name="Demo Manager", email="rahul.manager@taskmanager.com",
                            hashed_password=main.pwd.hash("Manager@123"), role=main.Role.manager)
        employee = main.User(full_name="Demo Employee", email="amit.employee@taskmanager.com",
                             hashed_password=main.pwd.hash("Employee@123"), role=main.Role.employee)
        session.add_all([admin, manager, employee])
        session.flush()
        team = main.Team(name="Web Development Team", manager_id=manager.id)
        session.add(team)
        session.flush()
        project = main.Project(name="Food Waste Management", owner_id=manager.id, team_id=team.id,
                               start_date=main.date.today(), target_date=main.date.today())
        unrelated = main.Project(name="Untracked work", owner_id=manager.id,
                                 start_date=main.date.today(), target_date=main.date.today())
        session.add_all([project, unrelated])
        session.flush()
        session.add_all([
            main.ProjectMember(project_id=project.id, user_id=employee.id),
            main.TeamMember(team_id=team.id, user_id=employee.id),
        ])
        task = main.Task(title="Seed task", project_id=project.id, assignee_id=employee.id,
                         created_by=manager.id, due_date=main.date.today())
        session.add(task)
        session.flush()
        activity = main.Activity(user_id=manager.id, project_id=project.id, task_id=task.id,
                                 action="task_created", description="Seed activity")
        session.add(activity)
        session.flush()
        for kind, record in (("user", admin), ("user", manager), ("user", employee),
                             ("team", team), ("project", project), ("task", task), ("activity", activity)):
            session.add(main.DemoSeedRecord(seed_key=f"{kind}:{record.id}",
                                            record_type=kind, record_id=record.id))

    cleanup_demo.main()
    output = capsys.readouterr().out
    with factory() as session:
        assert session.scalar(select(main.Project).where(main.Project.name == "Untracked work")) is not None
        assert session.scalar(select(main.User).where(main.User.email == "rahul.manager@taskmanager.com")) is not None
        assert session.scalar(select(main.User).where(main.User.email == "admin@taskmanager.com")) is not None
        assert session.scalar(select(main.User).where(main.User.email == "amit.employee@taskmanager.com")) is None
        assert session.scalar(select(main.Project).where(main.Project.name == "Food Waste Management")) is None
        assert session.scalar(select(main.DemoSeedRecord).where(main.DemoSeedRecord.record_type == "team")) is None
    assert "only active administrator" in output
    engine.dispose()
