from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role in ('admin', 'user')", name="ck_users_role"),
        CheckConstraint(
            "(auth_mode = 'password' and password_hash is not null) or "
            "(auth_mode = 'passkey_only' and password_hash is null)",
            name="ck_users_auth_mode",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    username: Mapped[str] = mapped_column(String(48), unique=True)
    password_hash: Mapped[str | None] = mapped_column(Text)
    auth_mode: Mapped[str] = mapped_column(String(16))
    role: Mapped[str] = mapped_column(String(8))
    active: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SessionRecord(Base):
    __tablename__ = "sessions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PasskeyCredential(Base):
    __tablename__ = "passkey_credentials"
    __table_args__ = (CheckConstraint("sign_count between 0 and 4294967295", name="ck_passkey_counter"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), unique=True)
    credential_id: Mapped[bytes] = mapped_column(LargeBinary, unique=True)
    public_key: Mapped[bytes] = mapped_column(LargeBinary)
    sign_count: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PasskeyEnrollment(Base):
    __tablename__ = "passkey_enrollments"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    generation: Mapped[UUID] = mapped_column(Uuid)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WebAuthnChallenge(Base):
    __tablename__ = "webauthn_challenges"
    __table_args__ = (
        CheckConstraint(
            "(operation = 'register' and user_id is not null and enrollment_generation is not null) or "
            "(operation = 'login' and enrollment_generation is null)", name="ck_webauthn_operation",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    enrollment_generation: Mapped[UUID | None] = mapped_column(Uuid)
    operation: Mapped[str] = mapped_column(String(12))
    state: Mapped[dict] = mapped_column(JSON)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Policy(Base):
    __tablename__ = "policies"
    __table_args__ = (
        Index("uq_policies_enabled_scope", "scope", unique=True, postgresql_where=text("enabled")),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    version: Mapped[str] = mapped_column(String(40), unique=True)
    mode: Mapped[str] = mapped_column(String(20))
    scope: Mapped[str] = mapped_column(String(20))
    thresholds: Mapped[dict] = mapped_column(JSON)
    rules: Mapped[dict] = mapped_column(JSON)
    enabled: Mapped[bool] = mapped_column(Boolean)
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    task: Mapped[str] = mapped_column(String(12))
    version: Mapped[str] = mapped_column(String(40), unique=True)
    artifact_hash: Mapped[str] = mapped_column(String(64))
    feature_version: Mapped[str] = mapped_column(String(40))
    model_metadata: Mapped[dict] = mapped_column("metadata", JSON)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Analysis(Base):
    __tablename__ = "analyses"
    __table_args__ = (
        CheckConstraint("risk_score between 0 and 100", name="ck_analyses_score"),
        CheckConstraint("(risk_level = 'indeterminado') = (risk_score is null)", name="ck_analyses_score_presence"),
        CheckConstraint("latency_ms >= 0", name="ck_analyses_latency"),
        CheckConstraint(
            "(risk_level = 'bajo' and recommended_action = 'permitir') or "
            "(risk_level in ('medio', 'indeterminado') and recommended_action = 'advertir') or "
            "(risk_level = 'alto' and recommended_action = 'bloquear')",
            name="ck_analyses_level_action",
        ),
        CheckConstraint(
            "(kind = 'url' and input_scope = 'full_url' and redacted_input is not null) or "
            "(kind = 'message' and input_scope = 'message' and redacted_input is null)",
            name="ck_analyses_kind_scope",
        ),
        Index("ix_analyses_level_timestamp", "risk_level", "timestamp"),
        Index("ix_analyses_kind_timestamp", "kind", "timestamp"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    policy_id: Mapped[UUID] = mapped_column(ForeignKey("policies.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    input_scope: Mapped[str] = mapped_column(String(20))
    redacted_input: Mapped[str | None] = mapped_column(String(280))
    risk_score: Mapped[int | None] = mapped_column(Integer)
    risk_level: Mapped[str] = mapped_column(String(16))
    verdict: Mapped[str] = mapped_column(String(24))
    reasons: Mapped[list[dict]] = mapped_column(JSON)
    recommended_action: Mapped[str] = mapped_column(String(12))
    heuristic_version: Mapped[str] = mapped_column(String(40))
    policy_version: Mapped[str] = mapped_column(String(40))
    latency_ms: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(20))
    dataset_kind: Mapped[str] = mapped_column(String(20))
    evidence_status: Mapped[str] = mapped_column(String(24))
    fusion_version: Mapped[str | None] = mapped_column(String(40))
    model_version: Mapped[str | None] = mapped_column(String(40))
    model_version_id: Mapped[UUID | None] = mapped_column(ForeignKey("model_versions.id"))
    model_dataset: Mapped[str | None] = mapped_column(String(12))
    ml_status: Mapped[str] = mapped_column(String(16), server_default="no_evaluado")
    ml_label: Mapped[str | None] = mapped_column(String(12))
    ml_score_type: Mapped[str | None] = mapped_column(String(20))
    ml_score: Mapped[float | None] = mapped_column(Float)
    ml_disagreement: Mapped[bool | None] = mapped_column(Boolean)
    message_details: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))


class ExtensionClient(Base):
    __tablename__ = "extension_clients"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    label: Mapped[str] = mapped_column(String(32))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SecurityEvent(Base):
    __tablename__ = "security_events"
    __table_args__ = (Index("uq_security_events_client_event", "extension_client_id", "client_event_id", unique=True),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    analysis_id: Mapped[UUID | None] = mapped_column(ForeignKey("analyses.id"), index=True)
    actor_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    correlation_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    kind: Mapped[str] = mapped_column(String(24))
    severity: Mapped[str] = mapped_column(String(16))
    source: Mapped[str] = mapped_column(String(20))
    result: Mapped[str] = mapped_column(String(24))
    evidence_ref: Mapped[str | None] = mapped_column(String(120))
    extension_client_id: Mapped[UUID | None] = mapped_column(ForeignKey("extension_clients.id"))
    client_event_id: Mapped[UUID | None] = mapped_column(Uuid)
    event_metadata: Mapped[dict | None] = mapped_column("metadata", JSON(none_as_null=True))


class ExperimentRun(Base):
    __tablename__ = "experiment_runs"
    __table_args__ = (
        CheckConstraint("experiment in ('E1', 'E2', 'E3')", name="ck_experiment_name"),
        CheckConstraint("dataset_kind in ('fixture', 'holdout', 'lab')", name="ck_experiment_dataset"),
        CheckConstraint("status in ('completed', 'failed') and finished_at >= started_at",
                        name="ck_experiment_finish"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    protocol_version: Mapped[str] = mapped_column(String(40))
    experiment: Mapped[str] = mapped_column(String(2))
    scenario: Mapped[str] = mapped_column(String(64))
    dataset_kind: Mapped[str] = mapped_column(String(12))
    dataset_hash: Mapped[str] = mapped_column(String(64))
    configuration_hash: Mapped[str] = mapped_column(String(64))
    manifest_hash: Mapped[str] = mapped_column(String(64))
    versions: Mapped[dict] = mapped_column(JSON)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(12))


class ExperimentResult(Base):
    __tablename__ = "experiment_results"
    __table_args__ = (
        CheckConstraint("finished_at >= started_at", name="ck_experiment_case_finish"),
        CheckConstraint("outcome in ('pass', 'fail', 'indeterminate')", name="ck_experiment_case_outcome"),
    )

    run_id: Mapped[UUID] = mapped_column(ForeignKey("experiment_runs.id"), primary_key=True)
    case_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    expected: Mapped[str] = mapped_column(String(48))
    actual: Mapped[str] = mapped_column(String(48))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    outcome: Mapped[str] = mapped_column(String(14))
    evidence_ref: Mapped[str | None] = mapped_column(String(120))
