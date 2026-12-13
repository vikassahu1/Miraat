"""add idempotency keys

Revision ID: a7d3e5b91f26
Revises: c41f8a2b7d90
"""

import sqlalchemy as sa
from alembic import op

revision = "a7d3e5b91f26"
down_revision = "c41f8a2b7d90"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "idempotency_keys",
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.Uuid(), nullable=False),
        sa.Column("response_enc", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["session_id"], ["sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("session_id", "key"),
    )


def downgrade() -> None:
    op.drop_table("idempotency_keys")
