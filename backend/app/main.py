from datetime import date, datetime, timedelta, timezone
from contextlib import asynccontextmanager
import asyncio
from enum import Enum
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import Boolean, Date, DateTime, Enum as SqlEnum, ForeignKey, String, Text, and_, asc, cast, create_engine, desc, exists, false, func, or_, select, Index
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

from app.core.config import settings
from app.services.notification_service import NotificationService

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

class Notification(Base):
    __tablename__="notifications"
    __table_args__=(Index("ix_notifications_recipient_created", "recipient_id", "created_at"), Index("ix_notifications_recipient_read", "recipient_id", "is_read"))
    id: Mapped[int]=mapped_column(primary_key=True)
    recipient_id: Mapped[int]=mapped_column(ForeignKey("users.id",ondelete="CASCADE"),index=True)
    actor_id: Mapped[Optional[int]]=mapped_column(ForeignKey("users.id",ondelete="SET NULL"),nullable=True)
    title: Mapped[str]=mapped_column(String(180))
    message: Mapped[str]=mapped_column(String(500))
    type: Mapped[str]=mapped_column(String(40),index=True)
    related_entity_type: Mapped[Optional[str]]=mapped_column(String(40),nullable=True)
    related_entity_id: Mapped[Optional[int]]=mapped_column(nullable=True)
    is_read: Mapped[bool]=mapped_column(Boolean,default=False,index=True)
    dedupe_key: Mapped[Optional[str]]=mapped_column(String(255),unique=True,nullable=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),index=True)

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
class UserCreate(BaseModel): full_name:str=Field(min_length=2,max_length=120); email:EmailStr; password:str=Field(min_length=12); role:Role=Role.employee
class UserUpdate(BaseModel): full_name:Optional[str]=None; email:Optional[EmailStr]=None; role:Optional[Role]=None
class ProjectCreate(BaseModel): name:str=Field(min_length=1,max_length=180); description:str=Field(default="",max_length=5000); start_date:date; target_date:date; member_ids:list[int]=[]; manager_id:Optional[int]=None; team_id:Optional[int]=None
class TaskCreate(BaseModel): title:str=Field(min_length=1,max_length=180); description:str=Field(default="",max_length=5000); project_id:int; assignee_id:int; priority:Priority=Priority.medium; status:TaskStatus=TaskStatus.todo; due_date:date
class StatusUpdate(BaseModel): status:TaskStatus
class TeamCreate(BaseModel): name:str=Field(min_length=1,max_length=160); description:str=Field(default="",max_length=5000); member_ids:list[int]=[]
class TeamUpdate(BaseModel): name:str=Field(min_length=1,max_length=160); description:str=Field(default="",max_length=5000); member_ids:list[int]=[]
class NotificationReadUpdate(BaseModel): is_read:bool

notification_service=NotificationService(Notification)

def notify(s:Session, recipient_ids, *, actor_id=None, title, message, notification_type, entity_type=None, entity_id=None, dedupe_key=None):
    for recipient_id in set(recipient_ids):
        recipient=s.get(User,recipient_id)
        if recipient and recipient.is_active:
            key=f"{dedupe_key}:{recipient_id}" if dedupe_key else None
            recipient_entity_type=entity_type;recipient_entity_id=entity_id
            # Employees receive team membership notices but have no team read API.
            if entity_type=="team" and recipient.role==Role.employee:
                recipient_entity_type=None;recipient_entity_id=None
            notification_service.create(s,recipient_id=recipient_id,actor_id=actor_id,title=title,message=message,notification_type=notification_type,related_entity_type=recipient_entity_type,related_entity_id=recipient_entity_id,dedupe_key=key)

def active_admin_ids(s:Session):
    return list(s.scalars(select(User.id).where(User.role==Role.admin,User.is_active.is_(True))).all())

def notify_employee_assignment(s:Session,employee:User,manager_ids,*,actor:User,entity_type:str,entity_id:int,entity_name:str):
    if actor.role!=Role.admin or employee.role!=Role.employee:return
    managers=s.scalars(select(User.id).where(User.id.in_(set(manager_ids)),User.role==Role.manager,User.is_active.is_(True))).all()
    for manager_id in managers:
        notify(s,[manager_id],actor_id=actor.id,title="New Employee Added",message=f"Admin added {employee.full_name} to {entity_name}. You can now manage the employee's tasks and project assignments.",notification_type="employee_assigned",entity_type=entity_type,entity_id=entity_id)

