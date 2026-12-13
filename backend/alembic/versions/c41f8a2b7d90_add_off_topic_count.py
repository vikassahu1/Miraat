"""add off topic count

Revision ID: c41f8a2b7d90
Revises: 9b7d3c1e4a52
"""

import sqlalchemy as sa
from alembic import op

revision = "c41f8a2b7d90"
down_revision = "9b7d3c1e4a52"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "sessions", sa.Column("off_topic_count", sa.Integer(), server_default="0", nullable=False)
    )


def downgrade() -> None:
    op.drop_column("sessions", "off_topic_count")
