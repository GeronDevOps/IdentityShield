from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, FiniteFloat, model_validator

from app.schemas.dashboard import Checksum, Identifier

CaseId = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,79}$")]
Duration = Annotated[FiniteFloat, Field(ge=0)]


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    case_id: CaseId
    started_at: AwareDatetime
    finished_at: AwareDatetime
    duration_ms: Duration


class Classification(Observation):
    variant: Literal["heuristic", "ml", "hybrid"]
    group: Annotated[str, Field(pattern=r"^[a-f0-9]{24}$")]
    expected: Literal["phishing", "legitimate"]
    actual: Literal["phishing", "legitimate", "abstain"]


class Navigation(Observation):
    variant: Literal["A", "B"]
    route: Literal["riesgo", "legitimo"]
    pair: int = Field(ge=1, le=100)
    browser: Literal["warning", "neutral", "unknown"]
    http_status: int | None = Field(ge=100, le=599)
    rules_before: Literal[0, 1]
    server_before: int = Field(ge=0)
    server_after: int = Field(ge=0)
    case_requests: int = Field(ge=0)


Scenario = Literal["password-A", "password-B", "passkey-B", "origin-B", "revoked-B"]
AuthResult = Literal["accepted", "denied", "browser-denied", "unknown"]


class Authentication(Observation):
    variant: Scenario
    pair: int = Field(ge=1, le=20)
    actual: AuthResult
    http_status: int | None = Field(ge=100, le=599)

    @model_validator(mode="after")
    def status_matches_observation(self) -> Self:
        expected_status = {"accepted": 200, "denied": 401, "browser-denied": None}
        if self.actual != "unknown" and self.http_status != expected_status[self.actual]:
            raise ValueError("El estado HTTP no concuerda con la observación.")
        if self.actual == "browser-denied" and self.variant != "origin-B":
            raise ValueError("El rechazo del navegador corresponde al control de origen.")
        return self


class Run(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    protocol: Literal["phase6-v1"]
    experiment: Literal["E1", "E2", "E3"]
    dataset_kind: Literal["fixture", "holdout", "lab"]
    dataset_hash: Checksum
    configuration_hash: Checksum
    versions: dict[Identifier, Identifier] = Field(min_length=1, max_length=12)
    task: Literal["url", "message"] | None = None
    started_at: AwareDatetime
    finished_at: AwareDatetime
    rows: list[Classification | Navigation | Authentication] = Field(max_length=150_000)

    @model_validator(mode="after")
    def coherent(self) -> Self:
        record_type = {"E1": Classification, "E2": Navigation, "E3": Authentication}[self.experiment]
        if self.experiment == "E1":
            if self.task is None or self.dataset_kind == "lab":
                raise ValueError("E1 requiere tarea y procedencia de dataset.")
        elif self.task is not None or self.dataset_kind != "lab":
            raise ValueError("E2 y E3 requieren origen de laboratorio.")
        if self.finished_at < self.started_at or any(
            not isinstance(row, record_type)
            or not self.started_at <= row.started_at <= row.finished_at <= self.finished_at
            for row in self.rows
        ):
            raise ValueError("Observación fuera de la corrida o del intervalo.")
        if len({(row.case_id, row.variant) for row in self.rows}) != len(self.rows):
            raise ValueError("Hay observaciones duplicadas.")
        if self.experiment == "E1":
            paired: dict[str, set[tuple[str, str, str]]] = {}
            for row in self.rows:
                assert isinstance(row, Classification)
                paired.setdefault(row.variant, set()).add((row.case_id, row.expected, row.group))
            if paired and (len(paired) != 3 or len({frozenset(value) for value in paired.values()}) != 1):
                raise ValueError("Las variantes de E1 requieren las mismas muestras y etiquetas.")
        else:
            keys = {(row.variant, row.pair, row.route if isinstance(row, Navigation) else None)
                    for row in self.rows if not isinstance(row, Classification)}
            if len(keys) != len(self.rows):
                raise ValueError("Hay observaciones repetidas para una misma pareja.")
        return self


class LatencySample(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    index: int = Field(ge=1, le=100)
    http_status: int = Field(ge=100, le=599)
    total_ms: Duration
    analysis_ms: Duration | None


class LatencyRun(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    protocol: Literal["phase6-v1"]
    warmup: Literal[5]
    target_p95_ms: Literal[500]
    started_at: AwareDatetime
    finished_at: AwareDatetime
    samples: list[LatencySample] = Field(min_length=100, max_length=100)

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if (self.finished_at < self.started_at or [row.index for row in self.samples] != list(range(1, 101))
                or any((row.http_status == 201) != (row.analysis_ms is not None) for row in self.samples)):
            raise ValueError("La serie de latencia no concuerda con el protocolo.")
        return self


class ProcessSample(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    utc: AwareDatetime
    cpu_seconds: Duration
    working_set_bytes: int = Field(gt=0)
