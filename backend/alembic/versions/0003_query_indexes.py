"""Index common filters and sort columns."""
from alembic import op
from sqlalchemy import inspect

revision="0003_query_indexes"
down_revision="0002_membership_timestamps"
branch_labels=None
depends_on=None

INDEXES={
    "projects": [("ix_projects_owner_id",["owner_id"]),("ix_projects_target_date",["target_date"])],
    "tasks": [("ix_tasks_priority",["priority"]),("ix_tasks_status",["status"]),("ix_tasks_due_date",["due_date"])],
    "teams": [("ix_teams_manager_id",["manager_id"])],
    "activities": [("ix_activities_project_id",["project_id"]),("ix_activities_task_id",["task_id"]),("ix_activities_created_at",["created_at"])],
}

def upgrade():
    inspector=inspect(op.get_bind())
    for table,indexes in INDEXES.items():
        existing={i["name"] for i in inspector.get_indexes(table)}
        for name,columns in indexes:
            if name not in existing:op.create_index(name,table,columns)

def downgrade():
    for table,indexes in INDEXES.items():
        inspector=inspect(op.get_bind());existing={i["name"] for i in inspector.get_indexes(table)}
        for name,_columns in indexes:
            if name in existing:op.drop_index(name,table_name=table)
