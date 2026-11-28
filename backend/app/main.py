from datetime import date, datetime, timedelta, timezone
from contextlib import asynccontextmanager
from enum import Enum
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import Boolean, Date, DateTime, Enum as SqlEnum, ForeignKey, String, Text, asc, create_engine, desc, func, or_, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

from app.core.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer = HTTPBearer(auto_error=False)

class Base(DeclarativeBase): pass
class Role(str, Enum): admin="admin"; manager="manager"; employee="employee"
class TaskStatus(str, Enum): todo="todo"; in_progress="in_progress"; done="done"
class Priority(str, Enum): low="low"; medium="medium"; high="high"

class User(Base):
    __tablename__="users"
    id: Mapped[int]=mapped_column(primary_key=True)
    full_name: Mapped[str]=mapped_column(String(120))
    email: Mapped[str]=mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str]=mapped_column(String(255))
    role: Mapped[Role]=mapped_column(SqlEnum(Role), default=Role.employee)
    is_active: Mapped[bool]=mapped_column(Boolean, default=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=lambda:datetime.now(timezone.utc))
    updated_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=lambda:datetime.now(timezone.utc), onupdate=lambda:datetime.now(timezone.utc))
    owned_projects: Mapped[list["Project"]]=relationship(back_populates="owner",foreign_keys="Project.owner_id")
    assigned_tasks: Mapped[list["Task"]]=relationship(back_populates="assignee",foreign_keys="Task.assignee_id")
    created_tasks: Mapped[list["Task"]]=relationship(back_populates="creator",foreign_keys="Task.created_by")
    teams: Mapped[list["Team"]]=relationship(secondary="team_members",back_populates="members")
    projects: Mapped[list["Project"]]=relationship(secondary="project_members",back_populates="members")

class Project(Base):
    __tablename__="projects"
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(180))
    description: Mapped[str]=mapped_column(Text, default="")
    owner_id: Mapped[int]=mapped_column(ForeignKey("users.id"),index=True)
    team_id: Mapped[Optional[int]]=mapped_column(ForeignKey("teams.id",ondelete="SET NULL"),nullable=True,index=True)
    start_date: Mapped[date]=mapped_column(Date)
    target_date: Mapped[date]=mapped_column(Date,index=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=lambda:datetime.now(timezone.utc))
    updated_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=lambda:datetime.now(timezone.utc), onupdate=lambda:datetime.now(timezone.utc))
    owner: Mapped[User]=relationship(back_populates="owned_projects",foreign_keys=[owner_id])
    tasks: Mapped[list["Task"]]=relationship(back_populates="project",cascade="all, delete-orphan")
    members: Mapped[list[User]]=relationship(secondary="project_members",back_populates="projects")
    team: Mapped[Optional["Team"]]=relationship(back_populates="projects")

class ProjectMember(Base):
    __tablename__="project_members"
    project_id: Mapped[int]=mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    added_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=lambda:datetime.now(timezone.utc))

class Task(Base):
    __tablename__="tasks"
    id: Mapped[int]=mapped_column(primary_key=True)
    title: Mapped[str]=mapped_column(String(180))
    description: Mapped[str]=mapped_column(Text, default="")
    project_id: Mapped[int]=mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    assignee_id: Mapped[int]=mapped_column(ForeignKey("users.id"), index=True)
    created_by: Mapped[int]=mapped_column(ForeignKey("users.id"))
    priority: Mapped[Priority]=mapped_column(SqlEnum(Priority), default=Priority.medium,index=True)
    status: Mapped[TaskStatus]=mapped_column(SqlEnum(TaskStatus), default=TaskStatus.todo,index=True)
    due_date: Mapped[date]=mapped_column(Date,index=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=lambda:datetime.now(timezone.utc))
    updated_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=lambda:datetime.now(timezone.utc), onupdate=lambda:datetime.now(timezone.utc))
    project: Mapped[Project]=relationship(back_populates="tasks")
    assignee: Mapped[User]=relationship(back_populates="assigned_tasks",foreign_keys=[assignee_id])
    creator: Mapped[User]=relationship(back_populates="created_tasks",foreign_keys=[created_by])

class Team(Base):
    __tablename__="teams"
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(160))
    description: Mapped[str]=mapped_column(Text, default="")
    manager_id: Mapped[int]=mapped_column(ForeignKey("users.id"),index=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=lambda:datetime.now(timezone.utc))
    manager: Mapped[User]=relationship(foreign_keys=[manager_id])
    members: Mapped[list[User]]=relationship(secondary="team_members",back_populates="teams")
    projects: Mapped[list[Project]]=relationship(back_populates="team")

