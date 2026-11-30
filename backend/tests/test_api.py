import pytest
from datetime import date, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.main as main

@pytest.fixture
def client(monkeypatch):
    engine=create_engine("sqlite://",connect_args={"check_same_thread":False},poolclass=StaticPool)
    main.Base.metadata.create_all(engine)
    factory=sessionmaker(bind=engine,autoflush=False,expire_on_commit=False)
    def override_db():
        session=factory()
        try: yield session
        finally: session.close()
    monkeypatch.setattr(main,"engine",engine)
    main.app.dependency_overrides[main.db]=override_db
    with factory() as s:
        s.add(main.User(full_name="Test Admin",email="admin@example.com",hashed_password=main.pwd.hash("AdminPassword!123"),role=main.Role.admin))
        s.add(main.User(full_name="Test Employee",email="employee@example.com",hashed_password=main.pwd.hash("EmployeePassword!123"),role=main.Role.employee))
        s.commit()
    with TestClient(main.app) as c: yield c
    main.app.dependency_overrides.clear()
    engine.dispose()

def token(client,email,password):
    r=client.post("/api/v1/auth/login",json={"email":email,"password":password})
    assert r.status_code==200
    return r.json()["access_token"]

def test_auth_and_admin_user_management(client):
    assert client.get("/").json()["docs"]=="/docs"
    assert client.get("/api/v1").json()["api_base"]=="/api/v1"
    assert client.post("/api/v1/auth/register").status_code==404
    assert client.get("/api/v1/auth/me").status_code==401
    admin=token(client,"admin@example.com","AdminPassword!123")
    headers={"Authorization":f"Bearer {admin}"}
    assert client.get("/api/v1/auth/me",headers=headers).json()["role"]=="admin"
    assert client.post("/api/v1/auth/login",json={"email":"admin@example.com","password":"incorrect-password"}).status_code==401
    assert client.put("/api/v1/users/1",headers=headers,json={"role":"manager"}).status_code==409
    created=client.post("/api/v1/users",headers=headers,json={"full_name":"New Person","email":"new@example.com","password":"NewPassword!123","role":"employee"})
    assert created.status_code==201
    assert "hashed_password" not in created.json()
    assert client.post("/api/v1/users",headers=headers,json={"full_name":"New Person","email":"new@example.com","password":"NewPassword!123","role":"employee"}).status_code==409
    assert client.post("/api/v1/users",headers=headers,json={"full_name":"New Admin","email":"new.admin@example.com","password":"NewPassword!123","role":"admin"}).status_code==403
    assert client.post("/api/v1/auth/login",json={"email":"new@example.com","password":"NewPassword!123"}).status_code==200
    created_manager=client.post("/api/v1/users",headers=headers,json={"full_name":"New Manager","email":"new.manager@example.com","password":"ManagerPassword!123","role":"manager"})
    assert created_manager.status_code==201 and created_manager.json()["role"]=="manager"
    manager_headers={"Authorization":f"Bearer {token(client,'new.manager@example.com','ManagerPassword!123')}"}
    assert client.post("/api/v1/users",headers=manager_headers,json={"full_name":"Blocked Person","email":"blocked@example.com","password":"NewPassword!123","role":"employee"}).status_code==403
    assert [u["id"] for u in client.get("/api/v1/users",headers=headers,params={"role":"manager","is_active":True}).json()]==[created_manager.json()["id"]]

def test_employee_can_only_see_own_tasks_and_update_status(client):
    admin=token(client,"admin@example.com","AdminPassword!123")
    admin_headers={"Authorization":f"Bearer {admin}"}
    project=client.post("/api/v1/projects",headers=admin_headers,json={"name":"Alpha","description":"","start_date":"2026-01-01","target_date":"2026-12-31","member_ids":[2]})
    assert project.status_code==201
    task=client.post("/api/v1/tasks",headers=admin_headers,json={"title":"Ship work","project_id":project.json()["id"],"assignee_id":2,"due_date":"2026-12-01","priority":"high"})
    assert task.status_code==201
    employee=token(client,"employee@example.com","EmployeePassword!123")
    headers={"Authorization":f"Bearer {employee}"}
    assert len(client.get("/api/v1/tasks",headers=headers).json())==1
    assert client.patch(f"/api/v1/tasks/{task.json()['id']}/status",headers=headers,json={"status":"done"}).status_code==200
    assert client.post("/api/v1/projects",headers=headers,json={}).status_code==403

