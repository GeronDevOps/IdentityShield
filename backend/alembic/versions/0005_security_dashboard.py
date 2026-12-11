"""Consultas de seguridad, auditoría y registro de experimentos."""

import sqlalchemy as sa
from alembic import op

revision = "0005_security_dashboard"
down_revision = "0004_portal_webauthn"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Las definiciones de esta revisión se mantienen independientes del ORM actual.
    op.create_table(
        "experiment_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("protocol_version", sa.String(40), nullable=False),
        sa.Column("experiment", sa.String(2), nullable=False),
        sa.Column("scenario", sa.String(64), nullable=False),
        sa.Column("dataset_kind", sa.String(12), nullable=False),
        sa.Column("dataset_hash", sa.String(64), nullable=False),
        sa.Column("configuration_hash", sa.String(64), nullable=False),
        sa.Column("manifest_hash", sa.String(64), nullable=False),
        sa.Column("versions", sa.JSON(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.CheckConstraint("experiment in ('E1', 'E2', 'E3')", name="ck_experiment_name"),
        sa.CheckConstraint("dataset_kind in ('fixture', 'holdout', 'lab')", name="ck_experiment_dataset"),
        sa.CheckConstraint("status in ('completed', 'failed') and finished_at >= started_at",
                           name="ck_experiment_finish"),
    )
    op.create_index("ix_experiment_runs_started_at", "experiment_runs", ["started_at"])
    op.create_table(
        "experiment_results",
        sa.Column("run_id", sa.Uuid(), sa.ForeignKey("experiment_runs.id"), primary_key=True),
        sa.Column("case_id", sa.String(80), primary_key=True),
        sa.Column("expected", sa.String(48), nullable=False),
        sa.Column("actual", sa.String(48), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("outcome", sa.String(14), nullable=False),
        sa.Column("evidence_ref", sa.String(120)),
        sa.CheckConstraint("finished_at >= started_at", name="ck_experiment_case_finish"),
        sa.CheckConstraint("outcome in ('pass', 'fail', 'indeterminate')", name="ck_experiment_case_outcome"),
    )
    op.create_index("ix_security_events_source_timestamp", "security_events", ["source", "timestamp"])
    op.create_index("ix_security_events_kind_timestamp", "security_events", ["kind", "timestamp"])
    op.execute("""
        CREATE VIEW audit_logs AS
        SELECT id, actor_id, kind AS action,
            CASE WHEN kind IN ('session_created', 'session_revoked') THEN 'session'
                 WHEN kind = 'export_created' THEN 'export' ELSE 'identity' END AS target_type,
            CASE WHEN kind IN ('session_created', 'session_revoked', 'export_created')
                 THEN correlation_id END AS target_id,
            result, timestamp, metadata ->> 'channel' AS channel
        FROM security_events
        WHERE source IN ('auth', 'dashboard') AND kind IN (
          'auth_success', 'auth_denied', 'session_created', 'session_revoked',
          'passkey_registered', 'passkey_counter_anomaly', 'export_created'
        )
    """)
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'identityshield_api') THEN
            GRANT SELECT ON experiment_runs, experiment_results, audit_logs TO identityshield_api;
            GRANT SELECT (id, analysis_id, timestamp, kind, severity, source, result, evidence_ref, metadata)
                ON security_events TO identityshield_api;
          END IF;
        END $$
    """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM experiment_runs) THEN
            RAISE EXCEPTION 'El retroceso descartaría experimentos registrados';
          END IF;
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'identityshield_api') THEN
            REVOKE SELECT (id, analysis_id, timestamp, kind, severity, source, result, evidence_ref, metadata)
                ON security_events FROM identityshield_api;
          END IF;
        END $$
    """)
    op.execute("DROP VIEW audit_logs")
    op.drop_index("ix_security_events_kind_timestamp", table_name="security_events")
    op.drop_index("ix_security_events_source_timestamp", table_name="security_events")
    op.drop_table("experiment_results")
    op.drop_table("experiment_runs")
