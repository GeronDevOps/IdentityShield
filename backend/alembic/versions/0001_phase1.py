"""Esquema inicial y política URL 1.0.0."""

import json

import sqlalchemy as sa
from alembic import op

revision = "0001_phase1"
down_revision = None
branch_labels = None
depends_on = None

THRESHOLDS = {"warn_at": 25, "block_at": 55}
RULES = {
    "weights": {
        "userinfo": 28, "ip_literal": 22, "internationalized_host": 14,
        "brand_similarity": 30, "auth_terms": 14, "subdomains": 10, "separators": 10,
        "long_host": 10, "long_url": 8, "plain_http": 8, "custom_port": 6,
    },
    "fictional_brands": ["nubaluna", "lumenvalle"],
    "host_length": 65, "url_length": 160, "subdomains": 3, "separators": 6,
}


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("username", sa.String(48), nullable=False, unique=True),
        sa.Column("password_hash", sa.Text()),
        sa.Column("auth_mode", sa.String(16), nullable=False),
        sa.Column("role", sa.String(8), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("role in ('admin', 'user')", name="ck_users_role"),
        sa.CheckConstraint(
            "(auth_mode = 'password' and password_hash is not null) or "
            "(auth_mode = 'passkey_only' and password_hash is null)", name="ck_users_auth_mode",
        ),
    )
    op.create_table(
        "sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])
    op.create_index("ix_sessions_expires_at", "sessions", ["expires_at"])
    op.create_table(
        "policies",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("version", sa.String(40), nullable=False, unique=True),
        sa.Column("mode", sa.String(20), nullable=False),
        sa.Column("scope", sa.String(20), nullable=False),
        sa.Column("thresholds", sa.JSON(), nullable=False),
        sa.Column("rules", sa.JSON(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "uq_policies_enabled_scope", "policies", ["scope"],
        unique=True, postgresql_where=sa.text("enabled"),
    )
    op.create_table(
        "analyses",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("policy_id", sa.Uuid(), sa.ForeignKey("policies.id"), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("input_scope", sa.String(20), nullable=False),
        sa.Column("redacted_input", sa.String(280), nullable=False),
        sa.Column("risk_score", sa.Integer(), nullable=False),
        sa.Column("risk_level", sa.String(16), nullable=False),
        sa.Column("verdict", sa.String(24), nullable=False),
        sa.Column("reasons", sa.JSON(), nullable=False),
        sa.Column("recommended_action", sa.String(12), nullable=False),
        sa.Column("heuristic_version", sa.String(40), nullable=False),
        sa.Column("policy_version", sa.String(40), nullable=False),
        sa.Column("latency_ms", sa.Float(), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("dataset_kind", sa.String(20), nullable=False),
        sa.Column("evidence_status", sa.String(24), nullable=False),
        sa.CheckConstraint("risk_score between 0 and 100", name="ck_analyses_score"),
        sa.CheckConstraint("latency_ms >= 0", name="ck_analyses_latency"),
        sa.CheckConstraint(
            "(risk_level = 'bajo' and recommended_action = 'permitir') or "
            "(risk_level = 'medio' and recommended_action = 'advertir') or "
            "(risk_level = 'alto' and recommended_action = 'bloquear')",
            name="ck_analyses_level_action",
        ),
    )
    op.create_index("ix_analyses_user_id", "analyses", ["user_id"])
    op.create_index("ix_analyses_timestamp", "analyses", ["timestamp"])
    op.create_index("ix_analyses_level_timestamp", "analyses", ["risk_level", "timestamp"])
    op.create_table(
        "security_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("analysis_id", sa.Uuid(), sa.ForeignKey("analyses.id")),
        sa.Column("actor_id", sa.Uuid(), sa.ForeignKey("users.id")),
        sa.Column("correlation_id", sa.Uuid(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("result", sa.String(24), nullable=False),
        sa.Column("evidence_ref", sa.String(120)),
    )
    for column in ("analysis_id", "actor_id", "correlation_id", "timestamp"):
        op.create_index(f"ix_security_events_{column}", "security_events", [column])

    # Keep the seed fixed in this revision; policy changes require a new revision/version.
    escaped_thresholds = json.dumps(THRESHOLDS).replace("'", "''")
    escaped_rules = json.dumps(RULES).replace("'", "''")
    op.execute(
        "INSERT INTO policies (id, version, mode, scope, thresholds, rules, enabled) VALUES "
        "('94011e16-a2f8-4a41-93b8-c4ca7930cc1a', 'url-policy-1.0.0', 'analysis', 'full_url', "
        f"'{escaped_thresholds}', '{escaped_rules}', true)"
    )
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'identityshield_api') THEN
            GRANT SELECT ON alembic_version, users, policies, analyses TO identityshield_api;
            GRANT SELECT, INSERT, UPDATE ON sessions TO identityshield_api;
            GRANT INSERT ON analyses, security_events TO identityshield_api;
          END IF;
        END $$
    """)


def downgrade() -> None:
    for table in ("security_events", "analyses", "policies", "sessions", "users"):
        op.drop_table(table)