def test_employee_can_see_member_project_even_without_assigned_tasks(client):
    admin=token(client,"admin@example.com","AdminPassword!123")
    ah={"Authorization":f"Bearer {admin}"}
    project=client.post("/api/v1/projects",headers=ah,json={"name":"Member only","start_date":"2026-01-01","target_date":"2026-12-31","member_ids":[2]}).json()
    employee=token(client,"employee@example.com","EmployeePassword!123")
    eh={"Authorization":f"Bearer {employee}"}
    visible=client.get("/api/v1/projects",headers=eh).json()
    summary=client.get("/api/v1/dashboard/summary",headers=eh).json()
    assert [row["id"] for row in visible]==[project["id"]]
    assert summary["total_projects"]==1 and summary["projects"][0]["total_tasks"]==0
    assert summary["projects"][0]["todo_tasks"]==0 and summary["projects"][0]["in_progress_tasks"]==0

def test_employee_cannot_read_or_edit_another_employees_task(client):
    admin=token(client,"admin@example.com","AdminPassword!123")
    ah={"Authorization":f"Bearer {admin}"}
    other=client.post("/api/v1/users",headers=ah,json={"full_name":"Other Employee","email":"other@example.com","password":"OtherPassword!123","role":"employee"}).json()
    project=client.post("/api/v1/projects",headers=ah,json={"name":"Restricted project","start_date":"2026-01-01","target_date":"2026-12-31","member_ids":[2,other["id"]]}).json()
    own=client.post("/api/v1/tasks",headers=ah,json={"title":"My work","project_id":project["id"],"assignee_id":2,"due_date":"2026-12-01"}).json()
    theirs=client.post("/api/v1/tasks",headers=ah,json={"title":"Private work","project_id":project["id"],"assignee_id":other["id"],"due_date":"2026-12-01"}).json()
    employee=token(client,"employee@example.com","EmployeePassword!123")
    eh={"Authorization":f"Bearer {employee}"}
    assert client.get(f"/api/v1/tasks/{theirs['id']}",headers=eh).status_code==404
    assert client.put(f"/api/v1/tasks/{own['id']}",headers=eh,json={"title":"Changed","project_id":project["id"],"assignee_id":2,"due_date":"2026-12-01"}).status_code==403

def test_manager_only_sees_projects_they_own(client):
    admin=token(client,"admin@example.com","AdminPassword!123")
    ah={"Authorization":f"Bearer {admin}"}
    m1=client.post("/api/v1/users",headers=ah,json={"full_name":"Manager One","email":"manager1@example.com","password":"ManagerPassword!1","role":"manager"}).json()
    m2=client.post("/api/v1/users",headers=ah,json={"full_name":"Manager Two","email":"manager2@example.com","password":"ManagerPassword!2","role":"manager"}).json()
    own=client.post("/api/v1/projects",headers=ah,json={"name":"Owned","start_date":"2026-01-01","target_date":"2026-12-31","manager_id":m1["id"]}).json()
    foreign=client.post("/api/v1/projects",headers=ah,json={"name":"Foreign","start_date":"2026-01-01","target_date":"2026-12-31","manager_id":m2["id"]}).json()
    manager=token(client,"manager1@example.com","ManagerPassword!1")
    mh={"Authorization":f"Bearer {manager}"}
    assert [p["id"] for p in client.get("/api/v1/projects",headers=mh).json()]==[own["id"]]
    assert client.get(f"/api/v1/projects/{foreign['id']}",headers=mh).status_code==404