class TeamMember(Base):
    __tablename__="team_members"
    team_id: Mapped[int]=mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    joined_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=lambda:datetime.now(timezone.utc))

class Activity(Base):
    __tablename__="activities"
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey("users.id"))
    project_id: Mapped[Optional[int]]=mapped_column(ForeignKey("projects.id", ondelete="SET NULL"), nullable=True,index=True)
    task_id: Mapped[Optional[int]]=mapped_column(ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True,index=True)
    action: Mapped[str]=mapped_column(String(80))
    description: Mapped[str]=mapped_column(String(255))
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=lambda:datetime.now(timezone.utc),index=True)

class DemoSeedRecord(Base):
    __tablename__="demo_seed_records"
    id: Mapped[int]=mapped_column(primary_key=True)
    seed_key: Mapped[str]=mapped_column(String(255),unique=True,index=True)
    record_type: Mapped[str]=mapped_column(String(40))
    record_id: Mapped[int]=mapped_column()
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))

def db():
    session=SessionLocal()
    try: yield session
    finally: session.close()

def user_out(u): return {"id":u.id,"full_name":u.full_name,"email":u.email,"role":u.role.value,"is_active":u.is_active,"created_at":u.created_at}
def project_out(p, session):
    tasks=session.scalars(select(Task).where(Task.project_id==p.id)).all()
    owner=session.get(User,p.owner_id)
    team=session.get(Team,p.team_id) if p.team_id else None
    completed=sum(t.status==TaskStatus.done for t in tasks)
    in_progress=sum(t.status==TaskStatus.in_progress for t in tasks)
    todo=sum(t.status==TaskStatus.todo for t in tasks)
    project_status="completed" if tasks and completed==len(tasks) else "overdue" if p.target_date<date.today() else "active"
    return {"id":p.id,"name":p.name,"description":p.description,"owner_id":p.owner_id,"owner_role":owner.role.value,"manager":owner.full_name,"team_id":p.team_id,"team":team.name if team else None,"start_date":p.start_date,"target_date":p.target_date,"status":project_status,"total_tasks":len(tasks),"completed_tasks":completed,"in_progress_tasks":in_progress,"todo_tasks":todo,"progress":round(100*completed/len(tasks)) if tasks else 0}
def task_out(t, session):
    p=session.get(Project,t.project_id); u=session.get(User,t.assignee_id); creator=session.get(User,t.created_by)
    return {"id":t.id,"title":t.title,"description":t.description,"project_id":t.project_id,"project":p.name if p else "","assignee_id":t.assignee_id,"assignee":u.full_name if u else "","created_by":t.created_by,"assigned_by":creator.full_name if creator else "","priority":t.priority.value,"status":t.status.value,"due_date":t.due_date,"created_at":t.created_at,"updated_at":t.updated_at}
def team_out(t, session):
    members=[]
    for row in session.scalars(select(TeamMember).where(TeamMember.team_id==t.id)).all():
        m=session.get(User,row.user_id)
        if m:
            count=session.scalar(select(func.count(Task.id)).join(Project,Project.id==Task.project_id).where(Task.assignee_id==m.id,Project.owner_id==t.manager_id)) or 0
            item=user_out(m);item["task_count"]=count;members.append(item)
    projects=session.scalars(select(Project).where(Project.team_id==t.id)).all()
    task_count=session.scalar(select(func.count(Task.id)).join(Project,Project.id==Task.project_id).where(Project.team_id==t.id)) or 0
    return {"id":t.id,"name":t.name,"description":t.description,"manager_id":t.manager_id,"manager":session.get(User,t.manager_id).full_name,"members":members,"projects":[{"id":p.id,"name":p.name} for p in projects],"task_count":task_count}
def project_access(p, u, s):
    return u.role==Role.admin or p.owner_id==u.id or s.scalar(select(ProjectMember.user_id).where(ProjectMember.project_id==p.id,ProjectMember.user_id==u.id)) is not None
def current_user(credentials:Optional[HTTPAuthorizationCredentials]=Depends(bearer), s:Session=Depends(db)):
    if not credentials:raise HTTPException(401,"Authentication required")
    token=credentials.credentials
    try: uid=int(jwt.decode(token,settings.secret_key,algorithms=[settings.algorithm])["sub"])
    except (JWTError,ValueError,KeyError): raise HTTPException(401,"Invalid or expired session")
    u=s.get(User,uid)
    if not u or not u.is_active: raise HTTPException(401,"Account unavailable")
    return u