def notification_out(n:Notification,s:Session,u:User):
    result={"id":n.id,"title":n.title,"message":n.message,"type":n.type,"is_read":n.is_read,"created_at":n.created_at,"actor_name":None,"related_entity_type":n.related_entity_type,"related_entity_id":n.related_entity_id,"related_project_id":None}
    actor=s.get(User,n.actor_id) if n.actor_id else None
    result["actor_name"]=actor.full_name if actor else None
    entity_type=n.related_entity_type; entity_id=n.related_entity_id
    allowed=False
    if entity_type=="project" and entity_id:
        p=s.get(Project,entity_id);allowed=bool(p and project_access(p,u,s))
        if allowed: result["related_project_id"]=p.id
    elif entity_type=="task" and entity_id:
        t=s.get(Task,entity_id)
        if t:
            p=s.get(Project,t.project_id)
            allowed=bool(u.role==Role.admin or (u.role==Role.manager and p and p.owner_id==u.id) or (u.role==Role.employee and t.assignee_id==u.id))
            if allowed: result["related_project_id"]=t.project_id
    elif entity_type=="team" and entity_id:
        team=s.get(Team,entity_id);allowed=bool(team and (u.role==Role.admin or (u.role==Role.manager and team.manager_id==u.id)))
    elif entity_type=="user" and entity_id:
        allowed=u.role==Role.admin or entity_id==u.id
    else: allowed=entity_type is None
    if not allowed:
        result.update(title="Workspace update",message="This item is no longer available.",related_entity_type=None,related_entity_id=None,related_project_id=None)
    return result

@asynccontextmanager
async def lifespan(_app):
    Base.metadata.create_all(engine)
    scheduler=asyncio.create_task(deadline_notification_loop()) if settings.notifications_scheduler_enabled else None
    try: yield
    finally:
        if scheduler:
            scheduler.cancel()
            try: await scheduler
            except asyncio.CancelledError: pass

def scan_deadline_notifications():
    if engine.dialect.name!="postgresql": return 0
    created=0; today=date.today(); soon=today+timedelta(days=settings.notification_deadline_soon_days)
    with SessionLocal() as s:
        with s.begin():
            locked=s.scalar(select(func.pg_try_advisory_xact_lock(761942018)))
            if not locked:return 0
            admins=active_admin_ids(s)
            for t in s.scalars(select(Task).where(Task.status!=TaskStatus.done,Task.due_date<=soon)).all():
                p=s.get(Project,t.project_id); recipients=set(admins)|{p.owner_id,t.assignee_id}
                kind="task_overdue" if t.due_date<today else "task_due_soon"
                label="overdue" if kind=="task_overdue" else "due soon"
                for rid in recipients:
                    n=notification_service.create(s,recipient_id=rid,title=f"Task {label}",message=f"{t.title} is {label}.",notification_type=kind,related_entity_type="task",related_entity_id=t.id,dedupe_key=f"{kind}:{t.id}:{t.due_date}:{rid}")
                    created+=bool(n)
            for p in s.scalars(select(Project).where(Project.target_date<=soon)).all():
                total=s.scalar(select(func.count(Task.id)).where(Task.project_id==p.id)) or 0
                done=s.scalar(select(func.count(Task.id)).where(Task.project_id==p.id,Task.status==TaskStatus.done)) or 0
                if total and total==done:continue
                kind="project_overdue" if p.target_date<today else "project_due_soon"
                label="overdue" if kind=="project_overdue" else "due soon"
                for rid in set(admins)|{p.owner_id}:
                    n=notification_service.create(s,recipient_id=rid,title=f"Project {label}",message=f"{p.name} is {label}.",notification_type=kind,related_entity_type="project",related_entity_id=p.id,dedupe_key=f"{kind}:{p.id}:{p.target_date}:{rid}")
                    created+=bool(n)
    return created

async def deadline_notification_loop():
    while True:
        try: await asyncio.to_thread(scan_deadline_notifications)
        except Exception: pass  # Do not log database details or secrets.
        await asyncio.sleep(settings.notification_scan_interval_seconds)

app=FastAPI(title="Team Task Manager API",version="1.0.0",lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=settings.cors_origins,allow_credentials=True,allow_methods=["*"],allow_headers=["*"])
@app.get("/")
@app.get("/api/v1")
def api_info(): return {"message":"Team Task Manager API is running","api_base":"/api/v1","docs":"/docs","health":"/health"}
@app.get("/health")
def health(): return {"status":"ok"}

