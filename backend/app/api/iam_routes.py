from datetime import UTC, datetime
from typing import Never
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fido2.server import Fido2Server
from sqlalchemy import ColumnElement, Select, select, update
from sqlalchemy.orm import Session

from app.auth import passkeys
from app.auth.audit import audit_auth
from app.auth.passwords import verify_password
from app.auth.sessions import (
    IDLE_TIMEOUT,
    PORTAL_COOKIE,
    Admin,
    Database,
    Portal,
    csrf_token,
    issue_session,
    portal_cookie,
)
from app.core.http import JSONRoute
from app.core.limits import RollingLimit
from app.models.records import SessionRecord, User
from app.repositories.dashboard import next_page
from app.schemas.api import LoginInput
from app.schemas.iam import (
    AdminSessionPage,
    AdminSessionView,
    CeremonyOptions,
    LoginVerification,
    PasskeyLoginOptions,
    PasskeyRegisterOptions,
    PortalIdentity,
    RegisterVerification,
    SessionView,
)


def portal_identity(user: User, csrf: str) -> PortalIdentity:
    return PortalIdentity(username=user.username, auth_mode=user.auth_mode, csrf_token=csrf)


def finish_login(db: Session, request: Request, response: Response, user: User, channel: str) -> PortalIdentity:
    token = issue_session(db, user, request.cookies.get(PORTAL_COOKIE))
    audit_auth(db, "auth_success", user, channel=channel)
    db.commit()
    portal_cookie(request, response, token)
    return portal_identity(user, csrf_token(token))


def passkey_server(request: Request) -> Fido2Server:
    try:
        return passkeys.server_for(request.app.state.settings.origin)
    except ValueError:
        raise HTTPException(503) from None


def deny(db: Session, channel: str) -> Never:
    audit_auth(db, "auth_denied", None, channel=channel)
    db.commit()
    raise HTTPException(401)


def session_view(session: SessionRecord, current: UUID | None) -> SessionView:
    return SessionView(id=session.id, created_at=session.created_at, last_seen_at=session.last_seen_at,
                       expires_at=session.expires_at, current=session.id == current)


def active_sessions() -> tuple[ColumnElement[bool], ...]:
    now = datetime.now(UTC)
    return (SessionRecord.revoked_at.is_(None), SessionRecord.expires_at > now,
            SessionRecord.last_seen_at > now - IDLE_TIMEOUT)


def employee_sessions(db: Session, limit: int, offset: int) -> AdminSessionPage:
    rows = list(db.execute(select(SessionRecord, User.username).join(User, User.id == SessionRecord.user_id)
                           .where(User.role == "user", *active_sessions())
                           .order_by(SessionRecord.last_seen_at.desc(), SessionRecord.id)
                           .offset(offset).limit(limit + 1)))
    return AdminSessionPage(
        items=[AdminSessionView(username=name, **session_view(row, None).model_dump()) for row, name in rows[:limit]],
        next_offset=next_page(rows, limit, offset),
    )


def revoke(db: Session, actor: User, target: UUID,
           allowed_user_ids: list[UUID] | Select[tuple[UUID]], channel: str) -> None:
    revoked = db.scalar(update(SessionRecord).where(
        SessionRecord.id == target, SessionRecord.user_id.in_(allowed_user_ids), *active_sessions(),
    ).values(revoked_at=datetime.now(UTC)).returning(SessionRecord.id))
    if revoked is None:
        raise HTTPException(404)
    audit_auth(db, "session_revoked", actor, channel=channel, session_id=revoked)
    db.commit()


