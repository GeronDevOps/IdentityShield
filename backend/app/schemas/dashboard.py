from datetime import date, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.detection.policy import RiskLevel
from app.schemas.api import Summary

Source = Literal["manual", "extension", "auth", "runner", "dashboard"]
Mode = Literal["analisis", "observacion", "prevencion", "identidad", "administracion"]
Dataset = Literal["manual", "lab", "fixture", "holdout"]
ExportFormat = Literal["csv", "json"]
Reference = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,119}$")]
Checksum = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,47}$")]
RunName = Literal["E1", "E2", "E3"]


class DashboardFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: date | None = None
    end: date | None = None
    source: Source | None = None
    severity: RiskLevel | None = None
    mode: Mode | None = None
    dataset: Dataset | None = None

    @model_validator(mode="after")
    def valid_dates(self) -> Self:
        # También permite calcular el límite exclusivo y los días de la gráfica.
        if any(day and not 2000 <= day.year <= 2100 for day in (self.start, self.end)):
            raise ValueError("Fecha fuera del intervalo admitido.")
        if self.start and self.end and self.start > self.end:
            raise ValueError("Intervalo de fechas invertido.")
        return self


class DashboardPageQuery(DashboardFilters):
    offset: int = Field(default=0, ge=0, le=100_000)
    limit: int = Field(default=20, ge=1, le=100)


class OverviewDay(BaseModel):
    day: date
    analyses: int = 0
    alerts: int = 0
    confirmed_blocks: int = 0
    revoked_sessions: int = 0


class Overview(Summary):
    alerts: int = 0
    confirmed_blocks: int = 0
    revoked_sessions: int = 0
    categories: dict[RiskLevel, int]
    daily: list[OverviewDay]


class EventView(BaseModel):
    id: UUID
    analysis_id: UUID | None
    timestamp: datetime
    kind: str
    severity: RiskLevel
    source: Source
    result: str
    mode: Mode
    dataset: Dataset
    evidence_ref: str | None
    evidence_status: Literal["registrado", "reportado", "confirmado"]
    policy_version: str | None = None


class EventPage(BaseModel):
    items: list[EventView]
    next_offset: int | None


class AuditView(BaseModel):
    id: UUID
    actor_id: UUID | None
    action: str
    target_type: str
    target_id: UUID | None
    result: str
    timestamp: datetime
    channel: str | None


class AuditPage(BaseModel):
    items: list[AuditView]
    next_offset: int | None


class EmployeeView(BaseModel):
    username: str
    auth_mode: Literal["password", "passkey_only"]
    active: bool
    passkey_registered: bool


class EmployeePage(BaseModel):
    items: list[EmployeeView]
    next_offset: int | None


class RunData(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)
    id: UUID
    protocol_version: Identifier = Field(max_length=40)
    experiment: RunName
    scenario: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")]
    dataset_kind: Literal["fixture", "holdout", "lab"]
    dataset_hash: Checksum
    configuration_hash: Checksum
    versions: Annotated[dict[Identifier, Identifier], Field(min_length=1, max_length=12)]
    started_at: AwareDatetime
    finished_at: AwareDatetime
    status: Literal["completed", "failed"]


class RunView(RunData):
    manifest_hash: Checksum
    cases: int


class CaseView(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)
    case_id: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")]
    expected: Identifier
    actual: Identifier
    started_at: AwareDatetime
    finished_at: AwareDatetime
    outcome: Literal["pass", "fail", "indeterminate"]
    evidence_ref: Reference | None = None


class ExperimentManifest(RunData):
    results: Annotated[list[CaseView], Field(max_length=5000)]

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if self.finished_at < self.started_at or (not self.results and self.status == "completed"):
            raise ValueError("Intervalo o resultados de corrida inválidos.")
        if len({result.case_id for result in self.results}) != len(self.results):
            raise ValueError("Los identificadores de caso deben ser únicos.")
        if any(not self.started_at <= case.started_at <= case.finished_at <= self.finished_at
               for case in self.results):
            raise ValueError("Hay un caso fuera del intervalo de ejecución.")
        return self


class RunPage(BaseModel):
    items: list[RunView]
    next_offset: int | None


class ResultsPage(BaseModel):
    run: RunView
    items: list[CaseView]
    next_offset: int | None