def roles(*allowed):
    def check(u:User=Depends(current_user)):
        if u.role not in allowed: raise HTTPException(403,"Not permitted")
        return u
    return check
def protect_last_admin(s:Session,target:User,new_role:Optional[Role]=None,new_active:Optional[bool]=None):
    removing_admin=target.role==Role.admin and ((new_role is not None and new_role!=Role.admin) or (new_active is False and target.is_active))
    if removing_admin and (s.scalar(select(func.count(User.id)).where(User.role==Role.admin,User.is_active.is_(True))) or 0)<=1:
        raise HTTPException(409,"Keep at least one active administrator")

class Login(BaseModel): email: EmailStr; password:str
class UserCreate(BaseModel): full_name:str=Field(min_length=2); email:EmailStr; password:str=Field(min_length=12); role:Role=Role.employee
class UserUpdate(BaseModel): full_name:Optional[str]=None; email:Optional[EmailStr]=None; role:Optional[Role]=None
class ProjectCreate(BaseModel): name:str=Field(min_length=1,max_length=180); description:str=Field(default="",max_length=5000); start_date:date; target_date:date; member_ids:list[int]=[]; manager_id:Optional[int]=None; team_id:Optional[int]=None
class TaskCreate(BaseModel): title:str=Field(min_length=1,max_length=180); description:str=Field(default="",max_length=5000); project_id:int; assignee_id:int; priority:Priority=Priority.medium; status:TaskStatus=TaskStatus.todo; due_date:date
class StatusUpdate(BaseModel): status:TaskStatus
class TeamCreate(BaseModel): name:str=Field(min_length=1,max_length=160); description:str=Field(default="",max_length=5000); member_ids:list[int]=[]
class TeamUpdate(BaseModel): name:str=Field(min_length=1,max_length=160); description:str=Field(default="",max_length=5000); member_ids:list[int]=[]

@asynccontextmanager
async def lifespan(_app):
    Base.metadata.create_all(engine)
    yield

app=FastAPI(title="Team Task Manager API",version="1.0.0",lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=settings.cors_origins,allow_credentials=True,allow_methods=["*"],allow_headers=["*"])
@app.get("/")
@app.get("/api/v1")
def api_info(): return {"message":"Team Task Manager API is running","api_base":"/api/v1","docs":"/docs","health":"/health"}
@app.get("/health")
def health(): return {"status":"ok"}

@app.post("/api/v1/auth/login")
def login(body:Login,s:Session=Depends(db)):
    u=s.scalar(select(User).where(User.email==body.email.lower()))
    if not u or not pwd.verify(body.password,u.hashed_password) or not u.is_active: raise HTTPException(401,"Email or password is incorrect")
    token=jwt.encode({"sub":str(u.id),"exp":datetime.now(timezone.utc)+timedelta(minutes=settings.access_token_minutes)},settings.secret_key,algorithm=settings.algorithm)
    return {"access_token":token,"token_type":"bearer","user":user_out(u)}
@app.post("/api/v1/auth/logout",status_code=204)
def logout(): return Response(status_code=204)
@app.get("/api/v1/auth/me")
def me(u:User=Depends(current_user)): return user_out(u)

@app.get("/api/v1/users")
def list_users(search:str="",role:Optional[Role]=None,is_active:Optional[bool]=None,sort_by:str="full_name",descending:bool=False,offset:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=500),s:Session=Depends(db),u:User=Depends(roles(Role.admin,Role.manager))):
    q=select(User)
    if u.role==Role.manager: q=q.where(User.role==Role.employee)
    if role: q=q.where(User.role==role)
    if is_active is not None:q=q.where(User.is_active.is_(is_active))
    if search: q=q.where((User.full_name.ilike(f"%{search}%"))|(User.email.ilike(f"%{search}%")))
    col={"full_name":User.full_name,"email":User.email,"role":User.role,"created_at":User.created_at}.get(sort_by,User.full_name)
    return [user_out(x) for x in s.scalars(q.order_by(desc(col) if descending else asc(col)).offset(offset).limit(limit)).all()]
