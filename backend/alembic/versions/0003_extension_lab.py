"""Credenciales limitadas, política de laboratorio y recepción de eventos MV3."""

import sqlalchemy as sa
from alembic import op

revision = "0003_extension_lab"
down_revision = "0002_message_ml"
branch_labels = None
depends_on = None
POLICY_ID = "d4ef38ed-65eb-4dda-a7d7-83c57034bd15"


def upgrade() -> None:
    op.create_table(
        "extension_clients",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("label", sa.String(32), nullable=False),
        sa.Column("token_hash", sa.String(64), unique=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
    )
    op.add_column("security_events", sa.Column("extension_client_id", sa.Uuid()))
    op.add_column("security_events", sa.Column("client_event_id", sa.Uuid()))
    op.add_column("security_events", sa.Column("metadata", sa.JSON(none_as_null=True)))
    op.create_foreign_key("fk_security_events_extension_client", "security_events", "extension_clients",
                          ["extension_client_id"], ["id"])
    op.create_index("uq_security_events_client_event", "security_events",
                    ["extension_client_id", "client_event_id"], unique=True)
    op.execute(sa.text(f"""
        INSERT INTO policies (id, version, mode, scope, thresholds, rules, enabled)
        VALUES ('{POLICY_ID}', 'extension-lab-1.0.0', 'navigation', 'extension_lab', '{{}}',
                '{{"rules": [{{"id": 1001, "origin": "http://127.0.0.1:8081", "path": "/riesgo",
                              "action": "redirect_warning"}}], "exclusions": ["http://localhost:8080"]}}', true)
    """))
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'identityshield_api') THEN
            GRANT SELECT ON extension_clients TO identityshield_api;
            GRANT SELECT (extension_client_id, client_event_id) ON security_events TO identityshield_api;
          END IF;
        END $$
    """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM extension_clients)
             OR EXISTS (SELECT 1 FROM security_events WHERE extension_client_id IS NOT NULL) THEN
            RAISE EXCEPTION 'El retroceso descartaría evidencia de la extensión';
          END IF;
        END $$
    """)
    op.execute(f"DELETE FROM policies WHERE id = '{POLICY_ID}'")
    op.drop_index("uq_security_events_client_event", table_name="security_events")
    op.drop_constraint("fk_security_events_extension_client", "security_events", type_="foreignkey")
    for name in ("client_event_id", "extension_client_id", "metadata"):
        op.drop_column("security_events", name)
    op.drop_table("extension_clients")
