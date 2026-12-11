from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import Date, case, cast, column, exists, func, literal, select, table, union_all
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.models.records import Analysis, PasskeyCredential, SecurityEvent, User
from app.repositories.analyses import analysis_page
from app.schemas.api import AnalysisPage
from app.schemas.dashboard import (
    AuditPage,
    AuditView,
    DashboardFilters,
    EmployeePage,
    EmployeeView,
    EventPage,
    EventView,
    Overview,
    OverviewDay,
)

EVENT_KINDS = (
    "analysis", "alert", "policy_installed", "policy_removed", "block_confirmed",
    "auth_success", "auth_denied", "session_created", "session_revoked", "passkey_registered",
    "passkey_counter_anomaly", "export_created",
)
EVENT_MODES = case(
    ((SecurityEvent.source == "manual") | (SecurityEvent.kind == "analysis"), "analisis"),
    (SecurityEvent.source == "auth", "identidad"),
    (SecurityEvent.source == "dashboard", "administracion"),
    (SecurityEvent.kind.in_(("block_confirmed", "policy_installed")), "prevencion"),
    else_="observacion",
)
EVENT_DATASETS = case((SecurityEvent.source == "manual", "manual"), else_="lab")
CONFIRMED_BLOCK = (
    (SecurityEvent.source == "runner") & (SecurityEvent.kind == "block_confirmed")
    & (SecurityEvent.result == "confirmed") & SecurityEvent.evidence_ref.is_not(None)
)
AUDIT = table("audit_logs", *(column(key) for key in (
    "id", "actor_id", "action", "target_type", "target_id", "result", "timestamp", "channel",
)))


def predicates(filters: DashboardFilters, timestamp: ColumnElement, *,
               source: ColumnElement, severity: ColumnElement, mode: ColumnElement,
               dataset: ColumnElement) -> list[ColumnElement]:
    matches = [
        field == value for field, value in (
            (source, filters.source), (severity, filters.severity),
            (mode, filters.mode), (dataset, filters.dataset),
        ) if value is not None
    ]
    if filters.start:
        matches.append(timestamp >= datetime.combine(filters.start, time.min, UTC))
    if filters.end:
        matches.append(timestamp < datetime.combine(filters.end + timedelta(days=1), time.min, UTC))
    return matches


def analysis_conditions(filters: DashboardFilters) -> list[ColumnElement]:
    return predicates(filters, Analysis.timestamp, source=Analysis.source, severity=Analysis.risk_level,
                      mode=literal("analisis"), dataset=Analysis.dataset_kind)


def event_conditions(filters: DashboardFilters) -> list[ColumnElement]:
    return [SecurityEvent.kind.in_(EVENT_KINDS), SecurityEvent.source.in_((
        "manual", "extension", "auth", "runner", "dashboard",
    )), *predicates(filters, SecurityEvent.timestamp, source=SecurityEvent.source,
                    severity=SecurityEvent.severity, mode=EVENT_MODES, dataset=EVENT_DATASETS)]


def next_page(rows: Sequence, limit: int, offset: int) -> int | None:
    return offset + limit if len(rows) > limit else None


def filtered_history(db: Session, filters: DashboardFilters, limit: int, offset: int) -> AnalysisPage:
    return analysis_page(db, limit, offset, conditions=analysis_conditions(filters))


def overview(db: Session, filters: DashboardFilters) -> Overview:
    end = filters.end or datetime.now(UTC).date()
    start = max(filters.start or date.min, end - timedelta(days=29))
    days = (start + timedelta(days=step) for step in range((end - start).days + 1))
    series = {day: OverviewDay(day=day) for day in days}
    categories = {"bajo": 0, "medio": 0, "alto": 0, "indeterminado": 0}
    result = Overview(total=0, high_risk=0, categories=categories, daily=list(series.values()))
    records = union_all(
        select(Analysis.timestamp.label("stamp"), literal("analyses").label("metric"),
               Analysis.risk_level.label("severity")).where(*analysis_conditions(filters)),
        select(SecurityEvent.timestamp, case(
            (SecurityEvent.kind == "alert", "alerts"),
            (CONFIRMED_BLOCK, "confirmed_blocks"),
            else_="revoked_sessions",
        ), SecurityEvent.severity).where(*event_conditions(filters),
            (SecurityEvent.kind.in_(("alert", "session_revoked"))) | CONFIRMED_BLOCK),
    ).subquery()
    utc_day = cast(func.timezone("UTC", records.c.stamp), Date)
    bucket = case((utc_day.between(start, end), utc_day)).label("bucket")
    for day, metric, severity, count in db.execute(select(
        bucket, records.c.metric, records.c.severity, func.count(),
    ).group_by(bucket, records.c.metric, records.c.severity)):
        if metric == "analyses":
            result.total += count
            result.categories[severity] += count
        else:
            setattr(result, metric, getattr(result, metric) + count)
        if day is not None:
            setattr(series[day], metric, getattr(series[day], metric) + count)
    result.high_risk = result.categories["alto"]
    return result


def event_projection():
    return select(
        SecurityEvent.id, SecurityEvent.analysis_id, SecurityEvent.timestamp, SecurityEvent.kind,
        SecurityEvent.severity, SecurityEvent.source, SecurityEvent.result, SecurityEvent.evidence_ref,
        EVENT_MODES.label("mode"), EVENT_DATASETS.label("dataset"),
        case((CONFIRMED_BLOCK, "confirmado"), (SecurityEvent.source == "extension", "reportado"),
             else_="registrado").label("evidence_status"),
        case((SecurityEvent.source == "extension", SecurityEvent.event_metadata["policy_version"].as_string()))
        .label("policy_version"),
    )


def event_page(db: Session, filters: DashboardFilters, limit: int, offset: int) -> EventPage:
    rows = list(db.execute(event_projection().where(*event_conditions(filters))
                           .order_by(SecurityEvent.timestamp.desc(), SecurityEvent.id.desc())
                           .offset(offset).limit(limit + 1)).mappings())
    return EventPage(items=[EventView.model_validate(row) for row in rows[:limit]],
                     next_offset=next_page(rows, limit, offset))


def event_detail(db: Session, event_id: UUID) -> EventView | None:
    row = db.execute(event_projection().where(
        SecurityEvent.id == event_id, *event_conditions(DashboardFilters()),
    )).mappings().first()
    return EventView.model_validate(row) if row else None


def audit_page(db: Session, limit: int, offset: int) -> AuditPage:
    rows = list(db.execute(select(AUDIT).order_by(AUDIT.c.timestamp.desc(), AUDIT.c.id.desc())
                           .offset(offset).limit(limit + 1)).mappings())
    return AuditPage(items=[AuditView.model_validate(row) for row in rows[:limit]],
                     next_offset=next_page(rows, limit, offset))


def employees(db: Session, limit: int, offset: int) -> EmployeePage:
    enrolled = exists(select(PasskeyCredential.id).where(PasskeyCredential.user_id == User.id))
    rows = list(db.execute(select(User.username, User.auth_mode, User.active, enrolled.label("passkey_registered"))
                           .where(User.role == "user").order_by(User.username).offset(offset)
                           .limit(limit + 1)).mappings())
    return EmployeePage(items=[EmployeeView.model_validate(row) for row in rows[:limit]],
                        next_offset=next_page(rows, limit, offset))