def test_team_crud_and_dashboard_progress(client):
    admin=token(client,"admin@example.com","AdminPassword!123")
    ah={"Authorization":f"Bearer {admin}"}
    project=client.post("/api/v1/projects",headers=ah,json={"name":"Metrics","start_date":"2026-01-01","target_date":"2026-12-31","member_ids":[2]}).json()
    task=client.post("/api/v1/tasks",headers=ah,json={"title":"Done task","project_id":project["id"],"assignee_id":2,"due_date":"2026-12-01","status":"done"})
    assert task.status_code==201
    assert client.get("/api/v1/projects",headers=ah).json()[0]["progress"]==100
    summary=client.get("/api/v1/dashboard/summary",headers=ah).json()
    assert summary["total_users"]==2 and summary["total_managers"]==0 and summary["total_employees"]==1
    assert summary["total_tasks"]==1 and summary["overall_completion"]==100
    assert summary["projects"][0]["status"]=="completed" and summary["projects"][0]["completed_tasks"]==1
    team=client.post("/api/v1/teams",headers=ah,json={"name":"Delivery","member_ids":[2]}).json()
    assert len(team["members"])==1
    linked=client.put(f"/api/v1/projects/{project['id']}",headers=ah,json={"name":"Metrics","description":"","start_date":"2026-01-01","target_date":"2026-12-31","member_ids":[2],"team_id":team["id"]})
    assert linked.status_code==200 and linked.json()["team_id"]==team["id"]
    assert [p["id"] for p in client.get(f"/api/v1/teams/{team['id']}",headers=ah).json()["projects"]]==[project["id"]]
    assert len(client.get("/api/v1/tasks",headers=ah,params={"team_id":team["id"]}).json())==1
    updated=client.put(f"/api/v1/teams/{team['id']}",headers=ah,json={"name":"Delivery Crew","description":"Updated"})
    assert updated.status_code==200 and updated.json()["name"]=="Delivery Crew"
    assert client.delete(f"/api/v1/teams/{team['id']}",headers=ah).status_code==204

def test_task_status_and_overdue_filters_match_dashboard_metrics(client):
    admin=token(client,"admin@example.com","AdminPassword!123")
    headers={"Authorization":f"Bearer {admin}"}
    project=client.post("/api/v1/projects",headers=headers,json={"name":"Filter metrics","start_date":"2026-01-01","target_date":"2026-12-31","member_ids":[2]}).json()
    past=(date.today()-timedelta(days=2)).isoformat()
    future=(date.today()+timedelta(days=2)).isoformat()
    task_specs=[("Late todo","todo",past),("Late progress","in_progress",past),("Late done","done",past),("Future todo","todo",future)]
    created=[]
    for title,status,due in task_specs:
        response=client.post("/api/v1/tasks",headers=headers,json={"title":title,"project_id":project["id"],"assignee_id":2,"due_date":due,"status":status})
        assert response.status_code==201
        created.append(response.json())
    overdue=client.get("/api/v1/tasks",headers=headers,params={"overdue":True}).json()
    done=client.get("/api/v1/tasks",headers=headers,params={"status":"done"}).json()
    in_progress=client.get("/api/v1/tasks",headers=headers,params={"status":"in_progress"}).json()
    todo=client.get("/api/v1/tasks",headers=headers,params={"status":"todo"}).json()
    summary=client.get("/api/v1/dashboard/summary",headers=headers).json()
    assert {task["id"] for task in overdue}=={created[0]["id"],created[1]["id"]}
    assert len(done)==summary["completed"]==1
    assert len(in_progress)==summary["in_progress"]==1
    assert len(todo)==summary["todo"]==2
    assert len(overdue)==summary["overdue"]==2


def test_notification_apis_are_recipient_scoped_and_mutable(client):
    admin_token=token(client,"admin@example.com","AdminPassword!123")
    employee_token=token(client,"employee@example.com","EmployeePassword!123")
    ah={"Authorization":f"Bearer {admin_token}"}; eh={"Authorization":f"Bearer {employee_token}"}
    project=client.post("/api/v1/projects",headers=ah,json={"name":"Notice project","start_date":"2026-11-01","target_date":"2026-12-31","member_ids":[2]}).json()
    task=client.post("/api/v1/tasks",headers=ah,json={"title":"Notice task","project_id":project["id"],"assignee_id":2,"due_date":"2026-12-01"}).json()
    rows=client.get("/api/v1/notifications",headers=eh).json()
    assert rows["unread_count"]>=1
    notice=next(n for n in rows["items"] if n["related_entity_type"]=="task" and n["related_entity_id"]==task["id"])
    admin_rows=client.get("/api/v1/notifications",headers=ah).json()
    assert notice["id"] not in {n["id"] for n in admin_rows["items"]}
    assert client.patch(f"/api/v1/notifications/{notice['id']}",headers=ah,json={"is_read":True}).status_code==404
    assert client.patch(f"/api/v1/notifications/{notice['id']}",headers=eh,json={"is_read":True}).json()["is_read"] is True
    unread=client.get("/api/v1/notifications",headers=eh,params={"state":"unread"}).json()
    assert notice["id"] not in {n["id"] for n in unread["items"]}
    assert client.patch(f"/api/v1/notifications/{notice['id']}",headers=eh,json={"is_read":False}).json()["is_read"] is False
    assert client.post("/api/v1/notifications/read-all",headers=eh).json()["updated"]>=1
    assert client.delete(f"/api/v1/notifications/{notice['id']}",headers=eh).status_code==204
    assert client.delete(f"/api/v1/notifications/{notice['id']}",headers=ah).status_code==404


