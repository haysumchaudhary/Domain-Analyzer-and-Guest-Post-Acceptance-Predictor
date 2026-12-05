"""Initial schema: model_versions, predictions, and feedback tables.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-05
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "model_versions",
        sa.Column("version", sa.String(), nullable=False),
        sa.Column(
            "trained_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=True,
        ),
        sa.Column("test_accuracy", sa.Float(), nullable=True),
        sa.Column("test_f1_macro", sa.Float(), nullable=True),
        sa.Column("test_roc_auc", sa.Float(), nullable=True),
        sa.Column("notes", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("version"),
    )
    op.create_table(
        "predictions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=True,
        ),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("niche", sa.String(), nullable=False),
        sa.Column("target_keyword", sa.String(), nullable=True),
        sa.Column("word_count", sa.Integer(), nullable=False),
        sa.Column("h2_count", sa.Integer(), nullable=False),
        sa.Column("h3_count", sa.Integer(), nullable=False),
        sa.Column("internal_links", sa.Integer(), nullable=False),
        sa.Column("external_authority_links", sa.Integer(), nullable=False),
        sa.Column("promotional_backlinks", sa.Integer(), nullable=False),
        sa.Column("keyword_density_pct", sa.Float(), nullable=False),
        sa.Column("flesch_reading_ease", sa.Float(), nullable=False),
        sa.Column("sentiment_subjectivity", sa.Float(), nullable=False),
        sa.Column("has_author_bio", sa.Boolean(), nullable=False),
        sa.Column("meta_description_present", sa.Boolean(), nullable=False),
        sa.Column("predicted_acceptance", sa.Integer(), nullable=False),
        sa.Column("acceptance_probability", sa.Float(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("predicted_tier", sa.Integer(), nullable=False),
        sa.Column("model_version", sa.String(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["model_version"], ["model_versions.version"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_predictions_id", "predictions", ["id"])
    op.create_index("ix_predictions_created_at", "predictions", ["created_at"])
    op.create_index("ix_predictions_niche", "predictions", ["niche"])
    op.create_index("ix_predictions_model_version", "predictions", ["model_version"])

    op.create_table(
        "feedback",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("prediction_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=True,
        ),
        sa.Column("is_helpful", sa.Boolean(), nullable=False),
        sa.Column("correct_acceptance_label", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["prediction_id"], ["predictions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_feedback_id", "feedback", ["id"])
    op.create_index("ix_feedback_prediction_id", "feedback", ["prediction_id"])


def downgrade() -> None:
    op.drop_index("ix_feedback_prediction_id", table_name="feedback")
    op.drop_index("ix_feedback_id", table_name="feedback")
    op.drop_table("feedback")
    op.drop_index("ix_predictions_model_version", table_name="predictions")
    op.drop_index("ix_predictions_niche", table_name="predictions")
    op.drop_index("ix_predictions_created_at", table_name="predictions")
    op.drop_index("ix_predictions_id", table_name="predictions")
    op.drop_table("predictions")
    op.drop_table("model_versions")
