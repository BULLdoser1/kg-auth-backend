"""processing jobs

Revision ID: 0002_processing_jobs
Revises: 0001_initial_auth
Create Date: 2026-06-14 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_processing_jobs"
down_revision = "0001_initial_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "processing_jobs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("stage", sa.String(length=128), nullable=False),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_processing_jobs_owner_id"), "processing_jobs", ["owner_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_processing_jobs_owner_id"), table_name="processing_jobs")
    op.drop_table("processing_jobs")