def test_admin_employee_creation_notifies_admin_then_only_assigned_manager(client):
    admin_token=token(client,"admin@example.com","AdminPassword!123")
    ah={"Authorization":f"Bearer {admin_token}"}
    manager_a=client.post("/api/v1/users",headers=ah,json={"full_name":"Manager A","email":"manager.a@example.com","password":"ManagerPassword!123","role":"manager"}).json()
    manager_b=client.post("/api/v1/users",headers=ah,json={"full_name":"Manager B","email":"manager.b@example.com","password":"ManagerPassword!123","role":"manager"}).json()
    employee=client.post("/api/v1/users",headers=ah,json={"full_name":"New Employee","email":"new.employee@example.com","password":"EmployeePassword!123","role":"employee"}).json()

    admin_notices=client.get("/api/v1/notifications",headers=ah).json()["items"]
    assert any(n["title"]=="Employee Account Created" and "New Employee" in n["message"] for n in admin_notices)
    manager_a_token=token(client,"manager.a@example.com","ManagerPassword!123")
    manager_b_token=token(client,"manager.b@example.com","ManagerPassword!123")
    mah={"Authorization":f"Bearer {manager_a_token}"}; mbh={"Authorization":f"Bearer {manager_b_token}"}
    assert not any(n["type"]=="employee_assigned" for n in client.get("/api/v1/notifications",headers=mah).json()["items"])
    assert not any(n["type"]=="employee_assigned" for n in client.get("/api/v1/notifications",headers=mbh).json()["items"])

    team=client.post("/api/v1/teams",headers=mah,json={"name":"Manager A Team","member_ids":[]}).json()
    assert client.post(f"/api/v1/teams/{team['id']}/members",headers=ah,json={"user_id":employee["id"]}).status_code==201
    a_notices=client.get("/api/v1/notifications",headers=mah).json()
    assignment=next(n for n in a_notices["items"] if n["type"]=="employee_assigned")
    assert assignment["title"]=="New Employee Added" and "New Employee" in assignment["message"]
    assert assignment["related_entity_type"]=="team" and assignment["related_entity_id"]==team["id"]
    assert a_notices["unread_count"]>=1
    b_notices=client.get("/api/v1/notifications",headers=mbh).json()["items"]
    assert not any(n["type"]=="employee_assigned" for n in b_notices)
    assert client.patch(f"/api/v1/notifications/{assignment['id']}",headers=mbh,json={"is_read":True}).status_code==404
    assert client.patch(f"/api/v1/notifications/{assignment['id']}",headers=mah,json={"is_read":True}).json()["is_read"] is True

    team_b=client.post("/api/v1/teams",headers=mbh,json={"name":"Manager B Team","member_ids":[]}).json()
    project=client.post("/api/v1/projects",headers=ah,json={"name":"Shared responsibility project","start_date":"2026-11-01","target_date":"2026-12-31","manager_id":manager_a["id"],"team_id":team_b["id"],"member_ids":[employee["id"]]}).json()
    a_project_notices=[n for n in client.get("/api/v1/notifications",headers=mah).json()["items"] if n["type"]=="employee_assigned" and n["related_entity_type"]=="project" and n["related_entity_id"]==project["id"]]
    b_team_notices=[n for n in client.get("/api/v1/notifications",headers=mbh).json()["items"] if n["type"]=="employee_assigned" and n["related_entity_type"]=="team" and n["related_entity_id"]==team_b["id"]]
    assert len(a_project_notices)==1 and len(b_team_notices)==1
    assert "Shared responsibility project" in b_team_notices[0]["message"]


