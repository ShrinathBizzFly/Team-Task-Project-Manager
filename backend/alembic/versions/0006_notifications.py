"""Add recipient scoped workspace notifications."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0006_notifications"
down_revision = "0005_demo_seed_records"
branch_labels = None
depends_on = None


def upgrade():
    if "notifications" not in inspect(op.get_bind()).get_table_names():
        op.create_table(
            "notifications",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("recipient_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("title", sa.String(180), nullable=False),
            sa.Column("message", sa.String(500), nullable=False),
            sa.Column("type", sa.String(40), nullable=False),
            sa.Column("related_entity_type", sa.String(40), nullable=True),
            sa.Column("related_entity_id", sa.Integer(), nullable=True),
            sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("dedupe_key", sa.String(255), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("dedupe_key", name="uq_notifications_dedupe_key"),
        )
    indexes = {item["name"] for item in inspect(op.get_bind()).get_indexes("notifications")}
    for name, cols in (("ix_notifications_recipient_id", ["recipient_id"]), ("ix_notifications_type", ["type"]), ("ix_notifications_is_read", ["is_read"]), ("ix_notifications_created_at", ["created_at"]), ("ix_notifications_recipient_created", ["recipient_id", "created_at"]), ("ix_notifications_recipient_read", ["recipient_id", "is_read"])):
        if name not in indexes: op.create_index(name, "notifications", cols)


def downgrade():
    if "notifications" in inspect(op.get_bind()).get_table_names(): op.drop_table("notifications")