def build_iam_router() -> APIRouter:
    router = APIRouter(tags=["portal-iam"])
    json_router = APIRouter(route_class=JSONRoute)
    passwords = RollingLimit(8)
    options = RollingLimit(20)
    verifies = RollingLimit(20)

    @json_router.post("/portal/auth/login", dependencies=[Depends(passwords)])
    def login(body: LoginInput, request: Request, response: Response, db: Database) -> PortalIdentity:
        user = db.scalar(select(User).where(User.username == body.username, User.role == "user",
                                           User.active.is_(True), User.auth_mode == "password"))
        if not verify_password(user.password_hash if user is not None else None, body.password) or user is None:
            deny(db, "portal_password")
        return finish_login(db, request, response, user, "portal_password")

    @router.get("/portal/auth/me")
    def identity(portal: Portal) -> PortalIdentity:
        return portal_identity(portal.user, portal.csrf)

    @router.get("/portal/workspace")
    def workspace(portal: Portal) -> dict[str, str]:
        return {"organization": "Lumenvalle", "document": "Resumen del turno de demostración",
                "summary": "La revisión ficticia de materiales está programada para el viernes."}

    @router.post("/portal/auth/logout", status_code=204)
    def logout(request: Request, portal: Portal, db: Database) -> Response:
        portal.session.revoked_at = datetime.now(UTC)
        audit_auth(db, "session_revoked", portal.user, channel="portal_logout", session_id=portal.session.id)
        db.commit()
        response = Response(status_code=204)
        portal_cookie(request, response, None)
        return response

    @json_router.post("/auth/passkeys/register/options", dependencies=[Depends(options)])
    def register_options(body: PasskeyRegisterOptions, request: Request, db: Database) -> CeremonyOptions:
        try:
            result = passkeys.begin_enrollment(db, passkey_server(request), body.username, body.bootstrap_token)
        except passkeys.RejectedPasskey:
            deny(db, passkeys.CHANNEL)
        db.commit()
        return result

    @json_router.post("/auth/passkeys/register/verify", status_code=204, dependencies=[Depends(verifies)])
    def register_verify(body: RegisterVerification, request: Request, db: Database) -> Response:
        try:
            user = passkeys.complete_enrollment(db, passkey_server(request), body)
        except passkeys.RejectedPasskey:
            deny(db, passkeys.CHANNEL)
        audit_auth(db, "passkey_registered", user, channel=passkeys.CHANNEL)
        db.commit()
        return Response(status_code=204)

    @json_router.post("/auth/passkeys/login/options", dependencies=[Depends(options)])
    def login_options(body: PasskeyLoginOptions, request: Request, db: Database) -> CeremonyOptions:
        result = passkeys.begin_login(db, passkey_server(request), body.username)
        db.commit()
        return result

    @json_router.post("/auth/passkeys/login/verify", dependencies=[Depends(verifies)])
    def login_verify(body: LoginVerification, request: Request, response: Response, db: Database) -> PortalIdentity:
        try:
            user = passkeys.complete_login(db, passkey_server(request), body)
        except passkeys.RejectedPasskey:
            deny(db, passkeys.CHANNEL)
        return finish_login(db, request, response, user, passkeys.CHANNEL)

    @router.get("/sessions")
    def own_sessions(portal: Portal, db: Database) -> list[SessionView]:
        rows = db.scalars(select(SessionRecord).where(SessionRecord.user_id == portal.user.id, *active_sessions())
                         .order_by(SessionRecord.last_seen_at.desc(), SessionRecord.id).limit(100))
        return [session_view(row, portal.session.id) for row in rows]

    @router.delete("/sessions/{session_id}", status_code=204)
    def revoke_own(session_id: UUID, request: Request, portal: Portal, db: Database) -> Response:
        revoke(db, portal.user, session_id, [portal.user.id], "portal_revoke")
        response = Response(status_code=204)
        if session_id == portal.session.id:
            portal_cookie(request, response, None)
        return response

    @router.get("/admin/portal/sessions")
    def portal_sessions(admin: Admin, db: Database) -> list[AdminSessionView]:
        return employee_sessions(db, 100, 0).items

    @router.delete("/admin/portal/sessions/{session_id}", status_code=204)
    def revoke_portal(session_id: UUID, admin: Admin, db: Database) -> Response:
        revoke(db, admin.user, session_id, select(User.id).where(User.role == "user"), "admin_revoke")
        return Response(status_code=204)

    router.include_router(json_router)
    return router