def test_task_status_events_notify_the_project_owner(client):
    admin_token=token(client,"admin@example.com","AdminPassword!123"); ah={"Authorization":f"Bearer {admin_token}"}
    project=client.post("/api/v1/projects",headers=ah,json={"name":"Status project","start_date":"2026-11-01","target_date":"2026-12-31","member_ids":[2]}).json()
    task=client.post("/api/v1/tasks",headers=ah,json={"title":"Status task","project_id":project["id"],"assignee_id":2,"due_date":"2026-12-01"}).json()
    employee=token(client,"employee@example.com","EmployeePassword!123")
    assert client.patch(f"/api/v1/tasks/{task['id']}/status",headers={"Authorization":f"Bearer {employee}"},json={"status":"in_progress"}).status_code==200
    owner_items=client.get("/api/v1/notifications",headers=ah).json()["items"]
    assert any(n["type"]=="task_status_changed" and n["related_entity_id"]==task["id"] for n in owner_items)


def test_task_priority_and_deadline_edits_notify_assignee_once(client):
    admin_token=token(client,"admin@example.com","AdminPassword!123"); ah={"Authorization":f"Bearer {admin_token}"}
    project=client.post("/api/v1/projects",headers=ah,json={"name":"Edit notice project","start_date":"2026-11-01","target_date":"2026-12-31","member_ids":[2]}).json()
    task=client.post("/api/v1/tasks",headers=ah,json={"title":"Edit notice task","project_id":project["id"],"assignee_id":2,"due_date":"2026-12-01","priority":"low"}).json()
    employee_token=token(client,"employee@example.com","EmployeePassword!123"); eh={"Authorization":f"Bearer {employee_token}"}
    payload={"title":task["title"],"description":task["description"],"project_id":project["id"],"assignee_id":2,"priority":"high","status":"todo","due_date":"2026-12-05"}
    assert client.put(f"/api/v1/tasks/{task['id']}",headers=ah,json=payload).status_code==200
    rows=client.get("/api/v1/notifications",headers=eh).json()["items"]
    notice=next(n for n in rows if n["type"]=="task_updated" and n["related_entity_id"]==task["id"])
    assert "deadline" in notice["message"] and "priority" in notice["message"]
    count=sum(n["type"]=="task_updated" and n["related_entity_id"]==task["id"] for n in rows)
    assert client.put(f"/api/v1/tasks/{task['id']}",headers=ah,json=payload).status_code==200
    rows_again=client.get("/api/v1/notifications",headers=eh).json()["items"]
    assert sum(n["type"]=="task_updated" and n["related_entity_id"]==task["id"] for n in rows_again)==count


def test_global_search_returns_categories_and_enforces_employee_scope(client):
    admin=token(client,"admin@example.com","AdminPassword!123")
    ah={"Authorization":f"Bearer {admin}"}
    outsider=client.post("/api/v1/users",headers=ah,json={"full_name":"Needle Person","email":"needle@example.com","password":"NeedlePassword!123","role":"employee"}).json()
    project=client.post("/api/v1/projects",headers=ah,json={"name":"Needle Project","description":"Searchable project","start_date":"2026-01-01","target_date":"2026-12-31","member_ids":[2]}).json()
    task=client.post("/api/v1/tasks",headers=ah,json={"title":"Needle Task","project_id":project["id"],"assignee_id":2,"due_date":"2026-12-01"}).json()
    team=client.post("/api/v1/teams",headers=ah,json={"name":"Needle Team","description":"Searchable team","member_ids":[2]}).json()

    assert client.get("/api/v1/search",params={"q":"Needle"}).status_code==401
    admin_results=client.get("/api/v1/search",headers=ah,params={"q":"Needle"})
    assert admin_results.status_code==200
    assert {item["type"] for item in admin_results.json()["results"]}=={"project","task","person","team"}
    assert outsider["email"] in {item.get("email") for item in admin_results.json()["results"] if item["type"]=="person"}
    assert client.get("/api/v1/search",headers=ah,params={"q":"Needle","type":"tasks","page":1,"limit":1}).json()["total"]==1

    employee=token(client,"employee@example.com","EmployeePassword!123")
    eh={"Authorization":f"Bearer {employee}"}
    employee_results=client.get("/api/v1/search",headers=eh,params={"q":"Needle"}).json()
    assert {item["id"] for item in employee_results["results"] if item["type"]=="project"}=={project["id"]}
    assert {item["id"] for item in employee_results["results"] if item["type"]=="task"}=={task["id"]}
    assert employee_results["counts"]["people"]==0
    assert employee_results["counts"]["teams"]==0
    assert client.get("/api/v1/search",headers=ah,params={"q":"x"}).status_code==422
