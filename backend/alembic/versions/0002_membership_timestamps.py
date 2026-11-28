"""Add update and membership timestamps."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision="0002_membership_timestamps"
down_revision="0001_initial"
branch_labels=None
depends_on=None

def upgrade():
    bind=op.get_bind(); inspector=inspect(bind)
    additions={
        "users":("updated_at",sa.DateTime(timezone=True)),
        "projects":("updated_at",sa.DateTime(timezone=True)),
        "project_members":("added_at",sa.DateTime(timezone=True)),
        "team_members":("joined_at",sa.DateTime(timezone=True)),
    }
    for table,(column,type_) in additions.items():
        if column not in {c["name"] for c in inspector.get_columns(table)}:
            op.add_column(table,sa.Column(column,type_,nullable=False,server_default=sa.func.now()))

def downgrade():
    bind=op.get_bind(); inspector=inspect(bind)
    removals={"users":"updated_at","projects":"updated_at","project_members":"added_at","team_members":"joined_at"}
    for table,column in removals.items():
        if column in {c["name"] for c in inspector.get_columns(table)}:op.drop_column(table,column)
