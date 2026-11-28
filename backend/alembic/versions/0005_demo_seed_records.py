"""Track records created or managed by the local demo seed."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0005_demo_seed_records"
down_revision = "0004_project_team_assignment"
branch_labels = None
depends_on = None


def upgrade():
    if "demo_seed_records" not in inspect(op.get_bind()).get_table_names():
        op.create_table(
            "demo_seed_records",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("seed_key", sa.String(length=255), nullable=False),
            sa.Column("record_type", sa.String(length=40), nullable=False),
            sa.Column("record_id", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("seed_key", name="uq_demo_seed_records_seed_key"),
        )
        op.create_index("ix_demo_seed_records_seed_key", "demo_seed_records", ["seed_key"])


def downgrade():
    if "demo_seed_records" in inspect(op.get_bind()).get_table_names():
        indexes = {item["name"] for item in inspect(op.get_bind()).get_indexes("demo_seed_records")}
        if "ix_demo_seed_records_seed_key" in indexes:
            op.drop_index("ix_demo_seed_records_seed_key", table_name="demo_seed_records")
        op.drop_table("demo_seed_records")