@app.get("/api/v1/users/{user_id}")
def get_user(user_id:int,s:Session=Depends(db),u:User=Depends(current_user)):
    x=s.get(User,user_id)
    if not x:raise HTTPException(404,"User not found")
    if u.role==Role.admin or x.id==u.id:return user_out(x)
    if u.role==Role.manager and x.role==Role.employee:
        allowed=s.scalar(select(ProjectMember.project_id).join(Project,Project.id==ProjectMember.project_id).where(Project.owner_id==u.id,ProjectMember.user_id==x.id))
        if allowed:return user_out(x)
    raise HTTPException(404,"User not found")
@app.post("/api/v1/users",status_code=201)
def create_user(b:UserCreate,s:Session=Depends(db),u:User=Depends(roles(Role.admin))):
    if s.scalar(select(User).where(User.email==b.email.lower())): raise HTTPException(409,"Email already exists")
    x=User(full_name=b.full_name,email=b.email.lower(),hashed_password=pwd.hash(b.password),role=b.role);s.add(x);s.commit();s.refresh(x);return user_out(x)
@app.put("/api/v1/users/{user_id}")
def update_user(user_id:int,b:UserUpdate,s:Session=Depends(db),u:User=Depends(roles(Role.admin))):
    x=s.get(User,user_id)
    if not x: raise HTTPException(404,"User not found")
    values=b.model_dump(exclude_unset=True)
    protect_last_admin(s,x,new_role=values.get("role"))
    if "email" in values and s.scalar(select(User).where(User.email==values["email"].lower(),User.id!=user_id)):raise HTTPException(409,"Email already exists")
    for k,v in values.items(): setattr(x,k,v.lower() if k=="email" else v)
    s.commit();return user_out(x)
@app.patch("/api/v1/users/{user_id}/status")
def toggle_user(user_id:int,s:Session=Depends(db),u:User=Depends(roles(Role.admin))):
    x=s.get(User,user_id)
    if not x: raise HTTPException(404,"User not found")
    if x.id==u.id: raise HTTPException(400,"You cannot deactivate your own account")
    protect_last_admin(s,x,new_active=not x.is_active)
    x.is_active=not x.is_active;s.commit();return user_out(x)
@app.delete("/api/v1/users/{user_id}",status_code=204)
def deactivate_user(user_id:int,s:Session=Depends(db),u:User=Depends(roles(Role.admin))):
    x=s.get(User,user_id)
    if not x: raise HTTPException(404,"User not found")
    if x.id==u.id: raise HTTPException(400,"You cannot deactivate your own account")
    protect_last_admin(s,x,new_active=False)
    x.is_active=False;s.commit();return Response(status_code=204)

@app.get("/api/v1/projects")
def projects(sort_by:str="target_date",descending:bool=False,offset:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=500),s:Session=Depends(db),u:User=Depends(current_user)):
    q=select(Project)
    if u.role==Role.manager:q=q.where(Project.owner_id==u.id)
    elif u.role==Role.employee:q=q.where(or_(Project.id.in_(select(ProjectMember.project_id).where(ProjectMember.user_id==u.id)),Project.id.in_(select(Task.project_id).where(Task.assignee_id==u.id))))
    col={"name":Project.name,"start_date":Project.start_date,"target_date":Project.target_date,"created_at":Project.created_at}.get(sort_by,Project.target_date)
    return [project_out(p,s) for p in s.scalars(q.order_by(desc(col) if descending else asc(col)).offset(offset).limit(limit)).all()]
@app.post("/api/v1/projects",status_code=201)
def create_project(b:ProjectCreate,s:Session=Depends(db),u:User=Depends(roles(Role.admin,Role.manager))):
    if b.target_date < b.start_date: raise HTTPException(422,"Target date must be after start date")
    owner=u
    if u.role==Role.admin and b.manager_id:
        owner=s.get(User,b.manager_id)
        if not owner or owner.role!=Role.manager:raise HTTPException(422,"Project owner must be a manager")
    if u.role==Role.manager and b.manager_id and b.manager_id!=u.id:raise HTTPException(403,"Managers cannot assign project ownership")
    if b.team_id:
        team=s.get(Team,b.team_id)
        if not team or (u.role==Role.manager and team.manager_id!=u.id):raise HTTPException(404,"Team not found")
    p=Project(name=b.name,description=b.description,owner_id=owner.id,team_id=b.team_id,start_date=b.start_date,target_date=b.target_date);s.add(p);s.flush()
    for uid in set(b.member_ids):
        m=s.get(User,uid)
        if not m or m.role!=Role.employee: raise HTTPException(422,"Project members must be employees")
        s.add(ProjectMember(project_id=p.id,user_id=uid))
    s.commit();s.refresh(p);return project_out(p,s)
