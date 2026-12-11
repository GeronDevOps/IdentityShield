from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.api import ReasonView

LabHost = Literal["127.0.0.1", "localhost"]
ExtensionVersion = Annotated[str, Field(pattern=r"^extension-lab-[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}$")]


class LabRule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Literal[1001]
    origin: Literal["http://127.0.0.1:8081"]
    path: Literal["/riesgo"]
    action: Literal["redirect_warning"]


class ExtensionPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: ExtensionVersion
    rules: Annotated[list[LabRule], Field(min_length=1, max_length=1)]
    exclusions: Annotated[list[Literal["http://localhost:8080"]], Field(min_length=1, max_length=1)]


class HostInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    host: LabHost


class HostAssessment(BaseModel):
    host: LabHost
    input_scope: Literal["host_only"] = "host_only"
    risk_score: int
    risk_level: Literal["bajo", "medio", "alto", "indeterminado"]
    reasons: list[ReasonView]
    heuristic_version: str
    policy_version: str


class ExtensionEventInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: UUID
    policy_version: ExtensionVersion
    kind: Literal["policy_installed", "policy_removed"]
    rule_id: Literal[1001]
