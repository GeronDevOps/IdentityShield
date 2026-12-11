"""Agrega análisis de mensajes y metadatos mínimos de inferencia."""

import sqlalchemy as sa
from alembic import op

revision = "0002_message_ml"
down_revision = "0001_phase1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "model_versions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("task", sa.String(12), nullable=False),
        sa.Column("version", sa.String(40), nullable=False, unique=True),
        sa.Column("artifact_hash", sa.String(64), nullable=False),
        sa.Column("feature_version", sa.String(40), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("trained_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'identityshield_api') THEN
            GRANT SELECT, INSERT ON model_versions TO identityshield_api;
          END IF;
        END $$
    """)
    columns = (
        sa.Column("fusion_version", sa.String(40)),
        sa.Column("model_version", sa.String(40)),
        sa.Column("model_dataset", sa.String(12)),
        sa.Column("ml_status", sa.String(16), server_default="no_evaluado", nullable=False),
        sa.Column("ml_label", sa.String(12)),
        sa.Column("ml_score_type", sa.String(20)),
        sa.Column("ml_score", sa.Float()),
        sa.Column("ml_disagreement", sa.Boolean()),
        sa.Column("message_details", sa.JSON(none_as_null=True)),
    )
    for column in columns:
        op.add_column("analyses", column)
    op.add_column("analyses", sa.Column("model_version_id", sa.Uuid()))
    op.create_foreign_key(
        "fk_analyses_model_version_id", "analyses", "model_versions", ["model_version_id"], ["id"],
    )
    op.alter_column("analyses", "redacted_input", nullable=True)
    op.alter_column("analyses", "risk_score", nullable=True)
    op.drop_constraint("ck_analyses_level_action", "analyses", type_="check")
    op.create_check_constraint(
        "ck_analyses_level_action", "analyses",
        "(risk_level = 'bajo' and recommended_action = 'permitir') or "
        "(risk_level in ('medio', 'indeterminado') and recommended_action = 'advertir') or "
        "(risk_level = 'alto' and recommended_action = 'bloquear')",
    )
    op.create_check_constraint(
        "ck_analyses_score_presence", "analyses", "(risk_level = 'indeterminado') = (risk_score is null)",
    )
    op.create_check_constraint(
        "ck_analyses_kind_scope", "analyses",
        "(kind = 'url' and input_scope = 'full_url' and redacted_input is not null) or "
        "(kind = 'message' and input_scope = 'message' and redacted_input is null)",
    )
    op.create_index("ix_analyses_kind_timestamp", "analyses", ["kind", "timestamp"])


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM analyses WHERE kind = 'message' OR fusion_version IS NOT NULL)
             OR EXISTS (SELECT 1 FROM model_versions) THEN
            RAISE EXCEPTION 'El retroceso descartaría evidencia de fase 2';
          END IF;
        END $$
    """)
    op.drop_index("ix_analyses_kind_timestamp", table_name="analyses")
    for constraint in ("ck_analyses_kind_scope", "ck_analyses_score_presence", "ck_analyses_level_action"):
        op.drop_constraint(constraint, "analyses", type_="check")
    op.create_check_constraint(
        "ck_analyses_level_action", "analyses",
        "(risk_level = 'bajo' and recommended_action = 'permitir') or "
        "(risk_level = 'medio' and recommended_action = 'advertir') or "
        "(risk_level = 'alto' and recommended_action = 'bloquear')",
    )
    op.alter_column("analyses", "risk_score", nullable=False)
    op.alter_column("analyses", "redacted_input", nullable=False)
    op.drop_constraint("fk_analyses_model_version_id", "analyses", type_="foreignkey")
    op.drop_column("analyses", "model_version_id")
    for name in ("message_details", "ml_disagreement", "ml_score", "ml_score_type", "ml_label", "ml_status",
                 "model_dataset", "model_version", "fusion_version"):
        op.drop_column("analyses", name)
    op.drop_table("model_versions")