@app.get("/api/v1/projects/{project_id}")
def get_project(project_id:int,s:Session=Depends(db),u:User=Depends(current_user)):
    p=s.get(Project,project_id)
    if not p or not project_access(p,u,s):raise HTTPException(404,"Project not found")
    return project_out(p,s)
@app.get("/api/v1/projects/{project_id}/members")
def project_members(project_id:int,s:Session=Depends(db),u:User=Depends(current_user)):
    p=s.get(Project,project_id)
    if not p or not project_access(p,u,s):raise HTTPException(404,"Project not found")
    rows=s.scalars(select(ProjectMember).where(ProjectMember.project_id==project_id)).all()
    return [user_out(s.get(User,row.user_id)) for row in rows]
@app.post("/api/v1/projects/{project_id}/members",status_code=201)
def add_project_member(project_id:int,b:dict,s:Session=Depends(db),u:User=Depends(current_user)):
    p=s.get(Project,project_id)
    if not p or (u.role!=Role.admin and p.owner_id!=u.id):raise HTTPException(404,"Project not found")
    m=s.get(User,b.get("user_id"))
    if not m or m.role!=Role.employee:raise HTTPException(422,"Project members must be employees")
    existing=s.get(ProjectMember,(project_id,m.id))
    if not existing:s.add(ProjectMember(project_id=project_id,user_id=m.id));s.commit()
    return user_out(m)
@app.delete("/api/v1/projects/{project_id}/members/{user_id}",status_code=204)
def remove_project_member(project_id:int,user_id:int,s:Session=Depends(db),u:User=Depends(current_user)):
    p=s.get(Project,project_id)
    if not p or (u.role!=Role.admin and p.owner_id!=u.id):raise HTTPException(404,"Project not found")
    if s.scalar(select(Task.id).where(Task.project_id==project_id,Task.assignee_id==user_id)):raise HTTPException(409,"Reassign this member's tasks before removing them")
    row=s.get(ProjectMember,(project_id,user_id))
    if row:s.delete(row);s.commit()
    return Response(status_code=204)
@app.put("/api/v1/projects/{project_id}")
def edit_project(project_id:int,b:ProjectCreate,s:Session=Depends(db),u:User=Depends(current_user)):
    p=s.get(Project,project_id)
    if not p or (u.role!=Role.admin and p.owner_id!=u.id):raise HTTPException(404,"Project not found")
    if b.target_date<b.start_date:raise HTTPException(422,"Target date must be after start date")
    requested=set(b.member_ids)
    assigned=set(s.scalars(select(Task.assignee_id).where(Task.project_id==p.id)).all())
    if not assigned.issubset(requested):raise HTTPException(409,"Reassign tasks before removing their assignees from this project")
    if u.role==Role.admin and b.manager_id:
        owner=s.get(User,b.manager_id)
        if not owner or owner.role!=Role.manager:raise HTTPException(422,"Project owner must be a manager")
        p.owner_id=owner.id
    elif u.role==Role.manager and b.manager_id and b.manager_id!=u.id:raise HTTPException(403,"Managers cannot assign project ownership")
    if b.team_id:
        team=s.get(Team,b.team_id)
        if not team or (u.role==Role.manager and team.manager_id!=u.id):raise HTTPException(404,"Team not found")
    p.team_id=b.team_id
    p.name=b.name;p.description=b.description;p.start_date=b.start_date;p.target_date=b.target_date
    s.query(ProjectMember).filter_by(project_id=p.id).delete()
    for uid in set(b.member_ids):
        m=s.get(User,uid)
        if not m or m.role!=Role.employee:raise HTTPException(422,"Project members must be employees")
        s.add(ProjectMember(project_id=p.id,user_id=uid))
    s.add(Activity(user_id=u.id,project_id=p.id,action="project_updated",description=f"Updated project {p.name}"));s.commit();return project_out(p,s)
@app.delete("/api/v1/projects/{project_id}",status_code=204)
def delete_project(project_id:int,s:Session=Depends(db),u:User=Depends(roles(Role.admin))):
    p=s.get(Project,project_id)
    if not p:raise HTTPException(404,"Project not found")
    s.delete(p);s.commit();return Response(status_code=204)

