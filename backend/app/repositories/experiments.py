from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.records import ExperimentResult, ExperimentRun
from app.repositories.dashboard import next_page
from app.schemas.dashboard import CaseView, ResultsPage, RunName, RunPage, RunView


def run_query():
    count = select(func.count()).where(ExperimentResult.run_id == ExperimentRun.id).scalar_subquery()
    return select(ExperimentRun, count)


def run_view(row: ExperimentRun, cases: int) -> RunView:
    return RunView.model_validate({**{field: getattr(row, field) for field in RunView.model_fields if field != "cases"},
                                   "cases": cases})


def list_runs(db: Session, limit: int, offset: int, experiment: RunName | None) -> RunPage:
    query = run_query()
    if experiment:
        query = query.where(ExperimentRun.experiment == experiment)
    rows = list(db.execute(query.order_by(ExperimentRun.started_at.desc(), ExperimentRun.id.desc())
                           .offset(offset).limit(limit + 1)))
    return RunPage(items=[run_view(run, count) for run, count in rows[:limit]],
                   next_offset=next_page(rows, limit, offset))


def run_results(db: Session, run_id: UUID, limit: int, offset: int) -> ResultsPage | None:
    row = db.execute(run_query().where(ExperimentRun.id == run_id)).one_or_none()
    if row is None:
        return None
    run, count = row
    cases = list(db.scalars(select(ExperimentResult).where(ExperimentResult.run_id == run_id)
                            .order_by(ExperimentResult.case_id).offset(offset).limit(limit + 1)))
    return ResultsPage(run=run_view(run, count), items=[CaseView.model_validate(case) for case in cases[:limit]],
                       next_offset=next_page(cases, limit, offset))
