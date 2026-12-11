"""Enrolamiento controlado, retos WebAuthn y claves públicas."""

import sqlalchemy as sa
from alembic import op

revision = "0004_portal_webauthn"
down_revision = "0003_extension_lab"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "passkey_credentials",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), unique=True, nullable=False),
        sa.Column("credential_id", sa.LargeBinary(), unique=True, nullable=False),
        sa.Column("public_key", sa.LargeBinary(), nullable=False),
        sa.Column("sign_count", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("sign_count between 0 and 4294967295", name="ck_passkey_counter"),
    )
    op.create_table(
        "passkey_enrollments",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("generation", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(64), unique=True, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "webauthn_challenges",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id")),
        sa.Column("enrollment_generation", sa.Uuid()),
        sa.Column("operation", sa.String(12), nullable=False),
        sa.Column("state", sa.JSON(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "(operation = 'register' and user_id is not null and enrollment_generation is not null) or "
            "(operation = 'login' and enrollment_generation is null)", name="ck_webauthn_operation",
        ),
    )
    op.create_index("ix_webauthn_challenges_expires_at", "webauthn_challenges", ["expires_at"])
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'identityshield_api') THEN
            GRANT SELECT, INSERT ON passkey_credentials, webauthn_challenges TO identityshield_api;
            GRANT UPDATE (sign_count, last_used_at) ON passkey_credentials TO identityshield_api;
            GRANT UPDATE (state, consumed_at) ON webauthn_challenges TO identityshield_api;
            GRANT SELECT, UPDATE (consumed_at) ON passkey_enrollments TO identityshield_api;
          END IF;
        END $$
    """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM passkey_credentials) OR EXISTS (SELECT 1 FROM passkey_enrollments)
             OR EXISTS (SELECT 1 FROM webauthn_challenges) THEN
            RAISE EXCEPTION 'El retroceso descartaría registros de autenticación de fase 4';
          END IF;
        END $$
    """)
    op.drop_table("webauthn_challenges")
    op.drop_table("passkey_enrollments")
    op.drop_table("passkey_credentials")