@app.get("/api/v1/tasks")
def tasks(status_filter:Optional[TaskStatus]=Query(None,alias="status"),project_id:Optional[int]=None,priority:Optional[Priority]=None,assignee_id:Optional[int]=None,team_id:Optional[int]=None,due_before:Optional[date]=None,due_after:Optional[date]=None,overdue:bool=False,sort_by:str="due_date",descending:bool=False,offset:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=500),s:Session=Depends(db),u:User=Depends(current_user)):
    q=select(Task)
    if u.role==Role.employee:q=q.where(Task.assignee_id==u.id)
    elif u.role==Role.manager:q=q.join(Project,Project.id==Task.project_id).where(Project.owner_id==u.id)
    if status_filter:q=q.where(Task.status==status_filter)
    if project_id:q=q.where(Task.project_id==project_id)
    if priority:q=q.where(Task.priority==priority)
    if assignee_id and u.role!=Role.employee:q=q.where(Task.assignee_id==assignee_id)
    if team_id and u.role!=Role.employee:q=q.join(Project,Project.id==Task.project_id).where(Project.team_id==team_id)
    if due_before:q=q.where(Task.due_date<=due_before)
    if due_after:q=q.where(Task.due_date>=due_after)
    if overdue:q=q.where(Task.due_date<date.today(),Task.status!=TaskStatus.done)
    col={"title":Task.title,"priority":Task.priority,"status":Task.status,"due_date":Task.due_date,"created_at":Task.created_at,"updated_at":Task.updated_at}.get(sort_by,Task.due_date)
    return [task_out(t,s) for t in s.scalars(q.order_by(desc(col) if descending else asc(col)).offset(offset).limit(limit)).all()]
@app.post("/api/v1/tasks",status_code=201)
def create_task(b:TaskCreate,s:Session=Depends(db),u:User=Depends(roles(Role.admin,Role.manager))):
    p=s.get(Project,b.project_id);a=s.get(User,b.assignee_id)
    if not p or (u.role==Role.manager and p.owner_id!=u.id):raise HTTPException(404,"Project not found")
    if not a or a.role!=Role.employee:raise HTTPException(422,"Assignee must be an employee")
    if s.scalar(select(ProjectMember).where(ProjectMember.project_id==p.id,ProjectMember.user_id==a.id)) is None:raise HTTPException(422,"Add the assignee to the project before assigning a task")
    t=Task(**b.model_dump(),created_by=u.id);s.add(t);s.flush();s.add(Activity(user_id=u.id,project_id=p.id,task_id=t.id,action="task_created",description=f"Created task {t.title}"));s.commit();s.refresh(t);return task_out(t,s)
@app.get("/api/v1/tasks/{task_id}")
def get_task(task_id:int,s:Session=Depends(db),u:User=Depends(current_user)):
    t=s.get(Task,task_id)
    if not t or (u.role==Role.employee and t.assignee_id!=u.id):raise HTTPException(404,"Task not found")
    p=s.get(Project,t.project_id)
    if u.role==Role.manager and p.owner_id!=u.id:raise HTTPException(404,"Task not found")
    return task_out(t,s)
@app.patch("/api/v1/tasks/{task_id}/status")
def change_task_status(task_id:int,b:StatusUpdate,s:Session=Depends(db),u:User=Depends(current_user)):
    t=s.get(Task,task_id)
    if not t or (u.role==Role.employee and t.assignee_id!=u.id):raise HTTPException(404,"Task not found")
    if u.role==Role.manager and s.get(Project,t.project_id).owner_id!=u.id:raise HTTPException(404,"Task not found")
    t.status=b.status;s.add(Activity(user_id=u.id,project_id=t.project_id,task_id=t.id,action="status_changed",description=f"Updated {t.title} to {b.status.value}"));s.commit();return task_out(t,s)
@app.put("/api/v1/tasks/{task_id}")
def edit_task(task_id:int,b:TaskCreate,s:Session=Depends(db),u:User=Depends(roles(Role.admin,Role.manager))):
    t=s.get(Task,task_id)
    if not t:raise HTTPException(404,"Task not found")
    p=s.get(Project,t.project_id)
    if u.role==Role.manager and (p.owner_id!=u.id or b.project_id!=p.id):raise HTTPException(404,"Task not found")
    if not s.get(Project,b.project_id):raise HTTPException(404,"Project not found")
    a=s.get(User,b.assignee_id)
    if not a or a.role!=Role.employee:raise HTTPException(422,"Assignee must be an employee")
    if s.scalar(select(ProjectMember).where(ProjectMember.project_id==b.project_id,ProjectMember.user_id==a.id)) is None:raise HTTPException(422,"Add the assignee to the project before assigning a task")
    for k,v in b.model_dump().items():setattr(t,k,v)
    s.add(Activity(user_id=u.id,project_id=t.project_id,task_id=t.id,action="task_updated",description=f"Updated task {t.title}"));s.commit();return task_out(t,s)
