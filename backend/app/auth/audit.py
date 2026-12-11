from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.models.records import SecurityEvent, User


def audit_auth(db: Session, kind: str, user: User | None, *,
               channel: str | None = None, session_id: UUID | None = None) -> None:
    denied = kind in {"auth_denied", "passkey_counter_anomaly"}
    metadata = {"channel": channel} if channel else None
    db.add(SecurityEvent(
        actor_id=user.id if user else None, correlation_id=session_id or uuid4(), timestamp=datetime.now(UTC),
        kind=kind, severity="medio" if denied else "bajo", source="auth",
        result="denied" if denied else "registered", event_metadata=metadata,
    ))
