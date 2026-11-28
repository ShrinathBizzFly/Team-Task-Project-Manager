"""Run a create/login/project/task/status smoke flow against DATABASE_URL."""
import secrets
import sys
from datetime import date, timedelta
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from app.main import (Activity, Project, ProjectMember, Role, SessionLocal,
                      Team, TeamMember, Task, User, app, pwd)

def main():
    stamp=secrets.token_hex(6)
    admin_email=f"smoke-admin-{stamp}@example.com"
    employee_email=f"smoke-employee-{stamp}@example.com"
    password=secrets.token_urlsafe(18)
    project_id=None
    ids=[]
    with SessionLocal() as s:
        admin=User(full_name="Smoke Admin",email=admin_email,hashed_password=pwd.hash(password),role=Role.admin)
        employee=User(full_name="Smoke Employee",email=employee_email,hashed_password=pwd.hash(password),role=Role.employee)
        s.add_all([admin,employee]);s.commit();ids=[admin.id,employee.id]
    try:
        with TestClient(app) as client:
            a=client.post("/api/v1/auth/login",json={"email":admin_email,"password":password})
            assert a.status_code==200,a.text
            ah={"Authorization":f"Bearer {a.json()['access_token']}"}
            team=client.post("/api/v1/teams",headers=ah,json={"name":f"Smoke team {stamp}","member_ids":[ids[1]]})
            assert team.status_code==201,team.text
            p=client.post("/api/v1/projects",headers=ah,json={"name":f"Smoke {stamp}","start_date":str(date.today()),"target_date":str(date.today()+timedelta(days=10)),"member_ids":[ids[1]],"team_id":team.json()["id"]})
            assert p.status_code==201,p.text
            project_id=p.json()["id"]
            alternate=client.post("/api/v1/projects",headers=ah,json={"name":f"Smoke alternate {stamp}","start_date":str(date.today()),"target_date":str(date.today()+timedelta(days=10)),"member_ids":[ids[1]],"team_id":team.json()["id"]})
            assert alternate.status_code==201,alternate.text
            choices=client.get("/api/v1/projects",headers=ah)
            smoke_projects=[row for row in choices.json() if row["name"].startswith(f"Smoke")]
            assert {row["id"] for row in smoke_projects}=={project_id,alternate.json()["id"]}
            team_detail=client.get(f"/api/v1/teams/{team.json()['id']}",headers=ah)
            assert team_detail.status_code==200 and team_detail.json()["projects"][0]["id"]==project_id,team_detail.text
            t=client.post("/api/v1/tasks",headers=ah,json={"title":"Smoke task","project_id":project_id,"assignee_id":ids[1],"due_date":str(date.today()+timedelta(days=2))})
            assert t.status_code==201,t.text
            e=client.post("/api/v1/auth/login",json={"email":employee_email,"password":password})
            assert e.status_code==200,e.text
            eh={"Authorization":f"Bearer {e.json()['access_token']}"}
            changed=client.patch(f"/api/v1/tasks/{t.json()['id']}/status",headers=eh,json={"status":"done"})
            assert changed.status_code==200 and changed.json()["status"]=="done",changed.text
            detail=client.get(f"/api/v1/projects/{project_id}",headers=eh)
            assert detail.status_code==200 and detail.json()["progress"]==100,detail.text
            reopened=client.get(f"/api/v1/tasks/{t.json()['id']}",headers=eh)
            assert reopened.status_code==200 and reopened.json()["project_id"]==project_id and reopened.json()["project"]==p.json()["name"],reopened.text
            with SessionLocal() as s:
                stored=s.get(Task,t.json()["id"])
                assert stored is not None and stored.project_id==project_id
            print("PostgreSQL API smoke flow: login, project/team assignment, task save/reopen association, employee status update, progress OK")
    finally:
        with SessionLocal() as s:
            s.execute(delete(Activity).where(Activity.user_id.in_(ids)))
            s.execute(delete(TeamMember).where(TeamMember.user_id.in_(ids)))
            s.execute(delete(ProjectMember).where(ProjectMember.user_id.in_(ids)))
            s.execute(delete(Task).where(Task.assignee_id.in_(ids)|Task.created_by.in_(ids)))
            s.execute(delete(Project).where(Project.owner_id.in_(ids)))
            s.execute(delete(Team).where(Team.manager_id.in_(ids)))
            s.execute(delete(User).where(User.id.in_(ids)))
            s.commit()

if __name__=="__main__":main()