@app.delete("/api/v1/tasks/{task_id}",status_code=204)
def delete_task(task_id:int,s:Session=Depends(db),u:User=Depends(roles(Role.admin,Role.manager))):
    t=s.get(Task,task_id)
    if not t:raise HTTPException(404,"Task not found")
    if u.role==Role.manager and s.get(Project,t.project_id).owner_id!=u.id:raise HTTPException(404,"Task not found")
    s.add(Activity(user_id=u.id,project_id=t.project_id,task_id=t.id,action="task_deleted",description=f"Deleted task {t.title}"));s.delete(t);s.commit();return Response(status_code=204)

@app.get("/api/v1/teams")
def teams(s:Session=Depends(db),u:User=Depends(current_user)):
    q=select(Team) if u.role==Role.admin else select(Team).where(Team.manager_id==u.id)
    return [team_out(t,s) for t in s.scalars(q).all()]
@app.get("/api/v1/teams/{team_id}")
def get_team(team_id:int,s:Session=Depends(db),u:User=Depends(current_user)):
    t=s.get(Team,team_id)
    if not t or (u.role==Role.manager and t.manager_id!=u.id) or u.role==Role.employee:raise HTTPException(404,"Team not found")
    return team_out(t,s)
@app.post("/api/v1/teams",status_code=201)
def create_team(b:TeamCreate,s:Session=Depends(db),u:User=Depends(roles(Role.admin,Role.manager))):
    t=Team(name=b.name,description=b.description,manager_id=u.id);s.add(t);s.flush()
    for uid in set(b.member_ids):
        m=s.get(User,uid)
        if not m or m.role!=Role.employee:raise HTTPException(422,"Team members must be employees")
        s.add(TeamMember(team_id=t.id,user_id=uid))
    s.commit();return team_out(t,s)
@app.put("/api/v1/teams/{team_id}")
def update_team(team_id:int,b:TeamUpdate,s:Session=Depends(db),u:User=Depends(roles(Role.admin,Role.manager))):
    t=s.get(Team,team_id)
    if not t or (u.role==Role.manager and t.manager_id!=u.id):raise HTTPException(404,"Team not found")
    members=[]
    for uid in set(b.member_ids):
        m=s.get(User,uid)
        if not m or m.role!=Role.employee:raise HTTPException(422,"Team members must be employees")
        members.append(uid)
    t.name=b.name;t.description=b.description
    s.query(TeamMember).filter_by(team_id=t.id).delete()
    for uid in members:s.add(TeamMember(team_id=t.id,user_id=uid))
    s.commit()
    return team_out(t,s)
@app.delete("/api/v1/teams/{team_id}",status_code=204)
def delete_team(team_id:int,s:Session=Depends(db),u:User=Depends(roles(Role.admin,Role.manager))):
    t=s.get(Team,team_id)
    if not t or (u.role==Role.manager and t.manager_id!=u.id):raise HTTPException(404,"Team not found")
    s.delete(t);s.commit();return Response(status_code=204)
@app.post("/api/v1/teams/{team_id}/members",status_code=201)
def add_team_member(team_id:int,b:dict,s:Session=Depends(db),u:User=Depends(roles(Role.admin,Role.manager))):
    t=s.get(Team,team_id)
    if not t or (u.role==Role.manager and t.manager_id!=u.id):raise HTTPException(404,"Team not found")
    m=s.get(User,b.get("user_id"))
    if not m or m.role!=Role.employee:raise HTTPException(422,"Team members must be employees")
    row=s.get(TeamMember,(team_id,m.id))
    if not row:s.add(TeamMember(team_id=team_id,user_id=m.id));s.commit()
    return user_out(m)
@app.delete("/api/v1/teams/{team_id}/members/{user_id}",status_code=204)
def remove_team_member(team_id:int,user_id:int,s:Session=Depends(db),u:User=Depends(roles(Role.admin,Role.manager))):
    t=s.get(Team,team_id)
    if not t or (u.role==Role.manager and t.manager_id!=u.id):raise HTTPException(404,"Team not found")
    row=s.get(TeamMember,(team_id,user_id))
    if row:s.delete(row);s.commit()
    return Response(status_code=204)