@app.get("/api/v1/notifications")
def list_notifications(state:str=Query("all",pattern="^(all|unread|read)$"),offset:int=Query(0,ge=0),limit:int=Query(20,ge=1,le=100),order:str=Query("desc",pattern="^(asc|desc)$"),s:Session=Depends(db),u:User=Depends(current_user)):
    items,total=notification_service.list_for_recipient(s,u.id,state=state,offset=offset,limit=limit,order=order)
    return {"items":[notification_out(n,s,u) for n in items],"total":total,"offset":offset,"limit":limit,"unread_count":notification_service.unread_count(s,u.id)}
@app.get("/api/v1/notifications/unread-count")
def notification_unread_count(s:Session=Depends(db),u:User=Depends(current_user)):
    return {"unread_count":notification_service.unread_count(s,u.id)}
@app.patch("/api/v1/notifications/{notification_id}")
def update_notification_read(notification_id:int,b:NotificationReadUpdate,s:Session=Depends(db),u:User=Depends(current_user)):
    n=notification_service.set_read(s,u.id,notification_id,b.is_read)
    if not n:raise HTTPException(404,"Notification not found")
    s.commit();return notification_out(n,s,u)
@app.post("/api/v1/notifications/read-all")
def read_all_notifications(s:Session=Depends(db),u:User=Depends(current_user)):
    count=notification_service.mark_all_read(s,u.id);s.commit();return {"updated":count}
@app.delete("/api/v1/notifications/{notification_id}",status_code=204)
def delete_notification(notification_id:int,s:Session=Depends(db),u:User=Depends(current_user)):
    if not notification_service.delete(s,u.id,notification_id):raise HTTPException(404,"Notification not found")
    s.commit();return Response(status_code=204)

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

