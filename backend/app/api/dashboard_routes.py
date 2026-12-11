from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.api.extension_routes import get_lab_policy
from app.api.iam_routes import employee_sessions
from app.auth.sessions import Admin, Database, PassiveAdmin
from app.core.http import JSONRoute
from app.core.limits import RollingLimit
from app.models.records import SecurityEvent
from app.repositories import dashboard, experiments
from app.schemas.api import AnalysisPage, AnalysisView
from app.schemas.dashboard import (
    AuditPage,
    CaseView,
    DashboardFilters,
    DashboardPageQuery,
    EmployeePage,
    EventPage,
    EventView,
    ExportFormat,
    Overview,
    ResultsPage,
    RunName,
    RunPage,
)
from app.schemas.extension import ExtensionPolicy
from app.schemas.iam import AdminSessionPage
from app.services.exports import EXPORT_LIMIT, download

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=100_000)]


def record_export(db: Session, admin: Admin, channel: str, run_id: UUID | None = None) -> None:
    db.add(SecurityEvent(
        actor_id=admin.user.id, correlation_id=run_id or uuid4(), timestamp=datetime.now(UTC),
        kind="export_created", severity="bajo", source="dashboard", result="registered",
        event_metadata={"channel": channel},
    ))
    db.commit()


def dashboard_router() -> APIRouter:
    router = APIRouter(tags=["dashboard"], dependencies=[Depends(RollingLimit(180))])
    exports = APIRouter(route_class=JSONRoute, dependencies=[Depends(RollingLimit(12))])

    @router.get("/dashboard/overview")
    def overview(admin: PassiveAdmin, db: Database, filters: Annotated[DashboardFilters, Query()]) -> Overview:
        return dashboard.overview(db, filters)

    @router.get("/dashboard/extension/policy")
    def extension_policy(admin: Admin, db: Database) -> ExtensionPolicy:
        return get_lab_policy(db)

    @router.get("/dashboard/analyses")
    def analyses(admin: Admin, db: Database, query: Annotated[DashboardPageQuery, Query()]) -> AnalysisPage:
        return dashboard.filtered_history(db, query, query.limit, query.offset)

    @router.get("/events")
    def events(admin: Admin, db: Database, query: Annotated[DashboardPageQuery, Query()]) -> EventPage:
        return dashboard.event_page(db, query, query.limit, query.offset)

    @router.get("/events/{event_id}")
    def event(event_id: UUID, admin: Admin, db: Database) -> EventView:
        item = dashboard.event_detail(db, event_id)
        if item is None:
            raise HTTPException(404)
        return item

    @router.get("/audit")
    def audit(admin: Admin, db: Database, limit: Limit = 20, offset: Offset = 0) -> AuditPage:
        return dashboard.audit_page(db, limit, offset)

    @router.get("/admin/portal/identities")
    def identities(admin: Admin, db: Database, limit: Limit = 20, offset: Offset = 0) -> EmployeePage:
        return dashboard.employees(db, limit, offset)

    @router.get("/dashboard/portal/sessions")
    def sessions(admin: Admin, db: Database, limit: Limit = 20, offset: Offset = 0) -> AdminSessionPage:
        return employee_sessions(db, limit, offset)

    @router.get("/experiments")
    def runs(admin: Admin, db: Database, limit: Limit = 20, offset: Offset = 0,
             experiment: RunName | None = None) -> RunPage:
        return experiments.list_runs(db, limit, offset, experiment)

    @router.get("/experiments/{run_id}/results")
    def results(run_id: UUID, admin: Admin, db: Database, limit: Limit = 20, offset: Offset = 0) -> ResultsPage:
        page = experiments.run_results(db, run_id, limit, offset)
        if page is None:
            raise HTTPException(404)
        return page

    @exports.post("/dashboard/metrics/export/{format}")
    def export_metrics(format: ExportFormat, filters: DashboardFilters, admin: Admin, db: Database) -> Response:
        payload = dashboard.overview(db, filters).model_dump(mode="json")
        rows = [{"metric": key, "group": "total", "value": payload[key]} for key in (
            "total", "high_risk", "alerts", "confirmed_blocks", "revoked_sessions",
        )]
        rows.extend({"metric": "risk_level", "group": key, "value": count}
                    for key, count in payload["categories"].items())
        rows.extend({"metric": key, "group": day["day"], "value": count}
                    for day in payload["daily"] for key, count in day.items() if key != "day")
        response = download(format, "identityshield-metricas", payload, columns=("metric", "group", "value"),
                            rows=rows)
        record_export(db, admin, "metrics")
        return response

    @exports.post("/dashboard/analyses/export/{format}")
    def export_analyses(format: ExportFormat, filters: DashboardFilters, admin: Admin, db: Database) -> Response:
        page = dashboard.filtered_history(db, filters, 1000, 0)
        if page.next_offset is not None:
            raise HTTPException(422)
        exported = AnalysisView.model_fields.keys() - {"message_details", "reasons"}
        rows = [item.model_dump(mode="json", include=exported) for item in page.items]
        response = download(format, "identityshield-analisis", rows,
                            columns=[name for name in AnalysisView.model_fields if name in exported], rows=rows)
        record_export(db, admin, "analyses")
        return response

    @exports.post("/events/export/{format}")
    def export_events(format: ExportFormat, filters: DashboardFilters, admin: Admin, db: Database) -> Response:
        page = dashboard.event_page(db, filters, EXPORT_LIMIT, 0)
        if page.next_offset is not None:
            raise HTTPException(422)
        rows = [item.model_dump(mode="json") for item in page.items]
        response = download(format, "identityshield-eventos", rows, columns=tuple(EventView.model_fields), rows=rows)
        record_export(db, admin, "events")
        return response

    @exports.post("/experiments/{run_id}/export/{format}")
    def export_run(run_id: UUID, format: ExportFormat, admin: Admin, db: Database) -> Response:
        page = experiments.run_results(db, run_id, EXPORT_LIMIT, 0)
        if page is None:
            raise HTTPException(404)
        if page.next_offset is not None:
            raise HTTPException(422)
        run = page.run.model_dump(mode="json")
        results = [item.model_dump(mode="json") for item in page.items]
        context = {key: run[key] for key in ("experiment", "scenario", "dataset_kind", "protocol_version",
                                             "dataset_hash", "configuration_hash", "manifest_hash")}
        rows = [{"run_id": run["id"], **context, **item} for item in results]
        response = download(format, "identityshield-experimento", {"run": run, "items": results},
                            columns=("run_id", *context, *CaseView.model_fields), rows=rows)
        record_export(db, admin, "experiment", run_id)
        return response

    router.include_router(exports)
    return router
