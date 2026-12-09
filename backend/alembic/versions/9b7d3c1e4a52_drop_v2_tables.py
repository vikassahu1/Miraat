"""drop v2 tables

Revision ID: 9b7d3c1e4a52
Revises: 5eec2734ccb3
"""

import sqlalchemy as sa
from alembic import op

revision = "9b7d3c1e4a52"
down_revision = "5eec2734ccb3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table("user_info")
    op.drop_table("test_history")


def downgrade() -> None:
    op.create_table(
        "test_history",
        sa.Column("test_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("date", sa.DateTime(), nullable=False),
        sa.Column("user_name", sa.String(length=50), nullable=False),
        sa.Column("encrypted_session_data", sa.Text(), nullable=False),
        sa.Column("encrypted_final_report", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("test_id"),
    )
    op.create_table(
        "user_info",
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("age", sa.Integer(), nullable=True),
        sa.Column("gender", sa.String(), nullable=True),
        sa.Column("email", sa.String(), nullable=True),
        sa.Column("hashed_password", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("name"),
        sa.UniqueConstraint("email"),
    )
