from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select, text

from app.auth.audit import audit_auth
from app.auth.passwords import verify_password
from app.auth.sessions import ABSOLUTE_TIMEOUT, Admin, Database, csrf_token, issue_session
from app.core.config import Settings
from app.core.http import COOKIE_NAME, JSONRoute
from app.core.limits import RollingLimit
from app.models.records import User
from app.repositories.analyses import analysis_page, analysis_summary
from app.schemas.api import (
    AnalysisPage,
    AnalysisView,
    Identity,
    LoginInput,
    MessageInput,
    Summary,
    URLInput,
)
from app.services.analysis_store import validated_policy
from app.services.message_analysis import analyze_message
from app.services.url_analysis import analyze_url


def build_router() -> APIRouter:
    router = APIRouter()
    json_router = APIRouter(route_class=JSONRoute)
    login_limit = RollingLimit(8)
    analysis_limit = RollingLimit(120)

    @router.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @router.get("/ready")
    def ready(db: Database) -> dict[str, str]:
        if db.scalar(text("SELECT version_num FROM alembic_version")) != "0005_security_dashboard":
            raise HTTPException(503)
        validated_policy(db)
        return {"status": "ready"}

    @json_router.post("/auth/login", dependencies=[Depends(login_limit)])
    def login(body: LoginInput, request: Request, response: Response, db: Database) -> Identity:
        user = db.scalar(select(User).where(User.username == body.username))
        eligible = user and user.active and user.role == "admin" and user.auth_mode == "password"
        if not verify_password(user.password_hash if eligible else None, body.password) or not user:
            audit_auth(db, "auth_denied", None)
            db.commit()
            raise HTTPException(401)
        token = issue_session(db, user, request.cookies.get(COOKIE_NAME))
        audit_auth(db, "auth_success", user)
        db.commit()
        settings: Settings = request.app.state.settings
        response.set_cookie(
            COOKIE_NAME, token, max_age=int(ABSOLUTE_TIMEOUT.total_seconds()),
            httponly=True, samesite="strict", secure=settings.secure_cookie,
        )
        return Identity(username=user.username, csrf_token=csrf_token(token))

    @router.get("/auth/me")
    def identity(admin: Admin) -> Identity:
        return Identity(username=admin.user.username, csrf_token=admin.csrf)

    @router.post("/auth/logout", status_code=204)
    def logout(request: Request, admin: Admin, db: Database) -> Response:
        admin.session.revoked_at = datetime.now(UTC)
        audit_auth(db, "session_revoked", admin.user, channel="admin_logout", session_id=admin.session.id)
        db.commit()
        response = Response(status_code=204)
        response.delete_cookie(
            COOKIE_NAME, httponly=True, samesite="strict", secure=request.app.state.settings.secure_cookie,
        )
        return response

    @json_router.post("/analysis/url", status_code=201, dependencies=[Depends(analysis_limit)])
    def create_analysis(body: URLInput, request: Request, admin: Admin, db: Database) -> AnalysisView:
        return AnalysisView.model_validate(analyze_url(db, admin.user, body.url, request.app.state.models))

    @json_router.post("/analysis/message", status_code=201, dependencies=[Depends(analysis_limit)])
    def create_message(body: MessageInput, request: Request, admin: Admin, db: Database) -> AnalysisView:
        return AnalysisView.model_validate(analyze_message(db, admin.user, body.text, request.app.state.models))

    @router.get("/analysis/url")
    def list_analyses(
        admin: Admin, db: Database,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> AnalysisPage:
        return analysis_page(db, limit, offset, "url")

    @router.get("/analysis/history")
    def list_history(
        admin: Admin, db: Database,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> AnalysisPage:
        return analysis_page(db, limit, offset)

    @router.get("/dashboard/summary")
    def get_summary(admin: Admin, db: Database) -> Summary:
        return analysis_summary(db)

    router.include_router(json_router)
    return router
