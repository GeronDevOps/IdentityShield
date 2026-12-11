from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.detection.message_text import MAX_MESSAGE_LENGTH
from app.detection.models import ModelLabel, ModelStatus, ScoreType
from app.detection.policy import RecommendedAction, RiskLevel
from app.detection.url_parser import MAX_URL_LENGTH

Username = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{2,47}$")]


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    username: Username
    password: Annotated[str, Field(min_length=1, max_length=128, repr=False)]


class Identity(BaseModel):
    username: str
    role: Literal["admin"] = "admin"
    csrf_token: str


class URLInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    url: Annotated[str, Field(min_length=1, max_length=MAX_URL_LENGTH, repr=False)]


class MessageInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    text: Annotated[str, Field(min_length=1, max_length=MAX_MESSAGE_LENGTH, repr=False)]


class ReasonView(BaseModel):
    code: str
    description: str
    points: int


class ModelView(BaseModel):
    model_version: str | None = None
    model_dataset: Literal["fixture", "authorized"] | None = None
    ml_status: ModelStatus = "no_evaluado"
    ml_label: ModelLabel | None = None
    ml_score_type: ScoreType | None = None
    ml_score: float | None = None
    ml_disagreement: bool | None = None


class LinkedURLView(ModelView):
    redacted_input: str
    risk_score: int
    risk_level: RiskLevel
    recommended_action: RecommendedAction
    reasons: list[ReasonView]


class MessageDetails(BaseModel):
    urls: list[LinkedURLView]
    invalid_links: int
    links_limited: bool


class AnalysisView(ModelView):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    timestamp: datetime
    kind: Literal["url", "message"]
    input_scope: Literal["full_url", "message"]
    redacted_input: str | None
    risk_score: int | None
    risk_level: RiskLevel
    verdict: Literal["estimacion_heuristica", "estimacion_hibrida"]
    reasons: list[ReasonView]
    recommended_action: RecommendedAction
    heuristic_version: str
    policy_version: str
    fusion_version: str | None = None
    message_details: MessageDetails | None = None
    latency_ms: float
    source: Literal["manual"]
    dataset_kind: Literal["manual"]
    evidence_status: Literal["analisis_registrado"]


class AnalysisPage(BaseModel):
    items: list[AnalysisView]
    next_offset: int | None


class Summary(BaseModel):
    total: int
    high_risk: int
