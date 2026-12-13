"""Add correct_tier_label and comment columns to feedback table (Lab 14 Ex 3).

Revision ID: 0002_feedback_tier_comment
Revises: 0001_initial
Create Date: 2026-12-05
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0002_feedback_tier_comment"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "feedback", sa.Column("correct_tier_label", sa.Integer(), nullable=True)
    )
    op.add_column("feedback", sa.Column("comment", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("feedback", "comment")
    op.drop_column("feedback", "correct_tier_label")