@app.get("/api/v1/search")
def global_search(q:str=Query(min_length=2,max_length=120),type_filter:str=Query("all",alias="type",pattern="^(all|projects|tasks|people|teams)$"),page:int=Query(1,ge=1),limit:int=Query(10,ge=1,le=50),s:Session=Depends(db),u:User=Depends(current_user)):
    term=q.strip()
    if len(term)<2:raise HTTPException(422,"Search query must contain at least 2 characters")
    escaped=term.replace("\\","\\\\").replace("%","\\%").replace("_","\\_")
    pattern=f"%{escaped}%"
    matches=lambda column:column.ilike(pattern,escape="\\")
    offset=(page-1)*limit

    project_has_tasks=exists(select(Task.id).where(Task.project_id==Project.id))
    project_has_open_tasks=exists(select(Task.id).where(Task.project_id==Project.id,Task.status!=TaskStatus.done))
    project_statuses={"completed":and_(project_has_tasks,~project_has_open_tasks),"overdue":and_(Project.target_date<date.today(),~and_(project_has_tasks,~project_has_open_tasks)),"active":and_(Project.target_date>=date.today(),~and_(project_has_tasks,~project_has_open_tasks))}
    project_search=[matches(Project.name),matches(Project.description),Project.owner.has(matches(User.full_name))]
    project_search.extend(condition for status_name,condition in project_statuses.items() if term.lower() in status_name)
    project_scope=[]
    if u.role==Role.manager:project_scope.append(Project.owner_id==u.id)
    elif u.role==Role.employee:
        project_scope.append(or_(Project.id.in_(select(ProjectMember.project_id).where(ProjectMember.user_id==u.id)),Project.id.in_(select(Task.project_id).where(Task.assignee_id==u.id))))
    project_where=and_(*project_scope,or_(*project_search))
    project_count=s.scalar(select(func.count(Project.id)).where(project_where)) or 0

    task_scope=[]
    if u.role==Role.employee:task_scope.append(Task.assignee_id==u.id)
    elif u.role==Role.manager:task_scope.append(Project.owner_id==u.id)
    task_search=or_(matches(Task.title),matches(Task.description),cast(Task.status,String).ilike(pattern,escape="\\"),cast(Task.priority,String).ilike(pattern,escape="\\"),matches(User.full_name),matches(Project.name))
    task_where=and_(*task_scope,task_search)
    task_count=s.scalar(select(func.count(Task.id)).join(Project,Project.id==Task.project_id).join(User,User.id==Task.assignee_id).where(task_where)) or 0

    if u.role==Role.admin:
        people_scope=[]
    elif u.role==Role.manager:
        people_scope=[and_(User.role==Role.employee,or_(User.id.in_(select(TeamMember.user_id).join(Team,Team.id==TeamMember.team_id).where(Team.manager_id==u.id)),User.id.in_(select(ProjectMember.user_id).join(Project,Project.id==ProjectMember.project_id).where(Project.owner_id==u.id)),User.id.in_(select(Task.assignee_id).join(Project,Project.id==Task.project_id).where(Project.owner_id==u.id))))]
    else:
        people_scope=[false()]
    people_search=[matches(User.full_name),matches(User.email),cast(User.role,String).ilike(pattern,escape="\\")]
    if "inactive" in term.lower() or "inact" in term.lower():people_search.append(User.is_active.is_(False))
    elif "active" in term.lower():people_search.append(User.is_active.is_(True))
    people_where=and_(*people_scope,or_(*people_search))
    people_count=s.scalar(select(func.count(User.id)).where(people_where)) or 0

    if u.role==Role.admin:team_scope=[]
    elif u.role==Role.manager:team_scope=[Team.manager_id==u.id]
    else:team_scope=[false()]
    member_match=exists(select(TeamMember.user_id).join(User,User.id==TeamMember.user_id).where(TeamMember.team_id==Team.id,or_(matches(User.full_name),matches(User.email),cast(User.role,String).ilike(pattern,escape="\\"))))
    manager_match=Team.manager.has(or_(matches(User.full_name),matches(User.email)))
    team_where=and_(*team_scope,or_(matches(Team.name),matches(Team.description),manager_match,member_match))
    team_count=s.scalar(select(func.count(Team.id)).where(team_where)) or 0

    counts={"projects":project_count,"tasks":task_count,"people":people_count,"teams":team_count}
    results=[]
    categories=("projects","tasks","people","teams") if type_filter=="all" else (type_filter,)
    if "projects" in categories:
        for project in s.scalars(select(Project).where(project_where).order_by(Project.name,Project.id).offset(offset).limit(limit)).all():
            item=project_out(project,s)
            results.append({"type":"project","id":project.id,"title":project.name,"description":project.description or "","status":item["status"],"progress":item["progress"],"completed_tasks":item["completed_tasks"],"total_tasks":item["total_tasks"],"due_date":project.target_date.isoformat(),"manager":item["manager"]})
    if "tasks" in categories:
        query=select(Task).join(Project,Project.id==Task.project_id).join(User,User.id==Task.assignee_id).where(task_where).order_by(Task.title,Task.id).offset(offset).limit(limit)
        for task in s.scalars(query).all():
            item=task_out(task,s)
            results.append({"type":"task","id":task.id,"title":task.title,"description":task.description or "","project_id":task.project_id,"project":item["project"],"assignee":item["assignee"],"priority":item["priority"],"status":item["status"],"due_date":task.due_date.isoformat()})
    if "people" in categories:
        for person in s.scalars(select(User).where(people_where).order_by(User.full_name,User.id).offset(offset).limit(limit)).all():
            results.append({"type":"person","id":person.id,"title":person.full_name,"description":person.email,"email":person.email,"role":person.role.value,"is_active":person.is_active})
    if "teams" in categories:
        for team in s.scalars(select(Team).where(team_where).order_by(Team.name,Team.id).offset(offset).limit(limit)).all():
            member_count=s.scalar(select(func.count(TeamMember.user_id)).where(TeamMember.team_id==team.id)) or 0
            manager=s.get(User,team.manager_id)
            results.append({"type":"team","id":team.id,"title":team.name,"description":team.description or "","manager":manager.full_name if manager else "","member_count":member_count})

    total=sum(counts.values()) if type_filter=="all" else counts[type_filter]
    total_pages=max((count+limit-1)//limit for count in (counts.values() if type_filter=="all" else [total]))
    return {"query":term,"type":type_filter,"page":page,"limit":limit,"total":total,"total_pages":total_pages,"has_more":page<total_pages,"counts":counts,"results":results}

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
    if b.role==Role.admin: raise HTTPException(403,"Administrators cannot be created through this form")
    if s.scalar(select(User).where(User.email==b.email.lower())): raise HTTPException(409,"Email already exists")
    x=User(full_name=b.full_name.strip(),email=b.email.lower(),hashed_password=pwd.hash(b.password),role=b.role)
    try:
        s.add(x);s.flush()
        title="Employee Account Created" if x.role==Role.employee else "Account created"
        message=f"A new employee account for {x.full_name} has been created successfully." if x.role==Role.employee else f"An account was created for {x.full_name}."
        notify(s,active_admin_ids(s),actor_id=u.id,title=title,message=message,notification_type="user_created",entity_type="user",entity_id=x.id);s.commit();s.refresh(x)
    except IntegrityError as error:
        s.rollback()
        # The unique constraint is authoritative if concurrent requests race.
        if s.scalar(select(User.id).where(User.email==b.email.lower())):
            raise HTTPException(409,"Email already exists") from error
        raise HTTPException(500,"Could not create account") from error
    return user_out(x)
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
    x.is_active=not x.is_active
    if x.is_active:notify(s,[x.id],actor_id=u.id,title="Account activated",message="Your account is active again.",notification_type="user_activated",entity_type="user",entity_id=x.id)
    notify(s,active_admin_ids(s),actor_id=u.id,title="Account status changed",message=f"Account status changed for {x.full_name}.",notification_type="user_status_changed",entity_type="user",entity_id=x.id)
    s.commit();return user_out(x)
@app.delete("/api/v1/users/{user_id}",status_code=204)
def deactivate_user(user_id:int,s:Session=Depends(db),u:User=Depends(roles(Role.admin))):
    x=s.get(User,user_id)
    if not x: raise HTTPException(404,"User not found")
    if x.id==u.id: raise HTTPException(400,"You cannot deactivate your own account")
    protect_last_admin(s,x,new_active=False)
    x.is_active=False;notify(s,active_admin_ids(s),actor_id=u.id,title="Account deactivated",message=f"Account deactivated for {x.full_name}.",notification_type="user_status_changed",entity_type="user",entity_id=x.id);s.commit();return Response(status_code=204)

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
    notify(s,active_admin_ids(s),actor_id=u.id,title="Project created",message=f"{p.name} was created.",notification_type="project_created",entity_type="project",entity_id=p.id)
    workspace_recipients=set(b.member_ids)
    if owner.role!=Role.admin:workspace_recipients.add(owner.id)
    notify(s,workspace_recipients,actor_id=u.id,title="Project workspace",message=f"You were added to {p.name}.",notification_type="project_created",entity_type="project",entity_id=p.id)
    manager_ids={owner.id}
    team=s.get(Team,b.team_id) if b.team_id else None
    for employee_id in set(b.member_ids):
        employee=s.get(User,employee_id)
        if employee:
            notify_employee_assignment(s,employee,manager_ids,actor=u,entity_type="project",entity_id=p.id,entity_name=p.name)
            if team and team.manager_id!=owner.id:notify_employee_assignment(s,employee,{team.manager_id},actor=u,entity_type="team",entity_id=team.id,entity_name=f"project {p.name} associated with team {team.name}")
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
    if not existing:
        s.add(ProjectMember(project_id=project_id,user_id=m.id));notify(s,[m.id],actor_id=u.id,title="Added to project",message=f"You were added to {p.name}.",notification_type="project_member_added",entity_type="project",entity_id=p.id)
        notify_employee_assignment(s,m,{p.owner_id},actor=u,entity_type="project",entity_id=p.id,entity_name=p.name)
        if p.team_id:
            team=s.get(Team,p.team_id)
            if team and team.manager_id!=p.owner_id:notify_employee_assignment(s,m,{team.manager_id},actor=u,entity_type="team",entity_id=team.id,entity_name=f"project {p.name} associated with team {team.name}")
        s.commit()
    return user_out(m)
@app.delete("/api/v1/projects/{project_id}/members/{user_id}",status_code=204)
def remove_project_member(project_id:int,user_id:int,s:Session=Depends(db),u:User=Depends(current_user)):
    p=s.get(Project,project_id)
    if not p or (u.role!=Role.admin and p.owner_id!=u.id):raise HTTPException(404,"Project not found")
    if s.scalar(select(Task.id).where(Task.project_id==project_id,Task.assignee_id==user_id)):raise HTTPException(409,"Reassign this member's tasks before removing them")
    row=s.get(ProjectMember,(project_id,user_id))
    if row:
        s.delete(row);notify(s,[user_id],actor_id=u.id,title="Removed from project",message=f"You were removed from {p.name}.",notification_type="project_member_removed");s.commit()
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
    old_target=p.target_date
    old_members=set(s.scalars(select(ProjectMember.user_id).where(ProjectMember.project_id==p.id)).all())
    p.team_id=b.team_id
    p.name=b.name;p.description=b.description;p.start_date=b.start_date;p.target_date=b.target_date
    s.query(ProjectMember).filter_by(project_id=p.id).delete()
    for uid in set(b.member_ids):
        m=s.get(User,uid)
        if not m or m.role!=Role.employee:raise HTTPException(422,"Project members must be employees")
        s.add(ProjectMember(project_id=p.id,user_id=uid))
    added_members=requested-old_members;removed_members=old_members-requested
    notify(s,added_members,actor_id=u.id,title="Added to project",message=f"You were added to {p.name}.",notification_type="project_member_added",entity_type="project",entity_id=p.id)
    for employee_id in added_members:
        employee=s.get(User,employee_id)
        if employee:
            notify_employee_assignment(s,employee,{p.owner_id},actor=u,entity_type="project",entity_id=p.id,entity_name=p.name)
            if p.team_id:
                team=s.get(Team,p.team_id)
                if team and team.manager_id!=p.owner_id:notify_employee_assignment(s,employee,{team.manager_id},actor=u,entity_type="team",entity_id=team.id,entity_name=f"project {p.name} associated with team {team.name}")
    notify(s,removed_members,actor_id=u.id,title="Removed from project",message=f"You were removed from {p.name}.",notification_type="project_member_removed")
    if old_target!=p.target_date:
        notify(s,[p.owner_id,*b.member_ids,*active_admin_ids(s)],actor_id=u.id,title="Project deadline changed",message=f"The target date for {p.name} changed.",notification_type="project_updated",entity_type="project",entity_id=p.id)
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
    t=Task(**b.model_dump(),created_by=u.id);s.add(t);s.flush();s.add(Activity(user_id=u.id,project_id=p.id,task_id=t.id,action="task_created",description=f"Created task {t.title}"));notify(s,[a.id],actor_id=u.id,title="Task assigned",message=f"You were assigned {t.title}.",notification_type="task_assigned",entity_type="task",entity_id=t.id);notify(s,[p.owner_id,*active_admin_ids(s)],actor_id=u.id,title="Task created",message=f"{t.title} was created in {p.name}.",notification_type="task_created",entity_type="task",entity_id=t.id);s.commit();s.refresh(t);return task_out(t,s)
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
    old_status=t.status
    if old_status!=b.status:
        t.status=b.status;s.add(Activity(user_id=u.id,project_id=t.project_id,task_id=t.id,action="status_changed",description=f"Updated {t.title} to {b.status.value}"))
        p=s.get(Project,t.project_id);notify(s,[p.owner_id,*active_admin_ids(s)],actor_id=u.id,title="Task status changed",message=f"{t.title} is now {b.status.value.replace('_',' ')}.",notification_type="task_status_changed",entity_type="task",entity_id=t.id)
        if t.assignee_id!=u.id:notify(s,[t.assignee_id],actor_id=u.id,title="Task status changed",message=f"{t.title} is now {b.status.value.replace('_',' ')}.",notification_type="task_status_changed",entity_type="task",entity_id=t.id)
        total=s.scalar(select(func.count(Task.id)).where(Task.project_id==p.id)) or 0;done=s.scalar(select(func.count(Task.id)).where(Task.project_id==p.id,Task.status==TaskStatus.done)) or 0
        if total and done==total and old_status!=TaskStatus.done:notify(s,[p.owner_id,*active_admin_ids(s)],actor_id=u.id,title="Project completed",message=f"All tasks in {p.name} are complete.",notification_type="project_completed",entity_type="project",entity_id=p.id)
        s.commit()
    return task_out(t,s)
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
    previous_assignee=t.assignee_id
    values=b.model_dump()
    previous_values={key:getattr(t,key) for key in values}
    changed={key for key,value in values.items() if previous_values[key]!=value}
    for k,v in values.items():setattr(t,k,v)
    if previous_assignee!=t.assignee_id:
        notify(s,[t.assignee_id],actor_id=u.id,title="Task assigned",message=f"You were assigned {t.title}.",notification_type="task_assigned",entity_type="task",entity_id=t.id)
        notify(s,[previous_assignee],actor_id=u.id,title="Task reassigned",message=f"You are no longer assigned to {t.title}.",notification_type="task_reassigned")
    if changed:
        p=s.get(Project,t.project_id)
        labels={"status":"status","priority":"priority","due_date":"deadline","assignee_id":"assignee","title":"title","description":"details","project_id":"project"}
        changed_text=", ".join(labels[key] for key in sorted(changed) if key in labels)
        notify(s,[p.owner_id,*active_admin_ids(s),t.assignee_id],actor_id=u.id,title="Task updated",message=f"{t.title} changed: {changed_text}.",notification_type="task_updated",entity_type="task",entity_id=t.id)
        if "status" in changed:
            total=s.scalar(select(func.count(Task.id)).where(Task.project_id==p.id)) or 0
            done=s.scalar(select(func.count(Task.id)).where(Task.project_id==p.id,Task.status==TaskStatus.done)) or 0
            if total and done==total and previous_values["status"]!=TaskStatus.done:
                notify(s,[p.owner_id,*active_admin_ids(s)],actor_id=u.id,title="Project completed",message=f"All tasks in {p.name} are complete.",notification_type="project_completed",entity_type="project",entity_id=p.id)
        s.add(Activity(user_id=u.id,project_id=t.project_id,task_id=t.id,action="task_updated",description=f"Updated task {t.title}"))
    s.commit();return task_out(t,s)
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
    notify(s,set(b.member_ids)|{t.manager_id},actor_id=u.id,title="Team created",message=f"You were added to {t.name}.",notification_type="team_created",entity_type="team",entity_id=t.id)
    s.commit();return team_out(t,s)
@app.put("/api/v1/teams/{team_id}")
def update_team(team_id:int,b:TeamUpdate,s:Session=Depends(db),u:User=Depends(roles(Role.admin,Role.manager))):
    t=s.get(Team,team_id)
    if not t or (u.role==Role.manager and t.manager_id!=u.id):raise HTTPException(404,"Team not found")
    members=[]
    old_members=set(s.scalars(select(TeamMember.user_id).where(TeamMember.team_id==t.id)).all())
    old_name,old_description=t.name,t.description
    for uid in set(b.member_ids):
        m=s.get(User,uid)
        if not m or m.role!=Role.employee:raise HTTPException(422,"Team members must be employees")
        members.append(uid)
    t.name=b.name;t.description=b.description
    s.query(TeamMember).filter_by(team_id=t.id).delete()
    for uid in members:s.add(TeamMember(team_id=t.id,user_id=uid))
    added_members=set(members)-old_members
    notify(s,added_members,actor_id=u.id,title="Added to team",message=f"You were added to {t.name}.",notification_type="team_member_added",entity_type="team",entity_id=t.id)
    manager_ids={t.manager_id}
    for employee_id in added_members:
        employee=s.get(User,employee_id)
        if employee:notify_employee_assignment(s,employee,manager_ids,actor=u,entity_type="team",entity_id=t.id,entity_name=t.name)
    notify(s,old_members-set(members),actor_id=u.id,title="Removed from team",message=f"You were removed from {t.name}.",notification_type="team_member_removed")
    if (old_name,old_description)!=(t.name,t.description):
        notify(s,old_members & set(members) | {t.manager_id},actor_id=u.id,title="Team updated",message=f"{t.name} was updated.",notification_type="team_updated",entity_type="team",entity_id=t.id)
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
    if not row:
        s.add(TeamMember(team_id=team_id,user_id=m.id));notify(s,[m.id],actor_id=u.id,title="Added to team",message=f"You were added to {t.name}.",notification_type="team_member_added",entity_type="team",entity_id=t.id)
        notify_employee_assignment(s,m,{t.manager_id},actor=u,entity_type="team",entity_id=t.id,entity_name=t.name);s.commit()
    return user_out(m)
@app.delete("/api/v1/teams/{team_id}/members/{user_id}",status_code=204)
def remove_team_member(team_id:int,user_id:int,s:Session=Depends(db),u:User=Depends(roles(Role.admin,Role.manager))):
    t=s.get(Team,team_id)
    if not t or (u.role==Role.manager and t.manager_id!=u.id):raise HTTPException(404,"Team not found")
    row=s.get(TeamMember,(team_id,user_id))
    if row:
        s.delete(row);notify(s,[user_id],actor_id=u.id,title="Removed from team",message=f"You were removed from {t.name}.",notification_type="team_member_removed");s.commit()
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
