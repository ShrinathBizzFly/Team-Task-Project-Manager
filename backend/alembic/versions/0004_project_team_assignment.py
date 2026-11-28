"""Link projects to a team."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision="0004_project_team_assignment"
down_revision="0003_query_indexes"
branch_labels=None
depends_on=None

def upgrade():
    bind=op.get_bind();inspector=inspect(bind)
    if "team_id" not in {c["name"] for c in inspector.get_columns("projects")}:
        op.add_column("projects",sa.Column("team_id",sa.Integer(),sa.ForeignKey("teams.id",ondelete="SET NULL"),nullable=True))
    if "ix_projects_team_id" not in {i["name"] for i in inspect(op.get_bind()).get_indexes("projects")}:
        op.create_index("ix_projects_team_id","projects",["team_id"])

def downgrade():
    indexes={i["name"] for i in inspect(op.get_bind()).get_indexes("projects")}
    if "ix_projects_team_id" in indexes:op.drop_index("ix_projects_team_id",table_name="projects")
    if "team_id" in {c["name"] for c in inspect(op.get_bind()).get_columns("projects")}:op.drop_column("projects","team_id")