@app.get("/api/v1/dashboard/summary")
def dashboard(s:Session=Depends(db),u:User=Depends(current_user)):
    tq=select(Task);pq=select(Project)
    if u.role==Role.employee:tq=tq.where(Task.assignee_id==u.id);pq=pq.where(or_(Project.id.in_(select(ProjectMember.project_id).where(ProjectMember.user_id==u.id)),Project.id.in_(select(Task.project_id).where(Task.assignee_id==u.id))))
    if u.role==Role.manager:tq=tq.join(Project,Project.id==Task.project_id).where(Project.owner_id==u.id);pq=pq.where(Project.owner_id==u.id)
    ts=s.scalars(tq).all();ps=s.scalars(pq).all()
    aq=select(Activity).outerjoin(Project,Project.id==Activity.project_id).outerjoin(Task,Task.id==Activity.task_id).order_by(Activity.created_at.desc()).limit(8)
    if u.role==Role.manager:aq=aq.where(Project.owner_id==u.id)
    elif u.role==Role.employee:aq=aq.where((Activity.user_id==u.id)|(Task.assignee_id==u.id))
    acts=s.scalars(aq).all()
    overdue=[t for t in ts if t.due_date<date.today() and t.status!=TaskStatus.done]
    completed=sum(t.status==TaskStatus.done for t in ts)
    total_users=s.scalar(select(func.count(User.id))) if u.role==Role.admin else None
    total_managers=s.scalar(select(func.count(User.id)).where(User.role==Role.manager,User.is_active.is_(True))) if u.role==Role.admin else None
    total_employees=s.scalar(select(func.count(User.id)).where(User.role==Role.employee,User.is_active.is_(True))) if u.role==Role.admin else None
    upcoming=[t for t in sorted(ts,key=lambda x:x.due_date) if t.due_date>=date.today() and t.status!=TaskStatus.done]
    return {"total_tasks":len(ts),"todo":sum(t.status==TaskStatus.todo for t in ts),"in_progress":sum(t.status==TaskStatus.in_progress for t in ts),"completed":completed,"overdue":len(overdue),"overall_completion":round(100*completed/len(ts)) if ts else 0,"total_projects":len(ps),"projects":[project_out(p,s) for p in ps],"tasks":[task_out(t,s) for t in upcoming[:8]],"overdue_tasks":[task_out(t,s) for t in sorted(overdue,key=lambda x:x.due_date)[:8]],"total_users":total_users,"total_managers":total_managers,"total_employees":total_employees,"recent_activity":[{"description":a.description,"created_at":a.created_at} for a in acts]}
@app.get("/api/v1/profile")
def profile(u:User=Depends(current_user)):return user_out(u)
@app.put("/api/v1/profile")
def update_profile(b:UserUpdate,s:Session=Depends(db),u:User=Depends(current_user)):
    values=b.model_dump(exclude_unset=True,exclude={"role"})
    if "email" in values and s.scalar(select(User).where(User.email==values["email"].lower(),User.id!=u.id)):raise HTTPException(409,"Email already exists")
    for k,v in values.items():setattr(u,k,v.lower() if k=="email" else v)
    s.commit();return user_out(u)
@app.patch("/api/v1/profile/password")
def change_password(b:dict,s:Session=Depends(db),u:User=Depends(current_user)):
    current=b.get("current_password","");new=b.get("new_password","")
    if not pwd.verify(current,u.hashed_password):raise HTTPException(400,"Current password is incorrect")
    if len(new)<12:raise HTTPException(422,"New password must have at least 12 characters")
    u.hashed_password=pwd.hash(new);s.commit();return {"message":"Password changed"}
@app.get("/api/v1/activity")
def activity(s:Session=Depends(db),u:User=Depends(current_user)):
    q=select(Activity).outerjoin(Project,Project.id==Activity.project_id).outerjoin(Task,Task.id==Activity.task_id).order_by(Activity.created_at.desc()).limit(50)
    if u.role==Role.employee:q=q.where((Activity.user_id==u.id)|(Task.assignee_id==u.id))
    elif u.role==Role.manager:q=q.where(Project.owner_id==u.id)
    return [{"id":a.id,"description":a.description,"action":a.action,"created_at":a.created_at,"user_id":a.user_id,"project_id":a.project_id,"task_id":a.task_id} for a in s.scalars(q).all()]
