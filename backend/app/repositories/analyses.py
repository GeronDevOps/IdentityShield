from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.models.records import Analysis, Policy
from app.schemas.api import AnalysisPage, AnalysisView, Summary


def current_policy(db: Session) -> Policy | None:
    return db.scalar(select(Policy).where(
        Policy.scope == "full_url", Policy.mode == "analysis", Policy.enabled.is_(True),
    ))


def analysis_page(db: Session, limit: int, offset: int, kind: str | None = None, *,
                  conditions: Sequence[ColumnElement] = ()) -> AnalysisPage:
    query = select(Analysis).where(*conditions)
    if kind is not None:
        query = query.where(Analysis.kind == kind)
    rows = list(db.scalars(query.order_by(Analysis.timestamp.desc(), Analysis.id.desc())
                           .offset(offset).limit(limit + 1)))
    return AnalysisPage(
        items=[AnalysisView.model_validate(row) for row in rows[:limit]],
        next_offset=offset + limit if len(rows) > limit else None,
    )


def analysis_summary(db: Session) -> Summary:
    total, high = db.execute(select(
        func.count(Analysis.id), func.count(Analysis.id).filter(Analysis.risk_level == "alto"),
    )).one()
    return Summary(total=total, high_risk=high)
