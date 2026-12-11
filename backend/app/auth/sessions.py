import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from hmac import compare_digest
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth.audit import audit_auth
from app.core.database import get_database
from app.core.http import COOKIE_NAME, require_origin
from app.models.records import SessionRecord, User

ABSOLUTE_TIMEOUT = timedelta(hours=8)
IDLE_TIMEOUT = timedelta(minutes=30)
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")
Database = Annotated[Session, Depends(get_database)]
PORTAL_COOKIE = "identityshield_portal"


def token_hash(token: str) -> str:
    return sha256(token.encode("ascii")).hexdigest()


def csrf_token(token: str) -> str:
    return sha256(f"csrf:{token}".encode("ascii")).hexdigest()


def issue_session(db: Session, user: User, previous: str | None) -> str:
    now = datetime.now(UTC)
    if previous and TOKEN_PATTERN.fullmatch(previous):
        retired = db.scalar(
            update(SessionRecord).where(
                SessionRecord.token_hash == token_hash(previous), SessionRecord.revoked_at.is_(None),
                SessionRecord.user_id.in_(select(User.id).where(User.role == user.role)),
            ).values(revoked_at=now).returning(SessionRecord.id)
        )
        if retired:
            audit_auth(db, "session_revoked", user, channel="rotation", session_id=retired)
    token = secrets.token_urlsafe(32)
    session_id = uuid4()
    db.add(SessionRecord(
        id=session_id, user_id=user.id, token_hash=token_hash(token), created_at=now,
        last_seen_at=now, expires_at=now + ABSOLUTE_TIMEOUT,
    ))
    audit_auth(db, "session_created", user, channel=user.role, session_id=session_id)
    return token


@dataclass(frozen=True, slots=True)
class AuthenticatedSession:
    user: User
    session: SessionRecord
    csrf: str


def require_session(request: Request, db: Session, cookie_name: str, role: str, *,
                    touch: bool = True) -> AuthenticatedSession:
    token = request.cookies.get(cookie_name)
    if not token or not TOKEN_PATTERN.fullmatch(token):
        raise HTTPException(401)
    now = datetime.now(UTC)
    query = (
        select(SessionRecord, User).join(User, User.id == SessionRecord.user_id).where(
            SessionRecord.token_hash == token_hash(token), SessionRecord.revoked_at.is_(None),
            SessionRecord.expires_at > now, SessionRecord.last_seen_at > now - IDLE_TIMEOUT,
            User.active.is_(True),
        )
    )
    row = db.execute(query.with_for_update(of=SessionRecord) if touch else query).one_or_none()
    if row is None:
        raise HTTPException(401)
    session, user = row
    if user.role != role:
        raise HTTPException(403)
    csrf = csrf_token(token)
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        require_origin(request)
        supplied = request.headers.get("X-CSRF-Token", "")
        if not supplied.isascii() or not compare_digest(csrf, supplied):
            raise HTTPException(403)

    if touch:
        session.last_seen_at = max(session.last_seen_at, now)
        if request.method in {"GET", "HEAD"}:
            db.commit()
    return AuthenticatedSession(user, session, csrf)


def require_admin(request: Request, db: Database) -> AuthenticatedSession:
    return require_session(request, db, COOKIE_NAME, "admin")


def require_portal(request: Request, db: Database) -> AuthenticatedSession:
    return require_session(request, db, PORTAL_COOKIE, "user")


def require_passive_admin(request: Request, db: Database) -> AuthenticatedSession:
    return require_session(request, db, COOKIE_NAME, "admin", touch=False)


def portal_cookie(request: Request, response: Response, token: str | None) -> None:
    attributes = {"httponly": True, "samesite": "strict", "secure": request.app.state.settings.secure_cookie}
    if token is None:
        response.delete_cookie(PORTAL_COOKIE, **attributes)
    else:
        response.set_cookie(PORTAL_COOKIE, token, max_age=int(ABSOLUTE_TIMEOUT.total_seconds()), **attributes)


Admin = Annotated[AuthenticatedSession, Depends(require_admin)]
PassiveAdmin = Annotated[AuthenticatedSession, Depends(require_passive_admin)]
Portal = Annotated[AuthenticatedSession, Depends(require_portal)]
